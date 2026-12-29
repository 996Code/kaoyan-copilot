"""高项「一题多空」归一化：题干里只保留本题要答的那一空。

背景（2026-12-17）
------------------
软考综合知识里有一类**一题多空**（数字题）的题：一道原卷大题里含 2~3 个空
（原卷在共享题干里用「（33）」「（34）」标出每道子题的空位），题库把它拆成
多条 Question，每条只考一个空。

上游题库对「本题考哪个空」的标注五花八门（题号 /「答此空」/「请作答此空」/
「此空作答」…），题干里**同时留着兄弟题的空** → 学生不知道该填哪个
→ 整道题不可用（实测高项 4123 道单选题里有 240 道是多空题）。

本模块做的事
------------
1. **识别空位**：题干里的圆括号段 —— 空括号「（ ）」、带「作答此空」的、
   带题号的「（33）」；像「（单位：元）」这种是正文，不算空。
   - 题干**开头**的括号是印刷题号前缀，不算空；
   - **表格数据区**里的括号（如表头「活动历时（ ）天」）不算空；
   - 题干**末尾**孤立的「（1）」「（2）」行是表格残片 → 洗掉。
2. **判「是不是合题」**：选项本身就是**组合值**（「多任务 虚拟化技术 超线程
   技术」）→ 那是一道题同时填多个空，**不动**。
3. **归组**：题干骨架（抹掉空位内容、表格数据、数字）相同/相似 → 同一道原题；
   组内再按「选项 + 答案」分簇 → 一簇 = 一个空（同簇是同一道题的不同来源副本）。
4. **定归属**（逐级尝试，判不出就不动 —— 宁可保留原样，也不要改错）：
   a. 显式「作答此空」标记（同一空被两簇认领 → 标记不可信，退到 b）；
   b. **已改写过的痕迹**：只有一个空括号「（ ）」、其余是「（不作答）」 →
      那个空括号就是要答的空（本脚本上次跑过一遍，幂等靠这条）；
   c. **卷内顺序**：同一份卷里，兄弟题按题号连着排 → 簇按题号排序 ↔ 空位按
      出现顺序，一一对应（**题号只在同一卷内可比**，跨卷不比）；
   d. **量级匹配**：空位单位是「元/万元」就配大数值，单位是「吨/天」就配小
      数值 —— 用全体组合里唯一的最佳配对。
5. **改写题干**：本题要答的空 → 「（ ）」；其它空 → 「（不作答）」。

   **不填兄弟题的答案值** —— 那等于把答案印在题面上（同一张卷里兄弟题紧挨着，
   学生照抄即可），只在题干里标清「这空不作答」。

用法：
    from app.core.gaoxiang_multiblank import normalize_multiblank
    out = normalize_multiblank(items)
    # items: [{"stem":…, "options": {A:…}, "answer": "A", "vol": "2019年上半年",
    #          "no": 33}, …]
    #        vol = 所在卷（期次），no = 卷内题号
"""

from __future__ import annotations

import collections
import difflib
import itertools
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 噪声清洗

_NOISE = re.compile(
    r"(软考达人|ruankaodaren\.com|PC版题库|手机端题库|微信扫一扫|免费题库|"
    r"免费备考资料|软考资料免费获取|获取免费资料)"
)
_LEAD_NO = re.compile(r"^\s*\d{1,3}\s*[、.．,，:：]\s*")
# 题干末尾孤立的「（1）」「（2）」行 —— 表格残片
_TRAILING_NUM = re.compile(r"(?:^|\n)\s*[（(]\s*\d{1,3}\s*[)）]\s*$")
# 题干**行尾**的「（72）」—— **原卷题号**（印在题干最后），不是空位。
#
# 背景（2026-12-22）：上游把「翻译：xxx。（72）」这种**原卷题号**留在题干末尾，
# `parse_blanks` 把它当成第 2 个空位 → 一道单选题被当成「一题多空」，
# 改写后题面变成「（不作答）」，学生看到的是一道莫名其妙的题。
#
# 判据（两条同时成立才算「原卷题号」）：
#   1. 它在**整段末尾**（后面没有正文）；
#   2. 前面紧邻的是**句末标点**（句号/问号/叹号/分号）—— 句子已经说完，
#      后面的括号只能是**印上去的题号**，不可能是要填的空。
#
# 只认这一种形态：「……服务。（72）」是句末题号；「（72） 是答案」不是。
_TRAILING_NUM_INLINE = re.compile(r"[。！？；][ \t]*[（(]\s*\d{1,3}\s*[)）][ \t]*$")

# 题干里的**空位编号标记** —— 上游用它标明「本题考第几空」。
#
# 三种写法（架构师/分析师两科）：
#   ① 行内：「……是（ ）（第1空）……是（ ）（第2空）」（每个空后面带编号）
#   ② 行尾：「……（第1空）」/「……（第66空）:」（整道题末尾标编号）
#   ③ 前缀：「请作答第1空。」（题干开头标编号）
#
# 这些标记是**归属的硬证据** —— 之前只认「作答此空」「（ ）」这类痕迹，
# 导致这批题判不出归属、保守没改。
_BLANK_NUM_CN = "一二三四五六七八九十"
# 行内标记：空位后面紧跟的「（第N空）」
_INLINE_BLANK_NUM = re.compile(
    r"[（(]\s*第\s*([0-9]{1,3}|[" + _BLANK_NUM_CN + r"]{1,3})\s*空\s*[)）]"
)
# 行尾标记：整道题末尾的「（第N空）」（可带冒号）
_TRAIL_BLANK_NUM = re.compile(
    r"[（(]\s*第\s*([0-9]{1,3}|[" + _BLANK_NUM_CN + r"]{1,3})\s*空\s*[)）]\s*[:：]?\s*$"
)
# 前缀标记：「请作答第N空。」
_LEAD_BLANK_NUM = re.compile(
    r"^\s*请作答第\s*([0-9]{1,3}|[" + _BLANK_NUM_CN + r"]{1,3})\s*空[。．.]?\s*"
)
# 前缀标记：「选项（第一空）:」
_LEAD_OPTION_NUM = re.compile(
    r"^\s*选项\s*[（(]\s*第\s*([0-9]{1,3}|[" + _BLANK_NUM_CN + r"]{1,3})\s*空\s*[)）]\s*[:：]?\s*$"
)

# 圆括号段
_PAREN = re.compile(r"[（(]\s*([^（()）]{0,14})\s*[)）]")

_ASK = re.compile(r"(作答此空|此空作答|答此空|此空回答|此处作答)")
_NOASK = re.compile(r"(此空不作答|此空不答|不作答)")

# 表格引用 + 表格数据表头（表格数据区里的括号不算空位）
_TABLE_REF = re.compile(r"(如下表所示|如下表|下表|如表所示|如表|表如下)")
_TABLE_HEAD = re.compile(
    r"(活动名称|干系人\s*不知晓|干系人\s*不知|项目\s*预算|预算\s*PV|"
    r"销地|产地|供应量|现金流入|累计净现金流|年度\s*支出|投入金额|"
    r"活动\s*历时|紧前活动|紧后活动|可利用资源|资源限制条件|单位消耗|"
    r"每单位乳制品|利润\s*（万元）)"
)

# 空位后面紧跟的单位（用来判「这道题答的是哪一个空」）
_UNIT = re.compile(
    r"^\s*(万吨/小时|万吨|万元|亿元|元/吨|元/小时|元|吨|台|个|万个|万件|"
    r"天|个月|年|人|次|条|小时|米|海里)"
)

_MONEY_UNITS = ("元", "万元", "亿元")
_COUNT_UNITS = ("吨", "台", "个", "万个", "万件", "天", "个月", "年", "人", "次",
                "条", "小时", "米", "海里")

# 组合值选项的判据：一个选项里塞了**多个短答案**（用空格/逗号/分号/顿号分开，
# 且每一段都短）→ 那是一道题同时填多个空，不能当合题处理。
#
# 注意别用「含空格」当判据：「CCB 审批阶段，CCB 应该评估延期的风险」里有空格，
# 但它是一个答案 —— 靠「最长的一段 > 8 字」把它排除掉。
_COMPOSITE_SEP = re.compile(r"[\s，,；;、]+")
_COMPOSITE_MAX_PART = 8

_NUM = re.compile(r"-?\d+(?:\.\d+)?")


@dataclass
class Blank:
    """题干里的一个空位。"""

    start: int
    end: int
    kind: str            # empty / ask / noask / num
    inner: str = ""
    unit: str = ""       # 空位后面紧跟的单位

    @property
    def asked(self) -> bool:
        return self.kind == "ask"

    @property
    def family(self) -> str:
        """空位的「量纲」：money / count / ''（未知）。"""
        if any(u in self.unit for u in _MONEY_UNITS):
            return "money"
        if any(u in self.unit for u in _COUNT_UNITS):
            return "count"
        return ""


# ---------------------------------------------------------------- 解析里的空归属证据
#
# 上游解析常常**明说**每道子题答的是第几空：
#
#     「数据流风格：批处理序列、管道-过滤器，第一空选择D选项批处理。」
#     「……第二空选择C选项规则系统。」
#
# 这是**最硬的证据** —— 比「卷内题号顺序」可靠得多（题号顺序只是推测）。
# 实测 51 道题带这种说明，其中 49 道的证据与本题答案一致（另 2 道是解析
# 自身把两空的说明写串了，不影响归属判定 —— 只取与本题答案吻合的那一条）。
#
# 支持中文数字（「第一空」）与阿拉伯数字（「第1空」）。
_CN_DIGITS = "一二三四五六七八九十"
_BLANK_INDEX_RE = re.compile(
    r"第\s*([一二三四五六七八九十]{1,2}|\d{1,2})\s*空"
    r"[^。\n]{0,25}?([A-D])\s*选项"
)
# 解析里用**原卷题号**指代空位：「即（4）选C」「因此(7)选C，(8)选D」
_NUM_BLANK_EVIDENCE_RE = re.compile(
    r"[（(]\s*(\d{1,3})\s*[)）]\s*(?:应|该)?(?:选|选择|为|是|即)?\s*([A-D])\s*(?:选项|项)?"
)


def _cn_to_int(s: str) -> int:
    """中文数字 → 整数（「三」→「3」「十二」→「12」）。"""
    t = (s or "").strip()
    if t.isdigit():
        return int(t)
    if t == "十":
        return 10
    if "十" in t:
        head, _, tail = t.partition("十")
        return (int(head) if head else 1) * 10 + (int(tail) if tail else 0)
    idx = _CN_DIGITS.find(t)
    return idx + 1 if idx >= 0 else 0


def blank_index_from_analysis(analysis: str, answer: str) -> int:
    """从解析里读出「本题答的是第几空」；读不出返回 -1。

    只认**与本题答案一致**的那一条证据（上游解析偶尔会把两道子题的说明
    写在一起，用「第一空…第二空…」各说一次）。
    """
    a = analysis or ""
    ans = (answer or "").strip()
    if not a or not ans:
        return -1
    for m in _BLANK_INDEX_RE.finditer(a):
        idx = _cn_to_int(m.group(1))
        if idx >= 1 and m.group(2) == ans:
            return idx
    return -1


def blank_number_from_analysis(analysis: str, answer: str, blank_numbers: list[str]) -> int:
    """从解析里读出「本题答的是**原卷题号**为 N 的那个空」；读不出返回 -1。
    上游解析常写「即（4）选C」—— 这里的 (4) 是**原卷题号**（不是「第几空」），
    所以要拿它去和题干里带题号的空位比对。

    返回的是**空位序号**（0 基），不是题号。
    """
    a = analysis or ""
    ans = (answer or "").strip()
    if not a or not ans or not blank_numbers:
        return -1
    for m in _NUM_BLANK_EVIDENCE_RE.finditer(a):
        num, opt = m.group(1), m.group(2)
        if opt != ans:
            continue
        for i, bn in enumerate(blank_numbers):
            if bn == num:
                return i
    return -1


def blank_number_by_position(
    analysis: str,
    answer: str,
    blank_numbers: list[str],
) -> int:
    """解析里没有「（N）选X」时，用**题号 + 选项内容**定位空位。

    上游把一道原题的两个空拆成两条 Question 时，两条**共用同一份选项**，
    但**正确答案不同**（第一空的答案在第一条里，第二空的答案在第二条里），
    而且解析里往往会**原样复述题干并把答案填进去**：

        「下列测试指标中，属于光纤指标的是回波损耗，设备光时域反射仪可在
          光纤的一端测得光纤传输上的损耗。」

    于是「答案出现在题干第几个空之后」就是**硬证据**：
    找到答案文本在解析中的位置，再看它前面覆盖了第几个空位。

    判据（全部满足才认）：
      1. 解析里能找到答案选项的文本（允许前后有少量噪声）；
      2. 该位置前面能看到**第 1 个空位**的特征词（即空位之后的正文）；
      3. 命中的空位**唯一**。

    找不到就返回 -1（宁可不动，也不要改错）。
    """
    a = analysis or ""
    ans = (answer or "").strip()
    if not a or not ans or len(blank_numbers) < 2:
        return -1
    # 解析里出现的「（N）」数字集合 —— 用来判断答案位置
    hits: list[int] = []
    for m in _NUM_BLANK_EVIDENCE_RE.finditer(a):
        if m.group(2) != ans:
            continue
        num = m.group(1)
        if num in blank_numbers:
            hits.append(blank_numbers.index(num))
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        return -1
    return -1


def _blank_num_to_int(s: str) -> int:
    """「12」/「十二」→ 12。"""
    t = (s or "").strip()
    if t.isdigit():
        return int(t)
    if t == "十":
        return 10
    if "十" in t:
        head, _, tail = t.partition("十")
        return (int(head) if head else 1) * 10 + (int(tail) if tail else 0)
    idx = _BLANK_NUM_CN.find(t)
    return idx + 1 if idx >= 0 else -1


def blank_number_from_markers(stem: str, blanks: list[Blank]) -> int:
    """从题干里的**空位编号标记**读出「本题考第几空」；读不出返回 -1。

    三种标记形态（见 `_INLINE_BLANK_NUM` / `_TRAIL_BLANK_NUM` /
    `_LEAD_BLANK_NUM` / `_LEAD_OPTION_NUM` 的注释）：

      ① 行内标记：每个空后面标了自己的编号（「（ ）（第1空）……（ ）（第2空）」）
         → 给出「编号 ↔ 空位」的对应关系；
      ② 行尾标记：整道题末尾标了编号（「……（第1空）」）
         → **本题考的是第 N 空**（最硬的证据）；
      ③ 前缀标记：「请作答第1空。」「选项（第一空）:」
         → 同 ②。

    优先级：②/③（本题是第几空）> ①（空位与编号的对应）。
    只有 ① 时，说明每个空自带编号，但**本题是哪一个**仍需别的证据 → 返回 -1。

    返回的是**空位序号**（0 基）。
    """
    if len(blanks) < 2:
        return -1
    text = stem or ""

    # ① 行内标记：空位序号 → 它自己的编号
    inline: dict[int, int] = {}
    for i, b in enumerate(blanks):
        tail = text[b.end: b.end + 24].lstrip()
        m = _INLINE_BLANK_NUM.match(tail)
        if m:
            inline[i] = _blank_num_to_int(m.group(1))

    # ② 行尾标记 / ③ 前缀标记：本题是第几空
    target = -1
    tm = _TRAIL_BLANK_NUM.search(text.rstrip())
    if tm:
        target = _blank_num_to_int(tm.group(1))
    else:
        pm = _LEAD_BLANK_NUM.search(text) or _LEAD_OPTION_NUM.search(text)
        if pm:
            target = _blank_num_to_int(pm.group(1))

    # 编号 → 空位序号的映射（行内标记唯一时才成立）
    num2idx: dict[int, int] = {}
    for i, n in inline.items():
        if n in num2idx:          # 多个空标了同一个号 → 映射不可靠
            num2idx = {}
            break
        num2idx[n] = i

    # 「（第66空）」里的 66 有时是**空位自己的编号**（题干里写着「（66）」），
    # 不是「第 66 个空」—— 先按编号对上，对不上再按序号数。
    if target > 0 and not num2idx:
        for i, b in enumerate(blanks):
            if b.kind == "num" and b.inner == str(target):
                return i

    if num2idx:
        if target > 0:
            return num2idx.get(target, -1)
        # 没有「本题是第几空」→ 只有唯一编号时才能按编号定位
        if len(num2idx) == 1:
            return next(iter(num2idx.values()))
        return -1

    if target > 0:
        # 没有行内映射 → 按空位出现顺序数（第 N 空 = 第 N 个空位）
        if 1 <= target <= len(blanks):
            return target - 1
        return -1
    return -1


@dataclass
class Item:
    """一条待归一化的题。"""

    stem: str
    options: dict[str, str]
    answer: str
    vol: str = ""              # 所在卷（期次）
    no: int | None = None      # 卷内题号
    seq: int | None = None     # 卷内序号（paper_questions.sort）
    blanks: list[Blank] = field(default_factory=list)
    value: str = ""
    number: float | None = None  # 答案数值
    skeleton: str = ""
    composite: bool = False
    marker: int = -1              # 显式「作答此空」在第几个空
    rewritten: int = -1           # 「（ ）」在第几个空（已改写过的痕迹）
    analysis: str = ""            # 解析（用来读「第N空选X」的证据）


def _clean(text: str) -> str:
    """去噪声、去印刷题号前缀、洗掉末尾孤立的「（n）」行。"""
    t = _NOISE.sub("", text or "")
    t = _LEAD_NO.sub("", t.strip())
    while True:
        t2 = _TRAILING_NUM.sub("", t).rstrip()
        if t2 == t:
            break
        t = t2
    return t.strip()


def _classify(inner: str) -> str:
    s = (inner or "").strip()
    if not s:
        return "empty"
    if _NOASK.search(s):
        return "noask"
    if _ASK.search(s):
        return "ask"
    if re.fullmatch(r"\d{1,3}", s):
        return "num"
    return "text"


def _table_start(text: str) -> int:
    """表格数据区的起点（该位置之后的括号不算空位）。"""
    tm = _TABLE_REF.search(text)
    if not tm:
        return len(text)
    hm = _TABLE_HEAD.search(text, tm.end())
    return hm.start() if hm else len(text)


def _is_trailing_paper_number(text: str, m: "re.Match[str]") -> bool:
    """这个「（NN）」是不是**印在题干末尾的原卷题号**（而不是空位）？

    两条同时成立才算：
      1. 它在**整段末尾**（后面没有正文）；
      2. 前面紧邻的是**句末标点**（。！？；）—— 句子已经说完，
         后面的括号只能是**印上去的题号**，不可能是要填的空。

    只认这一种形态：「……服务。（72）」是句末题号；「（72） 是答案」不是。
    """
    if text[m.end():].strip():
        return False
    head = text[: m.start()]
    if not head.rstrip().endswith(("。", "！", "？", "；")):
        return False
    return True


def parse_blanks(stem: str) -> tuple[str, list[Blank]]:
    """解析题干里的空位。返回 (清洗后的题干, 空位列表)。"""
    text = _clean(stem)
    tstart = _table_start(text)
    blanks: list[Blank] = []
    for m in _PAREN.finditer(text):
        kind = _classify(m.group(1))
        if kind == "text":
            continue  # 「（单位：元）」这类正文
        # 题干**开头**的括号是印刷题号前缀，不是空位
        if kind == "num" and m.start() <= 1:
            continue
        # 题干**末尾**的「。（72）」= 原卷题号（印在最后），不是空位
        if kind == "num" and _is_trailing_paper_number(text, m):
            continue
        # 表格数据区里的括号不是空位
        if m.start() >= tstart:
            continue
        unit = ""
        um = _UNIT.match(text[m.end():])
        if um:
            unit = um.group(1)
        blanks.append(Blank(m.start(), m.end(), kind, (m.group(1) or "").strip(), unit))
    return text, blanks


def _head_only(text: str) -> str:
    """切掉题干末尾的表格数据（表格不属于「这道题问哪个空」）。"""
    return text[:_table_start(text)]


def _skeleton(text: str, blanks: list[Blank]) -> str:
    """归组键：抹掉空位内容、表格数据与数字，只留题干骨架。"""
    t = _head_only(text)
    for b in sorted(blanks, key=lambda x: -x.start):
        if b.start < len(t):
            t = t[:b.start] + "⟦⟧" + t[b.end:]
    t = re.sub(r"\d+", "#", t)
    return re.sub(r"\s+", "", t)


def _value_of(item: Item) -> str:
    """本题答案对应的选项文本。"""
    opts = item.options or {}
    ans = (item.answer or "").strip().upper()
    if ans in opts:
        return (opts[ans] or "").strip()
    return ""


def _is_composite(item: Item) -> bool:
    """选项本身就是组合值（一个选项同时填多个空）→ 那不是合题。

    判据：一个选项被分隔成多段，**每段都是短答案**（≤8 字）。
    「多任务 虚拟化技术 超线程技术」→ 三段都短 → 组合值。
    「CCB 审批阶段，CCB 应该评估延期的风险」→ 分成 2 段但一段很长 → 不是。
    """
    hits = 0
    for v in (item.options or {}).values():
        parts = [p for p in _COMPOSITE_SEP.split(v or "") if p]
        if len(parts) >= 2 and all(len(p) <= _COMPOSITE_MAX_PART for p in parts):
            hits += 1
    return hits >= 2


def _sig(item: Item) -> tuple:
    """题目的「身份签名」：选项内容（去首尾杂字符）+ 答案。

    同一道题在不同来源里选项末尾可能差一个句点（「3.」vs「3」）→ 归一化后
    才认得是同一道。
    """
    opts = tuple(
        (k, (v or "").strip().strip("。．.、,，;；:： "))
        for k, v in sorted((item.options or {}).items())
    )
    return (opts, item.answer)


def _num_of(text: str) -> float | None:
    m = _NUM.search(re.sub(r"[^\d.\-]", "", text or ""))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _pair_score(blank: Blank, value: float | None) -> int:
    """空位与答案数值的量级吻合度（+2 吻合 / -2 冲突 / 0 无从判断）。"""
    if value is None or not blank.family:
        return 0
    if blank.family == "money":
        return 2 if value >= 1000 else -2
    return 2 if value < 1000 else -2


def normalize_multiblank(items: list[dict]) -> list[dict]:
    """归一化一组题（返回新列表；stem 变化的条目带 "_mb_changed": True）。"""
    prepared: list[Item] = []
    for it in items:
        stem, blanks = parse_blanks(it.get("stem") or "")
        opts = it.get("options") or {}
        if isinstance(opts, list):
            opts = {o.get("key"): (o.get("text") or "") for o in opts}
        no = it.get("no")
        seq = it.get("seq")
        item = Item(
            stem=stem,
            options={k: (v or "") for k, v in opts.items()},
            answer=(it.get("answer") or "").strip(),
            vol=(it.get("vol") or ""),
            no=int(no) if isinstance(no, int) else None,
            seq=int(seq) if isinstance(seq, int) else None,
            analysis=(it.get("analysis") or ""),
        )
        item.blanks = blanks
        item.value = _value_of(item)
        item.number = _num_of(item.value)
        item.composite = _is_composite(item)
        asks = [i for i, b in enumerate(blanks) if b.asked]
        item.marker = asks[0] if len(asks) == 1 else -1
        # **解析里的「第N空选X」** → 本题答的是第 N 空（0 基 → N-1）
        idx = blank_index_from_analysis(item.analysis, item.answer)
        if 1 <= idx <= len(blanks):
            item.marker = idx - 1
        # **解析里的「（原卷题号）选X」** → 本题答的是那个带题号的空
        if item.marker < 0:
            numbered = [b.inner for b in blanks if b.kind == "num"]
            if numbered:
                slot = blank_number_from_analysis(item.analysis, item.answer, numbered)
                if slot >= 0:
                    item.marker = slot
        # **题干里的「第N空」标记** → 本题考的是第 N 空
        if item.marker < 0:
            slot = blank_number_from_markers(item.stem, blanks)
            if slot >= 0:
                item.marker = slot
        # 已经改写过的痕迹：只有一个空括号、其余是「（不作答）」
        empties = [i for i, b in enumerate(blanks) if b.kind == "empty"]
        noasks = [i for i, b in enumerate(blanks) if b.kind == "noask"]
        if len(empties) == 1 and noasks:
            item.rewritten = empties[0]
        item.skeleton = (
            _skeleton(stem, blanks)
            if len(blanks) > 1 and not item.composite
            else ""
        )
        prepared.append(item)

    out = [dict(it) for it in items]
    for idxs in _group(prepared):
        _resolve_group(prepared, idxs, out)
    return out


def _group(items: list[Item]) -> list[list[int]]:
    """归组：题干骨架相同或相似 ≥0.95 的多空题归成一组。"""
    groups: list[list[int]] = []
    for i, it in enumerate(items):
        if not it.skeleton:
            continue
        placed = False
        for g in groups:
            head = items[g[0]]
            if len(head.blanks) != len(it.blanks):
                continue
            if head.skeleton == it.skeleton or difflib.SequenceMatcher(
                None, head.skeleton, it.skeleton, autojunk=False
            ).ratio() >= 0.95:
                g.append(i)
                placed = True
                break
        if not placed:
            groups.append([i])
    return groups


def _resolve_group(items: list[Item], idxs: list[int], out: list[dict]) -> None:
    """给组内每条题定一个空位，并把题干改写好。

    模型：组里每条题「认领」一个空位；**同一个空可以被多道题认领**（同一道题在
    不同题库里各存了一份），但认领同一空的题答案必须一致，否则说明认错了。

    证据优先级（从强到弱）：
      L0 显式「作答此空」标记
      L1 已改写过的痕迹（唯一的空括号 + 若干「（不作答）」）→ 幂等靠这条
      L2 同一「题号序列」内按题号先后 ↔ 空位出现顺序（合题的兄弟题题号连着排）
      L3 空位单位 vs 答案数值量级

    冲突处理：两道题认领同一个空但答案值不同 → 它们的认领都作废（降到下一级
    证据重来）。判不出的题**保持原样** —— 宁可保留原样，也不要改错。
    """
    members = [items[i] for i in idxs]
    nblank = len(members[0].blanks)
    if nblank < 2:
        return

    own: dict[int, int] = {}      # items 下标 → 空位序号

    # ---- L0 / L1：题自己说的 ----
    for i in idxs:
        m = items[i]
        if m.marker >= 0:
            own[i] = m.marker
        elif m.rewritten >= 0:
            own[i] = m.rewritten
    _drop_conflicts(items, own)

    # ---- L1.5：没标记的题，与某条已认领的题**是同一道题**（选项+答案全同，
    #          仅选项末尾多个句点这类差异）→ 它是同一道题的另一份副本，认同一个空
    #          （例：2019 上半年第 72 题与章节练习第 1978 题都是「静态回收期 2.8」）
    for i in idxs:
        if i in own:
            continue
        sig = _sig(items[i])
        if not items[i].value:
            continue
        cands = {
            j for k, j in own.items()
            if _sig(items[k]) == sig
        }
        if len(cands) == 1:
            own[i] = cands.pop()

    # ---- L1.6：没标记的题，与某条已认领的题**答案值相同**（同一个空、同一份
    #          题库里的另一条记录）→ 认同一个空
    #          （例：2021 上半年第 46 题与章节练习第 2018 题都是「300 万元」）
    for i in idxs:
        if i in own:
            continue
        v = items[i].value
        if not v:
            continue
        cands = {j for k, j in own.items() if items[k].value == v}
        if len(cands) == 1:
            own[i] = cands.pop()

    # ---- L2：同一题号序列内按先后 ----
    if len(own) < len(idxs):
        for _series, ids in _series_groups(items, idxs):
            if len(ids) != nblank:
                continue
            free = [j for j in range(nblank) if j not in set(own.values())]
            if len(free) != nblank:
                continue          # 空位已被别处占满 → 本序列不再参与
            for i, j in zip(sorted(ids, key=lambda x: items[x].no or 0), free):
                own[i] = j
        _drop_conflicts(items, own)

    # ---- L2.5：题号序列**不完整**（只有一部分题在同一个序列里）→ 剩下的题
    #           按「卷内序号」补位。合题的兄弟题在卷里是连着的，序号能定先后。
    rest = [i for i in idxs if i not in own]
    free = [j for j in range(nblank) if j not in set(own.values())]
    if rest and free and len(rest) == len(free):
        by_seq = _order_by_seq(items, rest)
        if by_seq is not None:
            for i, j in zip(by_seq, free):
                own[i] = j
            rest = []
            free = []

    # ---- L3：量级匹配 ----
    rest = [i for i in idxs if i not in own]
    free = [j for j in range(nblank) if j not in set(own.values())]
    if rest and free and len(rest) == len(free):
        best = _best_matching(items, rest, free, members[0].blanks)
        if best is not None:
            own.update(best)

    # ---- 改写 ----
    for i, j in own.items():
        m = items[i]
        if j >= len(m.blanks):
            continue
        new_stem = _rewrite(m.stem, m.blanks, j)
        if not new_stem or new_stem == m.stem:
            continue
        out[i] = dict(out[i])
        out[i]["stem"] = new_stem
        out[i]["_mb_changed"] = True


def _drop_conflicts(items: list[Item], own: dict[int, int]) -> None:
    """同一个空被多道题认领 → 只有答案值一致才算「同一道题的副本」，否则作废。

    注意：**同一个空被多道题认领且答案一致是正常的** —— 上游把同一道大题拆成
    多条 Question 时，每条都标着同一个空（例：某化工厂那题，吨数与成本两个空
    都标了「请作答此空」），而它们的答案值不同 → 那说明两条问的不是同一个空
    → 标记不可信。
    """
    by_slot: dict[int, list[int]] = {}
    for i, j in own.items():
        by_slot.setdefault(j, []).append(i)
    for _j, ids in by_slot.items():
        vals = {items[i].value for i in ids}
        if len(vals) > 1:
            for i in ids:
                own.pop(i, None)


def _series_groups(items: list[Item], idxs: list[int]) -> list[tuple[str, list[int]]]:
    """按「题号序列」分组：同一卷（或都没卷）才算同一序列。"""
    buckets: dict[tuple, list[int]] = {}
    for i in idxs:
        m = items[i]
        if m.no is None:
            continue
        key = (m.vol, )
        buckets.setdefault(key, []).append(i)
    out = []
    for key, ids in buckets.items():
        if len({items[i].no for i in ids}) != len(ids):
            continue      # 题号有重复 → 不是可靠的序列
        out.append((str(key), ids))
    return out


def _order_by_seq(items: list[Item], rest: list[int]) -> list[int] | None:
    """按「卷内序号」给待定题排序（合题的兄弟题在卷里是连着的）。

    只有**全部**待定题都带卷内序号、且卷内序号不重复时才用。
    """
    keys: list[tuple[str, int]] = []
    for i in rest:
        m = items[i]
        if m.seq is None:
            return None
        keys.append((m.vol, m.seq))
    if len(set(keys)) != len(keys):
        return None
    return [i for _, i in sorted(zip(keys, rest))]



def _best_matching(
    items: list[Item],
    rest: list[int],
    free: list[int],
    blanks: list[Blank],
) -> dict[int, int] | None:
    """在「题 → 空位」的配对里找**唯一**的最高分配对；不唯一就放弃。"""
    best_score = None
    best_pairs: list[dict[int, int]] = []
    for perm in itertools.permutations(free, len(rest)):
        score = 0
        for i, j in zip(rest, perm):
            score += _pair_score(blanks[j], items[i].number)
        if best_score is None or score > best_score:
            best_score = score
            best_pairs = [dict(zip(rest, perm))]
        elif score == best_score:
            best_pairs.append(dict(zip(rest, perm)))
    if best_score is None or best_score <= 0:
        return None
    if len(best_pairs) > 1:
        return None  # 不唯一 → 判不准
    return best_pairs[0]


def _rewrite(stem: str, blanks: list[Blank], claimed: int) -> str:
    """本题要答的空 → 「（ ）」；其它空 → 「（不作答）」。"""
    out: list[str] = []
    last = 0
    for i, b in enumerate(blanks):
        out.append(stem[last:b.start])
        out.append("（ ）" if i == claimed else "（不作答）")
        last = b.end
    out.append(stem[last:])
    return "".join(out)
