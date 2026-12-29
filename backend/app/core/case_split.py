"""案例大题（主观题）的解析与归并口径 —— 全站唯一。

背景（2026-12-16）：
  软考高项案例分析的原始数据（awesome-ruankao md + IHKYoung 结构化题库 +
  希赛回忆版）把「一道大题」拆成好几种形态，混在同一个题库里：

    A. **md 回忆版（答案内嵌）**：一条记录里依次是
       「背景 → 【问题1】（12 分）… → 参考答案 → … → 【问题2】… → 参考答案 …」
       答案就内嵌在题干里 —— 直接展示给学生等于泄题；
    B. **md 回忆版（答案成块）**：「背景 → 小问1…小问N → 参考答案 → 分条答案」；
    C. **结构化题库**：description = 背景，prompt = 一个问题，答案另给；
    D. **结构化题库碎片**：背景和问题拼在一段里（背景在前），答案另给；
    E. **结构化题库碎片（问题在前）**：「问题1（6 分）<问题>试题一（25 分）<背景>」。

  导入器原来把每条记录原样落库 → 同一个问题要答两遍、候选单元数被撑爆
  （2023 上半年一张卷 12 个候选，其实只有 3 道大题）、题干里混着参考答案。

模型（本模块）：
  * **大题（group）** = 一道案例题：有背景（background），有若干**小问**。
  * **小问（subquestion）** = 一条 Question，带分值（题面「（12 分）」）与参考答案。
  * 归并口径：
      1. 有背景的记录 → 按背景指纹聚成大题；
      2. 没背景的碎片 → 若是某大题背景的续文 → 并进那道大题；
      3. 小问重复 → 只保留一份（答案更全的胜出）。

对外只暴露纯函数，方便离线核对与单测。
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 标记定义

# 小问标记：
#   【问题1】（12 分）  【部题3】（3分）  问题1（12 分）  问题1：  问题：1.1
#   【问题：1.1】  问题：1.1
# 注意：「问题1」裸标不算 —— 答案块里的「问题1 - 采购管理不足」不是新小问。
SUBQ_MARK_RE = re.compile(
    r"(?:"
    r"【\s*(?:问题|部题)\s*[:：]?\s*\d+(?:\.\d+)*\s*】\s*(?:[（(]\s*(?P<s1>\d+(?:\.\d+)?)\s*分\s*[）)])?"
    r"|"
    r"(?:问题|部题)\s*\d+(?:\.\d+)*\s*"
    r"(?:"
    r"[（(]\s*(?P<s2>\d+(?:\.\d+)?)\s*分\s*[）)]"
    r"|[:：]"
    r")"
    r"|"
    # 「问题：1.1」「问题：1.1】」—— 冒号写法。序号必须一起吃掉，
    # 否则切出来的小问正文会以「1.1】」开头（2008-2015 期次全部命中）。
    r"(?:问题|部题)\s*[:：]\s*\d+(?:\.\d+)*\s*[】\]]?\s*[:：]?\s*"
    r")"
)
# 答案标记：「参考答案：」「参考答案要点：」「**参考答案**」
ANSWER_MARK_RE = re.compile(r"(?:\*\*)?(?:参考答案要点|参考答案)(?:\*\*)?\s*[:：]?\s*")
# 大题标记：「试题一（25 分）」—— 之后的正文是案例背景
CASE_MARK_RE = re.compile(
    r"试题\s*[一二三四五六七八九十\d]{1,3}\s*[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]"
)
# 答案块里宽松的小问分条标记：「问题1 - …」「【问题2】…」
_LOOSE_LABEL_RE = re.compile(
    r"(?:【\s*(?:问题|部题)\s*\d+(?:\.\d+)*\s*】|(?:问题|部题)\s*\d+(?:\.\d+)*)"
    r"\s*(?:[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]|[:：])?\s*(?:[-—]\s*)?"
)
# 模板套话（各来源写法不一，先去掉再比对）
BOILERPLATE_RE = re.compile(
    r"阅读下列说明[^。\n]*[。\n]|回答问题\s*\d*\s*至\s*问题\s*\d*|将解答填入[^。\n]*[。\n]|"
    r"【\s*说\s*明\s*】|题目描述|题目背景|主要问题|参考答案要点|^\s*问题\s*$",
    re.M,
)
# markdown 标题行（md 原文里的「### 题目背景」「#### 参考答案」）
_MD_HEADING_RE = re.compile(r"^\s*#{1,6}\s*", re.M)
# 背景引导词
_LEAD_TOKENS = (
    "题目描述", "题目背景", "案例背景", "案例描述", "背景中的", "背景", "说明", "【说明】", "请阅读",
)
# 全角标点 → 半角（比对时忽略标点差异）
_PUNCT_MAP = {
    "（": "(", "）": ")", "，": ",", "。": ".", "：": ":", "；": ";",
    "？": "?", "！": "!", "、": ",", "“": '"', "”": '"', "‘": "'", "’": "'",
    "【": "[", "】": "]", "《": "<", "》": ">", "～": "~", "－": "-", "—": "-",
}
_PUNCT_RE = re.compile("|".join(re.escape(k) for k in _PUNCT_MAP))
_CJK_RE = re.compile(r"[一-鿿]")
_SCORE_RE = re.compile(r"[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[）)]")

# 「第1题」「第 2 题」—— 机考回忆版里的小问编号写法
ORDINAL_MARK_RE = re.compile(r"第\s*(\d{1,2})\s*题")
# 答案块里的「问题N」
_ANS_QNUM_RE = re.compile(r"(?:问题|部题)\s*(\d{1,2})")
# 答案块里的行首分条：「N.」「N、」「N．」
_ANS_ENUM_CN_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})[ \t]*、")
_ANS_ENUM_DOT_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})[ \t]*[.．]")
# 题面里成列的编号清单（「1. … 2. … 3. …」）
_ENUM_ITEM_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})[ \t]*[.．、][ \t]*")
# 占位/无实质内容的源数据（不能给学生看）
_PLACEHOLDER_RE = re.compile(
    r"待补充|待完善|待整理|TODO|请在答题卡上作答|作答提示|无法作答|主要考点|"
    r"略，需根据原题图表|题干缺失|完整题干和答案|题目不完整"
)

# 背景指纹长度（够区分不同案例，又不会被小问正文带偏）
BG_FINGERPRINT_LEN = 40
# 背景至少要有这么多汉字才算「有背景」
MIN_BG_CJK = 20
# 小问正文至少这么长才算一条有效小问（太短的多半是解析碎片）
MIN_SUB_CJK = 8


@dataclass
class SubQuestion:
    label: str = ""
    score: float | None = None
    text: str = ""
    answer: str = ""


@dataclass
class CaseGroup:
    """一道案例大题。"""

    key: str = ""          # 背景指纹（或碎片标识）
    title: str = ""        # 「试题一」
    background: str = ""
    sub_questions: list[SubQuestion] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)  # 原始记录 id
    # 大题配图（背景里的表格/网络图）：结构化题库把图表放在 prompt 里，
    # 解析时会剥掉「图片：…」那几行 → 必须单独存起来，否则计算题
    # 「根据项目数据表…」的表就没了 → 整道题不可作答。
    images: list[str] = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        return bg_fingerprint(self.background)


# ---------------------------------------------------------------- 基础工具


def _clean(text: str) -> str:
    text = text or ""
    # markdown 标题行只留文字（去掉 ### / ####）
    text = _MD_HEADING_RE.sub("", text)
    text = BOILERPLATE_RE.sub(" ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _strip_lead(text: str) -> str:
    changed = True
    while changed:
        changed = False
        for token in _LEAD_TOKENS:
            if text.startswith(token):
                text = text[len(token):]
                changed = True
                break
    return text.strip()


def _cjk(text: str) -> str:
    return "".join(_CJK_RE.findall(text or ""))


# 常见的省略主语（题干被切开后丢了主语）
_LEADING_PRONOUNS = ("中的", "中的项目经理", "中的项目", "中的项目组", "中的公司")


def _restore_leading_subject(text: str) -> str:
    """切分后题干丢了主语（「中的项目经理在……」）→ 从答案里找回来。

    只做很保守的补全：答案里出现「<主语>在……」这类完整表述时才补。
    """
    t = (text or "").strip()
    for p in _LEADING_PRONOUNS:
        if t.startswith(p) and len(t) > len(p) + 4:
            return t
    return t


def normalize(text: str) -> str:
    """比对用的归一化：去空白 + 全角标点转半角。"""
    text = _PUNCT_RE.sub(lambda m: _PUNCT_MAP[m.group(0)], text or "")
    return re.sub(r"\s+", "", text)


# 「答题卡填写说明」套话：不是题面的一部分，去掉后才能看出两道题其实是同一道。
#   「请将下面(1)~(4)处的答案填写在对应栏内。」
#   「请在答题纸的对应栏内，正确选项填写"V"，错误填写"X"。」
#   「在候选答案中选择正确选项，将该选项的编号填入括号内。」
_FILL_INSTRUCTION_RE = re.compile(
    r"(?:请将下面[^。]{0,60}处的答案填写在(?:答题纸的|答题区的)?对应栏内[。.]?"
    r"|请在(?:答题纸的|答题区的)?对应栏内[^。]{0,120}[。.]?"
    r"|填写在(?:答题纸的|答题区的)?对应栏内[。.]?"
    r"|在候选答案中选择正确选项[^。]{0,120}[。.]?"
    r"|请把正确答案填入[^。]{0,80}[。.]?"
    r"|请在答题纸上作答[。.]?)"
)


def canonical_question(text: str) -> str:
    """题面的「规范化」指纹：去掉答题卡填写说明套话。

    两个来源描述同一道题时，措辞往往只差这句套话：
      md 版   「项目范围是否完成要以（1）来衡量，包括（2），（3），（4）。」
      题库版 「请将下面(1)~(4)处的答案填写在对应栏内。项目范围是否完成要以(1)来衡量…」
    不去掉套话就判成两道不同的题 → 卷上多一题、且参考答案是从别处猜配来的。

    套话可能只是一整行（「在候选答案中选择正确选项…」后面另起一行才是题面），
    所以清完还要把**行首空白**的残留去掉。
    """
    t = _FILL_INSTRUCTION_RE.sub("", text or "")
    # 套话独占一行时，行首会留下空行 → 去掉行首空白，避免「,将…」这种断头
    t = re.sub(r"^\s+", "", t)
    return normalize(t)


def bg_fingerprint(background: str) -> str:
    """背景指纹（归一化后的前 N 个字符）。"""
    return normalize(background)[:BG_FINGERPRINT_LEN]


_QLABEL_RE = re.compile(
    r"^\s*(?:【\s*(?:问题|部题)\s*[:：]?\s*\d+(?:\.\d+)*\s*】"
    r"|(?:问题|部题)\s*[:：]?\s*\d+(?:\.\d+)*\s*[:：]?)\s*"
)
# 上游把小问序号印在标签外侧时的残渣：「1.1】」「2.3]」——
# 标记被切掉一半后，正文会带着它开头（2009-2015 期次的 md 回忆版）。
_RESIDUAL_NUM_RE = re.compile(r"^\s*\d+(?:\.\d+)*\s*[】\]]\s*")


def _strip_qlabel(text: str) -> str:
    """去掉小问标签（「问题：1.1」「【问题1】」「问题1（6 分)」）。"""
    t = (text or "").strip()
    t = _QLABEL_RE.sub("", t, count=1)
    t = _RESIDUAL_NUM_RE.sub("", t, count=1)
    t = re.sub(r"^[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]\s*", "", t)
    return t.strip()


# 题面里内嵌的判断题答案：「…… → **×** **解析**：……」
_INLINE_ANS_RE = re.compile(r"\s*→\s*\**\s*[√×✓✗]\s*\**")


def _split_inline_answer(text: str) -> tuple[str, str]:
    """题面里直接写了判断结果 → 拆成 (题干, 答案)。"""
    m = _INLINE_ANS_RE.search(text or "")
    if not m:
        return (text or "").strip(), ""
    return text[: m.start()].strip(), text[m.start():].strip()


def _guess_score(text: str) -> float | None:
    m = _SCORE_RE.search(text or "")
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _guess_label(text: str) -> str:
    """从「【问题2】（5分）…」这类文本里取小问名。"""
    head = (text or "").strip()[:24]
    m = re.search(r"[【\[]\s*([^\]】]{1,12})\s*[】\]]", head)
    if m:
        return m.group(1).replace("部题", "问题")
    m = re.match(r"(问题\s*\d+(?:\.\d+)*)", head)
    if m:
        return m.group(1)
    return "问题"


def _mark_label(raw: str) -> str:
    label = re.sub(r"\s+", "", raw)
    label = re.sub(r"[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]$", "", label)
    label = label.strip("【】：: ")
    label = label.strip("-—")
    label = label.replace("部题", "问题")
    # 「问题：1.1」→ 「问题1.1」（冒号是上游写法，不是标签的一部分）
    label = re.sub(r"^问题[:：]", "问题", label)
    return label


def _find_subq_marks(text: str) -> list[tuple[int, int, float | None, str]]:
    """[(start, end, score, label)] —— 小问标记必须在行首或空白之后。"""
    out: list[tuple[int, int, float | None, str]] = []
    for m in SUBQ_MARK_RE.finditer(text):
        start = m.start()
        if start > 0 and text[start - 1] not in "\n\r\t 【（([":
            continue
        raw_score = m.group("s1") or m.group("s2")
        score = None
        if raw_score:
            try:
                score = float(raw_score)
            except ValueError:
                score = None
        out.append((start, m.end(), score, _mark_label(m.group(0))))
    return out


def _find_bare_question_marks(text: str) -> list[tuple[int, int, float | None, str]]:
    """裸「问题N」标记（题干里的「问题1」「问题2」当小问标题用）。

    2018 下半年等期次的源数据把小问写成裸「问题1 / 问题2 / …」，没有
    【】括号、也没有分值，靠这个切。

    歧义处理：「问题11、请简述…」里的第二个 1 是列表项编号（题内小项），
    不是「第 11 小问」—— 本考试最多 5 个小问，遇到两位数且后面跟着
    「、」「.」时按一位数处理。
    """
    out: list[tuple[int, int, float | None, str]] = []
    for m in re.finditer(r"(?:问题|部题)[ \t]*(\d{1,2})", text or ""):
        start = m.start()
        # 前面必须是边界（行首 / 空白 / 句读），不能是词中间
        if start > 0 and text[start - 1] not in "\n\r\t 。；，、）)】]:：？！?!":
            continue
        digits = m.group(1)
        end = m.end(1)
        if len(digits) == 2 and end < len(text) and text[end] in "、.．":
            # 「问题11、…」= 问题1 + 列表项「1、」
            digits = digits[0]
            end = m.start(1) + 1
        out.append((start, end, None, f"问题{int(digits)}"))
    return out


def _find_ordinal_marks(text: str) -> list[tuple[int, int, float | None, str]]:
    """「第1题 … 第2题 …」式小问标记（机考回忆版常见写法）。"""
    out: list[tuple[int, int, float | None, str]] = []
    for m in ORDINAL_MARK_RE.finditer(text):
        start = m.start()
        if start > 0 and text[start - 1] not in "\n\r\t 【（([":
            continue
        num = int(m.group(1))
        out.append((start, m.end(), None, f"问题{num}"))
    return out


def _is_placeholder(text: str) -> bool:
    """文本是不是「待补充 / 请在答题卡上作答」这类占位内容。"""
    return bool(_PLACEHOLDER_RE.search(text or ""))


_MEMOIR_PREFIX_RE = re.compile(
    r"^\s*[【\[]\s*(?:考友回忆版|考生回忆版|考生回忆|回忆版|考友回忆)\s*[】\]]\s*"
)


def strip_memoir_prefix(text: str) -> str:
    """去掉源数据里的「【考友回忆版】」前缀（比对背景前必须先去掉）。"""
    return _MEMOIR_PREFIX_RE.sub("", text or "", count=1).strip()


# ---------------------------------------------------------------- 2026 形态

# 「## 参考答案」独占一行的答案块起点
_ANSWER_SECTION_RE = re.compile(
    r"(?m)^[ \t]*(?:#{1,4}[ \t]*)?(?:\*\*)?参考答案(?:\*\*)?[ \t]*(?:[:：])?[ \t]*$"
)
# 题面里的小问编号：「01（7分）」独占一行
_NUM_LINE_RE = re.compile(
    r"(?m)^[ \t]*(\d{1,2})[ \t]*[（(][ \t]*(\d+(?:\.\d+)?)[ \t]*分[ \t]*[）)][ \t]*$"
)
# 答案块里的编号：「01（12 分）答案正文…」
_NUM_INLINE_RE = re.compile(
    r"(?m)^[ \t]*(\d{1,2})[ \t]*[（(][ \t]*(\d+(?:\.\d+)?)[ \t]*分[ \t]*[）)][ \t]*"
)
# 答案块里的「【问题N】」（可带分值「【问题1】（6分）」）
_ANS_BRACKET_RE = re.compile(
    r"[【\[]\s*(?:问题|部题)\s*(\d{1,2})\s*[】\]]"
    r"(?:\s*[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)])?"
)
# 「案例一：」抬头
_CASE_HEAD_RE = re.compile(r"^\s*案例\s*[一二三四五六七八九十\d]+\s*[:：]?\s*", re.M)
# 抬头里的「（考生回忆版）」
_MEMOIR_HEAD_RE = re.compile(
    r"^\s*[（(【\[]\s*(?:考生回忆版|考友回忆版|考生回忆|回忆版)\s*[）)】\]]\s*", re.M
)
# 抬头里的「问题：」
_ASK_LEAD_RE = re.compile(r"^\s*(?:\*\*)?\s*(?:问题|作答要求)\s*(?:\*\*)?\s*[:：]?\s*$", re.M)


def _strip_case_lead(text: str) -> str:
    """去掉大题抬头（「案例一：」「（考生回忆版）」「问题：」）。"""
    t = _CASE_HEAD_RE.sub("", text or "", count=1)
    t = _MEMOIR_HEAD_RE.sub("", t, count=1)
    t = _ASK_LEAD_RE.sub("", t, count=1)
    return _strip_lead(t)


def _parse_numbered_case_answers(a_part: str) -> dict[str, str]:
    """答案块 → {小问标签: 答案}。

    2026 上半年回忆版的答案块两种写法混用：
      * 「【问题1】 … 」→ 标签 问题1；
      * 「01（12 分）正文…」→ 标签 问题1（题号即编号）。
    """
    out: dict[str, str] = {}
    a_part = a_part or ""
    if not a_part.strip():
        return out
    cuts: list[tuple[int, int, str]] = []
    for m in _ANS_BRACKET_RE.finditer(a_part):
        cuts.append((m.start(), m.end(), f"问题{int(m.group(1))}"))
    for m in _NUM_INLINE_RE.finditer(a_part):
        cuts.append((m.start(), m.end(), f"问题{int(m.group(1))}"))
    cuts.sort()
    # 去重叠（同一位置被两个正则命中）
    filtered: list[tuple[int, int, str]] = []
    last_end = -1
    for start, end, label in cuts:
        if start < last_end:
            continue
        filtered.append((start, end, label))
        last_end = end
    for i, (start, end, label) in enumerate(filtered):
        stop = filtered[i + 1][0] if i + 1 < len(filtered) else len(a_part)
        body = a_part[end:stop].strip(" \t\r\n:：-—")
        body = _trim_batch_tail(body)
        if body:
            out[label] = body
    return out


def parse_case_section(
    text: str, description: str = "", reference_answer: str = ""
) -> tuple[str, list[SubQuestion]]:
    """2026 上半年回忆版形态：背景 + 「01（7分）」编号小问 + 「## 参考答案」块。

    同一个 md 文件里有多道大题（`# 案例1` / `# 案例2` / `# 案例3`），
    每道大题各带一个「## 参考答案」—— 所以按**大题**切，不能整文件一起解析。

    参数顺序与 parse_record 保持一致（description / prompt / reference_answer），
    实际正文走第一个参数。
    """
    raw = text or description or ""
    m = _ANSWER_SECTION_RE.search(raw)
    q_part = raw[: m.start()] if m else raw
    a_part = raw[m.end():] if m else ""

    subs: list[SubQuestion] = []
    background = ""

    num_marks = [
        (mm.start(), mm.end(), float(mm.group(2)), f"问题{int(mm.group(1))}")
        for mm in _NUM_LINE_RE.finditer(q_part)
    ]
    if len(num_marks) >= 2:
        for i, (start, end, score, label) in enumerate(num_marks):
            stop = num_marks[i + 1][0] if i + 1 < len(num_marks) else len(q_part)
            body = q_part[end:stop].strip()
            if len(_cjk(body)) < MIN_SUB_CJK:
                continue
            subs.append(SubQuestion(label=label, score=score, text=body))
        background = q_part[: num_marks[0][0]]
    else:
        marks = _find_subq_marks(q_part)
        if len(marks) >= 2:
            for i, (start, end, score, label) in enumerate(marks):
                stop = marks[i + 1][0] if i + 1 < len(marks) else len(q_part)
                body = q_part[end:stop].strip()
                if len(_cjk(body)) < MIN_SUB_CJK:
                    continue
                subs.append(
                    SubQuestion(label=label or f"问题{len(subs) + 1}", score=score, text=body)
                )
            background = q_part[: marks[0][0]]

    if not subs:
        return "", []

    answers = _parse_numbered_case_answers(a_part)
    for sq in subs:
        hit = answers.get(sq.label)
        if hit and len(hit) > len(sq.answer):
            sq.answer = hit
    return _bg_or_empty(_strip_case_lead(background)), _finalize(subs, "")


def _segment_by_number(text: str, regex) -> dict[int, str]:
    """按一种编号写法（行首「N.」或「N、」）把文本切成 {题号: 段}。

    只有「从 1 开始且逐个递增」的那一段才算顶层分段 —— 嵌套的子项
    （问题1 答案里的 1.2.3.4）会因为编号不接得上被丢弃。
    """
    cands = [(m.start(), m.end(), int(m.group(1))) for m in regex.finditer(text)]
    if not cands:
        return {}
    cands.sort()
    segs: list[tuple[int, int, int]] = []
    expect = 1
    for start, end, num in cands:
        if num == expect:
            segs.append((start, end, num))
            expect = num + 1
    if len(segs) < 2:
        return {}
    out: dict[int, str] = {}
    for i, (start, end, num) in enumerate(segs):
        stop = segs[i + 1][0] if i + 1 < len(segs) else len(text)
        body = text[end:stop].strip()
        if body:
            out[num] = body
    return out


def _split_numbered_answer(text: str, expected: int | None = None) -> dict[int, str]:
    """把「1. … 2. … 3. …」式的答案块拆成 {题号: 答案}。

    2022 下半年等期次的参考答案写成「1.\\n（1）…\\n2.\\n…」。
    同一条答案里可能混着两种编号（「1、」是题号、「1.」是题内小项），
    所以两种写法都试，取与**题目个数**对得上的那一套。

    还有第三种形态：「问题1\\n…\\n问题2\\n…」——答案用**小问标签**分段，
    而正文里又有「1、2、3…」的列表项编号。只按列表编号切会把
    「问题1 答案里的第 1 个列表项」当成「问题1 的答案」，
    还会把小问标签原样留在答案里（报告页看到「问题2\\n…」这种脏答案）。
    所以这里把「问题N」形态也作为候选，与 expected 对得上就用它。
    """
    text = (text or "").strip()
    if not text:
        return {}
    cands = [
        _segment_by_number(text, _ANS_ENUM_DOT_RE),
        _segment_by_number(text, _ANS_ENUM_CN_RE),
        _segment_by_qnum(text),
    ]
    cands = [c for c in cands if c]
    if not cands:
        return {}
    if expected is not None:
        exact = [c for c in cands if len(c) == expected]
        if exact:
            # 「问题N」形态优先：它的键与小问标签一一对应，列表编号形态
            # 可能只是某一条答案内部的列表项。
            for c in exact:
                if _is_qnum_form(text, c):
                    return c
            return exact[0]
    # 「问题N」形态：只要标签是 1..N 连续的一段，就是真的按小问分段
    for c in cands:
        if _is_qnum_form(text, c):
            return c
    # 否则取段数最多的那套（覆盖的原文最多）
    return max(cands, key=lambda c: (len(c), sum(len(v) for v in c.values())))


def _is_qnum_form(text: str, seg: dict[int, str]) -> bool:
    """这份切分是不是按「问题N」标签切出来的。

    判据：文本里的「问题N」标签去重后与切分的键完全一致，且编号从 1 连续。
    """
    nums = sorted({n for _, _, n in _qnum_positions(text)})
    if nums != sorted(seg):
        return False
    return nums == list(range(1, len(nums) + 1))


def _qnum_positions(text: str) -> list[tuple[int, int, int]]:
    """答案里的「问题N」标签位置 [(start, end, num)]。

    「问题41．对2．错…」= 「问题4」+ 列表项「1．」—— 两位数且第二位后面
    跟着「、.．」时按一位数处理（与小问标记 `_find_bare_question_marks`
    同一套歧义规则）。不处理的话「问题4」这一段会被当成「问题41」丢掉，
    答案里就残留「问题41．对2．错…」这种脏文本。
    """
    out: list[tuple[int, int, int]] = []
    for m in re.finditer(r"(?:问题|部题)[ \t]*(\d{1,2})", text or ""):
        digits = m.group(1)
        end = m.end(1)
        if len(digits) == 2 and end < len(text) and text[end] in "、.．":
            digits = digits[0]
            end = m.start(1) + 1
        out.append((m.start(), end, int(digits)))
    return out


def _segment_by_qnum(text: str) -> dict[int, str]:
    """按「问题N」标签把答案切成 {题号: 段}。

    同一编号出现多次时**先到先得**（后出现的段不再覆盖）—— 源数据里
    「问题3」偶尔会被误写（其实是下一小问的答案），取第一段更接近原意，
    也与 `distribute_answers` 的「首个标签优先」口径一致。
    """
    q = _qnum_positions(text)
    if len(q) < 2:
        return {}
    q.sort()
    out: dict[int, str] = {}
    for i, (start, end, num) in enumerate(q):
        if num in out:
            continue
        stop = q[i + 1][0] if i + 1 < len(q) else len(text)
        body = text[end:stop].strip()
        if body:
            out[num] = body
    return out


def _bigrams(text: str) -> set[str]:
    cjk = "".join(_CJK_RE.findall(text or ""))
    return {cjk[i: i + 2] for i in range(len(cjk) - 1)} or ({cjk} if cjk else set())


def _unigrams(text: str) -> set[str]:
    return set(_CJK_RE.findall(text or ""))


def _answer_overlap(answer: str, text: str) -> float:
    """答案与题面的重合度（2-gram Jaccard）——用来判断答案属于哪一个小问。"""
    a, b = _bigrams(answer), _bigrams(text)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _segment_overlap(answer: str, text: str) -> float:
    """答案段与题面的重合度（单字 Jaccard）。

    答案段往往比题面长得多（答题要点 vs 一句话的提问），2-gram Jaccard
    会被长答案稀释掉；单字 Jaccard 在这种长度差下更稳 —— 实测
    「项目经理符合干系人管理的工作包括…」这类答案段，只有单字重合度
    能把它正确归到「做了哪些工作是符合干系人管理的」那一问。
    """
    a, b = _unigrams(answer), _unigrams(text)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _question_overlap(answer: str, text: str) -> float:
    """答案段与题面的重合度 —— **题面侧的答题卡套话先去掉**。

    「请将下面(1)~(4)处的答案填写在对应栏内。项目范围是否完成要以(1)来衡量…」
    这种题面带着一句答题说明，套话里的字会稀释重合度，把答案配错问。
    """
    return _segment_overlap(answer, canonical_question(text))


# 小问标签里的序号：「问题2」→ 2；「问题」（没编号）→ None
_LABEL_NUM_RE = re.compile(r"^问题\s*(\d{1,2})$")


def _label_num(label: str) -> int | None:
    m = _LABEL_NUM_RE.match((label or "").strip())
    return int(m.group(1)) if m else None


# 答案段起点：行首的「1.」「1、」「问题1：」「【问题1】」
_ANS_SEG_START_RE = re.compile(
    r"^[ \t]*(?:"
    r"【\s*(?:问题|部题)\s*\d{1,2}\s*】[ \t]*|"
    r"(?:问题|部题)\s*\d{1,2}[ \t]*[:：]?[ \t]*|"
    r"\d{1,2}[ \t]*[.．、][ \t]*"
    r")"
)
# 段内行首的编号（「1. 」）—— 只去编号，不去内容
_ANS_SEG_NUM_RE = re.compile(r"^\d{1,2}[ \t]*[.．、][ \t]*")
# 行首编号：捕获编号与分隔符（分隔符用来区分「顶层条目」与「嵌套条目」）
_ANS_NUM_LINE_RE = re.compile(r"^[ \t]*(\d{1,2})\s*([.．、])[ \t]*")
# 答案里的顶层条目编号（「1、」「2、」）—— 中文顿号 = 顶层
_ANS_CN_ENUM_RE = re.compile(r"^[ \t]*(\d{1,2})\s*[、，,][ \t]*")
# 答案里的顶层条目编号（「1.」）—— 半角句点 = 顶层（当答案没有顿号条目时）
_ANS_DOT_ENUM_RE = re.compile(r"^[ \t]*(\d{1,2})\s*[.．][ \t]*")

# 段与题面的最低重合度：低于此值不认为「这段答的是这道题」
MIN_SEG_OVERLAP = 0.05


def _split_answer_segments(answer: str) -> list[str]:
    """把整块答案切成候选段：行首有编号/标签的地方起新段。"""
    blocks: list[list[str]] = []
    cur: list[str] = []
    for line in (answer or "").splitlines():
        if _ANS_SEG_START_RE.match(line) and cur:
            blocks.append(cur)
            cur = []
        cur.append(line)
    if cur:
        blocks.append(cur)
    out: list[str] = []
    for blk in blocks:
        seg = "\n".join(blk).strip()
        seg = _ANS_SEG_NUM_RE.sub("", seg, count=1).strip()
        if seg:
            out.append(seg)
    return out


def distribute_answers(
    subs: list[SubQuestion], answer: str, only_empty: bool = False
) -> None:
    """把「整条记录一份答案」分发到各小问。

    源数据里一份答案常常对应一道大题的全部小问（每道大题 4~5 个小问），
    整份塞给某一个小问 = 其余小问永远没有参考；按顺序塞 = 答案对错号。
    这里按三种形态分发：

      1. 答案自带标签（「问题1 - …」「【问题2】…」）→ 按标签对号入座；
         同一标签出现多次时（源数据里「问题3」出现两次），第一份给对应小问，
         富余的那份按内容相似度补给后面还没有答案的小问。
      2. 答案没有标签但能切成多段（行首编号）→ 每段挂到题面与之最相似的
         小问上（2-gram Jaccard）；同一小问可以拿到多段。
      3. 答案只有一段且没有标签 → 整份挂到最像的那一个小问上。

    only_empty=True 时只填「还没有答案」的小问（合并两个来源时用），
    否则「比现有答案更长」就覆盖 —— 题面里内嵌的答案优先。
    """
    answer = (answer or "").strip()
    if not answer or not subs:
        return

    # only_empty=True 时只填「还没有答案」的小问（合并两个来源时用），
    # 否则「比现有答案更长」就覆盖 —— 题面里内嵌的答案优先。
    if only_empty:
        cands = [sq for sq in subs if not sq.answer]
    else:
        cands = list(subs)
    if not cands:
        return

    # 只有一个小问 → 整份答案就是它的
    if len(cands) == 1:
        if len(answer) > len(cands[0].answer):
            cands[0].answer = answer
        return

    labeled = [(label, body) for label, body in _parse_answers(answer) if label]

    # ---- 形态 1：答案自带标签 ----
    if labeled:
        seen: set[str] = set()
        leftover: list[tuple[str, str]] = []
        for label, body in labeled:
            target = next((sq for sq in cands if sq.label == label), None)
            if target is not None and label not in seen:
                seen.add(label)
                if len(body) > len(target.answer):
                    target.answer = body
                continue
            leftover.append((label, body))
        # 富余的段（重复标签 / 多出来的）→ 补给还没有答案的小问
        for label, body in leftover:
            best_i, best_r = -1, 0.0
            for i, sq in enumerate(cands):
                if sq.answer:
                    continue
                r = _question_overlap(body, sq.text)
                if r > best_r:
                    best_i, best_r = i, r
            if best_i >= 0 and best_r >= MIN_SEG_OVERLAP:
                cands[best_i].answer = body
                continue
            # 相似度不够 → 按序号相邻给下一个还没答案的小问
            ln = _label_num(label) or 0
            nxt = [
                sq for sq in cands
                if not sq.answer and (_label_num(sq.label) or 0) > ln
            ]
            if nxt:
                nxt.sort(key=lambda sq: _label_num(sq.label) or 0)
                if len(body) > len(nxt[0].answer):
                    nxt[0].answer = body
        return

    # ---- 形态 2：答案没有标签，但能切成多段 ----
    segments = _split_answer_segments(answer)
    if len(segments) >= 2:
        if len(segments) == len(cands):
            # 段数与小问数一一对应 → 编号就是权威映射（最常见的形态）
            for sq, seg in zip(cands, segments):
                if len(seg) > len(sq.answer):
                    sq.answer = seg
            return
        bucket: dict[int, list[str]] = {}
        for seg in segments:
            best_i, best_r = -1, 0.0
            for i, sq in enumerate(cands):
                r = _question_overlap(seg, sq.text)
                if r > best_r:
                    best_i, best_r = i, r
            if best_i >= 0 and best_r >= MIN_SEG_OVERLAP:
                bucket.setdefault(best_i, []).append(seg)
        for i, parts in bucket.items():
            joined = "\n".join(parts)
            # **猜配来的答案只填空位** —— 已经有答案的小问（按标签对号入座的、
            # 或题面里内嵌的）不能被「内容像」覆盖：
            # 2021 下半年「问题4」的参考答案就是这么被换成了「问题1」的
            # 「WBS 必须面向可交付成果…」（内容相似度判错了问）。
            if cands[i].answer:
                continue
            cands[i].answer = joined
        return

    # ---- 形态 3：整块答案 → 挂到题面最像的那一个小问上 ----
    # **只挂给还没有答案的小问**：已经拿到答案的小问（题面里内嵌的、
    # 或前面按标签对号入座的）不能再被「猜配」覆盖 —— 2021 下半年「问题4」
    # 就是这么被挂成「WBS 必须面向可交付成果…」的（那其实是问题1 的答案）。
    empty = [sq for sq in cands if not sq.answer]
    if not empty:
        return
    best_i, best_r = -1, 0.0
    for sq in empty:
        r = _question_overlap(answer, sq.text)
        if r > best_r:
            best_i, best_r = cands.index(sq), r
    if best_i >= 0 and best_r >= MIN_SEG_OVERLAP and len(answer) > len(cands[best_i].answer):
        cands[best_i].answer = answer


def attach_group_answer(group: "CaseGroup", answer: str) -> None:
    """把「整道大题一份答案」挂到最像的那一个小问上。

    有些来源（希赛回忆版）只给整道大题一份参考答案，没有分到小问。
    挂给所有小问是错的（一个答案答四道题）；挂给第一小问也不准。
    这里按题面与答案的用词重合度挑最贴的那一个小问。
    """
    answer = (answer or "").strip()
    if not answer or not group.sub_questions:
        return
    # 答案里带「问题N」→ 直接按标签对号入座
    by_label = {label: body for label, body in _parse_answers(answer) if label}
    if by_label:
        for sq in group.sub_questions:
            hit = by_label.get(sq.label)
            if hit and len(hit) > len(sq.answer):
                sq.answer = hit
        return
    scored = [
        (_answer_overlap(answer, sq.text), sq) for sq in group.sub_questions
    ]
    scored.sort(key=lambda x: -x[0])
    best_score, best = scored[0]
    if best_score >= 0.12:
        if len(answer) > len(best.answer):
            best.answer = answer
        return
    # 重合度太低 → 给第一个还没有答案的小问
    for sq in group.sub_questions:
        if not sq.answer:
            sq.answer = answer
            return



def _split_ordinal_subquestions(text: str) -> list[SubQuestion]:
    """把「第1题 … 第2题 …」的正文切成一组小问。

    2022 下半年、2023 下半年等期次的源数据把「背景 + 第1题…第4题 + 答案」
    塞在同一条记录里，靠「问题N」标记切不开（题面用的是「第N题」），
    这里用「第N题」切。
    """
    marks = _find_ordinal_marks(text)
    if len(marks) < 2:
        return []
    subs: list[SubQuestion] = []
    for i, (start, end, _score, label) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[end:stop].strip()
        if len(_cjk(body)) < MIN_SUB_CJK:
            continue
        subs.append(SubQuestion(label=label, score=None, text=body, answer=""))
    return subs


# 题面里成列的小问清单（「主要问题：1. … 2. … 3. …」）
# 原文里冒号可能在加粗符前或后：「主要问题：」「**主要问题：**」「**主要问题**：」
_QUESTION_LEAD_RE = re.compile(
    r"^\s*(?:\*\*)?\s*(?:主要问题|问题清单|问题列表)\s*[:：]?\s*(?:\*\*)?\s*$", re.M
)
# 「参考答案要点 / 参考答案」作为答案块的开始
_ANSWER_HEAD_RE = re.compile(
    r"(?:\*\*)?\s*(?:参考答案要点|参考答案|作答要点)\s*(?:\*\*)?\s*[:：]?\s*$", re.M
)


def _parse_enumerated_questions(text: str) -> list[SubQuestion]:
    """把「1. … 2. … 3. …」的编号清单切成小问（每行一个，编号从 1 起）。"""
    prefix, subs = _parse_enumerated_questions_with_prefix(text)
    return subs


def _parse_enumerated_questions_with_prefix(text: str) -> tuple[str, list[SubQuestion]]:
    """同上，但同时返回编号清单之前的正文（背景）。"""
    text = _clean(text)
    if not text:
        return "", []
    cands: list[tuple[int, int, int]] = []
    for regex in (_ENUM_ITEM_RE, _ANS_ENUM_DOT_RE, _ANS_ENUM_CN_RE):
        for m in regex.finditer(text):
            cands.append((m.start(), m.end(), int(m.group(1))))
    cands.sort()
    segs: list[tuple[int, int, int]] = []
    expect = 1
    for start, end, num in cands:
        if num == expect:
            segs.append((start, end, num))
            expect = num + 1
    if len(segs) < 2:
        return "", []
    subs: list[SubQuestion] = []
    for i, (start, end, num) in enumerate(segs):
        stop = segs[i + 1][0] if i + 1 < len(segs) else len(text)
        body = text[end:stop].strip()
        body = re.sub(r"^[\*\*\s:：]+", "", body)
        if len(_cjk(body)) < MIN_SUB_CJK:
            continue
        subs.append(
            SubQuestion(label=f"问题{num}", score=None, text=body, answer="")
        )
    if len(subs) < 2:
        return "", []
    return text[: segs[0][0]].strip(), subs


def _parse_lead_list_shape(text: str) -> tuple[str, list[SubQuestion]]:
    """「主要问题：1. … 2. …」+「参考答案要点：问题N - …」形态。

    2023 下半年等期次的源数据没有背景，只有「主要问题」编号清单 +
    「参考答案要点」分条答案。这里把清单切成小问、答案按标签对号入座。

    注意要在**原文**上切 —— _clean 会把「参考答案要点」当套话删掉。

    判据（避免误伤正常题）：
      * 题面有「主要问题 / 问题清单 / 问题列表」引导词 → 一定按清单切；
      * 否则必须「编号清单的条数 == 分条答案的条数」且正文里**没有**
        显式小问标记（「问题N（x 分）」/【问题N】）—— 否则编号清单只是
        背景里的条目清单（例：2023 上半年背景里的「发现三个问题：1. 2. 3.」）。
    """
    raw = text or ""
    m = _ANSWER_HEAD_RE.search(raw)
    q_raw = raw[: m.start()] if m else raw
    a_part = raw[m.end():] if m else ""
    has_lead = bool(_QUESTION_LEAD_RE.search(q_raw))
    answers = _parse_answers(a_part) if a_part else []
    labels = {label for label, _ in answers if label}
    if not has_lead:
        if labels:
            return "", []
        if _find_subq_marks(q_raw) or _find_bare_question_marks(q_raw):
            return "", []
    bg, subs = _parse_enumerated_questions_with_prefix(q_raw)
    if len(subs) < 2:
        return "", []
    if not has_lead and len(subs) != len(labels):
        return "", []
    by_label = {label: body for label, body in answers if label}
    for sq in subs:
        hit = by_label.get(sq.label)
        if hit and len(hit) > len(sq.answer):
            sq.answer = _trim_batch_tail(hit)
    return _bg_or_empty(bg), _finalize(subs, "")


# 答案块尾部常跟着「第二批次（10月29日）」这类批次标记 → 截掉
_BATCH_TAIL_RE = re.compile(r"\n\s*第[一二三四五六七八九十\d]{1,3}批次[^\n]*")


def _trim_batch_tail(text: str) -> str:
    return _BATCH_TAIL_RE.split(text or "")[0].strip()


def _split_question_and_bg(text: str) -> tuple[str, str]:
    """题干里可能拼着背景（「问题1（6 分）…试题一（25 分）<背景>」）→ 拆成 (问题, 背景)。"""
    m = CASE_MARK_RE.search(text)
    if not m:
        return text, ""
    return text[: m.start()].strip(), text[m.end():].strip()


# ---------------------------------------------------------------- 记录解析


_IMAGE_RE = re.compile(r"^图片：\s*/assets/images/[^\s]+\.png$")
# 行内出现的图片引用（背景里夹着图表）
_IMAGE_LINE_RE = re.compile(r"图片：\s*/assets/images/[^\s]+\.png")


def _is_asset_only(text: str) -> bool:
    """文本是否只有图片引用（结构化题库把图表放在 prompt 里）。"""
    t = (text or "").strip()
    if not t:
        return False
    parts = [p.strip() for p in re.split(r"[\r\n]+", t) if p.strip()]
    if not parts:
        return False
    return all(_IMAGE_RE.match(p) for p in parts)


def parse_record(
    description: str, prompt: str, reference_answer: str = ""
) -> tuple[str, list[SubQuestion]]:
    """把一条原始记录解析成 (背景, 小问列表)。

    支持形态 A~G（见模块文档）。
    """
    raw_desc = description or ""
    raw_body = prompt or ""
    desc = _clean(raw_desc)
    body = _clean(raw_body)
    text = body or desc
    if not text:
        return "", []

    # 结构化题库常把图表放在 prompt、题干放在 description → prompt 只有图片时以 description 为准
    if body and _is_asset_only(body):
        if desc:
            text = desc + "\n\n" + body
        else:
            body = ""

    # ---- 形态 G：「主要问题：1. … 2. …」+「参考答案要点：问题N - …」 ----
    # 必须在**原文**上切 —— _clean 会把「参考答案要点」当套话删掉
    for source in (raw_desc, raw_body):
        if not source:
            continue
        bg, subs = _parse_lead_list_shape(source)
        if len(subs) >= 2:
            if reference_answer and len(reference_answer) > sum(
                len(s.answer) for s in subs
            ):
                for sq in subs:
                    if not sq.answer:
                        sq.answer = _trim_batch_tail(reference_answer)
                        break
            return bg, _finalize(subs, reference_answer)

    # ---- 形态 D/E：背景与问题拼在一段里（「问题…试题X（25 分）<背景>」） ----
    question_part, bg_part = _split_question_and_bg(text)
    if bg_part:
        subs = _parse_subquestions(question_part) or _parse_subquestions(text)
        if not subs and len(_cjk(question_part)) >= MIN_SUB_CJK:
            subs = [
                SubQuestion(
                    label=_guess_label(question_part),
                    score=_guess_score(question_part),
                    text=question_part,
                )
            ]
        if subs:
            return _bg_or_empty(bg_part), _finalize(subs, reference_answer)

    # ---- 形态 A/B：正文自带小问标记（答案可能内嵌） ----
    marks = _find_subq_marks(text)
    if marks:
        ans_marks = list(ANSWER_MARK_RE.finditer(text))
        first_ans = ans_marks[0].start() if ans_marks else None
        q_before = len([m for m in marks if first_ans is None or m[0] < first_ans])
        if first_ans is not None and len(ans_marks) > q_before:
            inline_bg, subs = _parse_interleaved(text)
        else:
            inline_bg, subs = _parse_block(text)
        if subs:
            background = inline_bg
            alt = _background_of(desc) if desc else ""
            if len(_cjk(alt)) > len(_cjk(background)):
                background = alt
            return _bg_or_empty(background), _finalize(subs, reference_answer)

    # ---- 形态 H：裸「问题1 / 问题2 / …」标记（无括号无分值） ----
    bare_marks = _find_bare_question_marks(text)
    if len(bare_marks) >= 2:
        subs = _subs_from_marks(text, bare_marks)
        if len(subs) >= 2:
            background = text[: bare_marks[0][0]].strip()
            numbered = _split_numbered_answer(reference_answer, expected=len(subs))
            for sq in subs:
                num = int(sq.label.replace("问题", "") or 0)
                if num in numbered and len(numbered[num]) > len(sq.answer):
                    sq.answer = numbered[num]
            return _bg_or_empty(background), _finalize(subs, reference_answer)

    # ---- 形态 F：正文用「第1题…第4题」编号（小问标签写成了「第N题」） ----
    ord_subs = _split_ordinal_subquestions(text)
    if len(ord_subs) >= 2:
        marks = _find_ordinal_marks(text)
        background = text[: marks[0][0]].strip()
        numbered = _split_numbered_answer(reference_answer, expected=len(ord_subs))
        for sq in ord_subs:
            if numbered:
                num = int(sq.label.replace("问题", "") or 0)
                if num in numbered and len(numbered[num]) > len(sq.answer):
                    sq.answer = numbered[num]
        return _bg_or_empty(background), _finalize(ord_subs, reference_answer)

    # ---- 形态 C：description 是背景，prompt 是问题 ----
    if desc and body and len(_cjk(desc)) >= MIN_BG_CJK:
        n_desc, n_body = normalize(desc), normalize(body)
        if n_body and n_body in n_desc and len(n_desc) > len(n_body):
            # description = 背景 + 问题 → 切出背景
            bg_part = _strip_prefix(desc, body) or ""
            subs = [_one_sub(body)]
            return _bg_or_empty(bg_part), _finalize(subs, reference_answer)
        if n_desc == n_body:
            # description 就是问题本身 → 没有独立背景
            return "", _finalize([_one_sub(body)], reference_answer)
        if len(_cjk(body)) >= MIN_SUB_CJK:
            return _bg_or_empty(desc), _finalize([_one_sub(body)], reference_answer)

    # ---- 形态 C'：description 是问题（背景在 prompt 里，但 prompt 只有图表） ----
    if desc and len(_cjk(desc)) >= MIN_SUB_CJK and not body:
        return "", _finalize([_one_sub(desc)], reference_answer)

    # ---- 兜底：整段就是背景（答案另给） ----
    background = desc if len(_cjk(desc)) >= MIN_BG_CJK else text
    subs: list[SubQuestion] = []
    if len(_cjk(text)) >= MIN_SUB_CJK:
        subs = [_one_sub(text)]
    return _bg_or_empty(background), _finalize(subs, reference_answer)


def _one_sub(text: str) -> SubQuestion:
    """一个没有答案的小问（答案稍后由 _finalize 兜底填入）。"""
    return SubQuestion(
        label=_guess_label(text),
        score=_guess_score(text),
        text=text,
    )


def _finalize(subs: list[SubQuestion], reference_answer: str) -> list[SubQuestion]:
    """收尾：去标签、去题干里误插的「参考答案」字样、记录级参考答案分发。"""
    for sq in subs:
        sq.text = _strip_qlabel(_strip_lead(_clean(sq.text))) or sq.label
        # 题干里误插的「参考答案」（源数据把答案词塞进了句子中间）
        if "参考答案" in sq.text:
            sq.text = sq.text.replace("参考答案", "").strip()
        q, inline = _split_inline_answer(sq.text)
        if inline:
            sq.text = q or sq.text
            if len(inline) > len(sq.answer):
                sq.answer = inline
        sq.answer = sq.answer.strip()
        if sq.score is None:
            sq.score = _guess_score(sq.text)
    # 记录级参考答案 → 分发到各小问（按标签/编号/内容相似度）
    distribute_answers(subs, reference_answer)
    return subs


def _bg_or_empty(text: str) -> str:
    text = _strip_lead(_clean(text))
    if len(_cjk(text)) >= MIN_BG_CJK:
        return text
    # 背景只有一张图（网络图/进度表）也算有效背景 —— 图表本身就是题干
    if _IMAGE_LINE_RE.search(text or ""):
        return text
    return ""


def _parse_interleaved(text: str) -> tuple[str, list[SubQuestion]]:
    """形态 A：每个小问后面紧跟自己的「参考答案」。"""
    marks = _find_subq_marks(text)
    ans_marks = list(ANSWER_MARK_RE.finditer(text))

    subs: list[SubQuestion] = []
    background = text[: marks[0][0]] if marks else ""
    for i, (start, end, score, label) in enumerate(marks):
        ans_hit = next((a for a in ans_marks if a.start() >= end), None)
        next_q = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        q_end = min(x for x in (ans_hit.start() if ans_hit else len(text), next_q) if x >= end)
        q_text = text[end:q_end]

        answer = ""
        if ans_hit is not None and end <= ans_hit.start() < next_q:
            answer = text[ans_hit.end(): next_q].strip()

        q_text, bg_tail = _split_question_and_bg(q_text.strip())
        if not background and bg_tail:
            background = bg_tail
        if not q_text and not answer:
            continue
        subs.append(
            SubQuestion(label=label or f"问题{len(subs) + 1}", score=score,
                        text=q_text, answer=answer)
        )
    return background, subs


def _parse_block(text: str) -> tuple[str, list[SubQuestion]]:
    """形态 B：小问列在前，末尾一个「参考答案」块（块内按标签分条）。"""
    first_ans = ANSWER_MARK_RE.search(text)
    if not first_ans:
        return _parse_interleaved(text)
    q_part = text[: first_ans.start()]
    a_part = text[first_ans.end():]

    marks = _find_subq_marks(q_part)
    subs: list[SubQuestion] = []
    background = ""
    if marks:
        background = q_part[: marks[0][0]]
        for i, (start, end, score, label) in enumerate(marks):
            stop = marks[i + 1][0] if i + 1 < len(marks) else len(q_part)
            body = q_part[end:stop].strip()
            q_text, bg_tail = _split_question_and_bg(body)
            if not background and bg_tail:
                background = bg_tail
            subs.append(
                SubQuestion(label=label or f"问题{len(subs) + 1}", score=score,
                            text=q_text, answer="")
            )
    else:
        q_text, bg_tail = _split_question_and_bg(q_part.strip())
        background = bg_tail
        if len(_cjk(q_text)) >= MIN_SUB_CJK:
            subs.append(
                SubQuestion(label=_guess_label(q_text), score=_guess_score(q_text),
                            text=q_text, answer="")
            )

    answers = _parse_answers(a_part)
    if answers:
        by_label = {label: ans for label, ans in answers if label}
        unlabeled = [ans for label, ans in answers if not label]
        if by_label:
            # 答案块是分条的（「**【问题1】** … **【问题4】** …」）
            # → 只按标签对号入座；没有对应答案的小问就是没有答案，
            #    绝不能按顺序把别人的答案安到它头上（会把问题4的答案塞给问题2）。
            for sq in subs:
                hit = by_label.get(sq.label)
                if hit and len(hit) > len(sq.answer):
                    sq.answer = hit
        elif unlabeled:
            # 答案块没有分条（整块「参考答案」/「解题思路」）→ 同一道大题的所有
            # 小问共用这份参考（只给第一个小问会让其余小问完全没参考可依）。
            for sq in subs:
                if len(unlabeled[0]) > len(sq.answer):
                    sq.answer = unlabeled[0]
    return background, subs


def _subs_from_marks(
    text: str, marks: list[tuple[int, int, float | None, str]]
) -> list[SubQuestion]:
    """按标记切出小问正文。"""
    subs: list[SubQuestion] = []
    for i, (start, end, score, label) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[end:stop].strip()
        if len(_cjk(body)) < MIN_SUB_CJK:
            body = body or text[start:end].strip()
        if not body:
            continue
        subs.append(
            SubQuestion(label=label or f"问题{len(subs) + 1}", score=score, text=body, answer="")
        )
    return subs


def _parse_subquestions(q_text: str) -> list[SubQuestion]:
    """从题干部分解析小问列表。"""
    marks = _find_subq_marks(q_text)
    if not marks:
        return []
    return _subs_from_marks(q_text, marks)


def _parse_answers(a_text: str) -> list[tuple[str, str]]:
    """从答案部分解析 [(label, answer)]。

    答案块里的分条标记比题干宽松：「问题1 - 采购管理不足」「【问题2】……」都算。

    注意「问题11．没有制定…」= 问题1 + 列表项「1．」—— 标签只取一位数。
    """
    a_text = _clean(a_text)
    if not a_text:
        return []
    marks = _find_subq_marks(a_text)
    loose = _LOOSE_LABEL_RE.findall(a_text)
    if not marks and not loose:
        return [("", a_text)]
    # 统一切成 (start, end, label)
    cuts: list[tuple[int, int, str]] = []
    for start, end, _score, label in marks:
        cuts.append((start, end, label))
    for m in _LOOSE_LABEL_RE.finditer(a_text):
        if all(m.start() < c[0] or m.start() >= c[1] for c in cuts):
            cuts.append((m.start(), m.end(), _mark_label(m.group(0))))
    cuts.sort()
    out: list[tuple[str, str]] = []
    for i, (start, end, label) in enumerate(cuts):
        stop = cuts[i + 1][0] if i + 1 < len(cuts) else len(a_text)
        body = a_text[end:stop].strip(" \t\r\n:：-—")
        if body:
            out.append((label, body))
    out = _fix_double_digit_labels(out)
    return out or [("", a_text)]


# 「问题11」这种标签：第二位数字其实是列表项编号 → 标签应为「问题1」
_DOUBLE_DIGIT_LABEL_RE = re.compile(r"^问题(\d{2})$")


def _fix_double_digit_labels(
    answers: list[tuple[str, str]]
) -> list[tuple[str, str]]:
    """把「问题11」这类两位数标签修正成「问题1」。

    源数据里「问题1」后面直接跟列表项「1．」时会被解析成「问题11」，
    后面接的又是「2．」时同理。判据：修正后如果与另一个标签重复，
    说明原标签确实是两位数（真·问题11）→ 不修。
    """
    if not any(_DOUBLE_DIGIT_LABEL_RE.match(label) for label, _ in answers):
        return answers
    out: list[tuple[str, str]] = []
    for label, body in answers:
        m = _DOUBLE_DIGIT_LABEL_RE.match(label)
        if m:
            fixed = f"问题{m.group(1)[0]}"
            if fixed in {lb for lb, _ in answers}:
                out.append((label, body))
                continue
            out.append((fixed, body))
            continue
        out.append((label, body))
    return out


def _background_of(text: str) -> str:
    """从一段文本里取背景部分：截到第一处小问标记之前。"""
    text = _clean(text)
    marks = _find_subq_marks(text)
    if marks:
        text = text[: marks[0][0]]
    text = _strip_lead(text)
    text = re.sub(r"^试题\s*[一二三四五六七八九十\d]+\s*[（(][^）)]*[）)]\s*", "", text)
    text = re.sub(r"^\s*[【\[]\s*说\s*明\s*[】\]]\s*", "", text)
    return _strip_lead(_clean(text))


# ---------------------------------------------------------------- 归并


def group_cases(records: list[dict]) -> list[CaseGroup]:
    """把一堆案例记录归并成大题列表。

    records: [{"id", "title", "description", "prompt", "reference_answer"}]
    返回：按首次出现顺序排列的大题列表。
    """
    groups: list[CaseGroup] = []
    by_fp: dict[str, CaseGroup] = {}
    leftovers: list[dict] = []

    # ---- 第一轮：带背景的记录 → 按背景指纹建大题 ----
    for rec in records:
        bg, subs = parse_record(
            rec.get("description") or "",
            rec.get("prompt") or "",
            rec.get("reference_answer") or "",
        )
        if not bg:
            leftovers.append(rec)
            continue
        fp = bg_fingerprint(bg)
        grp = by_fp.get(fp)
        if grp is None:
            # 背景写法不同、但小问实质相同 → 同一道大题（不同来源的同一道题）
            grp = _find_same_group(groups, bg, subs)
        if grp is None:
            grp = CaseGroup(key=fp, title=rec.get("title") or "", background=bg)
            groups.append(grp)
        by_fp[fp] = grp
        if len(bg) > len(grp.background):
            grp.background = bg
        _merge_subs(grp, subs)
        grp.sources.append(rec.get("id") or "")

    # ---- 第二轮：碎片 → 并进匹配上的大题 / 或自立门户 ----
    for rec in leftovers:
        raw_text = _clean((rec.get("description") or "") or (rec.get("prompt") or ""))
        bg, subs = parse_record(
            rec.get("description") or "",
            rec.get("prompt") or "",
            rec.get("reference_answer") or "",
        )
        if not subs:
            continue

        # 逐个小问找归属（碎片可能只对应某道大题的一个小问）
        matched = False
        for sq in subs:
            target = _match_group(groups, raw_text, sq)
            if target is not None:
                _merge_subs(target, [sq])
                target.sources.append(rec.get("id") or "")
                matched = True
        if matched:
            continue
        # 自立门户
        fp = f"frag:{normalize(rec.get('prompt') or raw_text)[:BG_FINGERPRINT_LEN]}"
        grp = CaseGroup(key=fp, title=rec.get("title") or "", background=bg)
        _merge_subs(grp, subs)
        grp.sources.append(rec.get("id") or "")
        groups.append(grp)

    return groups


def _strip_prefix(text: str, prefix: str) -> str:
    """去掉背景前缀（比对用归一化，但切分用原文长度近似）。"""
    n_text, n_prefix = normalize(text), normalize(prefix)
    if not n_prefix or not n_text.startswith(n_prefix):
        return text
    # 原文里逐字符匹配归一化前缀
    i = 0
    j = 0
    while i < len(text) and j < len(n_prefix):
        ch = text[i]
        if ch.strip():
            if _PUNCT_RE.sub(lambda m: _PUNCT_MAP[m.group(0)], ch) != n_prefix[j]:
                break
            j += 1
        i += 1
    return text[i:].strip()


def _merge_subs(grp: CaseGroup, subs: list[SubQuestion]) -> None:
    """并入小问：重复的保留答案更全的那份。"""
    for sq in subs:
        if not sq.text:
            continue
        key = normalize(sq.text)
        old = _find_dup(grp, sq, key)
        if old is None:
            grp.sub_questions.append(sq)
            continue
        if len(sq.answer) > len(old.answer):
            old.answer = sq.answer
        if old.score is None and sq.score is not None:
            old.score = sq.score


def _find_dup(grp: CaseGroup, sq: SubQuestion, key: str) -> SubQuestion | None:
    """找重复小问：先按归一化正文，再按「小问名 + 分值」（两来源措辞略有差异时兜底）。"""
    for old in grp.sub_questions:
        if normalize(old.text) == key:
            return old
    if sq.label and sq.score is not None:
        for old in grp.sub_questions:
            if old.label == sq.label and old.score == sq.score:
                return old
    return None


def _find_same_group(
    groups: list[CaseGroup], bg: str, subs: list[SubQuestion]
) -> CaseGroup | None:
    """两个大题背景写法不同、但小问实质相同 → 判定为同一道题。

    2024 上半年最典型：md 版的「试题一（关键路径）」和结构化题库版的
    「试题17（关键路径）」是同一道题的两个来源，背景措辞不同 → 必须合并，
    否则卷上会多出一道大题（考生要答两遍一样的题）。

    判据：小问配对相似度高 **且** 背景指纹也有一定重合（避免把两道
    考点相近但不同的题误并）。
    """
    if not subs or not groups:
        return None
    bg_sim = bg_fingerprint(bg)
    best: CaseGroup | None = None
    best_score = 0.0
    for grp in groups:
        if not grp.sub_questions:
            continue
        ratio = _pair_similarity(subs, grp.sub_questions)
        if ratio < 0.7:
            continue
        other = bg_fingerprint(grp.background)
        same_bg = 1.0 if other == bg_sim else difflib.SequenceMatcher(
            None, bg_sim, other
        ).ratio()
        if same_bg < 0.45:
            continue
        score = ratio * 0.8 + same_bg * 0.2
        if score > best_score:
            best, best_score = grp, score
    if best is not None and best_score >= 0.66:
        return best
    return None


def _pair_similarity(a: list[SubQuestion], b: list[SubQuestion]) -> float:
    """两组小问的整体相似度（按配对求平均，取最优配对）。"""
    if not a or not b:
        return 0.0
    used: set[int] = set()
    total = 0.0
    for sq in a:
        best = 0.0
        best_idx = -1
        for i, other in enumerate(b):
            if i in used:
                continue
            r = difflib.SequenceMatcher(None, normalize(sq.text), normalize(other.text)).ratio()
            if r > best:
                best, best_idx = r, i
        if best_idx >= 0 and best >= 0.6:
            used.add(best_idx)
            total += best
    return total / len(a)


def _match_group(
    groups: list[CaseGroup], raw_text: str, sq: SubQuestion | None = None
) -> CaseGroup | None:
    """碎片归属：正文以某大题背景开头 → 那道大题；否则按小问正文相似度找。"""
    norm_text = normalize(raw_text)
    if norm_text:
        best: CaseGroup | None = None
        best_len = 0
        for grp in groups:
            bg = normalize(grp.background)
            if not bg:
                continue
            if norm_text.startswith(bg) and len(bg) > best_len:
                best, best_len = grp, len(bg)
        if best is not None:
            return best
    if sq is not None:
        core = normalize(sq.text)
        if len(core) >= 8:
            best_ratio = 0.0
            best_group: CaseGroup | None = None
            for grp in groups:
                for other in grp.sub_questions:
                    ratio = difflib.SequenceMatcher(None, core, normalize(other.text)).ratio()
                    if ratio > best_ratio:
                        best_ratio, best_group = ratio, grp
            if best_group is not None and best_ratio >= 0.72:
                return best_group
    return None
