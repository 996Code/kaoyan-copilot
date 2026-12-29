"""会计职称真题回忆版 PDF 解析：data/raw/chuji_pdf_zhile/*.pdf → 题目记录。

PDF 版式（之了课堂「考生回忆版」模板，20 份初级真题）：
  页眉/页脚（必须先清，否则会插进题干中间）：
    零基础学会计 上之了课堂
    第 N 页 共 M 页
  标题行：
    2025 年初级会计考试真题【考生回忆版】
    《初级会计实务》5 月 17 日下午场
  题干：
    1.【单选题】下列各项中，属于企业非流动负债的是（ ）。
    A.短期借款
    B.应付账款
    C.预计负债
    D.应付票据
    【答案】C
    【解析】企业非流动负债包括长期借款……

坑：
  - 题号分隔符有 `1.` 与 `1、` 两种变体。
  - PDF 抽取会在正文中间插入页眉页脚（不只在首尾）→ 必须全文删除。
  - 选项可能跨行折行：选项行之后的非新行文本属于上一个选项。
  - 判断题答案是 √ / ×（不是字母）。
  - 中文字与数字之间会被插入空格（"2025 年"），比对/去重前要压掉。
"""

from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path

# ---------- 版式常量 ----------

# 页眉页脚：全文任意位置出现都要删
HEADER_RE = re.compile(r"^零基础学会计\s*上之了课堂\s*$")
FOOTER_RE = re.compile(r"^第\s*\d+\s*页\s*共\s*\d+\s*页\s*$")
# 标题行（信息用，解析时删）
TITLE_RE = re.compile(r"^【?考生回忆版】?$")
PAPER_TITLE_RE = re.compile(r"^\d{4}\s*年.*真题.*$")
SUBJECT_TITLE_RE = re.compile(r"^《.+?》.*$")

# 题号 + 题型：1.【单选题】 / 12、【判断题】
Q_START_RE = re.compile(r"^\s*(\d{1,3})\s*[.、．]\s*[【\[]\s*(单选题|多选题|判断题|不定项选择题|不定项)\s*[】\]]\s*")
# 无题号的题（3 处）
Q_START_NONUM_RE = re.compile(r"^\s*[【\[]\s*(单选题|多选题|判断题|不定项选择题|不定项)\s*[】\]]\s*")
# 选项行：A. / B、 / C．
OPT_RE = re.compile(r"^\s*([A-E])\s*[.、．]\s*(.*)$")
ANSWER_RE = re.compile(r"^\s*[【\[]\s*答案\s*[】\]]\s*(.*)$")
ANALYSIS_RE = re.compile(r"^\s*[【\[]\s*解析\s*[】\]]\s*(.*)$")

QTYPE_MAP = {
    "单选题": "single_choice",
    "多选题": "multi_choice",
    "判断题": "judge",
    "不定项选择题": "uncertain",
    "不定项": "uncertain",
}

# 判断题答案符号
JUDGE_TRUE = {"√", "对", "正确", "T", "V"}
JUDGE_FALSE = {"×", "错", "错误", "F", "X"}


def clean_lines(text: str) -> list[str]:
    """按行清洗：删页眉页脚标题、压掉中英文之间的多余空格、合并空行。"""
    out: list[str] = []
    for raw in (text or "").split("\n"):
        line = raw.replace("　", " ").replace("\xa0", " ").rstrip()
        if not line.strip():
            out.append("")
            continue
        if HEADER_RE.match(line.strip()) or FOOTER_RE.match(line.strip()):
            continue
        s = line.strip()
        # 标题行不参与题目解析
        if PAPER_TITLE_RE.match(s) or SUBJECT_TITLE_RE.match(s) or TITLE_RE.match(s):
            continue
        # PDF 抽取常在中文与数字/字母之间塞空格（"5 月 17 日"），压成紧凑形式
        s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[0-9A-Za-z])", "", s)
        s = re.sub(r"(?<=[0-9A-Za-z])\s+(?=[\u4e00-\u9fff])", "", s)
        s = re.sub(r"[ \t]{2,}", " ", s)
        out.append(s)
    return out


def _is_q_start(line: str) -> tuple[int | None, str | None]:
    m = Q_START_RE.match(line)
    if m:
        return int(m.group(1)), QTYPE_MAP.get(m.group(2))
    m = Q_START_NONUM_RE.match(line)
    if m:
        return None, QTYPE_MAP.get(m.group(1))
    return None, None


def parse_pdf_text(text: str) -> list[dict]:
    """把一份 PDF 的全文解析成题目记录列表。"""
    lines = clean_lines(text)
    blocks: list[dict] = []
    cur: dict | None = None

    def flush():
        nonlocal cur
        if cur is not None:
            rec = _finalize(cur)
            if rec:
                blocks.append(rec)
        cur = None

    for line in lines:
        if not line.strip():
            continue
        num, qtype = _is_q_start(line)
        if qtype:
            flush()
            cur = {
                "number": num,
                "qtype": qtype,
                "stem": [],
                "options": [],
                "answer": None,
                "analysis": [],
                "phase": "stem",
            }
            rest = Q_START_RE.sub("", line, count=1)
            if Q_START_RE.match(line):
                pass
            else:
                rest = Q_START_NONUM_RE.sub("", line, count=1)
            if rest.strip():
                cur["stem"].append(rest.strip())
            continue
        if cur is None:
            continue
        # 答案 / 解析
        m = ANSWER_RE.match(line)
        if m:
            body = m.group(1).strip()
            if re.fullmatch(r"[A-Ea-e]{1,5}", body) or body.replace(" ", "") in JUDGE_TRUE | JUDGE_FALSE:
                cur["answer"] = body
            else:
                # 有些卷把解析正文塞在【答案】后面（版式错乱）→ 归到解析
                cur["analysis"].append(body)
            cur["phase"] = "analysis"
            continue
        m = ANALYSIS_RE.match(line)
        if m:
            rest = m.group(1).strip()
            # 少数卷的版式是「【解析】B / 【答案】(1) …」——答案字母被塞在解析槽，
            # 真正的解析正文在【答案】后面。这种卷若不特判，答案会整题丢失。
            if cur["answer"] is None and re.fullmatch(r"[A-Ea-e]", rest):
                cur["answer"] = rest
            elif rest:
                cur["analysis"].append(rest)
            cur["phase"] = "analysis"
            continue
        # 选项行
        m = OPT_RE.match(line)
        if m and cur["phase"] in ("stem", "options"):
            cur["options"].append([m.group(1), m.group(2).strip()])
            cur["phase"] = "options"
            continue
        # 续行：按当前阶段归位
        if cur["phase"] == "stem":
            cur["stem"].append(line.strip())
        elif cur["phase"] == "options":
            if cur["options"]:
                cur["options"][-1][1] = (cur["options"][-1][1] + line.strip()).strip()
            else:
                cur["stem"].append(line.strip())
        else:
            cur["analysis"].append(line.strip())
    flush()
    return blocks


def _finalize(c: dict) -> dict | None:
    stem = " ".join(c["stem"]).strip()
    stem = re.sub(r"\s+", " ", stem)
    # 题干末尾的括号占位（ ）保留，是判断题/单选的作答标记
    if not stem:
        return None
    options = [{"key": k, "text": t} for k, t in c["options"]]
    analysis = " ".join(c["analysis"]).strip()
    answer = (c["answer"] or "").strip()
    qtype = c["qtype"]
    if qtype == "judge":
        # 判断题答案可能是 √/×，也可能是 A/B
        norm = answer.replace(" ", "")
        if norm in JUDGE_TRUE:
            answer = "对"
        elif norm in JUDGE_FALSE:
            answer = "错"
        options = [{"key": "A", "text": "对"}, {"key": "B", "text": "错"}]
    else:
        answer = re.sub(r"[^A-Ea-e]", "", answer).upper()
    return {
        "number": c["number"],
        "qtype": qtype,
        "stem": stem,
        "options": options,
        "answer": answer,
        "analysis": analysis,
    }


def normalize_for_fp(s: str) -> str:
    """题干/选项指纹前的归一：去标签、去空白、去标点。"""
    s = re.sub(r"<[^>]+>", "", s or "")
    s = html.unescape(s)
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[，。、；：？！“”‘’（）()《》【】…—\-·,.;:?!\"']+", "", s)
    return s


def fingerprint(stem: str, options: list | None = None) -> str:
    """题干指纹（带选项一起算，避免同题干不同选项被当成同一题）。"""
    s = normalize_for_fp(stem)
    for o in options or []:
        s += normalize_for_fp(o.get("text") or "")
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:12]


# ---------- 文件级信息 ----------

SUBJECT_HINTS = [
    ("初级会计实务", "chuji_sw"),
    ("经济法基础", "chuji_fagui"),
    ("初级会计经济法基础", "chuji_fagui"),
]


def guess_subject(name: str) -> str | None:
    for hint, code in SUBJECT_HINTS:
        if hint in name:
            return code
    return None


def guess_year(name: str) -> int | None:
    m = re.search(r"(20\d{2})", name)
    return int(m.group(1)) if m else None


def guess_batch(name: str) -> str:
    """批次名：'5月17日下午场' 之类（从文件名里抽，去掉年份与科目名）。"""
    s = re.sub(r"20\d{2}年?", "", name)
    s = re.sub(r"《[^》]*》", "", s)
    s = re.sub(r"初级会计实务|经济法基础", "", s)
    s = re.sub(r"考试真题.*$", "", s)
    s = re.sub(r"真题.*$", "", s)
    s = re.sub(r"考生回忆版|及答案考生回忆版", "", s)
    s = s.strip(" -—·、")
    return s or "未知批次"
