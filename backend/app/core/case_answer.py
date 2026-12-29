"""高项案例「参考答案」清洗（真题卷 + 模拟卷共用一套口径）。

背景（2026-12-18）
------------------
上游（md 原文 / 结构化题库）的参考答案带着五类噪声，直接渲染给学生看很难受：

1. **JSON 残骸** —— 整份答案被包成 JSON：
   - ``{"(1)×\\n(2)√"}``                      （正文塞进一个没有值的 key）
   - ``{"answer": {"(1)": "项目经理"}}``       （表格式填空题）
   - ``{"scoring_key_points": [...]}``         （采分点列表）
   - ``{"reference_answer": "...", "evaluation_criteria": "..."}``
   - ``{"作答提示": "本题属于主观案例分析题…"}``（占位提示，**不是答案**）
2. **小问标签** —— 开头是「问题1（6分）」「问题1.1：」「问题1关键路径为…」。
3. **评分说明** —— 「（答对1条1分，最多6分）」「（每空1分，顺序可变）」。
4. **行内分值注释** —— 「PV=…（1分）」「（题目参考答案为2天，按评分点为2天）」。
5. **检索引用标记** —— 「【turn0search1】」（LLM 检索残留）。

之前真题卷（`build_gaoxiang_case_fixture.py`）和模拟卷
（`build_gaoxiang_mock_case_fixture.py`）各洗各的，口径不一致 ——
同一类噪声在两边的处理还不一样。统一收在这里：两个构建脚本都调它。

用法：
    from app.core.case_answer import clean_reference_answer
    answer = clean_reference_answer(raw, label=sq.label)
"""

from __future__ import annotations

import ast
import json
import re

# ---------------------------------------------------------------- JSON 残骸

# 答案里出现这些 key 时，取它的值当正文
_JSON_KEY_PRIORITY = (
    "answer",
    "reference_answer",
    "scoring_key_points",
    "points",
    "explanation",
)
# 「提示/说明/备注」类 key —— 只有这些 key 时说明整份是占位提示，不是答案
_PLACEHOLDER_KEYS = ("提示", "作答", "说明", "备注", "注意", "要求")


def _flatten(value) -> str:
    """JSON 值 → 可读正文。"""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(x for x in (_flatten(v) for v in value) if x)
    if isinstance(value, dict):
        lines = []
        for k, v in value.items():
            s = _flatten(v)
            if not s:
                continue
            lines.append(s if isinstance(v, str) else f"{k}：{s}")
        return "\n".join(lines)
    return str(value).strip()


# 「key": "value"」—— 宽松 JSON 的键值对
_LOOSE_KV_RE = re.compile(r'"([^"\\]{1,60})"\s*:\s*"((?:[^"\\]|\\.)*)"')


def _loads_lenient(text: str):
    """尽量把一段文本解析成 dict；失败返回 None。

    上游的残骸有三种：
      1. 标准 JSON（``{"answer": {"(1)": "项目经理"}}``）；
      2. 单引号 / 裸换行 → `json.loads` 失败；
      3. 正文当 key（``{"1.合同签订问题：…"}``）→ 也不是合法 JSON。
    第 2 种先用 `ast.literal_eval`（Python 字面量），再用「键值对正则」兜底。
    """
    try:
        return json.loads(text)
    except ValueError:
        pass
    try:
        data = ast.literal_eval(text)
        if isinstance(data, dict):
            return data
    except (ValueError, SyntaxError):
        pass
    if '"' not in text:
        return None
    out: dict[str, str] = {}
    for m in _LOOSE_KV_RE.finditer(text):
        key = m.group(1)
        val = m.group(2)
        try:
            val = json.loads(f'"{val}"')
        except ValueError:
            val = val.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"')
        out.setdefault(key, val)
    return out or None


def extract_json_answer(text: str) -> str:
    """答案被包成 JSON 时，取出真正的正文；不是 JSON 就原样返回。

    上游的 JSON 残骸不都是合法 JSON：
      * ``{"1.合同签订问题：…\\n2.…"}``  —— key 后面没有冒号，还带裸换行；
      * ``{"reference_answer": '…'}``    —— 单引号（Python repr 出来的）。
    所以先试标准解析，再退回「按键取值」的宽松解析。
    """
    t = (text or "").strip()
    if not (t.startswith("{") and t.endswith("}")):
        return t
    inner = t[1:-1].strip()
    data = _loads_lenient(t)
    if data is None:
        # 「{"<正文>"}」：正文当成了 key → 去掉外壳与首尾引号
        body = inner
        if len(body) >= 2 and body[0] == body[-1] and body[0] in "\"'":
            body = body[1:-1]
        return body.replace("\\n", "\n").strip()
    if not isinstance(data, dict):
        return _flatten(data)
    # 选择题：选项 + 解析一起给（只给选项学生看不出为什么）
    if "selected_options" in data:
        opts = "、".join(str(x) for x in (data.get("selected_options") or []))
        ana = str(data.get("analysis") or "").strip()
        out = f"正确选项：{opts}" if opts else ""
        if ana:
            out = (out + "\n" + ana) if out else ana
        return out.strip()
    for key in _JSON_KEY_PRIORITY:
        if key in data:
            out = _flatten(data[key])
            if out:
                return out
    keys = list(data)
    if keys and all(
        any(hint in key for hint in _PLACEHOLDER_KEYS) for key in keys
    ):
        return ""  # 「作答提示」这类占位 —— 不是答案
    parts = []
    for k, v in data.items():
        s = _flatten(v)
        if s:
            parts.append(s if isinstance(v, str) else f"{k}：{s}")
    return "\n".join(parts)


# ---------------------------------------------------------------- 标签 / 分值

# 小问标签 + 可选分值：「问题1（6分）」「问题1.1：」「问题1关键路径为…」
# 序号**只吃一位**：真题答案里「问题17月份最低」= 「问题1」+「7月份最低」，
# 贪心吃两位会把「7月」吃掉。
_ANS_LABEL_RE = re.compile(
    r"^\s*(?:【\s*(?:问题|部题)\s*[:：]?\s*[0-9](?:\.[0-9]{1,2})?\s*】\s*"
    r"|(?:问题|部题)\s*[0-9](?:\.[0-9]{1,2})?\s*)"
    r"(?:[（(][^（）()]{0,40}[)）])?\s*[:：]?\s*"
)
# 评分说明 / 行内分值注释：括号里有数字且带「分」
_SCORE_NOTE_RE = re.compile(
    r"[（(](?=[^（）()]{0,60})[^（）()]{0,40}?\d+(?:\.\d+)?\s*分[^（）()]{0,24}[)）]"
)
# 「不少于80分」这类**是答案内容**的括号，不能当分值注释删掉
_SCORE_KEEP_HINTS = ("不少于", "至少", "不超过", "超过", "不低于", "高于", "低于", "以上")
# 评分备注块：【备注：每空1分，顺序可变…】
_NOTE_BLOCK_RE = re.compile(r"[【\[][^】\]]{0,200}(?:备注|评分说明|分值说明)[^】\]]{0,200}[】\]]")
# 检索引用残留：【turn0search1】
_CITE_RE = re.compile(r"[【\[]turn\d+search\d+[】\]]")
# 尾部的「解析」/「答案：」等空头
_TRAILING_JUNK_RE = re.compile(r"(?:\n|^)\s*(?:解析|答案|参考答案)\s*[:：]?\s*$")


def strip_answer_labels(text: str) -> str:
    """去掉答案开头的小问标签与分值：「问题1（6分）」「问题1.1：」。"""
    t = (text or "").strip()
    if not t:
        return t
    t = _ANS_LABEL_RE.sub("", t, count=1)
    # 「1. 一、 质量管理方面…」→ 去掉重复的编号头
    t = re.sub(r"^\s*\d{1,2}[.．、]\s*(?=[一二三四五六七八九十]、)", "", t, count=1)
    return t.strip()


# 开头的「参考答案要点/参考答案/作答要点/解析/答」
_ANS_HEAD_RE = re.compile(
    r"^\s*(?:参考答案要点|参考答案|作答要点|解析|答)\s*[:：]?\s*"
)
# 正文里黏着的「参考答案：」（含「（1）参考答案活动1：…」这种）
_ANS_INNER_REF_RE = re.compile(
    r"(?m)(^|[（(]\s*[0-9]{1,2}\s*[)）]\s*)参考答案要点\s*[:：]?\s*"
)
_ANS_INNER_REF2_RE = re.compile(
    r"(?m)(^|[（(]\s*[0-9]{1,2}\s*[)）]\s*)参考答案\s*[:：]?\s*"
)


def strip_score_notes(text: str) -> str:
    """去掉评分说明与行内分值注释；保留「不少于80分」这种答案内容。"""
    t = text or ""
    out = []
    last = 0
    for m in _SCORE_NOTE_RE.finditer(t):
        inner = m.group(0)[1:-1]
        if any(h in inner for h in _SCORE_KEEP_HINTS):
            continue
        out.append(t[last : m.start()])
        last = m.end()
    out.append(t[last:])
    return "".join(out)


def strip_note_blocks(text: str) -> str:
    """去掉【备注：…】这类评分备注块。"""
    t = _NOTE_BLOCK_RE.sub("", text or "")
    return _CITE_RE.sub("", t).strip()


# ---------------------------------------------------------------- 落单的加粗符

# 上游 md 的答案写成「**【问题1】** 正文」「**问题1 - 采购管理不足**：」——
# 切小问标签时把**加粗符切掉了一半**，正文里就剩下落单的「**」：
#   * 「采购管理不足**：\n- …」（开头那个被标签吃掉了，只剩结尾的）
#   * 「**\n\n答案正文」（结尾那个被切走了，只剩开头的）
# 渲染出来是莫名其妙的星号（实测 22 条），必须清掉。
_BOLD_RE = re.compile(r"\*\*+")


def strip_bold_residue(text: str) -> str:
    """去掉落单的 markdown 加粗标记（`**`）。

    规则：**同一行**里 `**` 出现偶数次 = 成对的行内加粗（正常排版，保留）；
    出现奇数次 = 有一个是落单的（上游切标签时切掉一半的那个）→ 全部去掉。

    - 「采购管理不足**：…」          → 「采购管理不足：…」
    - 「**\\n\\n答案正文」            → 「答案正文」
    - 「1. **关键链法（CCM）**：…」  → 原样保留（成对加粗，学生看到的��重点）
    """
    out: list[str] = []
    for line in (text or "").split("\n"):
        if line.count("**") % 2 == 1:
            line = _BOLD_RE.sub("", line)
        out.append(line)
    return "\n".join(out)


def clean_reference_answer(text: str, label: str | None = None) -> str:
    """参考答案总清洗（顺序要紧：先剥 JSON，再去标签，最后去分值/备注）。"""
    t = extract_json_answer(text or "")
    t = strip_answer_labels(t)
    t = _ANS_HEAD_RE.sub("", t, count=1)
    t = _ANS_INNER_REF_RE.sub(r"\1", t)
    t = _ANS_INNER_REF2_RE.sub(r"\1", t)
    t = strip_note_blocks(t)
    t = strip_score_notes(t)
    t = strip_bold_residue(t)
    t = _TRAILING_JUNK_RE.sub("", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- 复读题面


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def drop_restated_question(answer: str, question: str) -> str:
    """答案开头把题面整句复读了一遍 → 去掉那一句（重复看着像卡壳）。"""
    a = answer or ""
    q = question or ""
    nq = _norm(q)
    if len(nq) < 8:
        return a
    if not _norm(a).startswith(nq):
        return a
    # 按原文逐字符定位（归一化后长度对不上）→ 退化成「切掉前 nq 长度个非空白字符」
    idx = 0
    seen = 0
    for i, ch in enumerate(a):
        if ch.strip():
            seen += 1
            if seen == len(nq):
                idx = i + 1
                break
    if not idx:
        return a
    rest = a[idx:].lstrip(" \t\r\n：:，,。.；;")
    return rest.strip() or a.strip()


# ---------------------------------------------------------------- 通用套话答案

# 「（具体答案需根据原题网络图和数据表计算，此处为解题思路）」
# 这类不是**这一小问**的参考答案 —— 上游只给了一段解题思路，
# 整道大题的每个小问都挂着同一份 → 报告页的 AI 批改给每小问都是同一句评语，
# 学生看着像「这题没有针对我的答案」。
# 所以出库时把它当**没有答案**（留空），由 LLM 按小问逐条补采分点。
_GENERIC_ANSWER_RE = re.compile(
    r"具体答案需根据|此处为解题思路|具体数值需根据原题|"
    r"需结合原题|根据原题(?:表格|图表|网络图)|此处仅给出解题思路"
)


def is_generic_answer(text: str) -> bool:
    """这份「参考答案」是不是一段通用套话（不是某一小问的答案）。"""
    return bool(_GENERIC_ANSWER_RE.search(text or ""))
