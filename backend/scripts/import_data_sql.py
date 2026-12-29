"""导入 backend/data-sql/ 下的初始化 SQL（幂等，可重复执行）。

与 deploy.sh 配合：站点启动前跑一次，把题库/卷子/考点/词汇灌进（可能是空的）数据库。

* 文件顺序 = **名字排序**：`schema.sql` 最先，然后按目录名（`0_shared/` → `1_kaoyan/` …）、
  目录内按文件名（`10_question_groups.sql` → `20_questions.sql` → … → `70_…`）。
  序号由导出脚本按外键依赖编排，照名字排序导就不会撞外键。
* 连接串读环境变量 DATABASE_URL（与后端同一份配置）。
* **整次导入放在一个事务里**：psycopg 无参数 execute 走 simple 协议（一条 Query 消息可带
  多条语句），不开 autocommit 则事务跨越所有文件，最后统一 commit；任何文件失败 → 整体
  回滚，库保持导入前的样子（空库不会留半截数据）。
* 幂等由文件本身保证（ON CONFLICT DO NOTHING + setval），重复跑是 no-op。

用法（backend 目录 / 容器内 /app）：
    python -I scripts/import_data_sql.py                 # 导入全部（schema + 共享 + 四域）
    python -I scripts/import_data_sql.py --only kaoyan   # 只导某些域（schema 与共享表仍带上）
    python -I scripts/import_data_sql.py --dir /path     # 指定 SQL 目录
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import psycopg

# 导入后汇总行数用（只列数据表）
COUNT_TABLES = (
    "subjects", "modules", "knowledge_points", "words", "knowledge_cards",
    "question_groups", "questions", "papers", "paper_sections", "paper_questions",
    "question_knowledge_point",
)


def read_sql(path: Path) -> str:
    """必须 newline=""：Python 文本模式默认做 universal newlines 翻译，会把字面量里的
    `\\r\\n` 吞成 `\\n`——题干里的 Windows 换行就被静默改掉了（服务端本身是保留裸 CR 的）。"""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def iter_dirs(sql_dir: Path, only: set[str]) -> list[Path]:
    """按名字排序的域目录；--only 过滤时共享表目录始终保留（空库导入需要科目/模块）。"""
    dirs = sorted(p for p in sql_dir.iterdir() if p.is_dir())
    if only:
        dirs = [d for d in dirs if d.name.startswith("0_") or any(t in d.name for t in only)]
    return dirs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "data-sql"))
    ap.add_argument("--only", default="", help="只导入这些域目录（逗号分隔，如 kaoyan,gongkao）")
    args = ap.parse_args()

    url = os.environ.get("DATABASE_URL", "")
    if not url:
        print("错误：缺少 DATABASE_URL 环境变量", file=sys.stderr)
        return 2
    # SQLAlchemy 风格的驱动前缀 → 纯 libpq URL
    url = url.replace("postgresql+psycopg://", "postgresql://", 1)

    sql_dir = Path(args.dir)
    if not sql_dir.is_dir():
        print(f"跳过：SQL 目录不存在 {sql_dir}")
        return 0

    only = {s.strip() for s in args.only.split(",") if s.strip()}
    groups: list[tuple[str, list[Path]]] = []
    schema = sql_dir / "schema.sql"
    if schema.exists():
        groups.append((".", [schema]))
    for d in iter_dirs(sql_dir, only):
        files = sorted(d.glob("*.sql"))
        if files:
            groups.append((d.name, files))

    t_all = time.time()
    total_bytes = 0
    with psycopg.connect(url) as conn:
        try:
            for name, files in groups:
                t0, size = time.time(), 0
                for f in files:
                    sql = read_sql(f)
                    size += len(sql.encode("utf-8"))
                    conn.execute(sql)
                total_bytes += size
                print(f"  ✔ {name:<12} {len(files):>2} 文件  {size/1e6:7.2f} MB  {time.time()-t0:5.1f}s")
            conn.commit()
        except Exception as e:  # noqa: BLE001  任何 SQL 错误都该整体回滚并报出来
            conn.rollback()
            print(f"✖ 导入失败于 {f.name}，已整体回滚（库保持导入前状态）→ {e}", file=sys.stderr)
            return 1

        print(f"导入完成：{sum(len(fs) for _, fs in groups)} 个文件，{total_bytes/1e6:.1f} MB，{time.time()-t_all:.1f}s。行数：")
        for t in COUNT_TABLES:
            n = conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            print(f"    {t:<26} {n:>8}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
