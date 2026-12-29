"""把 OCR 解析出的高项真题导入数据库（补齐近 10 年真题卷的缺口）。

数据源：data/raw/xmb_itpm/ocr/*.txt（xiaomabenten/ruankao_itpm 扫描版真题 PDF，
经 scripts/ocr/pdf_ocr（macOS Vision）识别 → scripts/parse_itpm_ocr.py 结构化 → *.json）

导入口径：
  * 按「题面指纹」去重（题干归一化后比对）——同一道题在库里已有就跳过；
  * 题号沿用 OCR 的题号（真题卷里题号就是原卷序号）；
  * 解析一并入库（OCR 解析质量不错，比空着强）；
  * 卷不存在则自动建卷（题号缺口卷的补卷）。

用法（backend 目录）：
  .venv/bin/python -I scripts/import_itpm_ocr.py --dry
  .venv/bin/python -I scripts/import_itpm_ocr.py --term 2017b
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_lookup import find_paper  # noqa: E402
from app.models import (  # noqa: E402
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

ROOT = Path(__file__).resolve().parents[2]
JSON_DIR = ROOT / "data" / "raw" / "xmb_itpm"

# OCR 文件名 → (期次标签, 卷名)
TERMS = {
    "2016a": ("2016年上半年", "2016年上半年 综合知识"),
    "2016b": ("2016年下半年", "2016年下半年 综合知识"),
    "2017a": ("2017年上半年", "2017年上半年 综合知识"),
    "2017b": ("2017年下半年", "2017年下半年 综合知识"),
    "2018a": ("2018年上半年", "2018年上半年 综合知识"),
    "2018b": ("2018年下半年", "2018年下半年 综合知识"),
    "2019a": ("2019年上半年", "2019年上半年 综合知识"),
    "2019b": ("2019年下半年", "2019年下半年 综合知识"),
    "2021b": ("2021年下半年", "2021年下半年 综合知识"),
    "2022a": ("2022年上半年", "2022年上半年 综合知识"),
    "2022b": ("2022年下半年", "2022年下半年 综合知识"),
    "2022b_am": ("2022年11月 上午真题及答案解析", "2022年下半年 综合知识"),
    "2023a": ("2023年上半年", "2023年上半年 综合知识"),
    "2023d1": ("2023年下半年 第1批次", "2023年下半年 第1批次 综合知识"),
    "2023d2": ("2023年下半年 第2批次", "2023年下半年 第2批次 综合知识"),
    "2023d3": ("2023年下半年 第3批次", "2023年下半年 第3批次 综合知识"),
    "2023d4": ("2023年下半年 第4批次", "2023年下半年 第4批次 综合知识"),
}
YEAR = re.compile(r"(\d{4})年")
PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """题干归一化指纹：去空白/标点/空位括号 → 小写。用于跨源判重。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    t = PUNCT.sub("", t)
    return t.lower()


def _existing_fps(session, section_id: int) -> set[str]:
    rows = session.execute(
        select(Question.stem)
        .join(PaperQuestion, PaperQuestion.question_id == Question.id)
        .where(PaperQuestion.section_id == section_id)
    ).all()
    return {fingerprint(r[0]) for r in rows}


def _ensure_paper(session, subject, real_mod, name: str, year: int, label: str):
    # 按「科目 + 卷名」查卷（软考各资格期次名重合，只按卷名查会串科）
    paper = find_paper(session, subject.id, name)
    if paper is None:
        paper = Paper(
            name=name, year=year, subject_id=subject.id,
            duration_minutes=150, total_score=75, source="ruankao",
        )
        session.add(paper)
        session.flush()
        section = PaperSection(
            paper_id=paper.id, module_id=real_mod.id, name="综合知识", sort=1,
            instructions=f"单项选择题，每题 1 分。（{label} 回忆版，扫描件 OCR 复原）",
        )
        session.add(section)
        session.flush()
        return paper, section, True
    section = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
    return paper, section, False


def import_one(session, subject, real_mod, stem_name: str, term: str, paper_name: str,
                dry: bool = False) -> tuple[int, int]:
    f = JSON_DIR / f"{stem_name}.json"
    if not f.exists():
        return 0, 0
    data = json.load(open(f, encoding="utf-8"))
    if not data:
        return 0, 0
    year_m = YEAR.search(term)
    year = int(year_m.group(1)) if year_m else 0
    paper, section, created = _ensure_paper(session, subject, real_mod, paper_name, year, term)
    fps = _existing_fps(session, section.id)
    inserted = 0
    skipped = 0
    for no_s, item in data.items():
        no = int(no_s)
        fp = fingerprint(item["stem"])
        if not fp or fp in fps:
            skipped += 1
            continue
        src = f"ocr:{stem_name}:{no}"
        if session.scalar(select(Question.id).where(Question.source_note == src)):
            skipped += 1
            continue
        row = Question(
            module_id=real_mod.id,
            qtype="single_choice",
            number=no,
            stem=item["stem"],
            options=[{"key": k, "text": item["options"][k]} for k in "ABCD"],
            answer=item["answer"],
            analysis=(item.get("analysis") or None),
            year=year,
            score=1.0,
            source_note=src,
            raw={"term": term, "source_type": "real", "via": "ocr", "ocr_file": stem_name},
        )
        session.add(row)
        session.flush()
        max_sort = session.scalar(
            select(PaperQuestion.sort).where(PaperQuestion.section_id == section.id)
            .order_by(PaperQuestion.sort.desc()).limit(1)
        )
        session.add(PaperQuestion(question_id=row.id, section_id=section.id, sort=(max_sort or 0) + 1))
        fps.add(fp)
        inserted += 1
    if dry:
        session.rollback()
    else:
        session.commit()
    total = len(session.scalars(
        select(PaperQuestion.id).where(PaperQuestion.section_id == section.id)
    ).all())
    tag = "新建卷" if created else "已有卷"
    print(f"  {paper_name:<32} 解析 {len(data):>3} 道 → 补入 {inserted:>3}（判重跳过 {skipped}）；"
          f"卷现共 {total} 题（{tag}）")
    return inserted, total


def main(dry: bool, only: str | None) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == "gaoxiang"))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == "gx_real")
        )
        for stem_name, (term, paper_name) in TERMS.items():
            if only and only != stem_name:
                continue
            try:
                import_one(session, subject, real_mod, stem_name, term, paper_name, dry=dry)
            except Exception as e:  # noqa: BLE001 单个来源失败不拖垮整批
                session.rollback()
                print(f"  {paper_name}: 失败 {e}")
        if dry:
            session.rollback()
            print("（dry-run，已回滚）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--term", help="只处理某个 OCR 文件名，如 2017b")
    args = ap.parse_args()
    main(args.dry, args.term)
