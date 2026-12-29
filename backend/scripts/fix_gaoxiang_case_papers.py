"""高项「案例分析」卷重建：按「大题（背景 + 小问）」重建题组与小问。

背景（2026-12-16）：
  高项案例分析的原始数据把「一道大题」拆成多种形态混在库里：
    * md 回忆版 → 一条记录里塞了背景 + 全部小问 + **参考答案**（答案直接泄题）；
    * 结构化题库 → 一道大题被拆成多条（背景 + 一个小问），或只有小问正文；
    * 两边碎片重复 → 同一个问题在卷上出现两次。
  结果：2023 上半年一张卷出现 12 个候选单元（其实只有 3 道大题）、
  2024 上半年 23 个候选（6 道大题）、题干里混着参考答案。

口径来源：`scripts/fixtures/itpm_cases.json`（由 `build_gaoxiang_case_fixture.py`
从 md 原文 + 结构化题库生成，随 git 走）。

本脚本（幂等，带 --dry）：
  1. 清掉旧的案例子题与案例题组；
  2. 每道大题 = 一个题组（material = 背景），每个小问 = 一条 Question
     （stem 不含答案，answer = 参考答案，分值按题面）；
  3. 分值口径：每道大题 25 分（考试口径：一场 3 道大题 × 25 = 75）；
     候选数 > 3 的合卷写 choose_count = 3（考生挑 3 道练），其余不写（全做）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_case_papers.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core import ruankao_assets  # noqa: E402
from app.core.rubric_store import attach_rubric  # noqa: E402
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_paper,
    purge_exam_records_for_questions,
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

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm_cases.json"
# 扫描件来源的案例（2017 上/下、2018 上、2019 上、2020 下…）——md 题库里缺这几期，
# 由 scripts/build_gaoxiang_scan_cases.py 从 MinerU/信管网 OCR 文本生成。
_SCAN_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm_scan_cases.json"

TRACK = "gaoxiang"
BLOCK = "案例分析"
# 考试口径：一场 3 道大题，每道 25 分，该块满分 75
UNIT_SCORE = 25.0
BLOCK_TOTAL = 75.0
CHOOSE = 3


def distribute(scores: list[float | None], target: float) -> list[float]:
    """把小问分值调整到合计 target（一道大题 = 25 分）。

    * 题面写明了各小问分值且合计≈target → 用题面分值；
    * **部分小问有分值、部分没有** → 题面分值**原样保留**，剩下的分值平摊给
      没有分值的小问；
    * 题面分值之和**超过** target → 按比例缩放（题面分值只当比例参考），
      缩放后取整，误差补在分值最大的小问上。

    为什么要分三种：2011 上半年「试题3」的小问分值是 4/未知/未知，
    早先的写法把 4 分等比放大到 25 分 → 两个未知的小问分到 0 分
    （卷面上出现「0 分的题」，学生做完了也不算分）。
    """
    n = len(scores)
    if n == 0:
        return []
    known = {i: float(s) for i, s in enumerate(scores) if s is not None}
    total_known = sum(known.values())
    if known and len(known) == n and abs(total_known - target) <= 0.5:
        return [round(known[i], 1) for i in range(n)]
    if known and total_known < target:
        # 已知分值保留，余下分给没有分值的小问
        rest = round(target - total_known, 1)
        missing = [i for i in range(n) if i not in known]
        if not missing:
            # 所有小问都有分值、但加起来不到 target（题面分值偏小）
            # → 按比例放大到 target
            k = target / total_known
            vals = [round(known[i] * k, 1) for i in range(n)]
            diff = round(target - sum(vals), 1)
            if abs(diff) >= 0.1:
                idx = max(range(n), key=lambda i: vals[i])
                vals[idx] = round(vals[idx] + diff, 1)
            return vals
        per = round(rest / len(missing), 1)
        vals = [known.get(i) for i in range(n)]
        tmp = [per] * len(missing)
        tmp[-1] = round(rest - per * (len(missing) - 1), 1)
        for i, v in zip(missing, tmp):
            vals[i] = v
        return [round(v or 0, 1) for v in vals]
    if known and total_known > 0:
        # 按题面比例缩放
        raw = [float(s or 0) * (target / total_known) for s in scores]
    else:
        raw = [target / n] * n
    vals = [round(v, 1) for v in raw]
    diff = round(target - sum(vals), 1)
    if abs(diff) >= 0.1:
        # 误差补在分值最大的小问上（学生看到的分值之和必须正好是 25）
        idx = max(range(n), key=lambda i: vals[i])
        vals[idx] = round(vals[idx] + diff, 1)
    return vals


def _year_of(term: str) -> int | None:
    digits = "".join(ch for ch in term if ch.isdigit())
    return int(digits[:4]) if len(digits) >= 4 else None


def _public_img(path: str) -> str:
    """图片引用 → 前端放行的站内路径。

    两种来源：
      * md 题库：``/assets/images/<hash>.png`` → ``/paper-assets/ruankao/<hash>.png``
      * 扫描件：已经是 ``/paper-assets/mineru/<scan_id>/<hash>.jpg`` → 原样
    """
    p = (path or "").strip()
    if not p:
        return ""
    if p.startswith("/paper-assets/"):
        return p
    return ruankao_assets.public_src(p)


def rebuild_term(session, subject: Subject, case_mod: Module, term: str, cases: list[dict]):
    """重建某期次的案例分析卷。返回 (大题数, 小问数)。"""
    pname = f"{term} {BLOCK}"
    paper = session.scalar(
        select(Paper).where(
            Paper.subject_id == subject.id,
            Paper.source == "ruankao",
            Paper.name == pname,
        )
    )
    if paper is None:
        # 新期次（如 2026 年上半年的两个批次）还没有卷 → 建一张
        paper = Paper(
            name=pname,
            year=_year_of(term),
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
    # 题目被整卷替换后，旧的模考成绩（分数是上一代题目算的）无法复现，
    # 进行中的作答也无处落地 → 连同作答一起删，避免报告页出现
    # 「总分 30 / 卷面 75，但一题都没有」的自相矛盾页面。
    purge_exam_records_for_paper(session, paper.id)

    # ---- 清旧：小问（卷里挂着的）+ 旧题组 ----
    old_qids = [
        r[0]
        for r in session.execute(
            select(PaperQuestion.question_id).where(PaperQuestion.section_id == sec.id)
        ).all()
    ]
    if old_qids:
        # 题目换代 → 引用了这些题的模考记录连同作答一起删掉：
        # 否则报告页留着上一代题目算出的分数（而题目已经不存在），出现
        # 「总分 30 / 75，但一题都没有」的自相矛盾页面。
        purge_exam_records_for_questions(session, old_qids)
        # AI 缓存外键指向 questions → 先清缓存，否则删题会撞外键约束
        session.execute(delete(AiCache).where(AiCache.question_id.in_(old_qids)))
        session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(old_qids)))
        session.execute(delete(PaperQuestion).where(PaperQuestion.section_id == sec.id))
        session.execute(delete(Question).where(Question.id.in_(old_qids)))
    old_groups = [
        g.id
        for g in session.scalars(
            select(QuestionGroup).where(
                QuestionGroup.module_id == case_mod.id,
                QuestionGroup.title.like(f"{term} %"),
            )
        ).all()
    ]
    if old_groups:
        # 题组里的题可能**不在卷上**（结构化题库导入的「整道大题」孤儿记录：
        # 题组挂着 1 条题，但那条题从没挂进任何卷）。只删卷上那批题的话，
        # 这些题会继续引用题组 → 删题组撞外键约束。
        # 所以删题组前先把它下面的题一并清掉（连带作答/缓存/模考记录）。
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

    # ---- 建新的：大题 = 题组（背景），小问 = Question ----
    sort_i = 0
    n_q = 0
    for gi, case in enumerate(cases, 1):
        subs = [s for s in (case.get("sub_questions") or []) if (s.get("text") or "").strip()]
        if not subs:
            continue
        title = f"{term} {case.get('title') or f'试题{gi}'}"[:120]
        # 大题配图（表格/网络图）：计算题「根据项目数据表…」的表就在图里
        # → 必须随背景一起下发，否则整道题不可作答。
        material = (case.get("background") or "").strip()
        imgs = case.get("images") or []
        if imgs:
            # 用 markdown 图片语法（前端只渲染 ![](...) / <img src=...>，
            # 裸的「图片：xxx」只会变成一行看不懂的文本）。
            #
            # 路径两种来源：
            #   * md 题库 → 「/assets/images/<hash>.png」→ 改写成 /paper-assets/ruankao/
            #   * 扫描件   → 已是「/paper-assets/mineru/<scan_id>/<hash>.jpg」→ 原样用
            blocks = "\n\n".join(
                f"![]({_public_img(p)})" for p in imgs
            )
            material = (material + "\n\n" if material else "") + blocks
        group = QuestionGroup(
            module_id=case_mod.id,
            year=_year_of(term),
            title=title,
            material=material or None,
            extra={"gtype": "case", "rebuilt": True},
        )
        session.add(group)
        session.flush()
        scores = distribute([s.get("score") for s in subs], UNIT_SCORE)
        for si, (sq, score) in enumerate(zip(subs, scores), 1):
            # 参考答案里的图片引用也改写成可渲染路径（答案里的图是解题过程示意）
            answer = ruankao_assets.embed((sq.get("answer") or "").strip())
            stem = (sq.get("text") or "").strip()
            row = Question(
                module_id=case_mod.id,
                group_id=group.id,
                qtype="essay",
                number=si,
                stem=stem,
                answer=answer or None,
                year=_year_of(term),
                score=score,
                source_note=f"ruankao:{term}:{gi}:{si}"[:128],
                # 评分细则（逐条采分点）跟着**题目**走：按「题面+答案」指纹回填，
                # 整卷重建后细则不丢（不必再调一次 LLM 重新生成）。
                raw=attach_rubric(
                    {
                        "term": term,
                        "case_title": case.get("title"),
                        "sub_label": sq.get("label"),
                        "rebuilt": True,
                    },
                    stem,
                    answer or "",
                    score,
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
    n_cases = len([c for c in cases if c.get("sub_questions")])
    if n_cases > CHOOSE:
        sec.choose_count = CHOOSE
        sec.choice_note = (
            f"真题是 3 道大题全部作答（每道 {UNIT_SCORE:g} 分，本部分满分 {BLOCK_TOTAL:g} 分）；"
            f"本卷合并了多个批次的题本、共 {n_cases} 道候选 —— 请选 {CHOOSE} 道练习。"
        )
    else:
        sec.choose_count = None
        sec.choice_note = (
            f"本部分共 {n_cases} 道案例，每道 {UNIT_SCORE:g} 分，全部作答"
            f"（该部分满分 {BLOCK_TOTAL:g} 分）。"
        )
    if paper.total_score is None or abs(float(paper.total_score) - BLOCK_TOTAL) > 0.05:
        paper.total_score = BLOCK_TOTAL
    return (n_cases, n_q)


_CN_NUM = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
           "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}


def _case_index(title: str) -> int | None:
    """「试题一」/「试题1」→ 1（两种来源的写法不同，要归一到题号）。"""
    import re

    m = re.search(r"([一二三四五六七八九十\d]{1,3})", title or "")
    if not m:
        return None
    raw = m.group(1)
    if raw.isdigit():
        return int(raw)
    return int(_CN_NUM[raw]) if raw in _CN_NUM else None


def _merge_scan_into(md_cases: list[dict], scan_cases: list[dict]) -> str:
    """扫描件的大题并入 md 大题（只补缺，不覆盖）。

    **按题号对齐**（不按标题字符串）：md 题库的大题叫「试题一」、扫描件叫「试题1」，
    按字符串匹配永远匹配不上 → 会把同一道题重复入库（2021 下半年一度变成 6 道大题）。

    **结构必须完全一致才合并**（大题数、每道大题的小问数都相同）。
    不一致就整期跳过 —— 扫描件里混进来的多半是**上午选择题**的「试题一」
    （整卷 PDF 的第一道大题编号也是 1），硬合会把别的卷的题塞进真题卷。

    返回合并说明（给日志看）。
    """
    if len(md_cases) != len(scan_cases):
        return f"跳过（结构不同：md {len(md_cases)} 道 vs scan {len(scan_cases)} 道）"
    for a, b in zip(md_cases, scan_cases):
        if len(a.get("sub_questions") or []) != len(b.get("sub_questions") or []):
            return (
                f"跳过（{a.get('title')} 小问数不同：md "
                f"{len(a.get('sub_questions') or [])} vs scan "
                f"{len(b.get('sub_questions') or [])}）"
            )

    by_idx: dict[int, dict] = {}
    for c in md_cases:
        idx = _case_index(c.get("title") or "")
        if idx is not None:
            by_idx[idx] = c
    n_merged = 0
    for sc in scan_cases:
        idx = _case_index(sc.get("title") or "")
        cur = by_idx.get(idx) if idx is not None else None
        if cur is None:
            continue
        # 背景：扫描件的背景常常更完整（md 版被截断）
        if len(sc.get("background") or "") > len(cur.get("background") or ""):
            cur["background"] = sc["background"]
        if not cur.get("images") and sc.get("images"):
            cur["images"] = sc["images"]
        # 小问按**位置**对齐（md 的标签是「问题1.1」，扫描件是「问题1」，
        # 标签对不上但顺序一致）
        for cs, ss in zip(cur.get("sub_questions") or [], sc.get("sub_questions") or []):
            if cs.get("score") is None and ss.get("score") is not None:
                cs["score"] = ss["score"]
            if len(ss.get("text") or "") > len(cs.get("text") or ""):
                cs["text"] = ss["text"]
            if len(ss.get("answer") or "") > len(cs.get("answer") or ""):
                cs["answer"] = ss["answer"]
            n_merged += 1
    return f"合并 {n_merged} 个小问"


def main(dry: bool) -> None:
    if not _FIXTURE.exists():
        print(f"缺少 fixture：{_FIXTURE}（先跑 scripts/build_gaoxiang_case_fixture.py）")
        return
    payload = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    terms = payload.get("terms") or {}

    # 扫描件来源的期次（md 题库缺的 2017 上/下、2018 上、2019 上、2020 下…）
    if _SCAN_FIXTURE.exists():
        scan = json.loads(_SCAN_FIXTURE.read_text(encoding="utf-8"))
        n_scan = 0
        for term, cases in (scan.get("terms") or {}).items():
            if term in terms:
                # 已有 md 版本 → 扫描件只补 md 缺的小问/答案，不覆盖
                note = _merge_scan_into(terms[term], cases)
                print(f"  {term}: 扫描件并入 md → {note}")
            else:
                terms[term] = cases
                n_scan += 1
        print(f"扫描件新增期次 {n_scan} 个（其余与已有期次合并补全）")

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        case_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.name == BLOCK)
        )
        if case_mod is None:
            print("没找到案例分析模块")
            return

        total_cases = total_q = 0
        rebuilt = 0
        for term in sorted(terms):
            ng, nq = rebuild_term(session, subject, case_mod, term, terms[term])
            if ng:
                rebuilt += 1
                total_cases += ng
                total_q += nq
                print(f"  {term}: {ng} 道大题 · {nq} 个小问")
        session.flush()
        print(f"重建案例卷 {rebuilt} 套：{total_cases} 道大题 / {total_q} 个小问")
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
