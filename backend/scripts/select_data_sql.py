"""从 backend/data-sql/ 挑出一个「可安全导入」的子集目录（给 id 空间与本地不一致的**已有库**用）。

适用场景：目标库不是从本仓库 SQL 初始化的，部分科目/域已经用别的方式建好（例如服务器上由
import_soft_exams.py --pipeline 建的软考四科，id 与本地不同）。初始化 SQL 带显式 id，直接导会撞
id / 撞外键。做法：逐表比对 id 空间（见 docs/RUN.md「已有库怎么灌」），把**服务器已有**的科目
（及其模块）排除，只带零冲突的部分，组装成一个小目录，再用 import_data_sql.py --dir 导入：

    python -I scripts/select_data_sql.py --skip-subjects 3,11,12,13,14 --domains chuji,gongkao --out /tmp/sel
    DATABASE_URL=... python -I scripts/import_data_sql.py --dir /tmp/sel

* --skip-subjects：按**本地 id**排除科目行；同时排除这些科目的模块行（模块外键指向它们）。
* --domains：要带的域目录（目录名含该串即算，如 chuji 匹配 3_chuji）；不带则所有域目录都带。
* 0_shared 里的 words / knowledge_cards 与科目无关、已入库的库不需要，默认不带（空库请直接导全部）。
* 文件里的 setval 都是「全表 MAX(id)」，不会把目标库的序列往回拨。
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROW = re.compile(r"^\s*\((\d+), (\d+), ")          # (id, subject_id, …)   —— modules
SUBJ = re.compile(r"^\s*\((\d+), '")               # (id, 'code', …)       —— subjects


def filter_rows(text: str, skip_subjects: set[int], is_subject_file: bool) -> tuple[str, int]:
    """去掉命中 skip_subjects 的行，并修好 VALUES 最后一行的逗号。返回 (新文本, 去掉行数)。"""
    kept, dropped = [], 0
    for ln in text.splitlines(keepends=True):
        m = SUBJ.match(ln) if is_subject_file else ROW.match(ln)
        if m and int(m.group(1 if is_subject_file else 2)) in skip_subjects:
            dropped += 1
            continue
        kept.append(ln)
    for i in range(len(kept) - 1, -1, -1):
        if kept[i].startswith("  ("):
            kept[i] = kept[i].rstrip().rstrip(",") + "\n"
            break
    return "".join(kept), dropped


def select(src: Path, out: Path, skip_subjects: set[int], domains: set[str]) -> dict[str, int]:
    """组装子集目录。返回 {相对路径: 文件数} 概览。"""
    if out.exists():
        shutil.rmtree(out)
    (out / "0_shared").mkdir(parents=True)
    shutil.copy(src / "schema.sql", out / "schema.sql")
    stats = {}
    for name, pat in (("10_subjects.sql", SUBJ), ("20_modules.sql", ROW)):
        text = (src / "0_shared" / name).read_bytes().decode("utf-8")
        new, dropped = filter_rows(text, skip_subjects, is_subject_file=(pat is SUBJ))
        (out / "0_shared" / name).write_bytes(new.encode("utf-8"))
        stats[f"0_shared/{name}"] = dropped
    for d in sorted(p for p in src.iterdir() if p.is_dir() and p.name[:1].isdigit() and p.name[1] == "_"):
        if d.name.startswith("0_") or (domains and not any(t in d.name for t in domains)):
            continue
        shutil.copytree(d, out / d.name)
        stats[d.name] = sum(1 for _ in d.rglob("*.sql"))
    return stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(Path(__file__).resolve().parents[1] / "data-sql"))
    ap.add_argument("--out", required=True, help="组装出来的子集目录（会先清空）")
    ap.add_argument("--skip-subjects", default="", help="按本地 id 排除的科目，逗号分隔（其模块一并排除）")
    ap.add_argument("--domains", default="", help="要带的域目录名片段，逗号分隔（如 chuji,gongkao）；空=全部")
    args = ap.parse_args()

    skip = {int(s) for s in args.skip_subjects.split(",") if s.strip()}
    domains = {s.strip() for s in args.domains.split(",") if s.strip()}
    stats = select(Path(args.src), Path(args.out), skip, domains)
    print(f"子集目录：{args.out}")
    print(f"  0_shared/10_subjects.sql  去掉 {stats['0_shared/10_subjects.sql']} 行")
    print(f"  0_shared/20_modules.sql   去掉 {stats['0_shared/20_modules.sql']} 行")
    for k, n in stats.items():
        if k.endswith(".sql") or k.startswith("0_"):
            continue
        print(f"  {k}/  {n} 个文件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
