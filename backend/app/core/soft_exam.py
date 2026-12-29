"""软考高级资格（系统分析师 / 系统架构设计师 / 网络规划设计师 / 系统规划与管理师）
共用的领域知识 —— 导入器、判分派发、前端配置都从这里取，避免四处硬编码。

**为什么要单独一个模块**
----------------------
这四个科目与「高项」同属软考高级资格，考试结构完全一致：

    综合知识（75 道单选 / 150 分钟 / 75 分）
    案例分析（3 道大题 × 25 分 = 75 分）
    论文（任选 1 题 / 75 分）

但它们的**数据形态**与高项不同：
  * 上游用**英文 slug** 标知识模块（`computer_foundation` / `network` / …），
    高项用中文教程章名 —— 所以模块划分不能照抄高项；
  * 一题多空（数字题）大量存在，且**空位编号 == 原卷题号**（架构师/网规师）
    或题干写「请作答第 N 个空」（分析师）—— 归属判据比高项明确得多；
  * 案例背景正文开头常有一段**关键词残渣**（「广播 / 交换机 / 可靠性 …」），
    是上游从网页抓取时带进来的标签，不是题目内容。

**科目代码与模块前缀**
---------------------
科目 code：`analyst` / `architect` / `network` / `planner`（与上游题库 id 前缀一致）
模块 code 前缀：`an_` / `ar_` / `net_` / `pl_` —— 加科目前缀是为了让
`grading.rubric_for()` 能按模块 code 派发评分档次（模块 code 在全库不唯一：
会计五个科目都用 `cj_real`）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.answer_clean import strip_source_section
from app.core.vendor_noise import strip_vendor_noise, truncate_after_next_paper

# ---------------------------------------------------------------- 科目定义
@dataclass(frozen=True)
class SoftSubject:
    """一个软考高级资格科目。"""

    code: str            # 科目 code（与上游题库 id 前缀一致）
    name: str            # 完整名称
    short: str           # 短名（UI 用）
    prefix: str          # 模块 code 前缀
    bank: str            # 题库文件名（相对 data/raw/ruankao/data/）
    exam_date: str = ""  # 考试日期（YYYY-MM-DD；没配就在后台配）

    @property
    def goal(self) -> float:
        """及格线：软考高级资格 45 分（满分 75）。"""
        return 45.0

    @property
    def full(self) -> float:
        return 75.0


SUBJECTS: tuple[SoftSubject, ...] = (
    SoftSubject("analyst", "系统分析师", "分析师", "an_", "banks/analyst.json"),
    SoftSubject("architect", "系统架构设计师", "架构师", "ar_", "bank.json"),
    SoftSubject("network", "网络规划设计师", "网规师", "net_", "banks/network.json"),
    SoftSubject("planner", "系统规划与管理师", "规管师", "pl_", "banks/planner.json"),
)

SUBJECT_BY_CODE = {s.code: s for s in SUBJECTS}

# ---------------------------------------------------------------- 上游英文 slug → 中文
# 上游用英文 slug 标知识模块（analyst/network/planner 的 knowledge 首段与 slug
# 并不一致，且 slug 更粗）—— 章节划分以 knowledge 首段为主，slug 只在
# 「该科目几乎没有可用 knowledge」时兜底（architect 的 knowledge 99% 是
# 「PDF自动抽取」占位）。
SLUG_NAMES: dict[str, str] = {
    "computer_foundation": "计算机基础",
    "network": "计算机网络",
    "database": "数据库",
    "software_engineering": "软件工程",
    "architecture": "系统架构",
    "project_management": "项目管理",
    "service_management": "服务管理",
    "security": "信息安全",
    "legal_ip": "法律法规与知识产权",
    "english": "专业英语",
    "new_technology": "新一代信息技术",
    "embedded": "嵌入式技术",
    "other": "其他",
}

# knowledge / module 里的占位值（不是真实知识点，不建考点）
PLACEHOLDER_KNOWLEDGE = {
    "PDF自动抽取",
    "历年真题",
    "模拟密卷",
    "模拟题",
    "题目描述",
    "考点",
    "待补充",
}

TERM_YEAR_RE = re.compile(r"(\d{4})年")


def year_of(term: str) -> int:
    """期次 → 年份（「2020年下半年」→ 2020）。"""
    m = TERM_YEAR_RE.search(term or "")
    return int(m.group(1)) if m else 0


def is_placeholder_knowledge(text: str) -> bool:
    """knowledge 取值是不是占位（上游抓取残渣）。"""
    t = (text or "").strip()
    if not t:
        return True
    if t in PLACEHOLDER_KNOWLEDGE:
        return True
    # 「《信息系统项目管理师》综合知识模拟题1」这类卷名
    return t.startswith("《")


def knowledge_chapter(knowledge: str) -> str:
    """knowledge 全路径 → 一级章名（占位返回空串）。"""
    t = (knowledge or "").strip()
    if not t or is_placeholder_knowledge(t):
        return ""
    first = re.split(r"[>／/—–\s]", t)[0].strip()
    if not first or is_placeholder_knowledge(first):
        return ""
    return first


def slug_chapter(slug: str) -> str:
    """英文 module slug → 中文章名（未知 slug 回退原样）。"""
    s = (slug or "").strip()
    if not s:
        return ""
    return SLUG_NAMES.get(s, s)


# ---------------------------------------------------------------- 考试口径常量
# 软考高级资格三块：综合知识 75 / 案例分析 75（3×25）/ 论文 75（N 选 1）
BLOCK_CHOICE = "综合知识"
BLOCK_CASE = "案例分析"
BLOCK_ESSAY = "论文"

OBJECTIVE_TOTAL = 75.0        # 综合知识满分
OBJECTIVE_DURATION = 150      # 分钟
CASE_UNIT_SCORE = 25.0        # 一道案例大题 25 分
CASE_BLOCK_TOTAL = 75.0       # 案例块满分（3 道 × 25）
CASE_DURATION = 90            # 分钟
ESSAY_UNIT_SCORE = 75.0       # 一篇论文 75 分
ESSAY_BLOCK_TOTAL = 75.0      # 论文块满分（N 选 1）
ESSAY_DURATION = 120          # 分钟
CASE_CHOOSE = 3               # 候选池卷：考生选 3 道案例作答
ESSAY_CHOOSE = 1              # 论文：任选 1 题

# ---------------------------------------------------------------- 占位/残渣判据
# 上游把「考点提纲」「待补充」「来源URL」这类**不是题目**的内容也标成
# sourceType='real' 混在题库里。落到平台上学生点开就是一段「考点：- 用例图、
# 类图…」，不是题 —— 必须剔掉。
#
# 判据（任一命中即视为占位）：
#   * 正文出现「待补充」「来源URL」这类上游的占位标记；
#   * 正文以「考点」开头（考点提纲）；
#   * 「考点：」+「参考答案要点」同时出现（提纲形态）。
#
# **「题目描述」不是占位标记** —— 分析师 2023 上半年有一条真题的背景就以
# 「题目描述」开头（是真题），不能因为这三个字把它丢掉。
PLACEHOLDER_MARKS = ("待补充", "来源URL")
NOTE_HEAD = "考点"
# 上游生成器「没有题干」时写的错误答案（说明这条记录本来就没有真题内容）
NO_STEM_ANSWER = "缺少具体题干"

# 「考点提纲」形状：**独占一行的「考点」标签 + 一串「- xxx」条目**。
# 分析师 2023 上半年试题二~五、2024 上半年试题一/五、2024 下半年试题四都长这样：
#
#     涉及需求获取方法、用例描述、用例类对象等。
#
#     考点：
#     - 需求获取的常用方法（访谈、问卷、原型法、头脑风暴等）
#     - 用例图和用例描述
#
# 这**不是真题**（没有题面、没有小问），只是上游整理的考点清单 —— 落到平台上
# 学生点开就是一段提纲。之前只判了「以考点开头」和「考点：+参考答案要点」两种
# 形状，漏掉了「首行是'涉及…'、第二行才是'考点：'」这一种。
_OUTLINE_TAG_RE = re.compile(r"(?m)^[ \t]*考点[ \t]*[：:]?[ \t]*$")
_OUTLINE_BULLET_RE = re.compile(r"(?m)^[ \t]*[-*•][ \t]*\S[^\n]*$")
# 提纲里的「考点：」段落里若出现小问标记 → 是真题（答案里带「【问题1】」等）
_OUTLINE_SUBQ_RE = re.compile(
    r"(?:【\s*(?:问题|部题)\s*\d)|(?:问题\s*\d+\s*[（(])|(?:问题\s*[:：]\s*\d)"
)
OUTLINE_MIN_BULLETS = 2


def is_outline_text(text: str) -> bool:
    """这段文字是不是「考点提纲」（有独立的「考点」标签行 + 一串条目）。

    判据要严：必须有**独占一行的「考点」标签**、后面跟 ≥2 条「- xxx」条目，
    且整段里**没有小问标记**（有「【问题1】」= 真题答案/题面，不是提纲）。
    """
    t = text or ""
    m = _OUTLINE_TAG_RE.search(t)
    if not m:
        return False
    if _OUTLINE_SUBQ_RE.search(t):
        return False
    return len(_OUTLINE_BULLET_RE.findall(t[m.end():])) >= OUTLINE_MIN_BULLETS


def is_placeholder_record(*texts: str) -> bool:
    """这条记录是不是「考点提纲 / 待补充」这类占位内容（不是真题题面）。"""
    joined = "\n".join(t or "" for t in texts).strip()
    if not joined:
        return True
    if any(m in joined for m in PLACEHOLDER_MARKS):
        return True
    if joined.lstrip().startswith(NOTE_HEAD):
        return True
    if "考点：" in joined[:200] and "参考答案要点" in joined[:400]:
        return True
    # 上游生成器「没有题干」的错误答案
    if NO_STEM_ANSWER in joined:
        return True
    # 「涉及…／考点：- xxx」形状的考点提纲
    if is_outline_text(joined):
        return True
    return False


# 上游「标签 = 整题」的写法（小问标记放在 description 里，prompt 只剩正文）
WHOLE_QUESTION_LABEL = "整题"

# 参考答案里的检索引用残留：「【turn0search1】」（LLM 检索留下的）
CITE_RE = re.compile(r"[【\[]turn\d+search\d+[】\]]")


def strip_citations(text: str) -> str:
    """去掉参考答案里的检索引用残渣（【turn0search1】）。"""
    return CITE_RE.sub("", text or "").strip()

INSTRUCTIONS = {
    BLOCK_CHOICE: "单项选择题，每题 1 分。从 A/B/C/D 中选择最恰当的一项。",
    BLOCK_CASE: "案例分析：阅读背景材料，回答各小问。主观题交卷后可用 AI 批改对照参考答案。",
    BLOCK_ESSAY: "论文：从当期试题中任选一题，按规定结构写作。交卷后可用 AI 批改对照写作要点。",
}


def distribute(scores: list[float | None], target: float) -> list[float]:
    """把小问分值调整到合计 target（一道案例大题 = 25 分）。

    与高项的 `fix_gaoxiang_case_papers.distribute()` 同口径：
      * 题面写明了各小问分值且合计≈target → 用题面分值；
      * 部分有分值部分没有 → 已知分值原样保留，剩下的平摊给没有分值的小问；
      * 题面分值之和超过 target → 按比例缩放，误差补在分值最大的小问上。

    **不能出现 0 分小问**（学生做完了也不算分）—— 这是高项踩过的坑。
    """
    n = len(scores)
    if n == 0:
        return []
    known = {i: float(s) for i, s in enumerate(scores) if s is not None}
    total_known = sum(known.values())
    if known and len(known) == n and abs(total_known - target) <= 0.5:
        return [round(known[i], 1) for i in range(n)]
    if known and total_known < target:
        rest = round(target - total_known, 1)
        missing = [i for i in range(n) if i not in known]
        if not missing:
            k = target / total_known
            vals = [round(known[i] * k, 1) for i in range(n)]
            diff = round(target - sum(vals), 1)
            if abs(diff) >= 0.1:
                idx = max(range(n), key=lambda i: vals[i])
                vals[idx] = round(vals[idx] + diff, 1)
            return vals
        per = round(rest / len(missing), 1)
        vals = [known.get(i) for i in range(n)]
        tmp = [per] * len(missing)
        tmp[-1] = round(rest - per * (len(missing) - 1), 1)
        for i, v in zip(missing, tmp):
            vals[i] = v
        return [round(v or 0, 1) for v in vals]
    if known and total_known > 0:
        raw = [float(s or 0) * (target / total_known) for s in scores]
    else:
        raw = [target / n] * n
    vals = [round(v, 1) for v in raw]
    diff = round(target - sum(vals), 1)
    if abs(diff) >= 0.1:
        idx = max(range(n), key=lambda i: vals[i])
        vals[idx] = round(vals[idx] + diff, 1)
    return vals


# ---------------------------------------------------------------- 案例背景清洗
# 上游案例背景开头常有一段**关键词残渣**：抓取网页时带进来的标签列表，
# 每行一个短词（长度 ≤ 12），与正文明显不同段。见：
#   planner 2022上「关键指标 / 服务水平 / 设计阶段 / 维护 …」
#   network 2021下「广播 / 交换机 / 可靠性 / 网关 …」
# 判据：**开头连续**的短行（无句末标点、长度短）→ 视为残渣剥掉。
_SHORT_LABEL = re.compile(r"^[ \t　]*[一-鿿A-Za-z0-9（）()、，,·\-]{1,12}[ \t　]*$")
_SENTENCE_END = re.compile(r"[。！？；：.!?;:]$")


def strip_case_label_residue(text: str) -> str:
    """剥掉案例背景开头的关键词残渣行。"""
    lines = (text or "").split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        if _SENTENCE_END.search(s):
            break
        if not _SHORT_LABEL.match(s):
            break
        i += 1
    if i == 0:
        return text or ""
    return "\n".join(lines[i:]).lstrip("\n")


# 「试题一（25分）」这类大题标题行（不是正文）
CASE_TITLE_LINE = re.compile(r"^\s*[【\s]*试题\s*[一二三四五六七八九十\d]{1,3}\s*[】\s]*(?:[（(]\s*\d+(?:\.\d)?\s*分\s*[)）])?\s*$")


def strip_case_title_line(text: str) -> str:
    """剥掉背景开头的「试题一（25分）」标题行。"""
    lines = (text or "").split("\n")
    i = 0
    while i < len(lines) and (not lines[i].strip() or CASE_TITLE_LINE.match(lines[i])):
        i += 1
    if i == 0:
        return text or ""
    return "\n".join(lines[i:]).lstrip("\n")


def clean_case_description(desc: str) -> str:
    """案例背景清洗：剥标题行 + 剥关键词残渣。"""
    t = strip_case_title_line(desc or "")
    t = strip_case_label_residue(t)
    return t.strip()


# ---------------------------------------------------------------- 文本净化
# PostgreSQL 的 text/jsonb **不能存 NUL（0x00）字节** —— 插入时直接报
# `DataError: text fields cannot contain NUL (0x00) bytes`。
# 上游题库里确实有：architect 的某篇论文 prompt 里含 `确认仅\u00001批次`
# （原本是排版用的空格，被上游转成了 NUL）。
_NUL = "\x00"


def strip_nul(text: str) -> str:
    """去掉 NUL 字节（换回普通空格）。"""
    if not text:
        return text or ""
    return text.replace(_NUL, " ")


def sanitize_text(text: str) -> str:
    """入库前的通用净化：去 NUL + 去首尾空白。"""
    return strip_nul(text or "").strip()


# 上游把「### 【参考答案】」当标题留在答案开头（后面可能接正文，也可能空）
_ANSWER_HEAD = re.compile(r"^#{1,6}\s*【\s*参考答案\s*】\s*\n?")


def clean_answer(text: str) -> str:
    """参考答案清洗：剥掉标题行 + 去 NUL + 去厂商水印 + 去掉末尾的溯源段。

    剥完还空 → 返回空串（调用方据此判「这道题没答案」）。
    """
    t = strip_nul(text or "")
    t = _ANSWER_HEAD.sub("", t)
    t = strip_vendor_noise(t)
    t = truncate_after_next_paper(t)
    return strip_source_section(t).strip()
