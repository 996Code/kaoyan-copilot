"""高项「模拟/押题卷 + 章节练习」案例卷重建：按 md block 粒度落库。

背景（2026-12-17）：
  高项案例分析库里混着两类来源：
    * **真题**（`scripts/fixtures/itpm_cases.json`）：按「期次」成卷，
      一场 3 道大题，每道 25 分 —— 由 `fix_gaoxiang_case_papers.py` 维护；
    * **模拟/押题卷 + 章节练习**（`scripts/fixtures/itpm_mock_cases.json`）：
      本脚本负责。之前这些题的 stem 里塞着多个小问（上游 md 的「问题N」标记
      退化成纯文本），答案也对不上号 —— 195 道孤儿案例题，没有一道能正常作答。

本脚本（幂等，带 --dry）：
  1. 清掉旧的模拟/章节练习案例题组与子题（它们是「孤儿」：没挂任何卷）；
  2. 按 fixture 建题组（背景 + 配图）与小问（题面 + 参考答案 + 分值）；
  3. 合并成 4 张候选池卷（章节练习 / 押题密卷 / 模拟题 / 综合练习），
     每张卷都是「候选 N 道大题、选 3 道练」（考试口径：一场 3 道 × 25 = 75 分）；
  4. 与真题重复的大题跳过（模拟卷/章节练习里抄了真题的那几道）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_mock_case_papers.py [--dry]
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core import ruankao_assets  # noqa: E402
from app.core.rubric_store import attach_rubric  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_questions,
    purge_exam_records_for_paper,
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
)

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm_mock_cases.json"

TRACK = "gaoxiang"
BLOCK = "案例分析"
# 考试口径：一场 3 道大题，每道 25 分，该块满分 75
UNIT_SCORE = 25.0
BLOCK_TOTAL = 75.0
CHOOSE = 3
# 模拟卷不挂在某个考试年份上（它们是练习材料），统一挂当前年份
MOCK_YEAR = 2026

# 上游题集 → 候选池卷名
PAPER_GROUPS: list[tuple[str, tuple[str, ...]]] = [
    ("案例分析章节练习", ("案例分析 / 案例分析",)),
    ("案例分析押题密卷", ("案例分析押题密卷",)),
    ("案例分析模拟题", ("案例分析模拟试题",)),
    ("案例分析综合练习", ("案例分析综合练习",)),
]


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def _same_bg(a: str, b: str) -> bool:
    """两个背景是不是同一段（允许个别错字）。"""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na[:60] == nb[:60]:
        return True
    return difflib.SequenceMatcher(None, na[:120], nb[:120]).ratio() >= 0.9


def _paper_of(set_name: str) -> str:
    for target, prefixes in PAPER_GROUPS:
        for p in prefixes:
            if set_name.startswith(p):
                return target
    return set_name


def rebuild_paper(
    session, subject: Subject, case_mod: Module, name: str, cases: list[dict]
) -> tuple[int, int]:
    """重建某张候选池卷。返回 (大题数, 小问数)。"""
    pname = f"{name}"
    paper = session.scalar(
        select(Paper).where(
            Paper.subject_id == subject.id,
            Paper.source == "ruankao",
            Paper.name == pname,
        )
    )
    if paper is None:
        paper = Paper(
            name=pname,
            year=MOCK_YEAR,
            subject_id=subject.id,
            duration_minutes=90,
            total_score=BLOCK_TOTAL,
            source="ruankao",
        )
        session.add(paper)
        session.flush()
        sec = PaperSection(
            paper_id=paper.id,
            module_id=case_mod.id,
            name=BLOCK,
            sort=1,
            instructions="案例分析：阅读背景材料，回答各小问。主观题交卷后可用 AI 批改对照参考答案。",
        )
        session.add(sec)
        session.flush()
    sec = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
    if sec is None:
        return (0, 0)

    # ---- 整卷换代 → 这张卷上的模考记录全部作废 ----
    purge_exam_records_for_paper(session, paper.id)

    # ---- 清旧 ----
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
        session.execute(delete(Question).where(Question.id.in_(old_qids)))
    old_groups = [
        g.id
        for g in session.scalars(
            select(QuestionGroup).where(
                QuestionGroup.module_id == case_mod.id,
                QuestionGroup.title.like(f"{name} %"),
            )
        ).all()
    ]
    if old_groups:
        group_qids = [
            r[0]
            for r in session.execute(
                select(Question.id).where(Question.group_id.in_(old_groups))
            ).all()
        ]
        if group_qids:
            purge_exam_records_for_questions(session, group_qids)
            session.execute(delete(AiCache).where(AiCache.question_id.in_(group_qids)))
            session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(group_qids)))
            session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(group_qids)))
            session.execute(delete(Question).where(Question.id.in_(group_qids)))
        session.execute(delete(QuestionGroup).where(QuestionGroup.id.in_(old_groups)))
    session.flush()

    # ---- 建新 ----
    sort_i = 0
    n_q = 0
    n_cases = 0
    for gi, case in enumerate(cases, 1):
        subs = [
            s
            for s in (case.get("sub_questions") or [])
            if (s.get("text") or "").strip()
        ]
        if not subs:
            continue
        # 大题标题按**整卷候选池**重新编号（试题1…试题N）。
        # 上游每个来源小节（押题密卷1/2/3/4、模拟试题1…8）都从「试题1」开始编号，
        # 合并成一张候选池卷后会出现 4 个都叫「试题1」的大题 —— 考生在
        # 「选 3 道」弹窗里看到四个同名条目，根本分不清是哪道题。
        title = f"{name} 试题{gi}"[:120]
        # 背景里的「图片：/assets/images/xxx.png」只是上游的占位写法：
        # 图片本身由下面的图片块单独渲染（ruankao_assets.public_src），
        # 文字残留会让用户在正文里看到一行看不懂的路径。
        material = ruankao_assets.IMAGE_LINE_RE.sub("", case.get("background") or "")
        material = ruankao_assets.SRC_RE.sub("", material)
        material = re.sub(r"[ \t]{2,}", " ", material)
        material = re.sub(r"\n{3,}", "\n\n", material).strip()
        imgs = case.get("images") or []
        if imgs:
            blocks = "\n\n".join(f"![]({ruankao_assets.public_src(p)})" for p in imgs)
            material = (material + "\n\n" if material else "") + blocks
        group = QuestionGroup(
            module_id=case_mod.id,
            year=MOCK_YEAR,
            title=title,
            material=material or None,
            extra={"gtype": "case", "rebuilt": True, "mock": True},
        )
        session.add(group)
        session.flush()
        for si, sq in enumerate(subs, 1):
            answer = ruankao_assets.embed((sq.get("answer") or "").strip())
            stem = (sq.get("text") or "").strip()
            row = Question(
                module_id=case_mod.id,
                group_id=group.id,
                qtype="essay",
                number=si,
                stem=stem,
                answer=answer or None,
                year=MOCK_YEAR,
                score=float(sq.get("score") or 0),
                source_note=f"ruankao:mock:{name}:{gi}:{si}"[:128],
                # 评分细则（逐条采分点）跟着**题目**走：按「题面+答案」指纹回填，
                # 整卷重建后细则不丢（不必再调一次 LLM 重新生成）。
                raw=attach_rubric(
                    {
                        "term": name,
                        "case_title": case.get("title"),
                        "sub_label": sq.get("label"),
                        "mock": True,
                        "rebuilt": True,
                    },
                    stem,
                    answer or "",
                    float(sq.get("score") or 0),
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
        n_cases += 1

    # ---- 选做语义 ----
    if n_cases > CHOOSE:
        sec.choose_count = CHOOSE
        sec.choice_note = (
            f"一场考试 3 道大题（每道 {UNIT_SCORE:g} 分）全部作答，"
            f"本部分满分 {BLOCK_TOTAL:g} 分；本卷收录 {n_cases} 道候选 —— 请选 {CHOOSE} 道练习。"
        )
    else:
        sec.choose_count = None
        sec.choice_note = (
            f"本部分共 {n_cases} 道案例，每道 {UNIT_SCORE:g} 分，全部作答"
            f"（该部分满分 {BLOCK_TOTAL:g} 分）。"
        )
    paper.total_score = BLOCK_TOTAL
    return (n_cases, n_q)


def purge_old_mock(session, case_mod: Module) -> int:
    """清掉上一版导入的模拟/章节练习题组与孤儿子题。"""
    prefixes = [t for t, _ps in PAPER_GROUPS] + [
        p for _t, ps in PAPER_GROUPS for p in ps
    ]
    old_groups = []
    for g in session.scalars(
        select(QuestionGroup).where(QuestionGroup.module_id == case_mod.id)
    ).all():
        title = g.title or ""
        if any(title.startswith(p) for p in prefixes):
            old_groups.append(g.id)
    if not old_groups:
        return 0
    group_qids = [
        r[0]
        for r in session.execute(
            select(Question.id).where(Question.group_id.in_(old_groups))
        ).all()
    ]
    if group_qids:
        purge_exam_records_for_questions(session, group_qids)
        session.execute(delete(AiCache).where(AiCache.question_id.in_(group_qids)))
        session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(group_qids)))
        session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(group_qids)))
        session.execute(delete(Question).where(Question.id.in_(group_qids)))
    session.execute(delete(QuestionGroup).where(QuestionGroup.id.in_(old_groups)))
    session.flush()
    return len(group_qids)


def main(dry: bool) -> None:
    if not _FIXTURE.exists():
        print(f"缺少 fixture：{_FIXTURE}（先跑 scripts/build_gaoxiang_mock_case_fixture.py）")
        return
    payload = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    papers = payload.get("papers") or {}

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        case_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == "gx_case")
        )
        if case_mod is None:
            print("没找到案例分析模块")
            return

        purged = purge_old_mock(session, case_mod)

        # 已有**真题**题组的背景（用于剔除模拟卷/章节练习里抄的真题）。
        # 必须在 purge 之后取 —— 否则上一版的模拟题组也会被当成「已有背景」，
        # 把本次要建的同一批题全部误判成重复。
        mock_prefixes = [t for t, _ps in PAPER_GROUPS] + [
            p for _t, ps in PAPER_GROUPS for p in ps
        ]
        existing_bgs = [
            (g.material or "").strip()
            for g in session.scalars(
                select(QuestionGroup).where(QuestionGroup.module_id == case_mod.id)
            ).all()
            if not any((g.title or "").startswith(p) for p in mock_prefixes)
        ]

        # 按目标卷归并
        grouped: dict[str, list[dict]] = {}
        for set_name in sorted(papers):
            target = _paper_of(set_name)
            for c in papers[set_name]:
                bg = (c.get("background") or "").strip()
                if bg and any(_same_bg(bg, b) for b in existing_bgs if b):
                    continue  # 与已有真题题组重复
                grouped.setdefault(target, []).append(c)

        total_cases = total_q = 0
        rebuilt = 0
        for name in sorted(grouped):
            ng, nq = rebuild_paper(session, subject, case_mod, name, grouped[name])
            if ng:
                rebuilt += 1
                total_cases += ng
                total_q += nq
                print(f"  {name}: {ng} 道大题 · {nq} 个小问")
        session.flush()
        print(
            f"重建模拟案例卷 {rebuilt} 套：{total_cases} 道大题 / {total_q} 个小问"
            f"（清旧孤儿题 {purged} 道）"
        )
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
