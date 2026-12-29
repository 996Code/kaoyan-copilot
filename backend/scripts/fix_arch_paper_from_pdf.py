"""用**权威 PDF**校正某场真题（默认：架构师 2024 年上半年选择题）。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
架构师 2024 上半年这一场，DB 里的题是**两个上游按「同一题号」合并**的结果：

  * awesome-ruankao：#63-67 与 #68-75 是**上游自己重构的题**（它在「数据来源表」里
    写着「第63-67题 …知识点重构」「第68-75题 …历年英语题型模式重构」），
    #68-75 那两段英文（software engineering / software architecture）**根本不是
    这一场真题**；
  * hongge（ruankao-senior-architecture-designer）：#66 起是**另一套题号**
    （#66 知识产权 / #70 乳制品 / #71-75 另一篇英文段落 data dictionary）。

合并键是 `(term, questionNo)` → **同号覆盖** → 两边同号互相顶掉，
DB 里 #68 落成了「乳制品加工厂」、#73 落成了占位题干「第73题选项：」。

**权威依据**：环球网校第三方试卷 PDF（`oss-hqwx-video.hqwx.com`，随 fixture 一起
记录了 URL + SHA-256），它带「选择题解析」与**参考答案**。PDF 的题号是：

    #61 视角   #62 4+1视图   #63 静态测试  #64 白盒测试  #65 云计算虚拟化
    #66 TBAC   #67 灾难恢复(零数据丢失)          #68 乳制品加工厂
    #69 8个作业A~H工期      #70 作业A安排
    #71-75 The data dictionary is a specialized application…（英文段落，5 空）

**这个脚本做什么**
1. 解析 PDF：题干 / 选项 / 参考答案；
2. 识别「共享材料 + 多空」的题组（如 #71-75）；
3. 与 DB 现有题**按内容**匹配（不是按题号）；
4. 报告：哪些题号对不上、哪些题缺失、哪些题是多余的；
5. `--apply` 时按 PDF 校正：改题号 / 改答案 / 补缺题 / 删多余题 / 重排试卷。

用法（backend 目录）：
    pdftotext -layout <试卷>.pdf <试卷>.txt
    .venv/bin/python -I scripts/fix_arch_paper_from_pdf.py --pdf <试卷>.txt            # 审计
    .venv/bin/python -I scripts/fix_arch_paper_from_pdf.py --pdf <试卷>.txt --apply    # 落库
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    QuestionGroup,
    Subject,
)

# ---------------------------------------------------------------- PDF 解析

_Q_MARK = re.compile(r"[（(]\s*(\d{1,2})\s*[）)]")
_Q_OPT = re.compile(r"[（(]\s*(\d{1,2})\s*[）)]\s*[A-D]\s*[.．、]")
_BULLET = re.compile(r"[●•]")
_OPT = re.compile(r"(?:^|\s)([A-D])\s*[.．、]\s*(.+?)(?=\s+[A-D]\s*[.．、]|$)")
_ANALYSIS_HEAD = re.compile(r"^\s*((?:（\d+）\s*)+)\s*试题分析")


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("（", "(").replace("）", ")")
    t = re.sub(r"\s+", "", t)
    return t


def _clean(text: str) -> str:
    t = text or ""
    t = re.sub(r"学员专用\s*请勿外泄", " ", t)
    t = re.sub(r"关注公众号[^ ]*", " ", t)
    t = re.sub(r"系统架构设计师\s*\d+", " ", t)
    return t


def split_exam_and_analysis(text: str) -> tuple[str, str]:
    m = re.search(r"选择题解析", text)
    return (text[: m.start()], text[m.start():]) if m else (text, "")


def parse_answer_key(analysis_text: str) -> dict[int, str]:
    lines = analysis_text.split("\n")
    heads = []
    for i, ln in enumerate(lines):
        m = _ANALYSIS_HEAD.match(ln)
        if m:
            heads.append((i, [int(x) for x in re.findall(r"（(\d+)）", m.group(1))]))
    ans: dict[int, str] = {}
    for idx, (i, nums) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        body = "\n".join(lines[i:end])
        m = re.search(r"参考答案[：:]\s*([A-D])", body)
        if m:
            for n in nums:
                ans[n] = m.group(1)
    return ans


def _parse_block(block: list[str]) -> dict:
    """一个 ● 题块 → {'nos': [...], 'material': str, 'options': {no: {A:...}}}"""
    raw = "\n".join(block)
    # 找「题号 + 选项字母」的位置（= 选项区的起点）
    qopt = _Q_OPT.search(raw)
    if not qopt:
        return {}
    head = raw[: qopt.start()]
    tail = raw[qopt.start():]
    nos = [int(m.group(1)) for m in _Q_OPT.finditer(tail)]
    # 选项区：逐行收集
    options: dict[int, dict[str, str]] = {n: {} for n in nos}
    cur = nos[0]
    for ln in tail.split("\n"):
        mm = _Q_OPT.match(ln.strip())
        if mm:
            cur = int(mm.group(1))
            ln = ln[mm.end() - mm.start(2) - 1 :] if False else ln
        found = list(_OPT.finditer(ln))
        if found:
            for m in found:
                options.setdefault(cur, {})[m.group(1)] = m.group(2).strip()
        elif options.get(cur) and ln.strip():
            last = sorted(options[cur])[-1]
            options[cur][last] = (options[cur][last] + " " + ln.strip()).strip()
    return {"nos": nos, "material": head, "options": options}


def parse_pdf_questions(exam_text: str) -> list[dict]:
    """试卷正文 → [{'nos': [...], 'material': str, 'options': {no: {A:..}}}]"""
    lines = _clean(exam_text).split("\n")
    blocks: list[list[str]] = []
    cur: list[str] = []
    for ln in lines:
        if _BULLET.search(ln):
            if cur:
                blocks.append(cur)
            cur = [_BULLET.split(ln)[-1]]
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    out = []
    for blk in blocks:
        p = _parse_block(blk)
        if p.get("nos"):
            out.append(p)
    return out


# ---------------------------------------------------------------- 归一化指纹


def _stem_of(material: str, no: int) -> str:
    """材料里该题的空位 → 「（ ）」；其余题号占位保持原样（兄弟题的空）。"""
    t = material
    t = re.sub(rf"[（(]\s*{no}\s*[）)]", "（ ）", t, count=1)
    t = t.strip()
    t = _BULLET.split(t)[-1].strip() if _BULLET.search(t) else t
    return t


def _fingerprint(stem: str, options: dict[str, str]) -> str:
    opts = "".join(sorted(_norm(v) for v in options.values()))
    return _norm(stem) + "|" + opts


# ---------------------------------------------------------------- DB 读取


def load_db(term: str, code: str) -> dict[int, Question]:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == code))
        if subject is None:
            return {}
        mods = session.scalars(select(Module).where(Module.subject_id == subject.id)).all()
        if not mods:
            return {}
        qs = session.scalars(
            select(Question).where(Question.module_id.in_([m.id for m in mods]))
        ).all()
    by_no: dict[int, Question] = {}
    pat = re.compile(rf"{re.escape(term)}-(\d{{3}})$")
    for q in qs:
        m = pat.search(q.source_note or "")
        if m:
            by_no[int(m.group(1))] = q
    return by_no


def db_options(q: Question) -> dict[str, str]:
    opts = q.options
    if isinstance(opts, list):
        return {str(o.get("key")): str(o.get("text", "")).strip() for o in opts if o.get("key")}
    if isinstance(opts, dict):
        return {str(k): str(v).strip() for k, v in opts.items()}
    return {}


# ---------------------------------------------------------------- 匹配


def match(pdf_items: list[dict], db_qs: dict[int, Question]) -> tuple[list[dict], list[Question]]:
    """按内容匹配 PDF 题 ↔ DB 题。返回 (匹配表, 未匹配的 DB 题)。"""
    db_pool = list(db_qs.values())
    used: set[int] = set()
    rows = []
    for item in pdf_items:
        for no in item["nos"]:
            stem = _stem_of(item["material"], no)
            options = item["options"].get(no, {})
            fp = _fingerprint(stem, options)
            hit = None
            why = ""
            # 1) 选项集合完全一致 → 最强证据
            for q in db_pool:
                if q.id in used:
                    continue
                if _fingerprint(q.stem or "", db_options(q)) == fp:
                    hit, why = q, "opts"
                    break
            if hit is None:
                # 2) 题干相似度（取最优）
                best, best_r = None, 0.0
                for q in db_pool:
                    if q.id in used:
                        continue
                    r = difflib.SequenceMatcher(
                        None, _norm(stem), _norm(q.stem or "")
                    ).ratio()
                    if r > best_r:
                        best, best_r = q, r
                if best_r >= 0.55:
                    hit, why = best, f"stem{best_r:.2f}"
            if hit is not None:
                used.add(hit.id)
            rows.append(
                {
                    "pdf_no": no,
                    "stem": stem,
                    "options": options,
                    "db": hit,
                    "why": why,
                }
            )
    leftover = [q for q in db_pool if q.id not in used]
    return rows, leftover


# ---------------------------------------------------------------- 主流程


def audit(args) -> int:
    text = Path(args.pdf).read_text(encoding="utf-8")
    exam, analysis = split_exam_and_analysis(text)
    items = parse_pdf_questions(exam)
    answers = parse_answer_key(analysis)
    db_qs = load_db(args.term, args.code)
    rows, leftover = match(items, db_qs)

    print(f"PDF 解析出 {len(rows)} 题；DB 该场 {len(db_qs)} 题")
    print(f"\n{'PDF':>4} {'DB号':>5} {'DB id':>7} {'依据':<10} {'PDF答案':>7} {'DB答案':>7}  题干")
    print("-" * 120)
    problems = 0
    for r in rows:
        no = r["pdf_no"]
        q = r["db"]
        pa = answers.get(no)
        if q is None:
            print(f"{no:>4} {'—':>5} {'—':>7} {'缺':<10} {str(pa or '—'):>7} {'—':>7}  {r['stem'][:52]}")
            problems += 1
            continue
        db_ans = (q.answer or "").strip()[:1].upper()
        db_no = q.number
        notes = []
        if db_no != no:
            notes.append("题号错位")
        if pa and db_ans and pa != db_ans:
            notes.append("答案不一致")
        mark = ",".join(notes)
        if mark:
            problems += 1
        print(
            f"{no:>4} {db_no:>5} {q.id:>7} {r['why']:<10} {str(pa or '—'):>7} {db_ans:>7}  "
            f"{r['stem'][:40]}{('  ← ' + mark) if mark else ''}"
        )
    print(f"\n--- DB 里 PDF 没有的题（= 上游重构题 / 别场题，应删）{len(leftover)} 道：")
    for q in leftover:
        print(f"   id={q.id} num={q.number} ans={q.answer!r} gid={q.group_id} {(q.stem or '')[:56]!r}")
    print(f"\n需处理 {problems} 处")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--code", default="architect")
    ap.add_argument("--term", default="2024年上半年")
    ap.add_argument("--apply", action="store_true", help="真正落库（默认只审计）")
    args = ap.parse_args()
    if args.apply:
        print("（--apply 尚未实现：先看审计结果）")
        return
    sys.exit(audit(args))


if __name__ == "__main__":
    main()
