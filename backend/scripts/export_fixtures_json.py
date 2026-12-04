"""把 cnitpm DOCX 与 awesome md 的解析产物固化为 fixtures/itpm_extra.json（随 git 走，
服务器无需 python-docx 与 data/raw 源，import_gaoxiang.py 自动合并补题/建卷）。

用法（backend 目录）：
  .venv/bin/python scripts/export_fixtures_json.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.import_cnitpm_docx import parse_docx  # noqa: E402
from scripts.import_awesome_md import parse_md  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scripts" / "fixtures" / "itpm_extra.json"

CNITPM = [
    ("fixtures/2018a.docx", "2018年上半年"),
    ("fixtures/2018b.docx", "2018年下半年"),
    ("fixtures/2019a.docx", "2019年上半年"),
]
AWESOME = [
    ("../data/raw/awesome-ruankao/真题/信息系统项目管理师/2021年下半年/综合知识.md", "2021年下半年"),
    ("../data/raw/awesome-ruankao/真题/信息系统项目管理师/2021年上半年/综合知识.md", "2021年上半年"),
    ("../data/raw/awesome-ruankao/真题/信息系统项目管理师/2026年上半年/第一批次/综合知识.md", "2026年上半年 第一批次"),
    ("../data/raw/awesome-ruankao/真题/信息系统项目管理师/2026年上半年/第二批次/综合知识.md", "2026年上半年 第二批次"),
    ("../data/raw/awesome-ruankao/真题/信息系统项目管理师/2024年上半年/综合知识.md", "2024年上半年"),
]


def main():
    out = {}
    for rel, term in CNITPM:
        p = ROOT / "scripts" / rel
        if p.exists():
            qs = parse_docx(str(p))
            out[term] = [
                {"no": q["no"], "stem": q["stem"], "options": q["options"], "answer": q["answer"],
                 "analysis": (q.get("analysis") or "").strip()[:1500] or None}
                for q in qs if len(q["options"]) == 4 and q.get("answer")
            ]
    for rel, term in AWESOME:
        p = Path(str(ROOT.parent / "data/raw/awesome-ruankao/真题/信息系统项目管理师").replace("/真题/信息系统项目管理师", "")) 
        # 直接用相对仓库根的路径
        p2 = ROOT.parent / "data" / "raw" / "awesome-ruankao" / "真题" / "信息系统项目管理师" / term / "综合知识.md"
        if p2.exists():
            qs = parse_md(str(p2))
            out.setdefault(term, [])
            existing = {q["no"] for q in out[term]}
            out[term] = out[term] + [
                {"no": q["no"], "stem": q["stem"], "options": q["options"], "answer": q["answer"],
                 "analysis": None}
                for q in qs if q["no"] not in existing
            ]
    import json
    total = sum(len(v) for v in out.values())
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"导出 {total} 题到 {OUT}")


if __name__ == "__main__":
    main()
