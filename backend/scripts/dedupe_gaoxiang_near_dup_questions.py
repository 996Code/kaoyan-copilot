"""高项「同卷同题干两份」清理：题干一样、但选项文字有 OCR 噪声差异的**真副本**。

背景（2026-12-28 审计）
----------------------
上一轮（`dedupe_gaoxiang_same_question_dups.py`）清掉了「题干指纹相同 **且**
选项文字集合逐字相同」的 10 组副本。但审计发现还有 **39 组**学生看得见的重复：
同一段题干在同一张卷里出现两遍，只是**选项文字被不同源改写过**（OCR 噪声）：

    2023 上半年 #16「（ ）适用于PaaS云计算系统的设计、实现、部署和使用」
      库里一份（itpm 原题库）：选项「GB/T 35301《信息技术云计算.平台即服务(PaaS)参考架构》」
      库里一份（gx 重建）：  选项「GB/T 35301《信息技术 云计算 平台即服务（PaaS）参考架构》」
      → **逐字比选项**判成「不是同一道题」→ 两份都留在卷里 → 学生连做两遍。

判据（保守，只删有把握的）
--------------------------
1. **同一份卷** + 题干归一指纹相同（**区分空位角色**「（ ）」↔「（不作答）」）；
2. 两份的选项**语义一一对应** —— 用 `rebuild_gaoxiang_objective_papers.py` 的
   `_opt_map()`（它专门处理 OCR 噪声：截短、读错字、全半角、标点差异）；
   逐字比不出来的，用它比；
3. **空位角色不是互换** —— 互换的是「同一道大题的两个空」（合法，必须都留）；
4. 答案按**选项文字**比（不同源的同一道题选项顺序可能不同 → 字母不能直接比）：
   * 语义相同 → 纯冗余，删掉较差的那份；
   * 语义不同 → **真冲突**，不自动删，只报告（人工裁决）；
5. 留哪一份：题干/选项**更完整**的那份（选项总字数长、噪声少），
   同分则留**题号更小**的（卷面顺序稳定）。

用法（backend 目录）：
    .venv/bin/python -I scripts/dedupe_gaoxiang_near_dup_questions.py            # 审计
    .venv/bin/python -I scripts/dedupe_gaoxiang_near_dup_questions.py --apply    # 落库
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.gaoxiang_multiblank import parse_blanks  # noqa: E402
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    FavoriteQuestion,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    ReviewCard,
    ReviewLog,
    Subject,
    WrongItem,
    question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[1]


def _load_rebuild():
    """加载 rebuild 脚本（导入期脚本在包外，用文件路径加载）。"""
    path = _ROOT / "scripts" / "rebuild_gaoxiang_objective_papers.py"
    spec = importlib.util.spec_from_file_location("rgx_for_dedupe", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rgx_for_dedupe"] = mod
    spec.loader.exec_module(mod)
    return mod


RGX = _load_rebuild()

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-∶﹕「」『』【】〔〕]")
_QUOTES = re.compile(r"[\"'“”‘’`´〝〞〟＂＇]")
# 题干里的上游噪声（老师点评、站点水印）
_NOISE = re.compile(r"odaren|ruankaodaren|软考达人|PC版题库|手机端题库|微信扫一扫")


def fingerprint(text: str) -> str:
    """题干归一化指纹（**区分空位角色**）。

    「（ ）」→「◻」、「（不作答）」→「⊘」—— 一道大题的两个空，题面只差空位角色，
    不区分就会把它们并成一道。
    """
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*不作答\s*[)）]", "⊘", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    t = _QUOTES.sub("", t)
    t = _PUNCT.sub("", t)
    return t.lower()


def opt_dict(q: Question) -> dict[str, str]:
    return {o.get("key"): (o.get("text") or "") for o in (q.options or [])}


def blank_roles(stem: str) -> tuple[str, ...]:
    _text, blanks = parse_blanks(stem or "")
    return tuple(b.kind for b in blanks)


def roles_swapped(ra: tuple, rb: tuple) -> bool:
    """空位角色互换（empty↔noask 逐位对调）→ 同一道大题的两个空。"""
    if len(ra) != len(rb) or not ra or ra == rb:
        return False
    if sorted(ra) != sorted(rb):
        return False
    return all({a, b} == {"empty", "noask"} for a, b in zip(ra, rb))


def opt_map(a: dict, b: dict):
    """两组选项语义能不能一一对应（用 rebuild 的 `_opt_map`，专门对付 OCR 噪声）。"""
    return RGX._opt_map(a, b)


def answer_text(options: dict, letter: str) -> str:
    """答案字母 → 选项文字（指纹化）。不同源选项顺序不同 → 不能直接比字母。"""
    key = (letter or "").strip().upper()
    for k, v in (options or {}).items():
        if str(k).strip().upper() == key:
            return fingerprint(v)
    return ""


def quality(q: Question) -> tuple:
    """择优：噪声少 + 选项完整 + 题号小。"""
    stem = q.stem or ""
    noise = len(_NOISE.findall(stem))
    opt_len = sum(len(str(o.get("text") or "")) for o in (q.options or []))
    return (noise, -opt_len, q.number or 10**6, q.id)


def main(apply: bool) -> None:
    removed = 0
    unified = 0
    conflicts = 0
    kept_brothers = 0
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == "gaoxiang"))
        if subject is None:
            print("没找到高项科目")
            return
        rows = session.execute(
            select(PaperQuestion, Paper, Question)
            .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
            .join(Paper, Paper.id == PaperSection.paper_id)
            .join(Question, Question.id == PaperQuestion.question_id)
            .where(Paper.subject_id == subject.id, Question.qtype == "single_choice")
            .order_by(Paper.id, PaperQuestion.sort)
        ).all()
        by_paper: dict[int, list] = defaultdict(list)
        for pq, paper, q in rows:
            by_paper[paper.id].append((pq, paper, q))

        for _pid, items in by_paper.items():
            groups: dict[str, list] = defaultdict(list)
            for pq, paper, q in items:
                if not (q.stem or "").strip():
                    continue
                groups[fingerprint(q.stem)].append((pq, paper, q))
            for _fp, grp in groups.items():
                if len(grp) < 2:
                    continue
                # ① 选项语义必须一一对应（否则是「模板题干共用」的不同题）
                maps = []
                ok = True
                for i in range(len(grp)):
                    for j in range(i + 1, len(grp)):
                        m = opt_map(opt_dict(grp[i][2]), opt_dict(grp[j][2]))
                        if m is None:
                            ok = False
                        else:
                            maps.append((i, j, m))
                if not ok:
                    print(f"[{grp[0][1].name}] 题干相同但**选项不是同一组** → 是不同的题，都保留：")
                    for _pq, _p, q in grp:
                        print(f"     #{q.number} id={q.id} ans={q.answer} src={q.source_note}")
                    continue
                # ② 空位角色互换 → 真兄弟 → 都保留
                roles = [blank_roles(t[2].stem) for t in grp]
                if any(roles_swapped(roles[0], r) for r in roles[1:]):
                    kept_brothers += 1
                    print(f"[{grp[0][1].name}] 空位角色互换 → 同一道大题的两个空，都保留：")
                    for _pq, _p, q in grp:
                        print(f"     #{q.number} id={q.id} ans={q.answer} src={q.source_note}")
                    continue
                # ③ 答案按选项文字比
                keep_i = min(range(len(grp)), key=lambda i: quality(grp[i][2]))
                keep = grp[keep_i]
                keep_opts = opt_dict(keep[2])
                keep_ans = answer_text(keep_opts, keep[2].answer)
                rest = []
                for i, t in enumerate(grp):
                    if i == keep_i:
                        continue
                    other = grp[i]
                    other_opts = opt_dict(other[2])
                    other_ans = answer_text(other_opts, other[2].answer)
                    # 映射到 keep 的选项坐标系
                    m = opt_map(other_opts, keep_opts)
                    mapped = ""
                    if m and other[2].answer:
                        mapped = fingerprint(keep_opts.get(m.get(other[2].answer, ""), ""))
                    if keep_ans and mapped and keep_ans != mapped:
                        conflicts += 1
                        print(
                            f"[{grp[0][1].name}] ⚠️ 同题两答案（不自动删）："
                            f"#{keep[2].number} id={keep[2].id}={keep[2].answer} vs "
                            f"#{other[2].number} id={other[2].id}={other[2].answer}"
                        )
                        rest.append(other)  # 真冲突 → 保守起见都留
                    else:
                        rest.append(other)
                if conflicts and not rest:
                    continue
                print(
                    f"[{grp[0][1].name}] 同题干副本 {len(grp)} 份 → 留 "
                    f"#{keep[2].number} id={keep[2].id}（选项更完整/噪声更少）"
                )
                for _pq, _p, q in rest:
                    print(f"     删 #{q.number} id={q.id} ans={q.answer} src={q.source_note}")
                    if apply:
                        purge_exam_records_for_questions(session, [q.id])
                        session.execute(delete(AiCache).where(AiCache.question_id == q.id))
                        session.execute(delete(AnswerRecord).where(AnswerRecord.question_id == q.id))
                        session.execute(delete(WrongItem).where(WrongItem.question_id == q.id))
                        session.execute(delete(FavoriteQuestion).where(FavoriteQuestion.question_id == q.id))
                        session.execute(
                            delete(ReviewCard).where(
                                ReviewCard.card_type == "wrong_question",
                                ReviewCard.ref_id == q.id,
                            )
                        )
                        session.execute(
                            delete(question_knowledge_point).where(
                                question_knowledge_point.c.question_id == q.id
                            )
                        )
                        session.execute(
                            delete(PaperQuestion).where(PaperQuestion.question_id == q.id)
                        )
                        session.execute(delete(Question).where(Question.id == q.id))
                        removed += 1
        if apply:
            session.commit()
    print(
        f"\n删除副本 {removed} 道 · 保留真兄弟 {kept_brothers} 组 · "
        f"同题两答案（未动）{conflicts} 组"
        + ("（已落库）" if apply else "（dry-run，加 --apply 落库）")
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    args = ap.parse_args()
    main(args.apply)
