"""解析权威 PDF（环球网校第三方卷）→ 结构化题目数据。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
架构师 2024 上半年这一场，DB 里的题是**两个上游按「同一题号」合并**的结果：

  * awesome-ruankao：#63-67 与 #68-75 是**上游自己重构的题**（它在「数据来源表」里
    写着「第63-67题 …知识点重构」「第68-75题 …历年英语题型模式重构」），
    #68-75 那两段英文（software engineering / software architecture）**根本不是
    这一场真题**；
  * hongge：#66 起是**另一套题号**（#66 TBAC / #67 灾难恢复 / #68 乳制品 /
    #69-70 作业A~H / #71-75 data dictionary）。

合并键是 `(term, questionNo)` → **同号覆盖** → 两边同号互相顶掉。

**权威依据**：环球网校第三方试卷 PDF（`oss-hqwx-video.hqwx.com`），它带
「选择题解析」与**参考答案**。

PDF 本身有排版错位（重要）
--------------------------
第 49~75 题一带，PDF 的**选项标签**整体错位一格：

    ●良好的架构设计不具有的作用是（50）。
    (50) A.降低理解成本            B.提高代码的可重用性
    (51) C.使系统设计更符合需求        D.提高系统的可靠性   ← 这行其实也是 50 的 C/D

    ●以下关于事件、事件驱动的叙述中，错误的是（51）。
    (52) A.事件是可以由窗体或控件识别的操作 ...            ← 这行其实才是 51 的 A-D

所以**不能信选项行的标签**，只能信：
  1. **整卷顺序**（1..75 严格递增，每题恰好 4 个选项）；
  2. **题干里的空位标记**（第 i 个标记 ↔ 块内第 i 道题）；
  3. 「选择题解析」里的**参考答案**（那份是按真题号写的，可信）。

本模块采用的规则：
  * 题目顺序 = 块顺序，块内按「每 4 个选项字母 = 1 道题」切分；
  * 题号 = 顺序累计（1,2,3…），**不读选项标签**；
  * 题干里的第 i 个空位标记 ↔ 块内第 i 道题（这解决了英文长阅读里
    「空位编号 (1)..(5)」与「题号 71..75」不一致的问题）。

用法：
    pdftotext -layout <试卷>.pdf <试卷>.txt
    .venv/bin/python -I scripts/arch_pdf.py <试卷>.txt
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

# ---------------------------------------------------------------- 常量

_BULLET = "●"
_PAGE_NOISE = re.compile(
    r"^\s*(系统架构设计师\s+\d+\s+关注公众号，了解更多考试资讯"
    r"|学员专用\s*请勿外泄"
    r"|\d+\s*$)"
)
# 题干里的空位标记：全角/半角括号 + 数字
_BLANK = re.compile(r"[（(]\s*(\d{1,2})\s*[）)]")
# 选项字母 + 内容：字母前不能是字母/数字（PDF 里「B.操作不兼容C.返回值不匹配」这种
# 选项之间没有空格的情况也存在 —— 上一版漏了它，导致每题少一个选项、题号整体错位）
_OPT = re.compile(r"(?<![A-Za-z0-9])([A-D])\s*[.．、]\s*(.+?)(?=(?<![A-Za-z0-9])[A-D]\s*[.．、]|$)")
# 行首「(1) A.xxx」这种带标签的选项行（标签本身可能错位，只用于切选项区）
_OPT_LINE = re.compile(r"^\s*[（(]\s*\d{1,2}\s*[）)]\s*[A-D]\s*[.．、]")

_ANALYSIS_HEAD = re.compile(r"^\s*((?:[（(]\s*\d{1,2}\s*[）)]\s*)+)\s*试题分析")


def _norm(text: str) -> str:
    """归一化：NFKC + 全角括号转半角 + 去空白。用于比较，不用于展示。"""
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("（", "(").replace("）", ")")
    t = re.sub(r"\s+", "", t)
    return t


def clean_lines(text: str) -> list[str]:
    """去掉页眉页脚/水印行。"""
    out = []
    for ln in text.split("\n"):
        if _PAGE_NOISE.match(ln):
            continue
        out.append(ln.rstrip())
    return out


# ---------------------------------------------------------------- 试卷正文

def split_exam_and_analysis(text: str) -> tuple[str, str]:
    """PDF 里有两段：试卷正文 与 「选择题解析」。"""
    m = re.search(r"选择题解析", text)
    if not m:
        return text, ""
    return text[: m.start()], text[m.start():]


def _blocks(exam_text: str) -> list[list[str]]:
    """按 ● 切成题块（共享材料的 N 道题在**同一个块**里）。"""
    lines = clean_lines(exam_text)
    blocks: list[list[str]] = []
    cur: list[str] = []
    for ln in lines:
        if _BULLET in ln:
            if cur:
                blocks.append(cur)
            head, _, rest = ln.partition(_BULLET)
            cur = [rest]
            if head.strip():
                cur.append(head)
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    return [b for b in blocks if any(x.strip() for x in b)]


def _split_stem_options(block: list[str]) -> tuple[str, str]:
    """块 → (题干, 选项区)。选项区 = 从第一行「带标签的选项行」或第一个选项字母起。"""
    stem_lines: list[str] = []
    opt_lines: list[str] = []
    in_opts = False
    for ln in block:
        if not ln.strip():
            continue
        if in_opts:
            opt_lines.append(ln)
            continue
        if _OPT_LINE.match(ln) or _OPT.search(ln):
            in_opts = True
            opt_lines.append(ln)
            continue
        stem_lines.append(ln)
    return "\n".join(stem_lines).strip(), "\n".join(opt_lines)


def _parse_options(opt_area: str) -> list[tuple[str, str]]:
    """选项区 → [(字母, 内容)]（按出现顺序）。

    PDF 里选项标签会错位，所以**不校验字母顺序**，只按出现顺序取，
    顺序校验交给上层（每 4 个一组，且必须是 A/B/C/D）。
    """
    out: list[tuple[str, str]] = []
    for ln in opt_area.split("\n"):
        s = ln.strip()
        if not s:
            continue
        # 去掉行首的「(1) 」标签
        s = re.sub(r"^\s*[（(]\s*\d{1,2}\s*[）)]\s*", "", s)
        found = list(_OPT.finditer(s))
        if found:
            for f in found:
                txt = f.group(2).strip()
                if txt:
                    out.append((f.group(1), txt))
        elif out:
            # 续行：接到上一个选项后面
            k, v = out[-1]
            out[-1] = (k, (v + " " + s).strip())
    return out


def parse_questions(exam_text: str) -> list[dict]:
    """试卷正文 → [{'no','stem','blanks','options','shared_nos'}]（按顺序编号）。"""
    blocks = _blocks(exam_text)
    out: list[dict] = []
    no = 0
    for blk in blocks:
        stem, opt_area = _split_stem_options(blk)
        opts = _parse_options(opt_area)
        if not opts:
            continue
        nq = max(1, len(opts) // 4)
        # 题干里的空位标记（按出现顺序，去重）
        marks: list[int] = []
        for m in _BLANK.finditer(stem):
            v = int(m.group(1))
            if v not in marks:
                marks.append(v)
        group_nos = list(range(no + 1, no + 1 + nq))
        for i in range(nq):
            no += 1
            group = opts[i * 4: (i + 1) * 4]
            out.append(
                {
                    "no": no,
                    "stem": stem,
                    "blanks": marks,
                    "blank_index": i,          # 本题对应题干第几个空位标记
                    "options": {k: v for k, v in group},
                    "shared_nos": group_nos,
                }
            )
    return out


# ---------------------------------------------------------------- 答案与解析

def parse_analysis(analysis_text: str) -> tuple[dict[int, str], dict[int, str]]:
    """「选择题解析」→ ({题号: 答案}, {题号: 解析正文})。"""
    lines = analysis_text.split("\n")
    heads: list[tuple[int, list[int]]] = []
    for i, ln in enumerate(lines):
        m = _ANALYSIS_HEAD.match(ln)
        if m:
            heads.append((i, [int(x) for x in _BLANK.findall(m.group(1))]))
    answers: dict[int, str] = {}
    bodies: dict[int, str] = {}
    for idx, (i, nums) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        body = "\n".join(lines[i:end])
        m = re.search(r"参考答案[：:]\s*(.+)", body)
        if m:
            seg = m.group(1)
            explicit = re.findall(r"[（(]\s*(\d{1,2})\s*[）)]\s*([A-D])", seg)
            if explicit:
                for n, a in explicit:
                    answers[int(n)] = a
            else:
                letters = re.findall(r"([A-D])", seg)
                for n, a in zip(nums, letters):
                    answers[n] = a
        txt = re.sub(r"^\s*(?:[（(]\s*\d{1,2}\s*[）)]\s*)*试题分析\s*", "", body)
        txt = re.split(r"\n\s*参考答案[：:]", txt)[0]
        txt = re.sub(r"\n{2,}", "\n", txt).strip()
        for n in nums:
            bodies.setdefault(n, txt)
    return answers, bodies


# ---------------------------------------------------------------- 顶层入口

def parse_pdf(path: str | Path) -> dict:
    """→ {'questions': [{no, stem, options, answer, analysis, ...}], 'answers': {...}}"""
    text = Path(path).read_text(encoding="utf-8")
    exam, analysis = split_exam_and_analysis(text)
    answers, bodies = parse_analysis(analysis)
    qs = parse_questions(exam)
    out = []
    for q in qs:
        no = q["no"]
        out.append(
            {
                **q,
                "answer": answers.get(no),
                "analysis": bodies.get(no),
            }
        )
    return {"questions": out, "answers": answers}


if __name__ == "__main__":
    import json
    import sys

    p = sys.argv[1] if len(sys.argv) > 1 else "/tmp/arch2024h1.txt"
    data = parse_pdf(p)
    print(f"解析 {len(data['questions'])} 题，答案 {len(data['answers'])} 条")
    for q in data["questions"]:
        opts = " ".join(f"{k}.{v}" for k, v in sorted(q["options"].items()))
        print(f"[{q['no']:>3}] ans={q['answer']} shared={q['shared_nos']} marks={q['blanks']}")
        print(f"      stem: {' '.join(q['stem'].split())[:100]}")
        print(f"      opts: {opts[:170]}")
