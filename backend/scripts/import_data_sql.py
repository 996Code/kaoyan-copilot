"""导入 backend/data-sql/ 下的初始化 SQL（幂等，可重复执行）。

与 deploy.sh 配合：站点启动前跑一次，把题库/卷子/考点/词汇灌进（可能是空的）数据库。
读 .sql，没有就读 .sql.gz（仓库只跟踪 .gz）。

* 连接串读环境变量 DATABASE_URL（与后端同一份配置）。
* 一个文件一条 Query 消息 → psycopg 走 simple 协议、Postgres 把整个文件放在
  **一个隐式事务**里执行：中途任何语句失败，该文件整体回滚，不会留半截数据。
* 幂等由文件本身保证（ON CONFLICT DO NOTHING + setval），重复跑是 no-op。

用法（backend 目录 / 容器内 /app）：
    python -I scripts/import_data_sql.py                 # 导入全部（schema + 共享 + 四域）
    python -I scripts/import_data_sql.py --only kaoyan   # 只导某个/某些域
    python -I scripts/import_data_sql.py --dir /path     # 指定 SQL 目录
"""

from __future__ import annotations

import argparse
import gzip
import os
import sys
import time
from pathlib import Path

import psycopg

# 导入顺序 = 依赖顺序：建表 → 共享（科目/模块）→ 各域（题目引用模块，挂题引用题目）
ORDER = ("schema", "data_shared", "data_kaoyan", "data_gaoxiang", "data_chuji", "data_gongkao")

# 导入后汇总行数用（只列数据表）
COUNT_TABLES = (
    "subjects", "modules", "knowledge_points", "words", "knowledge_cards",
    "question_groups", "questions", "papers", "paper_sections", "paper_questions",
    "question_knowledge_point",
)


def read_sql(stem: Path) -> str | None:
    """优先读明文 .sql，否则读 .sql.gz；都没有返回 None。

    必须 newline=""：Python 文本模式默认做 universal newlines 翻译，会把字面量里的
    `\\r\\n` 吞成 `\\n`——题干里的 Windows 换行就被静默改掉了（服务端本身是保留裸 CR 的）。
    """
    plain, gz = stem.with_suffix(".sql"), stem.with_suffix(".sql.gz")
    if plain.exists():
        with open(plain, encoding="utf-8", newline="") as f:
            return f.read()
    if gz.exists():
        with gzip.open(gz, "rt", encoding="utf-8", newline="") as f:
            return f.read()
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "data-sql"))
    ap.add_argument("--only", default="", help="只导入这些文件（逗号分隔，如 kaoyan,gongkao；"
                    "schema/shared 仍会带上）")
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
    names = [n for n in ORDER if not only or n in ("schema", "data_shared") or n.removeprefix("data_") in only]

    with psycopg.connect(url) as conn:
        for name in names:
            sql = read_sql(sql_dir / name)
            if sql is None:
                print(f"  -- {name}: 文件不存在，跳过")
                continue
            t0 = time.time()
            try:
                conn.execute(sql)
                conn.commit()
            except Exception as e:  # noqa: BLE001  任何 SQL 错误都该回滚并报出来
                conn.rollback()
                print(f"✖ {name}: 导入失败，已回滚该文件 → {e}", file=sys.stderr)
                return 1
            print(f"  ✔ {name:<14} {len(sql)/1e6:7.2f} MB  {time.time()-t0:6.1f}s")

        print("行数：")
        for t in COUNT_TABLES:
            n = conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            print(f"    {t:<26} {n:>8}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
