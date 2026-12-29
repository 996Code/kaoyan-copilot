"""把数据库内容导出成**可读的 SQL 脚本**（不是 pg_dump 的 COPY 格式）。

为什么不用 `pg_dump`
--------------------
`pg_dump --data-only` 产出的是 COPY 段 + 大段二进制转义（\\x 十六进制），
人读不了、也不好 diff，而且**把个人数据（用户、口令哈希、作答记录）和
密钥（system_settings.llm_api_key）一起导出**。

本脚本产出的是**纯 INSERT 语句**，按考试域分文件：

    backend/data-sql/
      schema.sql              建表 + 索引 + 外键（从 SQLAlchemy 模型生成，与代码同源）
      data_shared.sql(.gz)    跨域共享的表（科目/模块/词汇/知识卡…）
      data_kaoyan.sql(.gz)    考研域
      data_gaoxiang.sql(.gz)  软考高项域
      data_chuji.sql(.gz)     会计职称域
      data_gongkao.sql(.gz)   公务员域
      README.md               导入说明

设计要点
--------
* **幂等**：每条 INSERT 以 `ON CONFLICT DO NOTHING` 收尾（不带冲突目标 → 主键或
  任何唯一键撞上都跳过），重复导入不报错、不覆盖已有数据。
* **外键顺序**：域内按 question_groups → questions → knowledge_points →
  papers → paper_sections → paper_questions → question_knowledge_point 写出，
  依次导入不会撞外键。`knowledge_points.parent_id` 是自引用外键，整表一条语句插完
  （Postgres 的外键约束触发器在语句结束时统一检查，拆批次会撞）。
* **序列推进**：显式写入 id 不会推进 SERIAL 序列 → 每张带 id 的表插完后
  `setval` 到 MAX(id)，否则之后新建题目/卷子会在 id=1 上主键冲突。
* **JSONB 列**按列类型识别并做 JSON 编码（标量字符串 `'D'` 必须写成 `'"D"'::jsonb`，
  否则 Postgres 会把 D 当 JSON 解析报错）。列清单直接取自模型元数据，不会漂移。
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
import gzip
import io
import json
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

# ---------------------------------------------------------------- 表归属

# 跨域共享（与考试域无关，或按科目/模块本身就分好域的小表）：科目/模块/词汇/知识速成卡
SHARED_TABLES = ("subjects", "modules", "words", "knowledge_cards")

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
# 自引用外键的表必须一条语句插完（见模块说明）
SINGLE_BATCH = {"knowledge_points"}

TRACKS = ("kaoyan", "gaoxiang", "chuji", "gongkao")

# 一次 INSERT 拼多少行（太大会让 psql 内存吃紧，太小会拖慢）
BATCH = 200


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


# ---------------------------------------------------------------- 渲染

def render_table(session, table: str, track: str | None) -> tuple[str, int]:
    """一张表 → INSERT 语句文本（含序列推进）。"""
    meta = Base.metadata.tables[table]
    cols = [c.name for c in meta.columns]
    is_json = {c.name: isinstance(c.type, JSONB) for c in meta.columns}
    rows = table_rows(session, table, track)
    if not rows:
        return "", 0

    buf = io.StringIO()
    buf.write(f"\n-- ===== {table}（{len(rows)} 行） =====\n")
    size = len(rows) if table in SINGLE_BATCH else BATCH
    for i in range(0, len(rows), size):
        chunk = rows[i:i + size]
        buf.write(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n")
        for j, row in enumerate(chunk):
            # ORM 实体按属性取；core Row（挂接表）按列名取
            get = row._mapping.__getitem__ if hasattr(row, "_mapping") else lambda c, _r=row: getattr(_r, c)
            vals = ", ".join(lit(get(c), is_json[c]) for c in cols)
            buf.write(f"  ({vals}){',' if j < len(chunk) - 1 else ''}\n")
        buf.write("ON CONFLICT DO NOTHING;\n\n")

    # 推进 SERIAL 序列（显式写 id 不会自动推进）
    pk = list(meta.primary_key.columns)
    if len(pk) == 1 and pk[0].name == "id" and isinstance(pk[0].type, Integer):
        buf.write(
            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
            f"(SELECT MAX(id) FROM {table}));\n\n"
        )
    return buf.getvalue(), len(rows)


HEADER = """-- {title}
-- 由 scripts/export_data_sql.py 生成（数据源：本地 kaoyan 库，{stamp}）
-- 导入：scripts/import_data_sql.py（deploy.sh 自动执行）
-- 每条 INSERT 以 ON CONFLICT DO NOTHING 收尾 → 幂等，可重复导入。
-- 不含：用户与个人数据（作答/错题/复习卡/模考记录/目标）、系统配置（含 llm_api_key）。
"""


def _write(out_dir: Path, name: str, text: str) -> int:
    """写明文 .sql + 压缩 .sql.gz，返回字节数（中文 3 字节/字，不能拿字符数当体积）。"""
    data = text.encode("utf-8")
    (out_dir / name).write_bytes(data)
    with gzip.open(out_dir / f"{name}.gz", "wb", compresslevel=9) as f:
        f.write(data)
    return len(data)


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.date.today().isoformat()

    schema = (
        "-- 表结构（建表 + 索引）\n"
        "-- 由 scripts/export_data_sql.py 从 SQLAlchemy 模型生成（与后端代码同源）\n"
        "-- IF NOT EXISTS：已有库上重跑不报错。\n\n"
        + render_ddl() + "\n"
    )
    print(f"schema.sql              {_write(out_dir, 'schema.sql', schema)/1024:8.1f} KB")

    with SessionLocal() as session:
        shared_buf, n = io.StringIO(), 0
        for table in SHARED_TABLES:
            text, k = render_table(session, table, None)
            shared_buf.write(text)
            n += k
        shared = HEADER.format(
            title="跨域共享数据（科目 / 模块 / 词汇 / 知识速成卡）", stamp=stamp,
        ) + shared_buf.getvalue()
        print(f"data_shared.sql          {_write(out_dir, 'data_shared.sql', shared)/1e6:8.2f} MB  ({n} 行)")

        for track in TRACKS:
            buf, n, parts = io.StringIO(), 0, []
            for table in DOMAIN_TABLES:
                text, k = render_table(session, table, track)
                buf.write(text)
                n += k
                if k:
                    parts.append(f"{table} {k}")
            body = HEADER.format(title=f"考试域数据：{track}", stamp=stamp) + buf.getvalue()
            size = _write(out_dir, f"data_{track}.sql", body)
            print(f"data_{track}.sql{'':10s} {size/1e6:8.2f} MB  ({n} 行)  " + " / ".join(parts))

    readme = f"""# 数据库初始化 SQL

由 `backend/scripts/export_data_sql.py` 从本地 `kaoyan` 库导出（{stamp}）。
每个数据文件都有明文 `.sql` 与压缩 `.sql.gz` 两份；**仓库只跟踪 `.sql.gz`**（明文可 `gunzip -k` 还原或随时重新导出）。

## 导入

```bash
# 容器内 / 本地（backend 目录）：自动按顺序读 .sql，没有则读 .sql.gz
python -I scripts/import_data_sql.py            # 读 backend/data-sql/
python -I scripts/import_data_sql.py --dir /path # 指定目录
```

`deploy.sh` 在启动站点前会自动跑一次（`SKIP_DATA_SQL=1` 可跳过）。

## 导入顺序（import_data_sql.py 已内置）

1. `schema.sql` — 建表 + 索引（从模型生成；已有库可跳过）
2. `data_shared.sql` — 科目 / 模块 / 词汇 / 知识卡
3. `data_kaoyan.sql` / `data_gaoxiang.sql` / `data_chuji.sql` / `data_gongkao.sql` — 四个考试域

## 特性

* **幂等**：`ON CONFLICT DO NOTHING` → 重复导入不报错、不覆盖已有数据；序列会 `setval` 到 MAX(id)。
* **外键安全**：域内按 question_groups → questions → knowledge_points → papers → paper_sections → paper_questions → question_knowledge_point 顺序写入。
* **按域拆分**：只导入需要的域就只跑那一个文件。
* **保留 id**：题目/卷的 id 是外键引用目标，原样保留。
* **不含敏感与个人数据**：`users`（口令哈希）、`system_settings`（含 `llm_api_key`）、以及用户私有表（作答 / 错题 / 复习卡 / 模考记录 / 备考目标 / 收藏 / AI 缓存）一律不导出。

## 导入后

* 后端启动时会自动 `ensure_schema()`（补列）+ 播种考点种子与考点讲解内容。
* 管理员账号与 LLM 配置请在「系统管理」页面设置（不随数据导入）。

## 重新导出

```bash
cd backend && .venv/bin/python -I scripts/export_data_sql.py
```

## 与 pg_dump 的区别

| | `pg_dump --data-only` | 本目录的 SQL |
|---|---|---|
| 格式 | COPY 段 + \\x 十六进制转义 | 纯 INSERT，可读可 diff |
| 敏感数据 | 全导（含 llm_api_key 与口令哈希） | 一律排除 |
| 幂等 | 否（重复导会冲突） | 是（ON CONFLICT DO NOTHING） |
| 拆域 | 难 | 一个域一个文件 |
"""
    (out_dir / "README.md").write_text(readme, encoding="utf-8")
    print("README.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "data-sql"))
    args = ap.parse_args()
    main(Path(args.out))
