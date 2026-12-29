"""软考四科「案例分析」记录的解析器 —— 全站唯一口径。

背景（2026-12-21）
------------------
软考高级资格的案例分析数据来自 ruankao 开源题库，**一条记录 = 一道大题**：
`description` 是案例背景，`subQuestions[]` 是若干小问条目。但上游的写法非常乱，
至少有六种**题面**形态与五种**答案**形态混在同一个题库里。

题面形态
  S1 **【问题N】形态**（分析师 2015~2023、架构师部分卷）：一个条目的 prompt 里
     塞了全部小问，标记写作「【问题1】（8分）…【问题2】（9分）」。
  S2 **「问题：N.M」形态**（分析师 2009~2017、网规师、规管师）：一个条目一个小问。
  S3 **「问题N.M（约x分）」形态**（网规师 2023、规管师 2022）。
  S4 **label 字段带序号形态**（架构师 2020+、分析师 2020 下）：`question_label`
     写「问题1」「问题2」，prompt 里**没有**标记。
  S5 **裸「问题N（x分）」形态**（架构师 2016~2019，标记写在 `#### 问题1（10分）` 里）。
  S6 **无标记形态**（架构师 2024+、规管师 2024、网规师 2023）。

答案形态
  A1 **【问题N】分段**（分析师多数卷）。
  A2 **「#### 问题N」分段**（架构师 2016+）。
  A3 **JSON**（网规师 `{"1.1优点1": "…"}`、规管师 `{"1.1": "…"}`）。
  A4 **编号串 JSON**（`1. {…}\n2. {…}\n3. {…}`，网规师/规管师）。
  A5 **编号串文本**（`1. …\n2. …\n3. …`，规管师 2022、网规师 2025）。

另外三种畸形：
  * **答案正文型条目**：条目的 prompt **就是答案**（上游把「题面 + 全部小问的答案」
    存成一条），ref 往往是同一段答案或空壳「### 【参考答案】」——
    这种条目**不产生题面**，只贡献答案；
  * **背景字段里内嵌了题目与答案**（分析师 2024 下：desc = 背景 + 【问题N】…+ 参考答案）；
  * **占位记录**：「待补充 / 来源URL / 考点提纲」被标成 `sourceType='real'` 混在真题里。

本模块把这些形态统一成**一个大题 = 背景 + 若干小问**：
  * `parse_case_record()` —— 单条记录 → 一道大题；
  * `parse_soft_case()` —— 一个期次的全部记录 → 归并后的大题列表。

对外只暴露纯函数，方便离线核对与单测。
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field

from app.core.case_split import MIN_SUB_CJK, _clean, _cjk, normalize, strip_memoir_prefix
from app.core.soft_assets import urls_in as _image_urls_in
from app.core.soft_exam import (
    clean_answer,
    clean_case_description,
    is_placeholder_record,
    strip_citations,
)
from app.core.vendor_noise import strip_vendor_noise

# ---------------------------------------------------------------- 标记定义

# 小问标记：认得四种上游写法
#   【问题1】/【问题1.1】/【部题3】（可带「（8分）」）
#   问题：1.1
#   问题1.1（约8分）
#   问题1（8分）
# 标记里如果带分值，**一并吃掉**（否则正文会残留「）」）。
SUBQ_ANY_RE = re.compile(
    r"(?:"
    r"【\s*(?:问题|部题)\s*[:：]?\s*(?P<n1>\d+(?:\.\d+)*)\s*】"
    r"(?:\s*[（(]\s*(?P<s1>\d+(?:\.\d)?)\s*分\s*[）)])?"
    r"|"
    r"(?:问题|部题)\s*[:：]\s*(?P<n2>\d+(?:\.\d+)*)"
    r"|"
    r"(?:问题|部题)\s*(?P<n3>\d+(?:\.\d+)+)\s*[（(]?\s*(?:约\s*)?(?P<s3>\d+(?:\.\d)?)\s*分\s*[）)]?"
    r"|"
    r"(?:问题|部题)\s*(?P<n4>\d+)\s*[（(]\s*(?:约\s*)?(?P<s4>\d+(?:\.\d)?)\s*分\s*[）)]"
    r")"
)
# 答案块里的小问标题（按可靠性排序）
ANS_HEAD_BRACKET_RE = re.compile(r"【\s*(?:问题|部题)\s*(\d+(?:\.\d+)*)\s*】")
ANS_HEAD_LINE_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:#{1,6}[ \t]*)?(?:问题|部题)[ \t]*(\d+(?:\.\d+)*)"
    r"[ \t]*(?:[（(][ \t]*约?\s*\d*(?:\.\d)?[ \t]*分[ \t]*[）)])?"
    r"[ \t]*[:：]?[ \t]*(?=\n|$)"
)
ANS_HEAD_COLON_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:问题|部题)[ \t]*(\d+(?:\.\d+)*)[ \t]*[:：][ \t]*"
)
# 「问题2（效用树填空）：」—— 编号与冒号之间夹了括注
ANS_HEAD_PAREN_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:问题|部题)[ \t]*(\d+(?:\.\d+)*)[ \t]*[（(][^）)\n]{0,24}[)）]"
    r"[ \t]*[:：]?[ \t]*"
)
# 「参考答案」作为**段内标记**（上游把题面与答案塞在同一条目里）
ANSWER_HEAD_TEXT_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:#{1,6}[ \t]*)?(?:参考答案|参考答案要点|作答要点|参考答案说明)"
    r"[ \t]*[:：]?[ \t]*(?=\n|$)"
)
# 「参考答案：」**行内**写法（题面与答案在同一行 → 必须按这个切）
ANSWER_HEAD_INLINE_RE = re.compile(
    r"(?:\*{0,2})(?:参考答案|参考答案要点|作答要点)(?:\*{0,2})[ \t]*[:：][ \t]*"
)
# 编号段（答案是一串「1. …」「2. …」）
ANS_NUM_SEG_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})[ \t]*[.．、][ \t]*")
# 带序号的小问标签（「问题1」「问题2.1」）
LABEL_SEQ_RE = re.compile(r"^问题\s*\d+(?:\.\d+)*$")
# 通用标签
LABEL_PLAIN = "问题"
# 上游把一道小问存成两条时的「空壳参考答案」
SHELL_ANSWER_RE = re.compile(r"^#{0,6}\s*【\s*参考答案\s*】\s*$")
# 「整题」标签（上游写法：小问标记放在 description 里，prompt 只剩正文）
WHOLE_LABEL = "整题"
# 题面像不像「问题」（区分题面型条目与答案正文型条目）
QUESTION_MARK_RE = re.compile(
    r"[？?]|请|试述|说明|指出|简述|列举|描述|分析|判断|填写|选择|阐述|论述|谈谈|有哪些|是什么|哪些"
)
# 大题序号：「试题一（25分）」/「试题1（25分）」
CASE_NO_RE = re.compile(r"试题\s*([一二三四五六七八九十\d]{1,3})\s*[（(]\s*\d+(?:\.\d)?\s*分")
_CN_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}
# 题面里写明的分值：「（8分）」「（约8分）」「(8分)」
SCORE_RE = re.compile(r"[（(]\s*约?\s*(\d+(?:\.\d)?)\s*分\s*[)）]")
# 「问题N.M」的小问标签
LABEL_DOTTED_RE = re.compile(r"^问题\s*(\d+)\.(\d+)$")
# 图片引用（**统一走 soft_assets 的正则** —— 全站只有一份解析口径，
# 否则这里会把带 `-ruankao` 后缀的 URL 与不带后缀的当成两张不同的图）
IMAGE_URL_RE = re.compile(r"https?://\S+?\.(?:jpg|jpeg|png|webp|gif)", re.I)
# 上游底稿提示（不是题目内容）
DRAFT_NOTE_RE = re.compile(r"^>.*(?:底稿|非官方标准答案|内容仍需复核).*$", re.M)
# 答案尾部附的「考情总结 / 数据来源 / 题型分析」段（不是答案）
ANSWER_TAIL_RE = re.compile(
    r"(?:\n|^)[ \t]*(?:#{1,6}[ \t]*)?(?:"
    r"数据来源|参考来源|来源说明|考情总结|题型分析|考点分析|考题分析|题目解析|"
    r"完整真题获取途径|真题获取途径|获取途径|来源[:：]"
    r")[ \t]*[:：]?[ \t]*\n",
    re.M,
)
# 「---」分隔线（上游用它把答案与「考情总结 / 数据来源」隔开）
ANSWER_TAIL_RULE_RE = re.compile(r"(?:\n|^)[ \t]*(?:-{3,}|={3,})[ \t]*(?:\n|$)")
# 付费墙残渣：「非学员版本，学员专属版本请进入 51CTO 软考网站」—— 不是答案
PAYWALL_RE = re.compile(r"非学员版本|学员专属版本|请进入\s*51CTO|51CTO\s*软考教研团队出品")
# 图表状态提示（上游自制的转录说明）
CHART_STATE_RE = re.compile(r"^>+\s*\*\*图表状态：\*\*.*$", re.M)
# 上游的「社区回忆汇总」免责声明（不是题目内容）
MEMOIR_NOTE_RE = re.compile(
    r"^[ \t]*(?:注\s*[:：].*)?(?:社区考生回忆汇总|考生回忆汇总|回忆汇总|"
    r"题目细节可能有偏差.*|如有完整真题[，,]?\s*欢迎补充.*|参考来源[:：].*)$",
    re.M,
)
# 「信管网公布的…真题（学员回忆版），背景材料及详细答案持续更新中」——
# 这段**来源说明**被上游塞进了最后一小问的题面里（规管师 2024 下 / 2025 下）。
# 学生看到的应该是「判断题。」，后面这一段是网站的话，不是题目。
SOURCE_NOTE_RE = re.compile(
    r"^[ \t]*说明\s*[:：][ \t]*以上为.{0,80}?(?:持续更新|仅供参考|学员回忆版)[^\n]*$",
    re.M,
)
# 卷面页眉页脚（「2016 年下半年 网络规划设计师 下午试卷 第 3页 （共 8页）」）
PAGE_HEADER_RE = re.compile(
    r"^\s*\d{4}\s*年.*?(?:上午|下午)试卷.*?第\s*\d+\s*页.*$", re.M
)
# 「答案正文型」条目的长度门槛（正文太短的按普通题面处理）
ANSWER_BODY_MIN = 60
# 带明确小问标记的题面：只要有这几个字就算一条有效小问
# （「问题1（6分）详细调研的步骤？」只有 7 个字，但它是完整的一问）
MIN_MARKED_CJK = 4

# ---------------------------------------------------------------- 答案污染判据
# 上游把**论文范文**塞进了案例分析的参考答案里（网规师 2012 下 / 2013 下 /
# 2015 下共 25 条小问）。这类答案长这样：
#
#     随着网络技术的发展和企业规模的壮大，…
#     请围绕“网络规划与设计中的 VPN 技术”论题，依次对以下三个方面进行论述。
#     1. 简要论述常用的 VPN 技术。 …
#
# 特征：**以论文题面开头 + 出现「请围绕…论题」「请以…为题」**。
# 学生看到这种答案是完全对不上题的（问的是案例小问，给的是论文范文）→ 必须判掉。
_ESSAY_ANSWER_RE = re.compile(
    r"请(?:围绕|以|就)[^。\n]{0,80}?(?:论题|为题|进行论述)"
)
# 论文范文里的分节标记（「一、VPN 技术和方案的叙述要点」「一、云计算的基本概念」）
_ESSAY_SECTION_RE = re.compile(r"(?m)^[ \t]*[一二三四五六七八九十][ \t]*、[ \t]*\S")


def looks_like_essay_answer(text: str) -> bool:
    """这段「参考答案」是不是论文范文（案例小问里混进来的错答案）。

    判据：**出现「请围绕…论题 / 请以…为题」** 且带论文式的分节标记。
    只看「请围绕…论题」这一句就够了 —— 案例小问的答案里不会出现这种措辞。
    """
    t = text or ""
    if not _ESSAY_ANSWER_RE.search(t):
        return False
    return True


# ---------------------------------------------------------------- 数据结构


@dataclass
class SoftSubQuestion:
    """一道案例小问。"""

    label: str = ""
    score: float | None = None
    text: str = ""
    answer: str = ""


@dataclass
class SoftCase:
    """一道案例大题。"""

    title: str = ""
    no: int | None = None          # 大题序号（「试题三」→ 3）
    background: str = ""
    sub_questions: list[SoftSubQuestion] = field(default_factory=list)
    source_id: str = ""
    term: str = ""
    images: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        """归并指纹：背景指纹优先，没有背景时用小问正文。"""
        if self.background.strip():
            return "bg:" + normalize(self.background)[:40]
        return "sq:" + normalize("".join(s.text for s in self.sub_questions))[:40]


# ---------------------------------------------------------------- 小工具


def _case_no(desc: str, title: str) -> int | None:
    """大题序号：「试题一（25分）」→ 1；没有标记时从 title 猜。"""
    m = CASE_NO_RE.search(desc or "")
    if m:
        raw = m.group(1)
        return int(raw) if raw.isdigit() else _CN_NUM.get(raw)
    m = re.search(r"([一二三四五六七八九十\d]{1,3})", title or "")
    if m:
        raw = m.group(1)
        return int(raw) if raw.isdigit() else _CN_NUM.get(raw)
    return None


def _looks_like_question(text: str) -> bool:
    """文本像「题目」还是像「答案正文」。"""
    t = (text or "").strip()
    if not t:
        return False
    if len(t) > 120:
        return False
    return bool(QUESTION_MARK_RE.search(t))


def _declared_score(text: str) -> float | None:
    """题面里写明的分值（「（8分）」「（约8分）」）。"""
    m = SCORE_RE.search(text or "")
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _label_of(raw: str) -> str:
    """上游 label 归一化（「问题1.1」保留、「整题」保留、「问题」保留）。"""
    lb = re.sub(r"\s+", "", raw or "")
    lb = lb.replace("部题", "问题")
    lb = re.sub(r"^问题[:：]", "问题", lb)
    return lb


def _sub_id(label: str) -> str:
    """小问标签 → 排序用 id（「问题1.1」→ "1.1"、「问题1」→ "1"、「问题」→ ""）。"""
    lb = _label_of(label)
    m = LABEL_DOTTED_RE.match(lb)
    if m:
        return f"{m.group(1)}.{m.group(2)}"
    m = re.match(r"^问题\s*(\d+)$", lb)
    if m:
        return m.group(1)
    return ""


def _strip_leading_mark(text: str) -> str:
    """去掉正文开头的小问标记（上游 label 与正文里各写了一遍）。"""
    t = (text or "").lstrip()
    m = SUBQ_ANY_RE.match(t)
    if m:
        t = t[m.end():]
    t = re.sub(r"^[:：]\s*", "", t)
    return t.strip()


def _clean_text(text: str) -> str:
    """正文净化：去页眉页脚、去图表状态说明、去回忆版免责声明、去来源说明、去厂商水印。"""
    t = PAGE_HEADER_RE.sub("", text or "")
    t = CHART_STATE_RE.sub("", t)
    t = MEMOIR_NOTE_RE.sub("", t)
    t = SOURCE_NOTE_RE.sub("", t)
    t = strip_vendor_noise(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _split_marked_text(text: str) -> list[tuple[str, str, float | None]]:
    """把一段带小问标记的文本切成 [(标记, 正文, 分值)]。"""
    t = _clean(text or "")
    if not t:
        return []
    marks: list[tuple[int, int, str, float | None]] = []
    for m in SUBQ_ANY_RE.finditer(t):
        start = m.start()
        # 标记必须在行首或空白之后（避免「回答问题1至问题3」被当成标记）
        if start > 0 and t[start - 1] not in "\n\r\t 【（([":
            continue
        num = m.group("n1") or m.group("n2") or m.group("n3") or m.group("n4") or ""
        raw_score = m.group("s1") or m.group("s3") or m.group("s4")
        score: float | None = None
        if raw_score:
            try:
                score = float(raw_score)
            except ValueError:
                score = None
        marks.append((start, m.end(), f"问题{num}" if num else "问题", score))
    if not marks:
        return []
    out: list[tuple[str, str, float | None]] = []
    for i, (start, end, label, score) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(t)
        body = t[end:stop].strip()
        body = re.sub(r"^[：:]\s*", "", body)
        if not body:
            continue
        out.append((label, body, score))
    return out


def _loads_loose(text: str):
    """宽松 JSON 解析（上游手写 JSON 常带尾逗号 / 单引号 / 裸换行）。"""
    try:
        return json.loads(text)
    except ValueError:
        pass
    t = re.sub(r",\s*([}\]])", r"\1", text)
    try:
        return json.loads(t)
    except ValueError:
        pass
    t2 = re.sub(r"(?<![\w\\])'([^'\\]*)'", r'"\1"', t)
    try:
        return json.loads(t2)
    except ValueError:
        pass
    t3 = re.sub(r"[\x00-\x1f]", " ", t2)
    try:
        return json.loads(t3)
    except ValueError:
        return None


def _json_answer_for_block(
    blk: dict, own_key: str = "", single: bool = False
) -> list[tuple[str, str, str]]:
    """一个 JSON 对象 → [(小问 id, 答案, 类型)]。

    key 的三种含义：
      * 「1.1优点1」/「问题1.1」→ **小问号** → 答案归到这个小问；
      * 「用户访谈」这种**内容维度** → 整块算这一小问的答案；
      * value 是 dict → 外层是内容维度、内层是小问号 → 内层逐个归位。

    value 是 list（规管师「要点」数组）→ 拼成多行文本，不留 Python 列表字面量。
    """
    out: list[tuple[str, str, str]] = []
    for k, v in blk.items():
        kid = _json_key_target(k)
        if isinstance(v, dict):
            # 外层 key 不是小问号（「用户访谈」「补充服务级别跟踪表」…）
            # → 内层是**内容维度**不是小问 → 整块算这一小问的答案
            if not kid:
                body = _join_json_dict(v)
                if body:
                    out.append((own_key, body, "id"))
                continue
            body = _join_json_dict(v)
            if body:
                out.append((kid, body, "id"))
            continue
        if isinstance(v, list):
            body = "\n".join(str(x) for x in v if str(x).strip())
            if body:
                out.append((kid or own_key, body, "id"))
            continue
        out.append((kid or own_key, str(v), "id"))
    return out


# 内层 key 的优先级：「要点/答案」是正文，「关键词」只是辅助标签
_JSON_BODY_KEYS = ("要点", "答案", "作答要点", "内容", "说明", "依据", "结论", "分析")
_JSON_AUX_KEYS = ("关键词", "要点关键词", "keyword", "keywords", "采分点", "评分点")


def _join_json_dict(d: dict) -> str:
    """JSON 内层 dict → 文本（优先「要点/答案」，其次全部；跳过纯关键词标签）。"""
    primary: list[str] = []
    aux: list[str] = []
    for k, v in d.items():
        if isinstance(v, (list, tuple)):
            body = "\n".join(str(x) for x in v if str(x).strip())
        else:
            body = str(v)
        if not body.strip():
            continue
        if any(a in str(k) for a in _JSON_AUX_KEYS):
            aux.append(f"{k}：{body}")
        elif any(p in str(k) for p in _JSON_BODY_KEYS):
            primary.append(f"{k}：{body}")
        else:
            primary.append(f"{k}：{body}")
    if primary:
        return "\n".join(primary)
    return "\n".join(aux)


def _json_blocks(text: str) -> list[dict]:
    """从一段文本里抽出所有 JSON 对象块（支持 `1. {…}` `2. {…}` 编号串）。"""
    out: list[dict] = []
    s = text or ""
    i = 0
    n = len(s)
    while i < n:
        if s[i] != "{":
            i += 1
            continue
        depth = 0
        in_str = False
        esc = False
        j = i
        while j < n:
            ch = s[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
            j += 1
        if j >= n:
            break
        obj = _loads_loose(s[i: j + 1])
        if isinstance(obj, dict):
            out.append(obj)
        i = j + 1
    return out


def _json_key_target(key: str) -> str:
    """JSON key → 小问 id：「1.1优点1」→ "1.1"、「问题1.1」→ "1.1"、「1.2(1)」→ "1.2"。"""
    k = re.sub(r"\s+", "", str(key))
    m = re.match(r"^问题(\d+(?:\.\d+)*)", k)
    if m:
        return m.group(1)
    m = re.match(r"^(\d+(?:\.\d+)+)", k)
    if m:
        return m.group(1)
    m = re.match(r"^(\d+)", k)
    if m:
        return m.group(1)
    return ""


def _clean_answer_text(text: str) -> str:
    """参考答案净化：去检索残渣、去空壳标题、去 NUL、去底稿提示与付费墙残渣。"""
    t = strip_citations(clean_answer(text))
    t = DRAFT_NOTE_RE.sub("", t)
    t = PAYWALL_RE.sub("", t)
    # ① 「---」分隔线之后的内容（上游用它把答案与附加信息隔开）
    m = ANSWER_TAIL_RULE_RE.search(t)
    if m:
        t = t[: m.start()]
    # ② 明确的段标题
    m = ANSWER_TAIL_RE.search(t)
    if m:
        t = t[: m.start()]
    t = re.sub(r"^\s*```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```\s*$", "", t)
    return t.strip()

def _strip_chart_state(text: str) -> str:
    """去掉上游的「图表状态」转录说明（不是题目内容）。"""
    return CHART_STATE_RE.sub("", text or "")


def _is_answer_body(sq: dict) -> bool:
    """这个条目的 prompt 是不是**答案正文**（而不是题面）？

    三种判据（都要求长度够大，避免把短答案误判）：
      1. ref 是空壳「### 【参考答案】」而 prompt 不像问题 → 答案正文型；
      2. ref 为空而 prompt 不像问题 → 答案正文型；
      3. ref 归一化后**以 prompt 开头**（或反之）→ prompt 就是答案的前半段。
    """
    p = (sq.get("prompt") or "").strip()
    r = (sq.get("reference_answer") or "").strip()
    if not p:
        return False
    np_, nr = normalize(p), normalize(r)
    if len(np_) < ANSWER_BODY_MIN:
        return False
    if SHELL_ANSWER_RE.match(r):
        return not _looks_like_question(p)
    if not r:
        return not _looks_like_question(p)
    if len(nr) >= ANSWER_BODY_MIN and (nr.startswith(np_) or np_.startswith(nr)):
        return True
    return False


# ---------------------------------------------------------------- 单条记录解析


def parse_case_record(rec: dict) -> SoftCase | None:
    """一条上游 case 记录 → 一道大题（背景 + 小问）。

    返回 None 表示这条记录是占位内容（待补充 / 来源URL / 考点提纲），应丢弃。
    """
    desc = strip_memoir_prefix((rec.get("description") or "").strip())
    raw_subs = rec.get("subQuestions") or []
    title = (rec.get("title") or "").strip()

    # ① 整条是不是占位（待补充 / 来源URL / 考点提纲）
    texts = [desc]
    for sq in raw_subs:
        texts.append(sq.get("prompt") or "")
        texts.append(sq.get("reference_answer") or "")
    if is_placeholder_record(*texts):
        return None

    # ② 条目级占位剔除
    entries: list[dict] = []
    for sq in raw_subs:
        p = sq.get("prompt") or ""
        a = sq.get("reference_answer") or ""
        if is_placeholder_record(p, a):
            continue
        entries.append(sq)
    if not entries and not desc.strip():
        return None

    # ③ 背景里内嵌的题目与答案（分析师 2024 下那类：desc = 背景 + 【问题N】+ 参考答案）
    desc_bg, desc_pieces = _split_desc(desc)

    # ④ 逐条目拆小问（答案正文型条目不产生题面，只贡献答案）
    pieces: list[SoftSubQuestion] = list(desc_pieces)
    entry_pieces: list[list[SoftSubQuestion]] = []
    for sq in entries:
        if _is_answer_body(sq):
            entry_pieces.append([])
            continue
        subs = _split_entry(sq)
        entry_pieces.append(subs)
        pieces.extend(subs)
    pieces = _dedupe_pieces(pieces)
    if not pieces:
        return None

    # ⑤ 答案
    answers = _collect_answers(desc, entries, entry_pieces, background=desc_bg)
    _assign_answers(pieces, answers)

    images = _images_of(desc, entries)

    return SoftCase(
        title=title,
        no=_case_no(desc, title),
        background=desc_bg,
        sub_questions=pieces,
        source_id=str(rec.get("id") or ""),
        term=str(rec.get("term") or ""),
        images=images,
    )


def _split_desc(desc: str) -> tuple[str, list[SoftSubQuestion]]:
    """背景字段 → (背景, 内嵌的小问)。

    desc 里带 ≥2 个小问标记 → 说明它其实是「题目 + 答案」而不是纯背景。
    段内的「参考答案：…」也要剥掉（否则题干里直接带答案 = 泄题）。
    """
    pieces = _split_marked_text(desc)
    if len(pieces) < 2:
        return clean_case_description(_clean_text(desc)), []
    first = SUBQ_ANY_RE.search(_clean(desc))
    bg = clean_case_description(_clean_text(_clean(desc)[: first.start()] if first else desc))
    out: list[SoftSubQuestion] = []
    inline_answers: list[str] = []
    for label, body, score in pieces:
        body = _strip_chart_state(body)
        m = ANSWER_HEAD_INLINE_RE.search(body)
        if m:
            inline_answers.append(body[m.end():])
            body = body[: m.start()].strip()
        if len(_cjk(body)) < MIN_MARKED_CJK:
            continue
        out.append(
            SoftSubQuestion(
                label=label,
                score=score or _declared_score(body),
                text=_strip_leading_mark(_clean_text(body)),
            )
        )
    if out and inline_answers:
        _assign_answers(out, _split_answer_text("\n\n".join(inline_answers), expected=len(out)))
    return bg, out


def _split_entry(sq: dict) -> list[SoftSubQuestion]:
    """一个 subQuestions 条目 → 若干小问。

    题面里**内嵌答案**（「…\\n\\n参考答案：\\n\\n答案正文」）→ 先切开，
    题面归小问、答案归答案（否则学生看到的题干里直接带着答案 = 泄题）。
    """
    prompt = (sq.get("prompt") or "").strip()
    raw_label = _label_of(sq.get("question_label") or "")

    # 题面里带小问标记 → 按标记切（先切标记，再在每段里剥掉内嵌答案）
    pieces = _split_marked_text(prompt)
    if len(pieces) >= 2:
        subs: list[SoftSubQuestion] = []
        inline_answers: list[str] = []
        for label, body, score in pieces:
            body = _strip_chart_state(body)
            # 标记本身已经说明了「这是第几小问、多少分」→ 题面可以很短
            # （「问题1（6分）详细调研的步骤？」只有 7 个字）。
            # 这里用比 MIN_SUB_CJK 更宽松的门槛，否则这类小问会被整条丢掉。
            if len(_cjk(body)) < MIN_MARKED_CJK:
                continue
            # 段内可能自带答案（「…题干…\n\n参考答案：\n\n答案…」）
            m = ANSWER_HEAD_INLINE_RE.search(body)
            if m:
                inline_answers.append(body[m.end():])
                body = body[: m.start()].strip()
            subs.append(
                SoftSubQuestion(
                    label=label,
                    score=score or _declared_score(body),
                    text=_strip_leading_mark(_clean_text(body)),
                )
            )
        if subs:
            if inline_answers:
                _assign_answers(
                    subs,
                    _split_answer_text(
                        "\n\n".join(inline_answers), expected=len(subs)
                    ),
                )
            return subs
        # 全被长度门槛滤掉了（题面极短）→ 保留标记切分的结果，只是不当题面用
        return []

    # 没有标记：整条 = 一个小问
    inline_ans = ""
    m = ANSWER_HEAD_INLINE_RE.search(prompt)
    if m:
        inline_ans = prompt[m.end():]
        prompt = prompt[: m.start()].strip()
    body = _strip_chart_state(_strip_leading_mark(prompt))
    if not body or len(_cjk(body)) < MIN_SUB_CJK:
        return []
    label = raw_label or LABEL_PLAIN
    if label == WHOLE_LABEL:
        label = LABEL_PLAIN
    sub = SoftSubQuestion(
        label=label,
        score=_declared_score(body),
        text=_clean_text(body),
    )
    if inline_ans:
        _assign_answers([sub], _split_answer_text(inline_ans, expected=1))
    return [sub]


def _dedupe_pieces(pieces: list[SoftSubQuestion]) -> list[SoftSubQuestion]:
    """同题去重。

    上游同一道小问常常存了两份：
      * 背景字段里已经写了「【问题1】…【问题4】」全套题面，
        `subQuestions` 里又逐条存了一遍（网规师 2016 下「试题3」就是这种）——
        不去重的话卷上会出现 7 个小问（4+3），分值被摊薄到出现 **0 分小问**；
      * 一条题面型 + 一条答案正文型（正文相同、label 相同）。

    去重键：正文归一化相同，**或**小问标签相同（「问题1」出现两次 = 同一问）。
    保留正文更长的那份，答案取更全的。
    """
    out: list[SoftSubQuestion] = []
    for p in pieces:
        key = normalize(p.text)
        dup = next((q for q in out if normalize(q.text) == key), None)
        if dup is None and _sub_id(p.label):
            # 同标签也算重复（背景字段与 subQuestions 各存了一份）
            dup = next(
                (q for q in out if _sub_id(q.label) and _sub_id(q.label) == _sub_id(p.label)),
                None,
            )
        if dup is None:
            out.append(p)
            continue
        if len(p.text) > len(dup.text):
            dup.text = p.text
            dup.label = p.label
        if len(p.answer) > len(dup.answer):
            dup.answer = p.answer
        if dup.score is None and p.score is not None:
            dup.score = p.score
    return out


def _collect_answers(
    desc: str,
    entries: list[dict],
    entry_pieces: list[list[SoftSubQuestion]],
    background: str = "",
) -> list[tuple[str, str, str, int]]:
    """收集参考答案 → [(小问 id, 答案, 类型, 所属条目下标)]。

    来源：
      * 背景里内嵌的「参考答案」段；
      * 每个条目的 reference_answer；
      * **答案正文型条目的 prompt**（上游把答案存在 prompt 里）。

    类型：
      * `"id"`  —— key 是小问 id（可精确对上）；
      * `"num"`  —— key 是**顺序编号**（「1.」「2.」），只能按出现顺序配。

    **编号段只有在段数 == 该条目的小问数时才算「逐小问的答案」**，
    否则它只是答案内部的要点清单（架构师 2020「Redis缓存」：一道小问的答案里
    列了 6 种淘汰机制，切开就全毁了）。

    `background` 用来剔除答案里**重复的案例背景**（上游把背景+答案整段塞进
    reference_answer —— 那一段不是任何小问的答案，见 `_is_background_copy`）。
    """
    out: list[tuple[str, str, str, int]] = []

    def put(key: str, body: str, kind: str, owner: int) -> None:
        body = _clean_answer_text(body)
        if not body:
            return
        # 整段都是案例背景的副本 → 不是任何小问的答案
        if _is_background_copy(body, background):
            return
        # 论文范文被塞进了案例答案 → 与小问完全对不上，不要给
        if looks_like_essay_answer(body):
            return
        out.append((key, body, kind, owner))

    # 背景里内嵌的答案（背景不是某个条目 → owner = -1）
    m = ANSWER_HEAD_TEXT_RE.search(desc or "")
    if m:
        seg = desc[m.end():]
        for key, body, kind in _split_answer_text(seg, bg=background):
            put(key, body, kind, -1)

    for idx, sq in enumerate(entries):
        ra = (sq.get("reference_answer") or "").strip()
        lb = _label_of(sq.get("question_label") or "")
        own = _sub_id(lb)
        n_pieces = len(entry_pieces[idx]) if idx < len(entry_pieces) else 1
        prompt = (sq.get("prompt") or "").strip()

        # 答案正文型条目：prompt 就是答案（可能还带着别的小问的答案）
        if _is_answer_body(sq):
            for key, body, kind in _split_answer_text(
                prompt, own_key=own, expected=n_pieces, bg=background
            ):
                put(key, body, kind, idx)
            if ra and not SHELL_ANSWER_RE.match(ra):
                for key, body, kind in _split_answer_text(
                    ra, own_key=own, expected=n_pieces, bg=background
                ):
                    put(key, body, kind, idx)
            continue

        if not ra or SHELL_ANSWER_RE.match(ra):
            continue
        parts = _split_answer_text(
            ra, own_key=own, expected=n_pieces, bg=background
        )
        if parts:
            for key, body, kind in parts:
                put(key, body, kind, idx)
            continue
        # 整块答案（没有分条标记）：按条目 label 挂
        put(own, ra, "id", idx)
    return out



def _split_answer_text(
    text: str, own_key: str = "", expected: int = 1, bg: str = ""
) -> list[tuple[str, str, str]]:
    """参考答案 → [(小问 id, 答案, 类型)]。

    认得五种写法：
      * 「【问题1】…【问题2】…」；
      * 「#### 问题1\\n…」；
      * 「问题1：…」；
      * JSON 形态（`{"1.1优点1": "…"}` / 编号串 `1. {…}`）；
      * 编号段（`1. …\\n2. …`）。

    `own_key` 是这条答案**本身**所属的小问 id —— 答案里内嵌的后续小问
    （「…\\n\\n### 问题2\\n…」）会被切走分给问题2，而**开头那一段**属于
    own_key，不能丢（架构师 2020「数据库设计」就靠这一段保住问题1 的答案）。

    `expected` 是这条答案对应的小问数 —— 编号段数与它相等时才按编号切。

    `bg` 是这道大题的**背景正文**。上游有一批案例把「背景 + 全部小问的答案」
    整段塞进 reference_answer（网规师 2016 下就是），此时答案里第一个
    【问题N】**之前**的那一段是**背景的副本**，不是任何小问的答案 ——
    留着它会盖掉真正的小问答案（`_assign_answers` 取「同 id 里更长的那段」，
    背景往往比小问答案长 → 问题1 拿到背景当答案）。所以要按背景指纹剔掉。
    """
    t = _clean(text or "")
    if not t:
        return []

    # JSON 形态
    blocks = _json_blocks(t)
    if blocks:
        json_chars = sum(len(json.dumps(b, ensure_ascii=False)) for b in blocks)
        if json_chars >= 0.4 * len(re.sub(r"\s", "", t)):
            # **编号串 JSON**（`1. {…}\n2. {…}\n3. {…}`）—— 每段对应一道小问。
            # 上游把「一段编号 JSON」当成一道大题的答案：段号 1/2/3 与该大题
            # 的小问一一对应（规管师 2023 上半年「服务级别跟踪表」就是这种：
            # 段1 的 key 是「补充服务级别跟踪表」「优化建议」这种**内容维度**，
            # 不是小问号）。这种情况必须按**段序**配给小问（kind="num"），
            # 否则整段答案会被挂到 own_key 上，第 2/3 小问拿不到答案。
            segs = _split_number_segments(t)
            if len(segs) >= 2 and len(segs) == len(blocks):
                out_num: list[tuple[str, str, str]] = []
                for (num, seg_body), blk in zip(segs, blocks):
                    seg_out = _json_answer_for_block(blk, own_key=own_key)
                    body = "\n".join(x[1] for x in seg_out) if seg_out else seg_body
                    out_num.append((num, body, "num"))
                if out_num:
                    return out_num
            out: list[tuple[str, str, str]] = []
            for b in blocks:
                out.extend(_json_answer_for_block(b, own_key=own_key, single=True))
            if out:
                return out

    # 小问标题
    for rex in (
        ANS_HEAD_BRACKET_RE,
        ANS_HEAD_LINE_RE,
        ANS_HEAD_COLON_RE,
        ANS_HEAD_PAREN_RE,
    ):
        heads = list(rex.finditer(t))
        if not heads:
            continue
        lead = t[: heads[0].start()].strip()
        out = []
        if len(heads) >= 2:
            # lead 若是背景的副本 → 丢掉（它不是任何小问的答案）
            if lead and not _is_background_copy(lead, bg):
                out.append((own_key, lead, "id"))
            for i, m in enumerate(heads):
                key = m.group(1) or ""
                start = m.end()
                stop = heads[i + 1].start() if i + 1 < len(heads) else len(t)
                body = t[start:stop].strip()
                if body:
                    out.append((key, body, "id"))
            if out:
                return out
            continue
        # 只有一个标题：前面有正文、且标题指向**别的小问**时才切
        key = heads[0].group(1) or ""
        if lead and key and key != own_key:
            if not _is_background_copy(lead, bg):
                out.append((own_key, lead, "id"))
            body = t[heads[0].end():].strip()
            if body:
                out.append((key, body, "id"))
            if out:
                return out
            continue
        break

    # 编号段（答案是一串「1. …」「2. …」）—— 段数与小问数一致才逐题分
    segs = _split_number_segments(t)
    if segs and expected > 1 and len(segs) == expected:
        return [(k, b, "num") for k, b in segs]
    return []


def _is_background_copy(text: str, background: str) -> bool:
    """这段文字是不是案例背景的副本（上游把背景重复写进了参考答案）。

    判据：归一化后一方以另一方的**前 40 个字**开头（背景通常比小问答案长，
    所以只要看「短的那段是不是长的那段的前缀」即可）。
    """
    a = normalize(text or "")
    b = normalize(background or "")
    if len(a) < 20 or len(b) < 20:
        return False
    n = min(40, len(a), len(b))
    if n < 20:
        return False
    return a[:n] == b[:n]


def _split_number_segments(text: str) -> list[tuple[str, str]]:
    """答案 → [(编号, 段)]（行首「1.」「2.」且编号从 1 连续）。"""
    cands = [(m.start(), m.end(), int(m.group(1))) for m in ANS_NUM_SEG_RE.finditer(text)]
    if not cands:
        return []
    segs: list[tuple[int, int, int]] = []
    expect = 1
    for start, end, num in cands:
        if num == expect:
            segs.append((start, end, num))
            expect = num + 1
    if len(segs) < 2:
        return []
    out: list[tuple[str, str]] = []
    for i, (start, end, num) in enumerate(segs):
        stop = segs[i + 1][0] if i + 1 < len(segs) else len(text)
        body = text[end:stop].strip()
        if body:
            out.append((str(num), body))
    return out


def _assign_answers(
    pieces: list[SoftSubQuestion], answers: list[tuple]
) -> None:
    """把答案挂到小问上（精确 id → 前缀 → 编号段按顺序 → 兜底）。

    `answers` 的元素是 `(key, body, kind)` 或 `(key, body, kind, owner)` ——
    两种都接受（`_split_answer_text` 直接给 3 元组，`_collect_answers` 给 4 元组）。

    **编号段答案（「1.」「2.」）只能按出现顺序配，且只能配给还没答案的小问**
    —— 它们是「第几题」的序号，不是小问 id；混进 id 表会把「第 2 题的答案」
    挂到「问题2.2」上（错位）。
    """
    if not answers:
        return
    table: dict[str, str] = {}
    numbered: list[str] = []
    for item in answers:
        key, body, kind = item[0], item[1], item[2]
        if not key:
            continue
        if kind == "num":
            numbered.append(body)
            continue
        if len(body) > len(table.get(key, "")):
            table[key] = body
    used: set[str] = set()

    # ① id 精确匹配
    for p in pieces:
        sid = _sub_id(p.label)
        if not sid:
            continue
        hit = table.get(sid)
        if hit:
            p.answer = hit
            used.add(sid)
    # ② 前缀匹配（「1.1」的答案在 key「1.1优点1」下 → 已在 ① 命中，这里补 id 不一致的）
    for p in pieces:
        if p.answer:
            continue
        sid = _sub_id(p.label)
        if not sid:
            continue
        for key, body in table.items():
            if key in used:
                continue
            if key.startswith(sid) or sid.startswith(key):
                p.answer = body
                used.add(key)
                break
    # ③ 编号段答案按顺序补给还没答案的小问
    for p in pieces:
        if p.answer or not numbered:
            break
        p.answer = numbered.pop(0)
    # ④ 剩余答案按顺序兜底
    leftover = [item[1] for item in answers if not item[0]]
    for p in pieces:
        if p.answer or not leftover:
            break
        p.answer = leftover.pop(0)

    # ⑤ 答案里又抄了一遍题干 → 去掉重复的前缀
    for p in pieces:
        p.answer = _drop_restated_question(p.text, p.answer)


def _drop_restated_question(text: str, answer: str) -> str:
    """参考答案开头重复了题面 → 去掉重复部分（上游 PDF 抽取常见）。

    上游的答案 PDF 往往把**题目原文抄一遍**再写答案，而且抄的时候可能
    **从题面中间开始**（题面带「（4 分）」而答案里只剩「分）」）：
      题面：…（4 分）随着 DDoS 攻击…
      答案：分）随着 DDoS 攻击…  ←← 抄了一遍题面
      答案：对于蠕虫病毒的攻击，在爆发之初一般可以采用…
    抄题面不是泄题，但学生在报告页会看到**题目被重复一遍**，白占版面。

    做法：归一化后在「答案」与「题面」之间找最长公共片段（允许答案从题面
    中间开始），把它从答案开头切掉；切完剩下的太短就保留原样。
    """
    a = (answer or "").strip()
    t = (text or "").strip()
    if not a or not t:
        return a
    na, nt = normalize(a), normalize(t)
    if len(na) < 12 or len(nt) < 12:
        return a

    # 找「答案开头 == 题面某处后缀」的最长匹配
    best = 0
    for k in range(len(nt)):
        m = 0
        while m < len(na) and k + m < len(nt) and na[m] == nt[k + m]:
            m += 1
        if m > best:
            best = m
        if best >= len(na):
            break
    if best < 12:
        return a

    # 归一化下标 → 原串下标（cut 位置）
    cut = _norm_cut_index(a, best)
    rest = a[cut:].strip()
    return rest if len(rest) >= 8 else a


def _norm_cut_index(text: str, n_norm: int) -> int:
    """「原串前 n 个归一化字符」对应的原串下标（归一化会丢空白/转半角）。"""
    from app.core.case_split import _PUNCT_MAP, _PUNCT_RE

    count = 0
    for i, ch in enumerate(text):
        if ch.isspace():
            continue
        rep = _PUNCT_MAP.get(ch, ch)
        for c in rep:
            if count >= n_norm:
                return i
            count += 1
    return len(text)


def _images_of(desc: str, entries: list[dict]) -> list[str]:
    """大题里引用的图片 URL（去重保序）。

    用 `soft_assets.urls_in`（全站唯一的 URL 解析口径）：能认带括号的文件名
    （`q9(1).jpg`）与扩展名前的空格（`…-1-1 .jpg`）。
    """
    out: list[str] = []
    texts = [desc] + [(e.get("prompt") or "") for e in entries]
    for t in texts:
        for u in _image_urls_in(t or ""):
            if u not in out:
                out.append(u)
    return out


# ---------------------------------------------------------------- 期次归并


def parse_soft_case(records: list[dict]) -> list[SoftCase]:
    """一个期次的全部 case 记录 → 归并后的大题列表。

    归并口径：
      1. 同**大题序号**（试题一 / 试题1）的记录 → 同一道大题；
      2. 序号缺失时按**背景相似度**（>= 0.72）合并；
      3. 合并后小问按「题面归一化」去重（答案更全的胜出）。
    """
    cases: list[SoftCase] = []
    for rec in records:
        c = parse_case_record(rec)
        if c is None:
            continue
        target = _find_same_case(cases, c)
        if target is None:
            cases.append(c)
            continue
        _merge_case(target, c)
    for c in cases:
        relabel(c)
    return cases


def _find_same_case(cases: list[SoftCase], c: SoftCase) -> SoftCase | None:
    """找「同一道大题」的已有记录。

    **背景优先于题号** —— 上游的题号与背景经常对不上（分析师 2023 上半年：
    title 叫「试题1」的记录，描述里写的是「试题一（25分）」，而另一条 title 叫
    「试题一」的记录背景是电商平台系统 —— 两者题号相同但**根本不是同一道题**）。
    先按背景指纹判同源，判不出再退回题号。
    """
    # ① 背景高度相似 → 同一道大题（不同来源的同一道题）
    if c.background.strip():
        best: SoftCase | None = None
        best_ratio = 0.0
        for other in cases:
            if not other.background.strip():
                continue
            ratio = difflib.SequenceMatcher(
                None, normalize(c.background), normalize(other.background)
            ).ratio()
            if ratio > best_ratio:
                best, best_ratio = other, ratio
        if best is not None and best_ratio >= 0.72:
            return best
    # ② 背景判不出（两边都没有背景）→ 按题号
    if c.no is not None:
        for other in cases:
            if other.no is not None and other.no == c.no:
                return other
    return None


def _merge_case(target: SoftCase, other: SoftCase) -> None:
    """把另一条记录并进目标大题。"""
    if len(other.background) > len(target.background):
        target.background = other.background
    for u in other.images:
        if u not in target.images:
            target.images.append(u)
    for sq in other.sub_questions:
        key = normalize(sq.text)
        dup = next((s for s in target.sub_questions if normalize(s.text) == key), None)
        if dup is None:
            target.sub_questions.append(sq)
            continue
        if len(sq.answer) > len(dup.answer):
            dup.answer = sq.answer
        if dup.score is None and sq.score is not None:
            dup.score = sq.score


def relabel(case: SoftCase) -> None:
    """大题内的小问标签归一（去重、连号友好）。

    * 「问题1.1」「问题1.2」保留原样（层次清楚）；
    * 通用标签「问题」按出现顺序改成「问题1」「问题2」…，且不与已有序号冲突。
    """
    used: set[str] = set()
    for sq in case.sub_questions:
        lb = sq.label or LABEL_PLAIN
        if LABEL_DOTTED_RE.match(lb):
            used.add(lb)
    n = 0
    for sq in case.sub_questions:
        lb = sq.label or LABEL_PLAIN
        if LABEL_DOTTED_RE.match(lb):
            sq.label = lb
            continue
        if LABEL_SEQ_RE.match(lb):
            sid = _sub_id(lb)
            if sid and lb not in used:
                used.add(lb)
                sq.label = lb
                continue
        n += 1
        while f"问题{n}" in used:
            n += 1
        lb = f"问题{n}"
        used.add(lb)
        sq.label = lb


def strip_essay_leak(text: str) -> str:
    """论文题干净化：去掉「写作要点」「来源URL」「数据来源」「解析」等段落。

    **泄题段一律从标记处删到文末**（上游的这些段都在末尾），而不是只删那一行 ——
    「写作要点：」下面跟着的就是提纲，删一行等于没删。
    """
    t = text or ""
    m = ESSAY_LEAK_HEAD_RE.search(t)
    if m:
        t = t[: m.start()]
    return t.strip()


# 论文题里的「泄题/溯源段」起点（都在文末）
ESSAY_LEAK_HEAD_RE = re.compile(
    r"(?m)^[ \t]*(?:"
    r"写作要点[ \t]*[:：]?"
    r"|来源[ \t]*URL[ \t]*[:：]?"
    r"|数据来源[ \t]*[:：]?"
    r"|参考来源[ \t]*[:：]?"
    r"|论文素材参考[ \t]*[:：]?"
    r"|解析[ \t]*[:：]"
    r")"
)
# 论文题里的「问题：N.M」小问标记（论文是整篇题，不该有小问号）
ESSAY_SUBQ_MARK_RE = re.compile(r"(?m)^[ \t]*(?:问题|部题)[ \t]*[:：][ \t]*\d+(?:\.\d+)*[ \t]*$")
# 论文题开头的「试题N」行
ESSAY_TRIAL_NO_RE = re.compile(r"(?m)^[ \t]*试题[ \t]*[一二三四五六七八九十\d]{1,3}[ \t]*$")
# 论文题里的「请围绕…论题」之前的关键词残渣行（短、无句读）
_ESSAY_SHORT_LINE_RE = re.compile(r"^[ \t]*[一-鿿A-Za-z0-9（）()、，,·\-]{1,12}[ \t　]*$")
_ESSAY_SENTENCE_END_RE = re.compile(r"[。！？；：.!?;:]$")
# 论文题里真正的提问起点
_ESSAY_ASK_RE = re.compile(r"请围绕|请以|请就|论述|谈谈|结合")


def clean_essay_prompt(text: str, title: str = "") -> str:
    """论文题面清洗 → **正文**（不含标题；标题由调用方拼在最前）。

    上游论文题面（网规师最典型）长这样：

        试题1
        数据安全

          网络安全

          系统安全
          …
          <一堆空行>
          论数据中心信息网络系统安全风险评测和防范技术
          <正文>

          问题：1.1
          请围绕"论…"论题，依次对以下三个方面进行论述。

    落到平台上学生看到的是一堆标签和空行 —— 全部剥掉，只留正文。
    """
    t = text or ""

    # ① 泄题/溯源段 → 删到文末
    t = strip_essay_leak(t)

    # ② 「问题：N.M」小问标记行（论文是整篇题，不该有小问号）
    t = ESSAY_SUBQ_MARK_RE.sub("", t)

    # ③ 「试题N」行
    t = ESSAY_TRIAL_NO_RE.sub("", t)

    # ④ 开头的关键词残渣（连续短行、无句读；后面才是正文）
    lines = t.split("\n")
    i = 0
    run = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        if _ESSAY_SENTENCE_END_RE.search(s):
            break
        if not _ESSAY_SHORT_LINE_RE.match(s):
            break
        run += 1
        i += 1
    if run >= 2:
        rest = "\n".join(lines[i:]).strip()
        # 后面是正经长句（正文）→ 前面那一堆短行是残渣
        if rest and len(rest.split("\n")[0]) > 12:
            lines = lines[i:]
    t = "\n".join(lines)

    # ⑤ 收尾：压掉多余空行、行尾空白与残留的 NBSP 空行
    t = t.replace("\xa0", " ")
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"^ +$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = t.strip()

    # ⑥ 正文开头若就是标题（上游 prompt 自带标题）→ 去掉，交给调用方统一拼
    if title:
        head = t.split("\n", 1)[0].strip()
        if head.rstrip(" 　") == title.strip().rstrip(" 　"):
            t = t.split("\n", 1)[1].strip() if "\n" in t else ""
        elif t.strip().startswith(title.strip()) and len(t) > len(title):
            t = t[len(title):].lstrip("\n 　")
    return t.strip()
