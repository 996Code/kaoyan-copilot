"""软考四科「案例分析」卷重建：按「大题 × 25 分」口径重建题组与小问。

背景（2026-12-21）
------------------
软考高级资格的案例分析，**一场考试 3 道大题、每道 25 分、本块满分 75**。
但上游题库的形态是「一堆大题记录」：
  * 分析师/架构师 一场收了 **5 道**大题（题库把多个批次/多份回忆版合进来了）；
  * 网规师/规管师 正常 3 道，个别期次只收到 1~2 道。

原导入器的两个错：
  1. **卷面满分 = 所有候选小问分值之和** → 5 道 × 25 = 125（应为 75）；
  2. 一道大题的多个小问被**合并成一条 Question**（题干里塞了全部小问）。

本脚本（幂等，带 --dry）：
  1. 用 `app.core.soft_case_parse` 重新解析每个期次 → 大题（背景 + 小问）；
  2. 每道大题 = 一个题组（material = 背景），每个小问 = 一条 Question；
  3. 分值：每道大题 25 分（小问按题面分值分配，**不能出现 0 分小问**）；
  4. 卷面满分 = 75；候选大题 > 3 → `choose_count = 3`（考生挑 3 道练），
     正好 3 道 → 不写 choose_count（全做）。

用法（backend 目录）：
    .venv/bin/python -I scripts/rebuild_soft_case_papers.py [--dry] [--only analyst]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core import soft_assets  # noqa: E402
from app.core.paper_lookup import find_paper  # noqa: E402
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_paper,
    purge_exam_records_for_questions,
)
from app.core.rubric_store import attach_rubric  # noqa: E402
from app.core.soft_case_parse import parse_soft_case  # noqa: E402
from app.core.soft_exam import (  # noqa: E402
    BLOCK_CASE,
    CASE_BLOCK_TOTAL,
    CASE_CHOOSE,
    CASE_DURATION,
    CASE_UNIT_SCORE,
    INSTRUCTIONS,
    SUBJECTS,
    distribute,
    sanitize_text,
    year_of,
)
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    QuestionGroup,
    Subject,
    question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[2]
_RAW = _ROOT / "data/raw/ruankao/data"
_FIXTURES = Path(__file__).resolve().parent / "fixtures"


def bank_path(code: str, bank: str) -> Path:
    """题库路径：本地 data/raw 优先，回落随 git 走的 fixture。"""
    raw = _RAW / bank
    if raw.exists():
        return raw
    return _FIXTURES / f"ruankao_{code}.json"


def load_bank(code: str, bank: str) -> dict:
    p = bank_path(code, bank)
    if not p.exists():
        raise SystemExit(f"题库缺失：{p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _clear_paper_content(session, paper: Paper, sec: PaperSection, module_id: int, term: str) -> None:
    """清掉这张卷上的旧题、旧题组（题目换代 = 模考成绩失效）。"""
    purge_exam_records_for_paper(session, paper.id)

    old_qids = [
        r[0]
        for r in session.execute(
            select(PaperQuestion.question_id).where(PaperQuestion.section_id == sec.id)
        ).all()
    ]
    if old_qids:
        purge_exam_records_for_questions(session, old_qids)
        session.execute(delete(AiCache).where(AiCache.question_id.in_(old_qids)))
        session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(old_qids)))
        session.execute(delete(PaperQuestion).where(PaperQuestion.section_id == sec.id))
        # 考点关联表有外键指向 questions → 删题前先解绑
        session.execute(
            question_knowledge_point.delete().where(
                question_knowledge_point.c.question_id.in_(old_qids)
            )
        )
        session.execute(delete(Question).where(Question.id.in_(old_qids)))

    # 旧题组：**只删本期的** —— 题组标题带期次前缀（`__CASE__<期次> …` /
    # 旧导入器的 `<期次> 试题N`），删多了会连别的期次一起干掉。
    old_groups = list(
        session.scalars(
            select(QuestionGroup).where(
                QuestionGroup.module_id == module_id,
                QuestionGroup.title.like(f"__CASE__{term} %"),
            )
        ).all()
    )
    old_groups += list(
        session.scalars(
            select(QuestionGroup).where(
                QuestionGroup.module_id == module_id,
                QuestionGroup.title.like(f"{term} %"),
            )
        ).all()
    )
    if old_groups:
        gids = [g.id for g in old_groups]
        group_qids = list(
            session.scalars(select(Question.id).where(Question.group_id.in_(gids))).all()
        )
        if group_qids:
            purge_exam_records_for_questions(session, group_qids)
            session.execute(delete(AiCache).where(AiCache.question_id.in_(group_qids)))
            session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(group_qids)))
            session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(group_qids)))
            session.execute(
                question_knowledge_point.delete().where(
                    question_knowledge_point.c.question_id.in_(group_qids)
                )
            )
            session.execute(delete(Question).where(Question.id.in_(group_qids)))
        session.execute(delete(QuestionGroup).where(QuestionGroup.id.in_(gids)))
    session.flush()


def rebuild_term(
    session,
    subject: Subject,
    case_mod: Module,
    term: str,
    cases: list,
) -> tuple[int, int]:
    """重建某期次的案例分析卷。返回 (大题数, 小问数)。"""
    pname = f"{term} {BLOCK_CASE}"
    paper = find_paper(session, subject.id, pname)
    if paper is None:
        paper = Paper(
            name=pname,
            year=year_of(term) or 0,
            subject_id=subject.id,
            duration_minutes=CASE_DURATION,
            total_score=CASE_BLOCK_TOTAL,
            source="ruankao",
        )
        session.add(paper)
        session.flush()
        sec = PaperSection(
            paper_id=paper.id,
            module_id=case_mod.id,
            name=BLOCK_CASE,
            sort=1,
            instructions=INSTRUCTIONS[BLOCK_CASE],
        )
        session.add(sec)
        session.flush()
    else:
        sec = session.scalar(
            select(PaperSection).where(PaperSection.paper_id == paper.id)
        )
        if sec is None:
            sec = PaperSection(
                paper_id=paper.id,
                module_id=case_mod.id,
                name=BLOCK_CASE,
                sort=1,
                instructions=INSTRUCTIONS[BLOCK_CASE],
            )
            session.add(sec)
            session.flush()
        sec.name = BLOCK_CASE
        sec.module_id = case_mod.id
        sec.sort = 1
        sec.instructions = INSTRUCTIONS[BLOCK_CASE]

    _clear_paper_content(session, paper, sec, case_mod.id, term)

    # ---- 建新的：大题 = 题组（背景），小问 = Question ----
    sort_i = 0
    n_q = 0
    n_cases = 0
    for gi, case in enumerate(cases, 1):
        subs = [s for s in case.sub_questions if (s.text or "").strip()]
        if not subs:
            continue
        n_cases += 1
        # 标题直接写「<期次> <案例标题>」—— **不要加 `__CASE__` 之类内部标记**：题组标题会原样
        # 下发到答题页（候选大题标题），标记会露给学生。旧数据的标记由序列化兜底剥掉
        # （paper_choice.clean_group_title）；期次同时写进 extra.case_term 供按期次查找。
        title = f"{term} {case.title or f'试题{gi}'}"[:120]
        material = (case.background or "").strip()
        # 大题配图：计算题的表/图就在背景里 → 必须随背景一起下发。
        # **先改写背景里已有的图片引用**（上游把图写成一行「图片：<url>」），
        # 再把 `case.images` 里**背景还没覆盖**的图补在末尾 ——
        # 否则同一张图会出现两次（一次在正文位置、一次在末尾）。
        already = {soft_assets.public_src(u) for u in soft_assets.urls_in(material)}
        material, _ = soft_assets.rewrite_images(material)
        if case.images:
            blocks = [
                f"![]({soft_assets.public_src(u)})"
                for u in case.images
                if soft_assets.public_src(u) not in already
            ]
            if blocks:
                material = (material + "\n\n" if material else "") + "\n\n".join(blocks)
        group = QuestionGroup(
            module_id=case_mod.id,
            year=year_of(term) or None,
            title=title,
            material=sanitize_text(material) or None,
            extra={"gtype": "case", "soft_module": case.source_id, "case_term": term},
        )
        session.add(group)
        session.flush()
        scores = distribute([s.score for s in subs], CASE_UNIT_SCORE)
        for si, (sq, score) in enumerate(zip(subs, scores), 1):
            stem = soft_assets.embed(sanitize_text(sq.text))
            answer = soft_assets.embed(sanitize_text(sq.answer)) or None
            row = Question(
                module_id=case_mod.id,
                group_id=group.id,
                qtype="essay",
                number=si,
                stem=stem,
                answer=answer,
                year=year_of(term) or None,
                score=score,
                source_note=f"ruankao:{subject.code}:{term}:{gi}:{si}"[:128],
                # 评分细则（逐条采分点）跟着**题目**走：按「题面+答案+满分」指纹
                # 从 fixture 回填（`scripts/fixtures/soft_rubrics.json`），
                # 整卷重建后细则不丢（不必再调一次 LLM 重新生成）。
                raw=attach_rubric(
                    {
                        "term": term,
                        "case_title": case.title,
                        "sub_label": sq.label,
                        "rebuilt": True,
                    },
                    stem,
                    answer or "",
                    score,
                    kind="soft",
                ),
            )
            session.add(row)
            session.flush()
            session.add(
                PaperQuestion(
                    question_id=row.id, section_id=sec.id, sort=sort_i, group_id=group.id
                )
            )
            sort_i += 1
            n_q += 1

    # ---- 选做语义 + 卷面满分 ----
    # 考试口径：一块 75 分 = 3 道 × 25 分。
    #  * 候选 > 3 道（上游把多份题本合进来了）→ 选做分区，卷面满分按**选做口径**
    #    算（选 3 道 × 25 = 75），不是候选题分值之和（否则出现「满分 191.7 分」）。
    #  * 候选 < 3 道（上游那期只找到 1~2 道）→ 卷面满分按**实际收录的分值**算，
    #    否则卷卡写着「满分 75」但只有 25 分的题，学生做完发现分母对不上。
    #
    # **必须先 flush**：会话是 autoflush=False，新建的最后一条 PaperQuestion
    # 还没落库 → 下面的统计会**漏掉最后一题**（2025 上半年案例卷满分写成 16.7，
    # 实际 25 分；2024 下半年写成 25，实际 50）。
    session.flush()
    got = round(sum(float(q.score or 0) for q in _paper_questions(session, sec.id)), 1)
    if n_cases > CASE_CHOOSE:
        sec.choose_count = CASE_CHOOSE
        sec.choice_note = (
            f"真题是 3 道大题全部作答（每道 {CASE_UNIT_SCORE:g} 分，本部分满分 "
            f"{CASE_BLOCK_TOTAL:g} 分）；本卷合并了多份题本、共 {n_cases} 道候选 —— "
            f"请选 {CASE_CHOOSE} 道练习。"
        )
        paper.total_score = CASE_BLOCK_TOTAL
    elif n_cases == 3:
        sec.choose_count = None
        sec.choice_note = (
            f"本部分共 {n_cases} 道案例，每道 {CASE_UNIT_SCORE:g} 分，全部作答"
            f"（该部分满分 {CASE_BLOCK_TOTAL:g} 分）。"
        )
        paper.total_score = CASE_BLOCK_TOTAL
    else:
        # 收录不全（上游那期只找到 1~2 道大题）
        sec.choose_count = None
        sec.choice_note = (
            f"本部分共 {n_cases} 道案例，每道 {CASE_UNIT_SCORE:g} 分，全部作答"
            f"（该部分满分 {got:g} 分；原卷 3 道，本库该期仅收录 {n_cases} 道）。"
        )
        paper.total_score = got if got > 0 else CASE_BLOCK_TOTAL
    paper.duration_minutes = CASE_DURATION
    return (n_cases, n_q)


def _paper_questions(session, section_id: int) -> list[Question]:
    return list(
        session.scalars(
            select(Question)
            .join(PaperQuestion, PaperQuestion.question_id == Question.id)
            .where(PaperQuestion.section_id == section_id)
            .order_by(PaperQuestion.sort)
        ).all()
    )


def _drop_empty_paper(session, subject: Subject, case_mod: Module, term: str) -> bool:
    """删掉「本期没有任何真题内容」的案例卷（连题带卷一起删）。

    返回是否真的删了。
    """
    pname = f"{term} {BLOCK_CASE}"
    paper = session.scalar(
        select(Paper).where(
            Paper.subject_id == subject.id, Paper.name == pname
        )
    )
    if paper is None:
        return False
    sec = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
    if sec is not None:
        _clear_paper_content(session, paper, sec, case_mod.id, term)
        session.execute(delete(PaperSection).where(PaperSection.id == sec.id))
    session.execute(delete(Paper).where(Paper.id == paper.id))
    session.flush()
    return True


def main(only: str | None, dry: bool) -> None:
    targets = [s for s in SUBJECTS if not only or s.code == only]
    if not targets:
        raise SystemExit(f"未知科目：{only}")
    with SessionLocal() as session:
        for sub in targets:
            print(f"\n=== 重建 {sub.name}（{sub.code}）案例卷 ===")
            subject = session.scalar(select(Subject).where(Subject.code == sub.code))
            if subject is None:
                print(f"  科目 {sub.code} 不存在，跳过")
                continue
            case_mod = session.scalar(
                select(Module).where(
                    Module.subject_id == subject.id, Module.code == f"{sub.prefix}case"
                )
            )
            if case_mod is None:
                print(f"  模块 {sub.prefix}case 不存在，跳过")
                continue
            bank = load_bank(sub.code, sub.bank)
            cases = [c for c in (bank.get("cases") or []) if c.get("sourceType") == "real"]
            by_term: dict[str, list] = defaultdict(list)
            for c in cases:
                by_term[c.get("term") or ""].append(c)
            total_c = total_q = 0
            for term in sorted(by_term):
                parsed = parse_soft_case(by_term[term])
                if not parsed:
                    # 这一期上游只有「考点提纲 / 待补充」这类占位内容 → 没有真题。
                    # 库里若还留着旧题（上一版解析器没认出占位），必须清掉 ——
                    # 否则卷卡上会出现一道「考点：- 用例图、类图…」的假题。
                    removed = _drop_empty_paper(session, subject, case_mod, term)
                    if removed:
                        print(f"  {term}: 全部为占位内容 → 已删除该期案例卷")
                    continue
                ng, nq = rebuild_term(session, subject, case_mod, term, parsed)
                total_c += ng
                total_q += nq
                print(f"  {term}: {ng} 道大题 · {nq} 个小问")
            session.flush()
            print(f"  合计：{total_c} 道大题 / {total_q} 个小问")
            if dry:
                session.rollback()
                print("  （dry-run，未提交）")
            else:
                session.commit()
                print("  已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default=None, choices=sorted(s.code for s in SUBJECTS))
    args = ap.parse_args()
    main(args.only, args.dry)
