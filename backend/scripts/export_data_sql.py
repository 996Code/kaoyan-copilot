"""把数据库内容导出成**可读的 SQL 脚本**（不是 pg_dump 的 COPY 格式），拆成多个小文件。

为什么不用 `pg_dump`
--------------------
`pg_dump --data-only` 产出的是 COPY 段 + 大段二进制转义（\\x 十六进制），
人读不了、也不好 diff，而且**把个人数据（用户、口令哈希、作答记录）和
密钥（system_settings.llm_api_key）一起导出**。

目录布局（backend/data-sql/，全部明文 .sql，随 git 走）
------------------------------------------------------

    schema.sql                  建表 + 索引 + 外键（从 SQLAlchemy 模型生成，与代码同源）
    0_shared/                   跨域共享：科目 / 模块 / 词汇 / 知识卡
      10_subjects.sql  20_modules.sql  30_words.sql  40_knowledge_cards.sql
    1_kaoyan/  2_gaoxiang/  3_chuji/  4_gongkao/      四个考试域，一域一目录
      10_question_groups.sql
      20_questions.sql          单文件超过 ~8MB 时自动分片：20_questions.p01.sql、.p02.sql …
      30_knowledge_points.sql
      40_papers.sql  50_paper_sections.sql  60_paper_questions.sql
      70_question_knowledge_point.sql
    README.md                   布局与导入说明

设计要点
--------
* **序号即导入顺序**：目录名 / 文件名前的两位数字决定顺序，按名字排序就能导。
  共享表先于各域（题目引用模块）；域内按外键依赖：题组 → 题目 → 考点 → 卷 →
  分区 → 挂题 → 题目↔考点。四个域互相独立，先后无所谓。
* **分片只在 INSERT 语句边界切**：单条 INSERT 约 1MB / 200 行封顶，所以单个文件 ≤ ~9MB。
  带 id 的表在**最后一个分片**末尾 `setval` 到 MAX(id)（显式写 id 不会推进 SERIAL 序列）。
* **考点自引用外键**（knowledge_points.parent_id）：父 id 恒小于子 id（SERIAL 插入顺序
  决定），按 id 排序即父先于子，分片后跨文件也不会撞外键；导出时校验，万一不成立改用拓扑序。
* **JSONB 列**按列类型识别并做 JSON 编码（标量字符串 'D' 必须写成 '"D"'::jsonb，
  否则 Postgres 会把 D 当 JSON 解析报错）。列清单直接取自模型元数据，不会漂移。
* **幂等**：每条 INSERT 以 `ON CONFLICT DO NOTHING` 收尾（不带冲突目标 → 主键或
  任何唯一键撞上都跳过），重复导入不报错、不覆盖已有数据。
* **确定性输出**：文件里不写导出日期等易变信息 → 数据没变的文件重新导出后字节不变，
  git 不会产生无谓 diff。
* **保留 id**：题目/卷的 id 是外键引用目标，必须原样保留（不是自增重排）。
* **不导出敏感/个人数据**：`users`（口令哈希）、`system_settings`（含
  `llm_api_key`）、以及所有用户私有表（作答/错题/复习卡/模考记录/目标…）一律不导出。

用法（backend 目录）：
    .venv/bin/python -I scripts/export_data_sql.py                # 导出到 backend/data-sql/
    .venv/bin/python -I scripts/export_data_sql.py --out /tmp/x   # 指定输出目录

导入：`scripts/import_data_sql.py`（见该脚本；deploy.sh 会自动跑）。
"""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import Integer, select  # noqa: E402
from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.dialects.postgresql import JSONB  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

import app.models  # noqa: E402,F401  注册全部模型
from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Base, KnowledgeCard, KnowledgePoint, Module, Paper, PaperQuestion, PaperSection,
    Question, QuestionGroup, Subject, Word,
)
from app.models.question import question_knowledge_point  # noqa: E402

# ---------------------------------------------------------------- 布局

SHARED_DIR = "0_shared"
# 跨域共享（与考试域无关，或按科目/模块本身就分好域的小表）：科目/模块/词汇/知识速成卡
SHARED_TABLES = ("subjects", "modules", "words", "knowledge_cards")

# 域目录（序号即目录顺序）→ track
DOMAIN_DIRS = (
    ("1_kaoyan", "kaoyan"),
    ("2_gaoxiang", "gaoxiang"),
    ("3_chuji", "chuji"),
    ("4_gongkao", "gongkao"),
)
# 域内表：**顺序即外键依赖顺序**（题组先于题目；卷 → 分区 → 挂题；题目↔考点挂接最后）
DOMAIN_TABLES = (
    "question_groups",
    "questions",
    "knowledge_points",
    "papers",
    "paper_sections",
    "paper_questions",
    "question_knowledge_point",
)

# 单条 INSERT：最多 200 行 / 约 1MB（大字段行多时自动减行）
MAX_ROWS_PER_STMT = 200
MAX_STMT_BYTES = 1 << 20
# 单个 .sql 文件：约 8MB 封顶，只能在语句边界切
MAX_PART_BYTES = 8 << 20

PART_HEADER = (
    "-- {table}{part}\n"
    "-- 由 scripts/export_data_sql.py 生成；导入见同目录 README.md。\n"
    "-- 幂等：ON CONFLICT DO NOTHING。\n\n"
)


# ---------------------------------------------------------------- 字面量

def lit(v, is_json: bool = False) -> str:
    """Python 值 → SQL 字面量。is_json=True 时按 JSONB 列编码（任何标量都要 JSON 化）。"""
    if v is None:
        return "NULL"
    if is_json:
        # 字符串 "D" → '"D"'；dict/list → 原样 JSON；数字/布尔 → JSON 标量
        return "'" + json.dumps(v, ensure_ascii=False, default=str).replace("'", "''") + "'::jsonb"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, datetime.datetime):
        # 列是 timestamptz：统一转 UTC 再写，避免受导出机器时区影响
        if v.tzinfo is not None:
            v = v.astimezone(datetime.timezone.utc)
        return "'" + v.isoformat() + "'"
    if isinstance(v, datetime.date):
        return "'" + v.isoformat() + "'"
    return "'" + str(v).replace("'", "''") + "'"


# ---------------------------------------------------------------- DDL

def render_ddl() -> str:
    """从 SQLAlchemy 模型生成建表 + 索引 SQL（与代码同源，模型变了 SQL 跟着变）。

    IF NOT EXISTS：在已有库上重跑不报错（缺列由启动时的 ensure_schema 补）。
    """
    d = postgresql.dialect()
    out: list[str] = []
    for t in Base.metadata.sorted_tables:
        out.append(str(CreateTable(t, if_not_exists=True).compile(dialect=d)).strip() + ";")
        for ix in sorted(t.indexes, key=lambda i: i.name or ""):
            out.append(str(CreateIndex(ix, if_not_exists=True).compile(dialect=d)).strip() + ";")
    return "\n\n".join(out)


# ---------------------------------------------------------------- 取数

def _through_module(stmt, col):
    """题目/题组/考点 → modules → subjects，用于按域过滤。"""
    return (
        stmt.join(Module, col == Module.id)
        .join(Subject, Module.subject_id == Subject.id)
    )


def table_rows(session, table: str, track: str | None):
    """取一张表的数据。track=None 取全表（共享表）；否则按域过滤。"""
    T = {
        "subjects": Subject, "modules": Module, "words": Word, "knowledge_cards": KnowledgeCard,
    }
    if table in T:
        return session.scalars(select(T[table]).order_by(T[table].id)).all()

    if track is None:
        raise ValueError(f"{table} 必须按域导出（track 不能为空）")

    if table == "question_groups":
        stmt = _through_module(select(QuestionGroup), QuestionGroup.module_id)
        return session.scalars(stmt.where(Subject.track == track).order_by(QuestionGroup.id)).all()

    if table == "questions":
        stmt = _through_module(select(Question), Question.module_id)
        return session.scalars(stmt.where(Subject.track == track).order_by(Question.id)).all()

    if table == "knowledge_points":
        stmt = _through_module(select(KnowledgePoint), KnowledgePoint.module_id)
        return session.scalars(stmt.where(Subject.track == track).order_by(KnowledgePoint.id)).all()

    if table == "papers":
        stmt = select(Paper).join(Subject, Paper.subject_id == Subject.id)
        return session.scalars(stmt.where(Subject.track == track).order_by(Paper.id)).all()

    if table == "paper_sections":
        stmt = (
            select(PaperSection).join(Paper, PaperSection.paper_id == Paper.id)
            .join(Subject, Paper.subject_id == Subject.id)
        )
        return session.scalars(stmt.where(Subject.track == track).order_by(PaperSection.id)).all()

    if table == "paper_questions":
        stmt = (
            select(PaperQuestion).join(PaperSection, PaperQuestion.section_id == PaperSection.id)
            .join(Paper, PaperSection.paper_id == Paper.id)
            .join(Subject, Paper.subject_id == Subject.id)
        )
        return session.scalars(stmt.where(Subject.track == track).order_by(PaperQuestion.id)).all()

    if table == "question_knowledge_point":
        qkp = question_knowledge_point
        stmt = (
            select(qkp.c.question_id, qkp.c.knowledge_point_id)
            .join(Question, Question.id == qkp.c.question_id)
            .join(Module, Question.module_id == Module.id)
            .join(Subject, Module.subject_id == Subject.id)
            .where(Subject.track == track)
            .order_by(qkp.c.question_id, qkp.c.knowledge_point_id)
        )
        return session.execute(stmt).all()

    raise ValueError(f"未知表：{table}")


def _order_kps(rows):
    """考点按「父先于子」排序。父 id 恒小于子 id 时保持 id 序（稳定、diff 友好）；
    万一不成立（历史数据/手工导入）就退回拓扑序，保证分片导入不撞自引用外键。"""
    if all(kp.parent_id is None or kp.parent_id < kp.id for kp in rows):
        return rows
    by_parent: dict[int | None, list] = {}
    for kp in rows:  # 输入已按 id 排序 → 同父内保持 id 序，结果确定
        by_parent.setdefault(kp.parent_id, []).append(kp)
    out, stack = [], list(reversed(by_parent.get(None, [])))
    while stack:
        kp = stack.pop()
        out.append(kp)
        stack.extend(reversed(by_parent.get(kp.id, [])))
    return out


# ---------------------------------------------------------------- 渲染

def _insert_stmt(table: str, cols: list[str], literals: list[str]) -> str:
    body = ",\n".join(f"  ({v})" for v in literals)
    return f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n{body}\nON CONFLICT DO NOTHING;\n"


def table_statements(session, table: str, track: str | None) -> tuple[list[str], str, int]:
    """一张表 → (INSERT 语句列表, 收尾语句(setval，可为空), 行数)。

    每条语句 ≤ MAX_ROWS_PER_STMT 行且约 ≤ MAX_STMT_BYTES；调用方再按文件预算切分。
    """
    meta = Base.metadata.tables[table]
    cols = [c.name for c in meta.columns]
    is_json = {c.name: isinstance(c.type, JSONB) for c in meta.columns}
    rows = table_rows(session, table, track)
    if not rows:
        return [], "", 0
    if table == "knowledge_points":
        rows = _order_kps(rows)

    stmts: list[str] = []
    chunk: list[str] = []
    chunk_bytes = 0
    for row in rows:
        # ORM 实体按属性取；core Row（挂接表）按列名取
        get = row._mapping.__getitem__ if hasattr(row, "_mapping") else (lambda c, _r=row: getattr(_r, c))
        v = ", ".join(lit(get(c), is_json[c]) for c in cols)
        b = len(v.encode("utf-8"))
        if chunk and (len(chunk) >= MAX_ROWS_PER_STMT or chunk_bytes + b > MAX_STMT_BYTES):
            stmts.append(_insert_stmt(table, cols, chunk))
            chunk, chunk_bytes = [], 0
        chunk.append(v)
        chunk_bytes += b
    if chunk:
        stmts.append(_insert_stmt(table, cols, chunk))

    # 推进 SERIAL 序列（显式写 id 不会自动推进）—— 放最后一个分片末尾
    tail = ""
    pk = list(meta.primary_key.columns)
    if len(pk) == 1 and pk[0].name == "id" and isinstance(pk[0].type, Integer):
        tail = (f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"(SELECT MAX(id) FROM {table}));\n")
    return stmts, tail, len(rows)


def split_parts(table: str, stmts: list[str], tail: str) -> list[str]:
    """语句列表 → 文件内容列表：累计超过 MAX_PART_BYTES 就开新文件（只在语句边界切）。

    预算按 **UTF-8 字节**算（中文 3 字节/字），不能用 StringIO.tell()——那是字符数。
    """
    parts: list[str] = []
    buf: list[str] = []
    size = 0
    for s in stmts:
        b = len(s.encode("utf-8"))
        if buf and size + b > MAX_PART_BYTES:
            parts.append("".join(buf))
            buf, size = [], 0
        buf.append(s)
        size += b
    if tail:
        buf.append("\n" + tail)
    if buf:
        parts.append("".join(buf))
    return parts


def write_table(out_dir: Path, idx: int, table: str, stmts: list[str], tail: str) -> tuple[int, int]:
    """一张表写到 out_dir：单文件 `NN_<table>.sql`，多分片 `NN_<table>.pNN.sql`。返回 (文件数, 字节数)。"""
    parts = split_parts(table, stmts, tail)
    if not parts:
        return 0, 0
    multi = len(parts) > 1
    total = 0
    for i, body in enumerate(parts, 1):
        tag = f".p{i:02d}" if multi else ""
        text = PART_HEADER.format(table=table, part=f" · {tag[1:]}" if multi else "") + body
        (out_dir / f"{idx:02d}_{table}{tag}.sql").write_bytes(text.encode("utf-8"))
        total += len(text.encode("utf-8"))
    return len(parts), total


# ---------------------------------------------------------------- 主流程

def _clean(out_dir: Path) -> None:
    """只清掉本脚本生成的东西（schema/README/序号目录），不碰其他文件。

    必须清：上一版分片数更多时，残留的旧分片会被导进去。
    """
    for name in ("schema.sql", "README.md"):
        (out_dir / name).unlink(missing_ok=True)
    for p in out_dir.iterdir():
        # 本脚本的域目录形如 "0_shared" / "4_gongkao"：一位数字 + 下划线
        if p.is_dir() and len(p.name) > 2 and p.name[0].isdigit() and p.name[1] == "_":
            shutil.rmtree(p)


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _clean(out_dir)

    schema = (
        "-- 表结构（建表 + 索引）\n"
        "-- 由 scripts/export_data_sql.py 从 SQLAlchemy 模型生成（与后端代码同源）\n"
        "-- IF NOT EXISTS：已有库上重跑不报错。\n\n"
        + render_ddl() + "\n"
    )
    (out_dir / "schema.sql").write_bytes(schema.encode("utf-8"))
    print(f"schema.sql   {len(schema.encode('utf-8'))/1024:8.1f} KB")

    summary: list[tuple[str, str, int, int, int]] = []  # (dir, table, rows, files, bytes)
    with SessionLocal() as session:
        for dirname, track in ((SHARED_DIR, None),) + DOMAIN_DIRS:
            d = out_dir / dirname
            d.mkdir()
            for i, table in enumerate(SHARED_TABLES if track is None else DOMAIN_TABLES, 1):
                stmts, tail, n = table_statements(session, table, track)
                files, size = write_table(d, i * 10, table, stmts, tail)
                if n:
                    summary.append((dirname, table, n, files, size))
                    name = f"{dirname}/{i * 10:02d}_{table}.sql"[:46].ljust(46)
                    print(f"{name}{size/1e6:8.2f} MB  {n:>7} 行  {files} 文件")

    # README：只写稳定信息（不写日期），数据没变时文件不变
    lines = [
        "# 数据库初始化 SQL", "",
        "由 `backend/scripts/export_data_sql.py` 从本地 `kaoyan` 库导出，**全部明文 INSERT**（不是 pg_dump），随 git 走。",
        "", "## 导入", "",
        "```bash",
        "cd backend",
        "DATABASE_URL=postgresql+psycopg://user:pass@host:5432/kaoyan \\",
        "  .venv/bin/python -I scripts/import_data_sql.py            # 全部；空库 ~10 秒",
        "DATABASE_URL=... .venv/bin/python -I scripts/import_data_sql.py --only kaoyan   # 只导某些域",
        "```", "",
        "`deploy.sh` 在启动站点前自动跑一次（`SKIP_DATA_SQL=1` 跳过）。",
        "**目标库不是空库时不要直接导全部**（SQL 带显式 id）：先比对 id 空间，用 `scripts/select_data_sql.py` 挑零冲突的部分再导，",
        "并在该服务器的 `backend/.env` 写 `SKIP_DATA_SQL=1`——见 docs/RUN.md「已有库怎么灌」。",
        "",
        "## 布局与顺序", "",
        "**目录名 / 文件名前的序号就是导入顺序**（按名字排序即可）：`schema.sql` → `0_shared/` → 各域目录。",
        "共享表先于各域（题目引用模块）；域内按外键依赖：题组 → 题目 → 考点 → 卷 → 分区 → 挂题 → 题目↔考点。",
        "单表超过 ~8MB 自动分片（`20_questions.p01.sql …`），只在 INSERT 语句边界切。",
        "",
        "| 目录 | 表 | 行数 | 文件数 | 体积 |",
        "|---|---|---:|---:|---:|",
    ]
    for dirname, table, n, files, size in summary:
        lines.append(f"| {dirname} | {table} | {n:,} | {files} | {size/1e6:.1f} MB |")
    lines += [
        "", "## 特性", "",
        "* **幂等**：`ON CONFLICT DO NOTHING` → 重复导入不报错、不覆盖已有数据；带 id 的表在最后一个分片 `setval` 到 MAX(id)。",
        "* **整次导入一个事务**：任何文件失败整体回滚，不留半截数据。",
        "* **不含敏感与个人数据**：`users`（口令哈希）、`system_settings`（含 `llm_api_key`）、用户私有表（作答 / 错题 / 复习卡 / 模考记录 / 目标 / 收藏 / AI 缓存）一律不导出。",
        "* 导入后后端启动会自动 `ensure_schema()`（补列）+ 播种考点内容；管理员账号由 `AUTH_USERNAME/AUTH_PASSWORD` 建，LLM 配置在系统管理页填。",
        "", "## 重新导出", "",
        "```bash",
        "cd backend && .venv/bin/python -I scripts/export_data_sql.py   # ~10 秒，整目录重写（含清理旧分片）",
        "git add backend/data-sql && git commit -m '数据：重出初始化 SQL' && git push",
        "```",
        "",
        "文件里不含导出日期 → 数据没变的文件重导后字节不变，git 不会有无谓 diff。",
        "",
    ]
    (out_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")
    total_files = sum(x[3] for x in summary)
    total_bytes = sum(x[4] for x in summary)
    print(f"\n合计 {total_files} 个数据文件，{total_bytes/1e6:.1f} MB（明文）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "data-sql"))
    args = ap.parse_args()
    main(Path(args.out))
