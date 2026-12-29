"""高项「同卷同题副本」清理：把同一份卷里**同一道题**的多份副本收敛成一份。

背景（2026-12-26 审计）
------------------------
高项客观卷是**多源合并**（ruankao 题库 / 信管网 docx / 老师扫描件 OCR /
awesome md / extra fixture）产出的，同一道题在不同源里各存一份 → 落到卷里
就是「题面一字不差、答案不同」的两道题（学生无论选哪个都有一道是错的）。

实测 10 组（2017H2 干系人管理 / 2018H1 控制范围 / 2019H2 企业战略 /
2020H2 软件测试·规划工具·著作权·变更初审 / 2022H1 系统规划 /
2023H1 规划沟通·规划绩效域）。

根因（两个）：
  ① **跨源合题判据过宽** —— `rebuild_gaoxiang_objective_papers.py` 的
     `_is_sibling` 单空版分支只要求「题干骨架相似 + 答案文本不同」，
     于是**同一道题的两个来源副本**也被判成「同一道大题的两个空」→
     两份都留在卷里。已在 rebuild 脚本里收紧（要求「一方答案文字出现在
     另一方题干里」—— 真兄弟才有这个特征）。
  ② **裁决表的键会漂移** —— 裁决表按「期次|题号」索引，但题号在重建时是
     **重新分配**的 → 35 条裁决里 23 条键漂移（裁决落到别的题上）。
     已改成 **题干指纹 + 期次** 索引（schema 3），并配套
     `apply_gaoxiang_verdicts_by_fp.py` 落库。

处置口径
--------
1. **同一道题**（题干指纹相同 + 选项文字集合相同 + 同卷）→ 保留**题号最小**
   的那份（= 原卷里先出现的那道），删掉其余副本（连带作答 / 错题 / 收藏 /
   考点挂接）。选项**顺序**不同不算「不同的题」。
2. **空位角色互换**（一条的「（ ）」+「（不作答）」与另一条正好对调）→
   是**同一道大题的两个空**，不是重复题 → **两条都保留**。
3. 答案不统一时 → 以**裁决表**为准（按题干指纹匹配）；没有裁决 →
   保留题号最小那份的答案。

用法（backend 目录）：
    .venv/bin/python -I scripts/dedupe_gaoxiang_same_question_dups.py            # 审计
    .venv/bin/python -I scripts/dedupe_gaoxiang_same_question_dups.py --apply    # 落库
"""

import sys, json, re, unicodedata, itertools
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select, delete
from app.core.db import SessionLocal
from app.core.gaoxiang_multiblank import parse_blanks
from app.core.question_rebuild import purge_exam_records_for_questions
from app.models import (AiCache, AnswerRecord, FavoriteQuestion, Module, Paper, PaperQuestion,
                        PaperSection, Question, ReviewCard, ReviewLog, Subject, WrongItem,
                        question_knowledge_point)

PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")
def fp(t):
    t = re.sub(r"[\s　]+", "", t or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t); t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（()\s*[^（()）]{0,14}\s*[)）]", "◻", t); t = re.sub(r"[()（）]", "", t)
    return PUNCT.sub("", t).lower()
def optset(o): return frozenset(fp(x.get("text") or "") for x in (o or []))
def ans_text(o,a):
    k=(a or "").strip().upper()
    for x in o or []:
        if str(x.get("key") or "").strip().upper()==k: return fp(x.get("text") or "")
    return ""
def roles(stem):
    _t, bl = parse_blanks(stem or "")
    return tuple(b.kind for b in bl)
def swapped(ra, rb):
    if len(ra)!=len(rb) or not ra: return False
    if ra==rb: return False
    if sorted(ra)!=sorted(rb): return False
    return all({a,b}=={"empty","noask"} for a,b in zip(ra,rb))

fix = json.loads((Path(__file__).resolve().parent / "fixtures" / "gaoxiang_answer_verdicts.json").read_text(encoding="utf-8"))
vfp = {v.get("fingerprint"): v for v in fix["verdicts"].values() if v.get("fingerprint")}

APPLY = "--apply" in sys.argv
removed = unified = 0
with SessionLocal() as s:
    sub = s.scalar(select(Subject).where(Subject.code=="gaoxiang"))
    rows = s.execute(select(PaperQuestion, PaperSection, Paper, Question)
        .join(PaperSection, PaperSection.id==PaperQuestion.section_id)
        .join(Paper, Paper.id==PaperSection.paper_id)
        .join(Question, Question.id==PaperQuestion.question_id)
        .where(Paper.subject_id==sub.id, Question.qtype=="single_choice")
        .order_by(Paper.id, PaperQuestion.sort)).all()
    byp={}
    for pq,sec,p,q in rows: byp.setdefault(p.id,[]).append((pq,p,q))
    for pid, items in byp.items():
        g={}
        for pq,p,q in items:
            if not (q.stem or "").strip(): continue
            g.setdefault((fp(q.stem), optset(q.options)), []).append((pq,p,q))
        for key, grp in g.items():
            if len(grp)<2: continue
            grp.sort(key=lambda t:(t[2].number or 0, t[0].sort or 0))
            # 空位角色互换 → 真兄弟 → 保留
            keep, rest = grp[0], grp[1:]
            for cand in grp[1:]:
                if swapped(roles(grp[0][2].stem), roles(cand[2].stem)):
                    keep = cand if (cand[2].number or 0) < (keep[2].number or 0) else keep
                    rest = [r for r in rest if r is not cand]
            if not rest: continue
            v = vfp.get(key[0])
            if v:
                want = v["answer"]
                for _pq,_p,q in [keep]:
                    if q.answer != want:
                        raw=dict(q.raw or {}); raw["answer_verdict"]={"old":q.answer,"final":want,
                            "reason":v.get("reason"),"source":v.get("source"),"date":"2026-12-26"}
                        raw.pop("answer_disputed",None); q.raw=raw; q.answer=want; unified+=1
            print(f"[{keep[1].name}] 同题副本 {len(grp)} 份 → 留 #{keep[2].number}（裁决={'有' if v else '无'}）")
            for _pq,_p,q in rest:
                print(f"     删 #{q.number} id={q.id} ans={q.answer} src={q.source_note}")
                if APPLY:
                    purge_exam_records_for_questions(s, [q.id])
                    s.execute(delete(AiCache).where(AiCache.question_id==q.id))
                    s.execute(delete(AnswerRecord).where(AnswerRecord.question_id==q.id))
                    s.execute(delete(WrongItem).where(WrongItem.question_id==q.id))
                    s.execute(delete(FavoriteQuestion).where(FavoriteQuestion.question_id==q.id))
                    s.execute(delete(ReviewCard).where(ReviewCard.card_type=="wrong_question", ReviewCard.ref_id==q.id))
                    s.execute(delete(question_knowledge_point).where(question_knowledge_point.c.question_id==q.id))
                    s.execute(delete(PaperQuestion).where(PaperQuestion.question_id==q.id))
                    s.execute(delete(Question).where(Question.id==q.id))
                    removed+=1
    if APPLY:
        s.commit()
print(f"\n删除副本 {removed} 道 · 答案统一 {unified} 处" + ("（已落库）" if APPLY else "（dry-run，加 --apply 落库）"))
