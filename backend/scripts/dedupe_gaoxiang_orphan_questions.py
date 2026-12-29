"""清理高项域里**与卷上题重复的孤儿题**（同一道题在库里存了两份）。

背景（2026-12-17，体检发现）：
  库的导入链路有多个来源（ruankao 题库 / awesome md / cnitpm DOCX / OCR 复原），
  同一道真题在库里有两份记录：
    * 一份挂在卷上（答题卡里出现）；
    * 一份是**孤儿**（不在任何卷上，但会出现在「专项练习」的抽题池里）。
  结果：学生在专项练习里做「2024 上半年 第1批次」，抽到的可能是同题的另一份
  记录 —— 答案甚至不一样（选项顺序被不同来源打乱过）。
  实测 98 道这种孤儿真题（2024 上半年 51 + 2025 上半年 37 + 2021下/2023上/2022下 各少量），
  其中 9 道两版答案**真冲突**（如「关于大语言模型的描述，不正确的是」：
  一版标 A、一版标 B），学生无论选哪个都可能判错。

判据：题干指纹（归一化后）与卷上某题完全一致 → 认定为同一道题。
处理：
  1. **答案一致**（按选项文本语义比对，排除选项顺序差异）→ 保留卷上那份，
     删除孤儿那份（连带它的作答/缓存/考点挂接）。
  2. **答案冲突** → 以**解析更详细**的那份为准，把它的答案同步到卷上题，
     再删孤儿那份（不删是因为卷上题才是用户真正会做的那份）。
  3. 孤儿题若是「卷上没有的真·新题」（指纹对不上）→ 保留不动（另有脚本补卷）。

用法（backend 目录）：.venv/bin/python -I scripts/dedupe_gaoxiang_orphan_questions.py [--dry]
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import (  # noqa: E402
    AiCache, AnswerRecord, FavoriteQuestion, Module, PaperQuestion, PaperSection,
    Question, ReviewCard, Subject, WrongItem, question_knowledge_point,
)

TRACK = "gaoxiang"
PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return PUNCT.sub("", t).lower()


def opt_text(q: Question, key: str) -> str:
    """某选项的文本（指纹化）。"""
    for o in q.options or []:
        if o.get("key") == key:
            return fingerprint(str(o.get("text") or ""))
    return ""


def option_map(q: Question, other: Question) -> dict[str, str] | None:
    """把 q 的选项 key 映射到 other 的选项 key（按文本相似度）。

    两个来源的同一道题，选项**顺序**经常不同（甚至有错字：「进行进行」），
    所以不能按 key 比，要按选项文本匹配。

    返回 None 表示「选项集根本不是同一组」→ 这是**另一道题**
    （例：同一段材料被拆成「哪个最远」+「最短路径多少公里」两问，
    选项分别是「V6/V7/V8/V9」和「17/14/13/11」），不能去重。
    """
    q_opts = {str(o.get("key")): str(o.get("text") or "") for o in (q.options or [])}
    o_opts = {str(o.get("key")): str(o.get("text") or "") for o in (other.options or [])}
    if not q_opts or not o_opts:
        return None
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for qk, qt in q_opts.items():
        best, best_r = None, 0.0
        for ok, ot in o_opts.items():
            if ok in used:
                continue
            r = difflib.SequenceMatcher(
                None, fingerprint(qt), fingerprint(ot), autojunk=False
            ).ratio()
            if r > best_r:
                best, best_r = ok, r
        if best is None or best_r < 0.55:
            return None  # 选项文本对不上 → 不是同一组选项
        mapping[qk] = best
        used.add(best)
    return mapping


def purge_question(session, qids: list[int]) -> None:
    """删题前清掉所有引用（外键都在这里）。"""
    if not qids:
        return
    purge_exam_records_for_questions(session, qids)
    session.execute(delete(AiCache).where(AiCache.question_id.in_(qids)))
    session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(qids)))
    session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(qids)))
    session.execute(delete(WrongItem).where(WrongItem.question_id.in_(qids)))
    session.execute(delete(FavoriteQuestion).where(FavoriteQuestion.question_id.in_(qids)))
    session.execute(
        delete(ReviewCard).where(
            ReviewCard.card_type == "wrong_question", ReviewCard.ref_id.in_(qids)
        )
    )
    session.execute(
        delete(question_knowledge_point).where(
            question_knowledge_point.c.question_id.in_(qids)
        )
    )
    session.execute(delete(Question).where(Question.id.in_(qids)))


def main(dry: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        mods = {
            m.code: m
            for m in session.scalars(
                select(Module).where(Module.subject_id == subject.id)
            ).all()
        }
        dropped = 0
        synced = 0
        disputed = 0
        for code in ("gx_real", "gx_essay", "gx_case", "gx_mock"):
            mod = mods.get(code)
            if mod is None:
                continue
            sec_ids = list(
                session.scalars(
                    select(PaperSection.id).where(PaperSection.module_id == mod.id)
                ).all()
            )
            if not sec_ids:
                continue
            on_paper: set[int] = {
                r[0]
                for r in session.execute(
                    select(PaperQuestion.question_id).where(
                        PaperQuestion.section_id.in_(sec_ids)
                    )
                ).all()
            }
            qs = session.scalars(
                select(Question).where(Question.module_id == mod.id)
            ).all()
            orphans = [q for q in qs if q.id not in on_paper]
            if not orphans:
                continue
            fp2paper: dict[str, list[int]] = {}
            for r in session.execute(
                select(Question.id, Question.stem)
                .select_from(PaperQuestion)
                .join(Question, Question.id == PaperQuestion.question_id)
                .where(PaperQuestion.section_id.in_(sec_ids))
            ).all():
                fp2paper.setdefault(fingerprint(r[1]), []).append(r[0])
            drop_ids: list[int] = []
            for q in orphans:
                fp = fingerprint(q.stem)
                pids = fp2paper.get(fp)
                if not pids:
                    continue  # 真·新题 → 保留
                p = session.get(Question, pids[0])
                if p is None:
                    continue
                mapping = option_map(q, p)
                if mapping is None:
                    # 选项集根本不是同一组 → 不同的题（同一材料的两问）→ 两份都保留
                    continue
                # 答案语义比较：把孤儿题的答案 key 映射到卷上题的 key
                a_key = (q.answer or "").strip()
                b_key = (p.answer or "").strip()
                same = a_key in mapping and mapping[a_key] == b_key
                if not same:
                    # 真冲突（两个来源给了不同答案）→ 不擅自选边：
                    # 保留**两份**（孤儿那份也留在库里），并在两份上都打
                    # 「答案存在版本争议」标记，前端会显示警示标签。
                    for qq in (q, p):
                        raw = dict(qq.raw or {})
                        raw["answer_disputed"] = True
                        qq.raw = raw
                    disputed += 1
                    print(
                        f"  答案冲突 → 保留两份并标记争议：孤儿 #{q.id}({a_key}) "
                        f"vs 卷上 #{p.id}({b_key})"
                    )
                    continue
                drop_ids.append(q.id)
            if drop_ids:
                purge_question(session, drop_ids)
                dropped += len(drop_ids)
                print(f"  {code}: 删除重复孤儿题 {len(drop_ids)} 道")
        session.flush()
        print(
            f"删除重复孤儿题 {dropped} 道；答案冲突标记 {disputed} 处；答案同步 {synced} 处"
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
