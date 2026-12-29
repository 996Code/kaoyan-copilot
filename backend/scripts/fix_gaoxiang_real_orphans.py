"""高项「历年真题」剩余孤儿题清理：与卷上题重复的按「答案语义」判定后处理。

背景（2026-12-17）：
  `dedupe_gaoxiang_orphan_questions.py` 已经清掉了 91 道孤儿真题，剩下 7 道
  是**答案冲突**的 —— 同一道题在库里两份，答案不一样：
    * 「关于大语言模型的描述，不正确的是」：一份标 A、一份标 B；
    * 「V1 到二级运转站最远」：一份是「17/14/13/11」、一份是「V6/V7/V8/V9」；
    * 「某视频监控系统…」：一份标 A、一份标 B。
  学生在专项练习里抽到哪一份，就只能按那一份判 —— 有一半概率判错。

本脚本（幂等，带 --dry）：
  * 选项集相同（按选项文本相似度映射 key）→ 两份答案语义相同 → 删孤儿；
  * 选项集不同 → **不是同一道题**（同一段材料被拆成两问）→ 两份都保留；
  * 选项集相同但答案语义不同 → 真冲突 → 保留卷上那份，删孤儿那份，
    并在卷上题上打「答案存在版本争议」标记（前端会显示警示标签）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_real_orphans.py [--dry]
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
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_questions,
)
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    FavoriteQuestion,
    Module,
    PaperQuestion,
    PaperSection,
    Question,
    ReviewCard,
    Subject,
    WrongItem,
    question_knowledge_point,
)

TRACK = "gaoxiang"
MODULE_CODE = "gx_real"

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return _PUNCT.sub("", t).lower()


def option_map(q: Question, other: Question) -> dict[str, str] | None:
    """把 q 的选项 key 映射到 other 的选项 key（按选项文本相似度）。

    返回 None 表示「选项集根本不是同一组」→ 这是**另一道题**
    （同一段材料被拆成「哪个最远」+「最短路径多少公里」两问）。

    选项文本的两种相似都算：
      * 相似度（difflib）—— 选项措辞略有出入；
      * **字符包含** —— 同一个选项被截短（md 解析时截掉了修饰语，
        例：「为方便各学院技术人员排查网络故障，网络管理员将…的网络拓扑图
        共享至学校内部技术交流群」被截成「将网络拓扑图共享至学校内部技术交流群」）。
        判据：短选项的字符集合有 ≥85% 落在某个长选项里。
    """
    qo = {str(o.get("key")): str(o.get("text") or "") for o in (q.options or [])}
    oo = {str(o.get("key")): str(o.get("text") or "") for o in (other.options or [])}
    if not qo or not oo:
        return None
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for qk, qt in qo.items():
        fq = fingerprint(qt)
        cq = set(fq)
        best, best_r = None, 0.0
        for ok, ot in oo.items():
            if ok in used:
                continue
            fo = fingerprint(ot)
            co = set(fo)
            r = difflib.SequenceMatcher(None, fq, fo, autojunk=False).ratio()
            # 截短的选项：短的那份字符几乎全在长的那份里 → 同一选项
            if cq and co:
                cover = len(cq & co) / len(cq)
                if cover >= 0.85:
                    r = max(r, 0.9)
            if r > best_r:
                best, best_r = ok, r
        if best is None or best_r < 0.55:
            return None
        mapping[qk] = best
        used.add(best)
    return mapping


def purge_question(session, qids: list[int]) -> None:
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
        mod = session.scalar(
            select(Module).where(
                Module.subject_id == subject.id, Module.code == MODULE_CODE
            )
        )
        if mod is None:
            print("没找到历年真题模块")
            return

        sec_ids = list(
            session.scalars(
                select(PaperSection.id).where(PaperSection.module_id == mod.id)
            ).all()
        )
        on_paper = {
            r[0]
            for r in session.execute(
                select(PaperQuestion.question_id).where(
                    PaperQuestion.section_id.in_(sec_ids)
                )
            ).all()
        }
        qs = session.scalars(select(Question).where(Question.module_id == mod.id)).all()
        orphans = [q for q in qs if q.id not in on_paper]

        # 卷上题的指纹索引
        fp_index: dict[str, list[Question]] = {}
        for q in qs:
            if q.id in on_paper:
                fp_index.setdefault(fingerprint(q.stem or ""), []).append(q)

        drop_ids: list[int] = []
        disputed = 0
        keep = 0
        for q in orphans:
            f = fingerprint(q.stem or "")
            cands = fp_index.get(f) or []
            if not cands:
                keep += 1
                continue
            resolved = False
            for p in cands:
                mapping = option_map(q, p)
                if mapping is None:
                    continue  # 选项集不同 → 不是同一道题
                a_key = (q.answer or "").strip()
                b_key = (p.answer or "").strip()
                if mapping.get(a_key) == b_key:
                    drop_ids.append(q.id)  # 答案一致 → 删孤儿
                else:
                    # 真冲突 → 保留卷上那份，孤儿那份删掉（卷上那份有更全的解析）
                    raw = dict(p.raw or {})
                    raw["answer_disputed"] = True
                    p.raw = raw
                    drop_ids.append(q.id)
                    disputed += 1
                    print(
                        f"  答案冲突 → 保留卷上 #{p.id}（{b_key}）并标记争议；"
                        f"删孤儿 #{q.id}（{a_key}）"
                    )
                resolved = True
                break
            if not resolved:
                keep += 1

        if drop_ids:
            purge_question(session, drop_ids)
            session.flush()
        print(
            f"删除重复孤儿真题 {len(drop_ids)} 道；答案冲突标记 {disputed} 处；"
            f"保留（不同题）{keep} 道"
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
