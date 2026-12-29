"""构建高项「模拟/押题卷 + 章节练习」案例大题的 fixture。

背景（2026-12-17 首版 / 2026-12-18 二版）
----------------------------------------
上游 `IHKYoung/RuanKao → src/data/case-bank.json` 把「押题密卷 / 模拟试题 /
章节练习 / 综合练习」里的案例题整理成 `cases[]`，但**归并口径是错的**：

  * 上游按**背景指纹**把 md block 归并成 case。实测 `case-110` 一个 case
    同时拥有 4 个 md block，分别来自「押题密卷2 / 模拟试题1 / 模拟试题5 /
    模拟试题7」——它们是**四道完全不同的案例**（人力资源 / 关键路径 /
    风险管理 / 医疗大数据），只是背景被上游混在了一起；
  * 于是 `case.stemText` 只有一份 → 用它当背景，会把 A 题的背景贴到
    B 题上（实测 4 个小节的题面跟背景完全对不上），或者背景被清空；
  * 上游还有几个小节把**多道大题塞进一个 block**（如「押题密卷2」的
    一个 block 里塞了「事件一/二/三」三道不同案例的小问），答案按
    「问题N答案：」切开才能对号入座。

  本脚本**按 md block 重建**，不信任上游的 case 归并：

    1. **block = (小节, rawId)**：一个 block 是一个 md 片段，可能含多道
       大题，也可能只是一道大题的若干小问；
    2. **小问**：block 的 promptHtml 按行内「问题N（X分）」切（支持中文
       题号「问题一【5分】」）；答案按「问题N」标签切后对号入座；
    3. **背景**：优先取 block 自己 prompt 里的「说明 …」段；取不到时，
       在**全部** case 的 stemText 里找与本 block 题面/答案最相似的一段
       （相似度 ≥ 阈值才认）；仍然取不到但**有配图**时，背景留空、
       靠图给数据；两者都没有 → 这道大题**不可作答**，直接丢弃；
    4. **成卷**：同一小节里背景相同的 block 合成一道大题（真实的一张大题
       会被拆成多个 block），背景不同的各自成题；
    5. **分值**：题面标注优先，合计按考试口径摊到 25 分/道大题。

二版补的清洗（2026-12-18，浏览器自审时逐条看出来的）
--------------------------------------------------
上游 md 的排版噪声会直接漏到学生面前，本版统一洗掉：

  * **空括号编号**：上游把「（1）」「（2）」的小问序号印成了空括号
    （`()请给出……`），还把「请将下面(1)～(5)处」印成「请将下面()~()处」。
    题号在学生眼里就是「缺字」→ 按答案里的枚举条数把序号补回去，
    并跳过题面里已经出现的编号（避免和已有的「（3）」打架）；
  * **全角数字指代**：上游写「根据问题３的……」，其中「３」是**指代
    另一小问**而不是新小问的开始 —— 首版把它当小问切分点，题面被切成
    「根据」+「的项目当前绩效……」两段。本版标签只认 ASCII 数字，
    并把「根据/基于/参见…问题N」整段挖掉；
  * **「参考答案：」字样**：答案正文里残留「（1）参考答案活动1：……」→
    去掉标签，只留答案本身；
  * **背景抬头**：「试题一 说明 某科技公司……」→ 去掉抬头与「说明」；
  * **配图**：题面里的「图片：/assets/images/xxx.png」不该以文字形式出现
    —— 图已单独收进大题配图（会渲染在背景材料里）；答案只有一张图时，
    保留成 markdown 图片（那就是答案本身）。

产出（随 git 走，服务器部署无需 data/raw）：
  backend/scripts/fixtures/itpm_mock_cases.json
    {"papers": {"<卷名>": [{"title","background","images","sub_questions":[...]}]}}

用法（backend 目录）：.venv/bin/python -I scripts/build_gaoxiang_mock_case_fixture.py [--dry]
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.case_answer import (  # noqa: E402
    clean_reference_answer,
    drop_restated_question,
    is_generic_answer,
)
from app.core.case_split import (  # noqa: E402
    _clean,
    _cjk,
    _strip_lead,
    strip_memoir_prefix,
)

_ROOT = Path(__file__).resolve().parents[2]
_UPSTREAM = (
    _ROOT
    / "data/raw/ruankao/data/exam-materials/信息系统项目管理师/raw/IHKYoung"
    / "结构化题库/src/data/case-bank.json"
)
_REAL_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm_cases.json"
OUT = Path(__file__).resolve().parent / "fixtures" / "itpm_mock_cases.json"

# 一道大题的目标分值（考试口径：一场 3 道大题 × 25 = 75）
UNIT_SCORE = 25.0

# ---------------------------------------------------------------- 标记定义
#
# 小问标签**只认 ASCII 数字**：上游 md 里偶尔出现全角「问题３」，
# 那几乎都是「根据问题３的……」这种**指代别的小问**，当成小问起点会把
# 题面拦腰截断（首版就踩过：题面只剩「根据」两个字）。

# 行内小问标记：「问题1（8分）」「问题一[7分]」「【问题1】」
# **必须吃掉右括号** —— 否则切出来的小问正文会以「）」开头。
_MARK_RE = re.compile(
    r"【\s*(?:问题|部题)\s*([0-9]{1,2})\s*】"
    r"|(?:问题|部题)\s*([0-9]{1,2})\s*[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[)）]"
    r"|(?:问题|部题)\s*([一二三四五六七八九十]{1,2})\s*[【\[]\s*(\d+(?:\.\d+)?)\s*分\s*[】\]]"
    r"|(?:问题|部题)\s*([一二三四五六七八九十]{1,2})\s*[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[)）]"
)
# 「问题43（分）」= 「问题4」+「3（分）」—— 上游把分值印反了（缺数字）
_TIGHT_MARK_RE = re.compile(
    r"(?:问题|部题)[ \t]*([0-9]{1,2})[ \t]*(\d+(?:\.\d+)?)[ \t]*[（(]\s*分\s*[)）]"
)
# 「问题3（8）」—— 分值印漏了「分」字
_NO_UNIT_MARK_RE = re.compile(
    r"(?:问题|部题)[ \t]*([0-9]{1,2})[ \t]*[（(]\s*(\d+(?:\.\d+)?)\s*[)）]"
)
# 「【问题3如果系统测试…」—— 上游的【 没闭合，标签粘在正文里
_OPEN_BRACKET_RE = re.compile(r"【[ \t]*(?:问题|部题)[ \t]*([0-9]{1,2})(?![0-9】])")
# 裸标小问（「问题1」无分值）—— 行首写法
_BARE_RE = re.compile(r"(?m)^[ \t]*(?:问题|部题)[ \t]*([0-9]{1,2})")
# 裸标小问（行内写法）：「问题1请结合案例…」—— 上游 md 里小问常与正文连写
_INLINE_BARE_RE = re.compile(r"(?:问题|部题)[ \t]*([0-9]{1,2})")
# 小问标签（ASCII 数字或中文）：「问题一」「问题 2」「【问题3】」
_QLABEL_RE = re.compile(r"(?:问题|部题)[ \t]*([0-9]{1,2}|[一二三四五六七八九十]{1,2})")
# 区间引用：「回答问题1至问题4」「回答【问题1】至【问题4】」——
# 这是**引导句**，不是小问起点 → 整段都要跳过。
_RANGE_RE = re.compile(
    r"(?:回答|见|参见)[^。\n]{0,4}?(?:问题|部题)[ \t]*[0-9]{1,2}[^。\n]{0,3}?"
    r"(?:至|到|-|~|～)[^。\n]{0,3}?(?:问题|部题)[ \t]*[0-9]{1,2}"
)
_SCORE_RE = re.compile(r"[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[)）]")
# 分值注释：「（10分）」「（3分，每空1分，顺序可变）」—— 注释整体去掉，只留分值
_SCORE_NOTE_RE = re.compile(r"^\s*[（(]\s*(\d+(?:\.\d+)?)\s*分[^）)]*[)）]\s*")
# 「3（分）」—— 裸分值（题号印错位时的残留）
_BARE_SCORE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*[（(]\s*分\s*[)）]\s*")
# 空括号：上游把小问序号印丢了（「()请给出……」）
_EMPTY_PAREN_RE = re.compile(r"[（(][)）]")
# 空括号对：填空题的区间指引「请将下面()~()处」
_EMPTY_PAIR_RE = re.compile(r"[（(][)）]\s*[~～\-—至到]\s*[（(][)）]")
# 已经带编号的空（「（3 ）」）—— 用于跳过已用号
_NUMBERED_RE = re.compile(r"[（(]\s*([0-9]{1,2})\s*[)）]")
# 答案里的枚举条：「（1）xxx」「1. xxx」「1、xxx」
_ANS_ENUM_RE = re.compile(
    r"(?m)^[ \t]*(?:[（(][ \t]*([0-9]{1,2})[ \t]*[)）]|([0-9]{1,2})[ \t]*[.、．])"
)
_IMG_RE = re.compile(r"/assets/images/([0-9a-f]{8,})\.png")
# 「图片：/assets/images/xxx.png」整行
_IMG_LINE_RE = re.compile(r"^\s*图片：\s*/assets/images/[0-9a-f]{8,}\.png\s*$", re.M)
# 独立成词的「说明」标记 —— 上游把「抬头 + 引导句 + 说明 + 叙述」连成一段：
#   「试题二（25分） 阅读下列说明，回答问题1至问题4，将解答填入答题纸的对应栏内。 说明 某项目基本情况如下表所示: …」
# 「说明」**之后**才是案例叙述；之前是抬头/引导句/小问残留。
# 「阅读下列说明」「本说明」不算 —— 前一个字是中文，说明它不是独立标记。
_NOTE_MARK_RE = re.compile(
    r"(?:^|(?<=[\s。；，、,;（(【\[「]))说明"
    r"(?=[\s。；，、,;：:）)】\]」]|[一-鿿])"
)
# 引导句（**必须有界**）：上游有一段引导句后面没有句号，
# 写成 [^。\n]* 会一路吃到段尾，把整段案例叙述都吃掉（首版就踩过：
# 「某项目基本情况如下表所示…」整段背景消失，学生只看到一张配图）。
_GUIDE_RE = re.compile(
    r"(?:请?阅读(?:下述|下列|以下)[^。\n]{0,120}?[。\n])"
    r"|(?:将解答填入[^。\n]{0,60}[。\n]?)"
    r"|(?:回答(?:问题|部题)[^。\n]{0,30}?至(?:问题|部题)[^。\n]{0,20}[。\n]?)"
)
# 题面里引用了图表/案例上下文 —— 没有背景就没法答
_NEEDS_CONTEXT_RE = re.compile(
    r"如图|下图|上图|如下表|下表|上表|如表|图所示|表所示|该表|该图|"
    r"案例|上述|该项目|本项目"
)
_CN = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}
# 背景至少这么长（汉字）才算有背景
MIN_BG_CJK = 20
# 背景「引子」的下限：短背景只要是叙述（不是题面）就算数 ——
# 「某项目活动信息如下表所示：」真正的数据在配图里，文字只是引子。
MIN_BG_CJK_LOOSE = 8
# 背景相似度阈值：block 的题面/答案与某个 case 背景的重合度
BG_MATCH_RATIO = 0.30


# ---------------------------------------------------------------- 文本工具


def strip_html(text: str) -> str:
    """HTML → 纯文本（保留图片引用与换行）。"""
    t = text or ""
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = re.sub(r"</p\s*>", "\n", t)
    t = re.sub(
        r"<img\b[^>]*?src=[\"']([^\"']+)[\"'][^>]*>",
        r" 图片：\1 ",
        t,
        flags=re.I,
    )
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = t.replace("\r", "")
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return normalize_ranges(t).strip()


def normalize_ranges(text: str) -> str:
    """把被换行拆散的区间「（1）\\n～\\n（5）」接回成「（1）～（5）」。

    上游 md 里 `<br/>` 把区间指引拆成三段，切段时会被当成三个编号项。
    """
    t = re.sub(
        r"[（(]\s*([0-9]{1,2})\s*[)）]\s*[~～]\s*\n\s*[（(]\s*([0-9]{1,2})\s*[)）]",
        r"（\1）～（\2）",
        text or "",
    )
    t = re.sub(
        r"([0-9]{1,2})\s*[)）]\s*[~～]\s*\n\s*[（(]\s*([0-9]{1,2})\s*[)）]",
        r"（\1）～（\2）",
        t,
    )
    # 「请将下面\n（1）～（5）处……」—— 引导句与区间之间不该断行
    t = re.sub(r"(请将下面|下面|在)\s*\n\s*(?=[（(]\s*[0-9])", r"\1", t)
    return t


def cn_num(text: str) -> int | None:
    if text.isdigit():
        return int(text)
    if text in _CN:
        return _CN[text]
    if len(text) == 2 and text[0] == "十":
        return 10 + _CN.get(text[1], 0)
    if len(text) == 2 and text[1] == "十":
        return _CN.get(text[0], 1) * 10
    return None


def label_num(label: str) -> int | None:
    """「问题一」「问题 2」「【问题3】」→ 小问编号。"""
    m = _QLABEL_RE.search(label or "")
    if not m:
        return None
    return cn_num(m.group(1))


def mark_info(m: re.Match) -> tuple[int, float | None]:
    g = m.groups()
    if g[0] is not None:
        return int(g[0]), None
    if g[1] is not None:
        return int(g[1]), float(g[2])
    if g[3] is not None:
        n = cn_num(g[3])
        return (n, float(g[4])) if n else (0, None)
    if g[5] is not None:
        n = cn_num(g[5])
        return (n, float(g[6])) if n else (0, None)
    return 0, None


def mask_ranges(text: str) -> str:
    """把「回答问题1至问题4」这类**区间引用**挖掉。

    保持长度不变 —— 后面按位置切分时不会错位。

    * 区间引用是引导句（「回答问题1至问题4」），不是小问起点；
    * 「根据问题３的……」这类**指代**不用挖：标签只认 ASCII 数字，
      全角的「问题３」本来就不会被当成小问起点（首版把它当起点，
      题面被拦腰截成「根据」两个字）。
    """
    if not text:
        return text
    out: list[str] = []
    last = 0
    for m in _RANGE_RE.finditer(text):
        if m.start() < last:
            continue
        out.append(text[last : m.start()])
        out.append(" " * (m.end() - m.start()))
        last = m.end()
    out.append(text[last:])
    return "".join(out)


def find_marks(text: str) -> list[tuple[int, int, int, float | None]]:
    """行内小问标记 [(start, end, 编号, 分值)]。

    认这些写法：
      * 「问题1（8分）」「问题一[7分]」「【问题1】」—— 带分值；
      * 「问题43（分）」—— 上游把分值印反了（题号 + 裸分值）；
      * 「问题3（8）」—— 上游印漏了「分」字；
      * 「【问题3如果系统测试…」—— 上游的【 没闭合，标签粘在正文里；
      * 行首的「问题1」—— 上游 md 里独立成行；
      * 行内的「问题1请结合案例…」—— 上游把「问题N」写成标签后接正文。
    """
    text = mask_ranges(text)
    marks: list[tuple[int, int, int, float | None]] = []
    for m in _MARK_RE.finditer(text):
        num, score = mark_info(m)
        if num:
            marks.append((m.start(), m.end(), num, score))
    for m in _TIGHT_MARK_RE.finditer(text):
        num = int(m.group(1))
        if any(s <= m.start() < e for s, e, _n, _sc in marks):
            continue
        marks.append((m.start(), m.end(), num, float(m.group(2))))
    for m in _NO_UNIT_MARK_RE.finditer(text):
        num = int(m.group(1))
        if any(s <= m.start() < e for s, e, _n, _sc in marks):
            continue
        marks.append((m.start(), m.end(), num, float(m.group(2))))
    for m in _OPEN_BRACKET_RE.finditer(text):
        num = int(m.group(1))
        if any(s <= m.start() < e for s, e, _n, _sc in marks):
            continue
        marks.append((m.start(), m.end(), num, None))
    for m in _BARE_RE.finditer(text):
        digits = m.group(1)
        end = m.end(1)
        num = int(digits)
        if len(digits) == 2 and end < len(text) and text[end] in "、.．":
            num = int(digits[0])
            end = m.start(1) + 1
        if any(s <= m.start() < e for s, e, _n, _sc in marks):
            continue
        marks.append((m.start(), end, num, None))
    marks.sort()
    out: list[tuple[int, int, int, float | None]] = []
    last_end = -1
    for s, e, n, sc in marks:
        if s < last_end:
            continue
        out.append((s, e, n, sc))
        last_end = e
    return out


def find_inline_bare_marks(text: str) -> list[tuple[int, int, int, float | None]]:
    """行内裸标小问（「问题1请结合案例…」）。

    要跳过「回答问题1至问题4」这种**区间引用**（它是背景的一部分，
    不是小问起点）—— 与上游 `shouldSkipQuestionMarker` 同一套规则。
    """
    text = mask_ranges(text)
    out: list[tuple[int, int, int, float | None]] = []
    for m in _INLINE_BARE_RE.finditer(text):
        before = text[max(0, m.start() - 12) : m.start()]
        after = text[m.end() : m.end() + 3]
        if re.search(r"(?:回答|至|到)[^。\n]{0,6}$", before):
            continue
        if re.match(r"^[至到\-~～]", after):
            continue
        digits = m.group(1)
        end = m.end(1)
        num = int(digits)
        if len(digits) == 2 and end < len(text) and text[end] in "、.．":
            num = int(digits[0])
            end = m.start(1) + 1
        out.append((m.start(), end, num, None))
    out.sort()
    dedup: list[tuple[int, int, int, float | None]] = []
    last_end = -1
    for s, e, n, sc in out:
        if s < last_end:
            continue
        dedup.append((s, e, n, sc))
        last_end = e
    return dedup


def clean_background(text: str) -> str:
    """背景清洗：去抬头、去引导句、去引导词。

    **顺序很关键**，而且每一步的边界都必须收紧：

    ① 「说明」标记优先 —— 上游把
       「试题二（25分） 阅读下列说明，回答问题1至问题4，将解答填入答题纸的对应栏内。
       说明 某项目基本情况如下表所示: …」
       连成一段。**「说明」之后**才是案例叙述，之前是抬头/引导句/小问残留。
       先切这一刀，后面所有正则都只作用在干净的叙述上。

    ② 引导句 —— 必须在 `_clean` 之前去掉（`_clean` 的 BOILERPLATE_RE 会把
       「阅读下列说明…」「回答问题1至问题4」整段删掉，剩下的逗号残骸救不回来）。
       但**必须有界**：`[^。\n]*` 一路吃到段尾，会把整段案例叙述吃掉
       （首版就踩过：「某项目基本情况如下表所示…」整段背景消失，
       学生只看到一张配图，题目直接不可作答）。

    ③ 大题抬头（「试题二（25分）」「试题二」）—— 只在**段首**去掉，
       段中间的抬头是小问残留，要单独判（见 `is_question_stem`）。

    ④ 最后才 `_clean`（去 markdown 标题行/套话）+ `_strip_lead`（去「说明」引导词）。
    """
    t = strip_memoir_prefix(text or "")
    # ① 「说明」标记：它之后才是案例叙述
    m = _NOTE_MARK_RE.search(t)
    if m:
        t = t[m.end():]
    # ② 引导句（有界）
    t = _GUIDE_RE.sub(" ", t)
    # ③ 段首的大题抬头
    t = re.sub(
        r"^\s*(?:试题\s*[一二三四五六七八九十\d]{1,3}\s*[（(][^）)]*[）)]\s*"
        r"|第\s*\d{1,2}\s*题\s*[（(][^）)]*[）)]\s*[:：]?\s*)",
        "",
        t,
    )
    t = re.sub(r"^\s*试题\s*[一二三四五六七八九十\d]{1,3}\s*[:：]?\s*", "", t)
    t = _clean(t)
    t = re.sub(r"^【\s*(?:问题|部题)\s*\d+\s*】\s*", "", t)
    return _strip_lead(t).strip()


# 背景判定：这段文字到底是「案例叙述」还是「小问残留 / 题面」
_QSTEM_RE = re.compile(
    r"^\s*(?:【\s*)?(?:问题|部题)\s*[0-9]{1,2}\s*(?:[（(][^）)]*[）)])?\s*"
)
# 大题抬头（段中间的也算）：「试题二（25分）」「试题三（25 分）」
_CASE_HDR_RE = re.compile(r"试题\s*[一二三四五六七八九十\d]{1,3}\s*[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]")
# 「结合案例」= 题面用语，不是背景
_ASK_RE = re.compile(r"结合案例|请分析|请回答|请指出|请简述|请说明|请写出|请计算|请判断|请补充|请给出|请描述|请列举")


def is_question_stem(text: str) -> bool:
    """这段文字是「小问/题面」而不是「案例叙述」吗？

    背景池里混着真题的**碎片**（上游把「问题1（4分） 写出项目的关键路径…
    试题二（25分） 说明 某信息系统项目包含以下8个活动…」当成一个 case 的
    stemText）。这类碎片一旦被当成背景，学生看到的材料区就是一段问句 +
    半截背景 —— 比没有背景更糟。
    """
    t = (text or "").strip()
    if not t:
        return True
    if _QSTEM_RE.match(t):
        return True
    # 「…题干… 试题二（25分） 说明 …」→ 抬头夹在中间 = 碎片
    if _CASE_HDR_RE.search(t) and not t.startswith("试题"):
        return True
    return False


def split_prompt(text: str) -> tuple[str, list[tuple[int, float | None, str]]]:
    """题面 → (背景前缀, [(编号, 分值, 正文)])。

    先找带分值的标记（「问题1（8分）」）；一个都没有时，退到行内裸标
    （「问题1请结合案例…」）—— 上游 md 里的裸标没有分值，分值得另找。

    **一个都没找到**时：整段就是背景 + 一个复合小问（上游把背景和小问
    写在一起，例如「A公司承接了…… 结合案例，请分析……」）。
    这时不能把整段当题面（背景会被重复念一遍），也不能丢掉背景 →
    按「最后一段是提问」的形态切：背景 = 前面的叙述，题面 = 最后一段。
    """
    marks = find_marks(text)
    if len(marks) < 2:
        inline = find_inline_bare_marks(text)
        # 裸标必须成段出现（「问题1」「问题2」…）才当成小问序列
        if len(inline) >= 2:
            marks = inline
    if not marks:
        return split_narrative(text)
    head = text[: marks[0][0]].strip()
    subs: list[tuple[int, float | None, str]] = []
    for i, (s, e, num, score) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[e:stop].strip()
        body = re.sub(r"^[（(]\s*\d+(?:\.\d+)?\s*分\s*[)）]\s*", "", body).strip()
        if score is None:
            ms = _SCORE_RE.search(body[:40])
            if ms:
                score = float(ms.group(1))
                body = body[ms.end():].strip()
        else:
            # 「问题43（分）」的残留：把裸分值从正文里去掉
            body = _BARE_SCORE_RE.sub("", body).strip()
        body = _clean_sub_body(body)
        subs.append((num, score, body))
    return head, subs


# 叙述型题面：结尾是提问（「……结合案例，请分析……」「……有哪些？」）
_ASK_TAIL_RE = re.compile(
    r"(?:结合案例|请分析|请回答|请指出|请简述|请说明|请写出|请计算|请判断|"
    r"请补充|请给出|请描述|请列举|有哪些|是什么|如何|多少|是多少|？|\?)"
)
# 编号段：「（1）请指出…」「()请给出…」
_NUM_PARA_RE = re.compile(r"^[（(]\s*([0-9]{1,2})\s*[)）]\s*")
# 空编号段：「()请给出…」（上游印丢序号）
_EMPTY_NUM_PARA_RE = re.compile(r"^[（(]\s*[)）]\s*")


def split_narrative(text: str) -> tuple[str, list[tuple[int, float | None, str]]]:
    """「背景叙述 + 结尾提问」型题面 → (背景, [(编号, None, 提问)])。

    上游 md 里这种题没有「问题N」标签（`findQuestionStart` 找不到），
    整段都被塞进 promptHtml。处理办法：

      1. 按段落切开；
      2. 找**第一段提问**（含「请分析/有哪些…」等）；
      3. 它之前的是背景；
      4. 背景之后的编号项：
         * 每项都是**独立提问**（「（1）请指出…」）→ 各自成一个小问；
         * 否则是**填空延续**（「（1）满足要求的程度。」）→ 合并成一个
           小问（填空题本来就是一个大题里的若干空）。
    """
    t = (text or "").strip()
    if not t:
        return "", []
    paras = [p.strip() for p in re.split(r"\n+", t) if p.strip()]
    if len(paras) < 2:
        return t, []

    first_q = None
    for i, p in enumerate(paras):
        if _NUM_PARA_RE.match(p) or _EMPTY_NUM_PARA_RE.match(p):
            first_q = i
            break
        if _ASK_TAIL_RE.search(p):
            first_q = i
            break
    if first_q is None:
        # 兜底：最后一段短且像提问 → 当提问
        last = paras[-1]
        if len(last) <= 120 and re.search(r"[计算求测估列填答写说]", last):
            first_q = len(paras) - 1
    if first_q is None or first_q == 0:
        # 没有可分 → 整段当一个小问（背景交给 case 的 stemText）
        return t, []

    bg = "\n".join(paras[:first_q]).strip()
    tail = paras[first_q:]

    # 以「（N）」开头切段（保留编号原文 —— 填空题的题面要带「（1）（2）…」）
    groups: list[tuple[int | None, list[str]]] = []
    for p in tail:
        m = _NUM_PARA_RE.match(p)
        me = _EMPTY_NUM_PARA_RE.match(p)
        if m:
            groups.append((int(m.group(1)), [p[m.start():].strip()]))
        elif me:
            groups.append((None, [p[me.start():].strip()]))
        elif groups:
            groups[-1][1].append(p)
        else:
            groups.append((None, [p]))

    bodies = [(num, "\n".join(x for x in lines if x).strip()) for num, lines in groups]
    bodies = [(n, b) for n, b in bodies if b]
    if not bodies:
        return t, []

    # 每一项都是独立提问 → 各自成小问；否则整段算一个小问（填空题）
    standalone = [bool(_ASK_TAIL_RE.search(b)) for _n, b in bodies]
    if len(bodies) >= 2 and all(standalone):
        subs: list[tuple[int, float | None, str]] = [
            (n or i + 1, None, b) for i, (n, b) in enumerate(bodies)
        ]
        return bg, subs

    # 填空题：引导句（「请将下面（1）～（5）处的答案填入…」）在**背景**里，
    # 正文段只印了空括号（「（ ）满足要求的程度。」）—— 引导句属于题面，
    # 要从背景里挪回来。
    tail_text = "\n".join(b for _n, b in bodies)
    idx = bg.find("请将下面")
    if idx < 0:
        idx = bg.find("请把正确答案填入")
    if idx > 0:
        lead = bg[idx:].strip()
        bg = bg[:idx].strip()
        tail_text = lead + "\n" + tail_text
    return bg, [(1, None, tail_text)]


# 小问正文里的残留噪声（上游 md 的排版噪声，不属于题面）
_SUB_NOISE_RE = re.compile(
    r"^\s*[，,、。]?\s*"
    r"|请回答第\d+个问题\s*$"
    r"|\s*请回答第\d+个问题\s*$"
)


def _clean_sub_body(body: str) -> str:
    """清掉小问正文里的排版噪声。

    * 行首的「，」—— 上游把「问题1（6分），请结合…」的逗号留在正文开头；
    * 结尾的「请回答第3个问题」—— 上游 md 里的提示语；
    * 开头的分值注释「（3分，每空1分）」—— 分值已单独入库。
    """
    t = (body or "").strip()
    t = re.sub(r"^[，,、。；;]\s*", "", t)
    t = _SCORE_NOTE_RE.sub("", t)
    t = re.sub(r"\s*请回答第\s*\d+\s*个问题\s*$", "", t)
    return t.strip()


def restore_blank_numbers(text: str, ans_items: int = 0) -> str:
    """把上游印丢的小问序号补回去。

    上游 md 把「（1）」「（2）」印成了空括号：`()请给出……`，
    填空题的区间指引也变成「请将下面()~()处」。在学生眼里就是「缺字」。

    规则：
      * 题面里**已经出现过**的编号（`(3)`）不再重复用；
      * 其余空括号按出现顺序补 1、2、3…；
      * 区间指引补成「(1)～(N)」，N 取「补出来的编号数」与
        「答案里的枚举条数」里的较大者（答案才知道有几空）。
    """
    t = text or ""
    if not t:
        return t
    # ① 区间指引先摘出来（它不是「空」，是范围说明）
    pairs: list[str] = []

    def _stash(m: re.Match) -> str:
        pairs.append(m.group(0))
        return f"\x00{len(pairs) - 1}\x00"

    t = _EMPTY_PAIR_RE.sub(_stash, t)

    used = {int(n) for n in _NUMBERED_RE.findall(t)}
    blanks = list(_EMPTY_PAREN_RE.finditer(t))
    if not blanks:
        if pairs:
            t = _fill_pairs(t, pairs, ans_items)
        return t

    nxt = 1
    assigned: list[int] = []
    out: list[str] = []
    last = 0
    for m in blanks:
        out.append(t[last : m.start()])
        while nxt in used:
            nxt += 1
        used.add(nxt)
        assigned.append(nxt)
        out.append(f"（{nxt}）")
        last = m.end()
        nxt += 1
    out.append(t[last:])
    t = "".join(out)
    return _fill_pairs(t, pairs, max(ans_items, len(assigned)))


def _fill_pairs(text: str, pairs: list[str], n: int) -> str:
    """把区间指引补成「（1）～（N）」。

    N 拿不到（答案里没有枚举条）时**原样放回** —— 宁可留一个空括号，
    也不能留一个「\x000\x00」这样的占位符漏给学生看。
    """
    if not pairs:
        return text
    for i, raw in enumerate(pairs):
        text = text.replace(f"\x00{i}\x00", f"（1）～（{n}）" if n >= 2 else raw)
    return text


def ans_enum_count(answer: str) -> int:
    """答案里的枚举条数（「（1）…（2）…」→ 2）。"""
    if not answer:
        return 0
    seen: set[int] = set()
    for m in _ANS_ENUM_RE.finditer(answer):
        raw = m.group(1) or m.group(2)
        n = int(raw)
        if 1 <= n <= 20:
            seen.add(n)
    return max(seen) if seen else 0


def split_enum_answer(answer: str, n: int) -> dict[int, str]:
    """把枚举式答案切成 {序号: 答案}。

    叙述型大题的小问没有「问题N」标签，答案却是逐条枚举的
    （「（1）关键路径为…（2）总工期为…」）—— 按序号一一对应。
    """
    if not answer or n <= 0:
        return {}
    text = answer or ""
    hits = list(_ANS_ENUM_RE.finditer(text))
    if len(hits) < n:
        return {}
    out: dict[int, str] = {}
    for i, m in enumerate(hits):
        num = int(m.group(1) or m.group(2))
        stop = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        body = text[m.end() : stop].strip()
        if body:
            out.setdefault(num, body)
    # 序号不连续（上游从 1 开始但有缺号）时按顺序重排
    if len(out) != n:
        seq = sorted(out.items())
        if len(seq) == n:
            return {i + 1: body for i, (_num, body) in enumerate(seq)}
        return {}
    return out


def clean_answer(text: str) -> str:
    """洗掉答案里的标签与噪声，只留答案本身。

    * 开头的「问题1」「（5分）」「参考答案：」「答：」；
    * 正文里的「（1）参考答案活动1：……」→ 「（1）活动1：……」。
    """
    t = (text or "").strip()
    # ① 小问标签 + 可选分值：「问题1（5分）」「问题1：」
    t = re.sub(
        r"^\s*(?:问题|部题)\s*[0-9]{1,2}\s*(?:[（(][^）)]*[)）])?\s*[:：]?\s*",
        "",
        t,
        count=1,
    )
    # ② 开头的分值注释
    t = _SCORE_NOTE_RE.sub("", t, count=1)
    # ③ 开头的「参考答案要点/参考答案/作答要点/答」
    t = re.sub(
        r"^\s*(?:参考答案要点|参考答案|作答要点|解析|答)\s*[:：]?\s*", "", t, count=1
    )
    # ④ 正文里的「参考答案：」残留（含「（1）参考答案xxx」这种黏在一起的）
    t = re.sub(
        r"(?m)(^|[（(]\s*[0-9]{1,2}\s*[)）]\s*)参考答案要点\s*[:：]?\s*", r"\1", t
    )
    t = re.sub(r"(?m)(^|[（(]\s*[0-9]{1,2}\s*[)）]\s*)参考答案\s*[:：]?\s*", r"\1", t)
    t = re.sub(r"参考答案\s*[:：]\s*", "", t)
    t = re.sub(r"^\s*[:：\-—]\s*", "", t)
    return t.strip()


def strip_answer_images(text: str) -> str:
    """把答案里的图片引用换成 markdown 图片（图片本身就是答案）。"""
    t = text or ""
    return re.sub(
        r"图片：\s*(/assets/images/[0-9a-f]{8,}\.png)",
        r"![](\1)",
        t,
    )


def drop_images(text: str) -> str:
    """把题面里的图片引用去掉（图会单独渲染在背景材料里）。"""
    t = _IMG_LINE_RE.sub("", text or "")
    t = re.sub(r"图片：\s*/assets/images/[0-9a-f]{8,}\.png", "", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def split_bg_and_subs(text: str) -> tuple[str, list[tuple[int, float | None, str]]]:
    """题面 → (背景, 小问列表)。

    上游把「背景 + 小问」塞在同一个块里（`splitStemAndPrompt` 只按
    「问题N」起点切，**切不掉背景**）。这里按三种形态还原：

      A. 背景独占一块，题面从「问题N」开始 → 背景 = 标签之前；
      B. 背景 + 小问连在一段里（题面第一行就是「问题N」）→
         背景 = 标签之前的部分；
      C. 题面**整体**就是背景 + 一个复合小问（没有可切的小问标签）→
         整段当背景，小问留空（后续按「无背景且有配图」处理）。
    """
    marks = find_marks(text)
    if len(marks) < 2:
        inline = find_inline_bare_marks(text)
        # 裸标必须成段出现（「问题1」「问题2」…）才当成小问序列
        if len(inline) >= 2:
            marks = inline
    if not marks:
        return text.strip(), []
    head = text[: marks[0][0]].strip()
    subs: list[tuple[int, float | None, str]] = []
    for i, (s, e, num, score) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[e:stop].strip()
        body = re.sub(r"^[（(]\s*\d+(?:\.\d+)?\s*分\s*[)）]\s*", "", body).strip()
        if score is None:
            ms = _SCORE_RE.search(body[:40])
            if ms:
                score = float(ms.group(1))
                body = body[ms.end():].strip()
        else:
            # 「问题43（分）」的残留：把裸分值从正文里去掉
            body = _BARE_SCORE_RE.sub("", body).strip()
        body = _clean_sub_body(body)
        subs.append((num, score, body))
    return head, subs


def split_answer(text: str) -> dict[int, str]:
    """答案 → {小问编号: 答案正文}（按「问题N」标签切，支持中文题号）。

    上游答案里有三种写法：
      * 「问题1 … 问题2 …」（题干式复读）；
      * 「问题1答案：… 问题2答案：…」（答案式分段）；
      * 「问题11.公司高层…」（**题号与答案首条分条黏在一起**）。

    第三种最坑：「问题1」后面紧跟「1.」→ 正则把「问题11」当成题号 11，
    后面的小问「问题2」「问题3」同理全错位 → 整道大题一个答案都配不上。
    判据：标签后的数字若**紧接着又跟一个数字**（「问题11.」/「问题21、」），
    说明第一个数字是题号、第二个是答案的第一条分条序号 → 只取第一个数字。
    """
    ans = mask_ranges(text or "")
    # 「问题N答案：」这种是**答案分段点**，先按它切
    by_answer_tag = re.split(r"(?:问题|部题)[ \t]*[0-9]{1,2}[ \t]*答案[ \t]*[:：]?", ans)
    if len(by_answer_tag) > 1:
        out: dict[int, str] = {}
        # 第一段通常是小问1 之前的残留，按「问题1」等标签再切一次
        first = by_answer_tag[0]
        m0 = _QLABEL_RE.search(first)
        if m0:
            n0 = cn_num(m0.group(1))
            if n0 and first[m0.end():].strip():
                out.setdefault(n0, first[m0.end():].strip())
        for i, seg in enumerate(by_answer_tag[1:], start=1):
            # 段首的「问题N」是标签（切分时被吃掉了，这里补回来）
            m = _QLABEL_RE.match(seg)
            num = None
            body = seg
            if m:
                num = cn_num(m.group(1))
                body = seg[m.end():]
            body = body.strip(" \t\r\n:：-—")
            if num and body:
                out.setdefault(num, body)
        if out:
            return out

    positions: list[tuple[int, int, int]] = []
    for m in _QLABEL_RE.finditer(ans):
        num = cn_num(m.group(1))
        if num is None:
            continue
        digits = m.group(1)
        end = m.end()
        # 「问题11.」「问题21、」—— 题号后面紧跟答案的第一条分条序号
        # （上游把「问题1」和「1.」黏在了一起）→ 题号只取第一个数字。
        if (
            digits.isdigit()
            and len(digits) == 2
            and end < len(ans)
            and ans[end] in ".、，,)）：:"
        ):
            num = int(digits[0])
            end = m.start(1) + 1
        positions.append((m.start(), end, num))
    out2: dict[int, str] = {}
    for i, (s, e, num) in enumerate(positions):
        if num in out2:
            continue
        stop = positions[i + 1][0] if i + 1 < len(positions) else len(ans)
        body = ans[e:stop].strip(" \t\r\n:：-—")
        if body:
            out2.setdefault(num, body)
    return out2


def bg_key(text: str) -> str:
    return re.sub(r"\s+", "", text or "")[:60]


def _is_self_contained(items: list[dict]) -> bool:
    """这组小问是不是「自足的知识型问答」（不需要案例背景也能答）？

    「从采购管理角度出发，采购管理的活动有哪些？」这种题没有背景，
    题面本身就是全部信息 —— 丢了是白丢。反过来，「结合案例，请分析…」
    /「如图所示…」依赖上下文，没有背景就不可作答 → 丢弃。
    """
    for it in items:
        for s in it["subs"]:
            t = s["text"] or ""
            if not t.strip():
                continue
            if _NEEDS_CONTEXT_RE.search(t) or _ASK_RE.search(t):
                return False
    return bool(items and any((s["text"] or "").strip() for it in items for s in it["subs"]))


def same_bg(a: str, b: str) -> bool:
    ka, kb = bg_key(a), bg_key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    return difflib.SequenceMatcher(None, ka, kb).ratio() >= 0.9


def _char_set(text: str) -> set[str]:
    return set(_cjk(text))


# 稀有片段：连续 2~4 个汉字 / 英文词 / 数字 —— 用来做背景与题面的匹配。
# 纯字符集合会被「项目/公司/案例/结合/说明」这类通用词淹没；
# 稀有片段（人名、项目专名、数字）才是真正能把背景和题面钉在一起的东西。
_RARE_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{1,}|\d+(?:\.\d+)?|[一-鿿]{2,6}")


def rare_grams(text: str) -> set[str]:
    out: set[str] = set()
    for m in _RARE_RE.finditer(text or ""):
        s = m.group(0)
        if re.fullmatch(r"[一-鿿]+", s):
            for n in (2, 3, 4):
                for i in range(len(s) - n + 1):
                    out.add(s[i : i + n])
        else:
            out.add(s.lower())
    return out


def rare_coverage(probe_grams: set[str], bg_grams: set[str]) -> float:
    """probe 里的稀有片段有多少能在背景里找到（0~1）。

    方向是「题面 → 背景」：题面里出现的具体名词（活动 A、人名、数字）
    如果背景里也有，说明这段背景确实配得上这道题。
    """
    if not probe_grams or not bg_grams:
        return 0.0
    return len(probe_grams & bg_grams) / len(probe_grams)


def distribute(scores: list[float | None], target: float) -> list[float]:
    """小问分值摊到合计 target（题面写了分值且合计≈target 时用题面值）。"""
    n = len(scores)
    if n == 0:
        return []
    known = [s for s in scores if s is not None]
    total = sum(known)
    if len(known) == n and abs(total - target) <= 0.5:
        return [round(float(s), 1) for s in scores]
    if total > 0:
        vals: list[float | None] = [float(s) if s is not None else None for s in scores]
        rest = max(target - total, 0.0)
        missing = [i for i, v in enumerate(vals) if v is None]
        if missing:
            per = round(rest / len(missing), 1)
            tmp = [per] * len(missing)
            tmp[-1] = round(rest - per * (len(missing) - 1), 1)
            for i, v in zip(missing, tmp):
                vals[i] = v
        else:
            k = target / total
            vals = [round(float(v) * k, 1) for v in vals]
        diff = round(target - sum(v for v in vals if v is not None), 1)
        if abs(diff) >= 0.1:
            idx = max(range(n), key=lambda i: vals[i] or 0)
            vals[idx] = round((vals[idx] or 0) + diff, 1)
    else:
        per = round(target / n, 1)
        vals = [per] * n
        vals[-1] = round(target - per * (n - 1), 1)
    return [round(float(v or 0), 1) for v in vals]


# ---------------------------------------------------------------- 主流程


def paper_name(file: str, section: str) -> str:
    """小节名 → 卷名（「《信息系统项目管理师》案例分析押题密卷1」→「案例分析押题密卷1」）。"""
    name = section or file
    name = re.sub(r"^《信息系统项目管理师》", "", name).strip()
    name = re.sub(r"^信息系统项目管理师", "", name).strip()
    return name or file


def real_backgrounds() -> list[str]:
    """真题案例的背景指纹（用于剔除「章节练习」里抄的真题）。"""
    if not _REAL_FIXTURE.exists():
        return []
    payload = json.loads(_REAL_FIXTURE.read_text(encoding="utf-8"))
    out = []
    for cases in (payload.get("terms") or {}).values():
        for c in cases:
            bg = (c.get("background") or "").strip()
            if bg:
                out.append(bg)
    return out


def build() -> tuple[dict[str, list[dict]], dict]:
    if not _UPSTREAM.exists():
        raise SystemExit(f"缺少上游题库：{_UPSTREAM}")
    payload = json.loads(_UPSTREAM.read_text(encoding="utf-8"))
    cases = payload.get("cases") or []

    # ---- 每个 case 的 sections / stemText / stemHtml 配图 ----
    # 注意：case 的 sources 里可能同时有「章节练习」和「历年真题」两条 ——
    # 那是同一道题在真题 md 里也出现过，不是「一道题被拆到多个小节」。
    # 真正被拆开的标志是：**多个非真题小节**共享一个 case（实测
    # case-110 同时属于押题密卷2/模拟试题1/模拟试题7/模拟试题5）。
    case_secs: dict[str, set] = {}
    for c in cases:
        case_secs[c.get("id") or ""] = {
            (s.get("fileName") or "", s.get("sectionTitle") or "")
            for s in c.get("sources") or []
            if "历年真题" not in (s.get("fileName") or "")
        }
    # stemHtml 里带着案例的表格/网络图 —— 上游 stemText 把「图片：…」那行
    # 剥掉了，但**图才是计算题的数据来源**（没图整道题不可作答）。
    # 只有「单小节」的 case 才能安全地把 stemHtml 的图算给它
    # （多小节 case 的 stemHtml 属于它的第一个来源小节）。
    # 存储格式与真题 fixture（itpm_cases.json）保持一致：完整路径
    # 「/assets/images/<hash>.png」—— 取图脚本按这个模式扫描。
    case_imgs: dict[str, list[str]] = {}
    for c in cases:
        cid = c.get("id") or ""
        if len(case_secs.get(cid, ())) > 1:
            continue
        case_imgs[cid] = list(
            dict.fromkeys(
                f"/assets/images/{h}.png"
                for h in _IMG_RE.findall(c.get("stemHtml") or "")
            )
        )

    # ---- 全部 case 的 stemText 当作「背景候选池」 ----
    # 上游的 case 归并可能是错的（一个 case 混了 4 道题），但 stemText 本身
    # 仍是真实存在的背景文本 —— 只要按内容相似度匹配回去即可。
    #
    # **只收模拟卷/章节练习的 case**：历年真题的 stemText 大多是
    # 「问题1（4分） 写出项目的关键路径… 试题二（25分） 说明 …」这种碎片
    # （上游把「小问 + 下一道大题的抬头」拼进同一段）—— 当背景用的话，
    # 学生看到的材料区就是一段问句，比没有背景更糟。
    # 真题背景由 itpm_cases.json（真题 fixture）单独维护。
    bg_pool: list[tuple[str, str]] = []
    for c in cases:
        if c.get("sourceCategory") == "历年真题":
            continue
        st = clean_background((c.get("stemText") or "").strip())
        # 背景可以很短（「某项目活动信息如下表所示：」）—— 真正的数据在配图里，
        # 文字只是引子。只有「是题面」才要排除。
        if len(_cjk(st)) < MIN_BG_CJK_LOOSE or is_question_stem(st):
            continue
        bg_pool.append((c.get("id") or "", st))
    bg_index = dict(bg_pool)
    bg_grams = {cid: rare_grams(st) for cid, st in bg_pool}

    # ---- 按 md block 收集（跳过真题，真题走 itpm_cases.json）----
    blocks: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for c in cases:
        if c.get("sourceCategory") == "历年真题":
            continue
        for q in c.get("questions") or []:
            src = q.get("source") or {}
            key = (
                src.get("fileName") or "",
                src.get("sectionTitle") or "",
                src.get("rawId") or "",
            )
            blocks[key].append(
                {
                    "label": q.get("label") or "问题",
                    "prompt": strip_html(q.get("promptHtml") or ""),
                    "answer": strip_html(
                        q.get("answerHtml") or q.get("explanationHtml") or ""
                    ),
                    "case_id": c.get("id") or "",
                }
            )

    real_bgs = real_backgrounds()
    stats = {
        "blocks": 0,
        "dropped_no_bg": 0,
        "dropped_real_dup": 0,
        "no_ans": 0,
        "bg_from_stem": 0,
        "bg_from_pool": 0,
    }

    # ---- 第一遍：每个 block 解析出「小问 + 配图 + 候选背景」 ----
    # block = md 片段。真实的一道大题会被上游拆成多个 block（每个小问
    # 一个 block，各带各的 rawId）→ 同一小节里**背景相同**的 block
    # 才是同一道大题，第二遍按背景聚类合并。
    per_section: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for (file, section, raw_id), blist in blocks.items():
        stats["blocks"] += 1
        case_id = blist[0].get("case_id", "") if blist else ""

        # ---- 这个 block 的小问 ----
        subs: list[dict] = []
        head = ""
        for b in blist:
            h, parts = split_prompt(b["prompt"])
            if not head:
                head = h
            answer = b["answer"]
            if not parts:
                # 整个 block 就是一个小问
                num = label_num(b["label"]) or 1
                text = h.strip()
                score = None
                ms = _SCORE_RE.search(text[:40])
                if ms:
                    score = float(ms.group(1))
                    text = text[ms.end():].strip()
                subs.append({"num": num, "score": score, "text": text, "answer": answer})
                continue
            # block 里有多个行内小问 → 答案按「问题N」切，按编号对号入座
            ans_map = split_answer(answer)
            if not ans_map and len(parts) > 1:
                # 叙述型题：答案是一条条枚举（「（1）…（2）…」），
                # 没有「问题N」标签 → 按序号一一对应。
                ans_map = split_enum_answer(answer, len(parts))
            for num, score, text in parts:
                subs.append(
                    {
                        "num": num,
                        "score": score,
                        "text": text,
                        "answer": ans_map.get(num, ""),
                    }
                )
            # 叙述型题只有一个小问时，答案整体就是它的答案
            if not ans_map and len(parts) == 1 and answer.strip():
                subs[-1]["answer"] = answer
        # 上游把「一道大题的多小问」拆成多个 block，每个 block 的答案
        # 只覆盖自己的那个小问（block 的 label 就是小问编号）→ 补挂。
        for b in blist:
            lab = label_num(b["label"])
            if lab is None:
                continue
            target = next((s for s in subs if s["num"] == lab), None)
            if target is not None and not target["answer"] and b["answer"]:
                target["answer"] = b["answer"]

        if not subs:
            continue

        # ---- 配图 ----
        # 题面里的图 = 这道大题的**数据来源**（活动表/网络图/矩阵）→ 挂背景；
        # 答案里的图 = **答案本身**（解答图）→ 留在答案里，不重复挂背景。
        # 混在一起会让材料区多出一堆与题面无关的图。
        images: list[str] = []
        for b in blist:
            for h in _IMG_RE.findall(b["prompt"]):
                ref = f"/assets/images/{h}.png"
                if ref not in images:
                    images.append(ref)
        # 单小节 case 的 stemHtml 里还有案例自己的表格/网络图
        for ref in case_imgs.get(case_id, []):
            if ref not in images:
                images.append(ref)

        # ---- 候选背景 ----
        probe = " ".join(s["text"] + s["answer"] for s in subs)
        probe_grams = rare_grams(probe)
        bg = ""
        bg_src = ""
        # ① block 自己的 prompt 里带「说明 …」
        own = clean_background(head)
        if len(_cjk(own)) >= MIN_BG_CJK and not is_question_stem(own):
            bg = own
            bg_src = "own"
        # ② case 只属于一个小节时，它自己的 stemText 就是这道大题的背景
        elif len(case_secs.get(case_id, ())) <= 1:
            stem = bg_index.get(case_id, "")
            if len(_cjk(stem)) >= MIN_BG_CJK_LOOSE:
                bg = stem
                bg_src = "stem"
        # ③ 仍拿不到 → 在背景候选池里找最匹配的一段（跨小节的 case 背景被
        #    上游混在一起，只能靠内容相似度找回）。判据用**稀有片段覆盖率**
        #    （题面里的专名/数字在背景里出现多少）—— 纯字符重合会被
        #    「项目/公司/案例」这类通用词淹没。
        if not bg:
            best, best_r = "", 0.0
            for cid2, cand in bg_pool:
                r = rare_coverage(probe_grams, bg_grams.get(cid2, set()))
                if r > best_r:
                    best, best_r = cand, r
            if best_r >= BG_MATCH_RATIO:
                bg = best
                bg_src = "pool"
                if len(_cjk(bg)) < MIN_BG_CJK:
                    bg = ""
                    bg_src = ""
        # 背景 == 题面 → 知识型问答（上游的 stemText 就是小问本身），
        # 把它当背景等于把同一句话显示两遍 → 只留题面。
        if bg:
            nb = bg_key(bg)
            if nb and any(nb == bg_key(s["text"]) for s in subs):
                bg = ""
                bg_src = ""

        per_section[(file, section)].append(
            {
                "raw_id": raw_id,
                "case_id": case_id,
                "subs": subs,
                "images": images,
                "bg": bg,
                "bg_src": bg_src,
            }
        )

    # ---- 第二遍：同小节内按背景聚类 → 一道大题 ----
    # 上游把「一道大题」拆成多个 block（每个小问一个 block，各带各的 rawId），
    # 同一个 case_id 就是同一道大题 —— 这是最可靠的归并依据。
    # 背景相同但 case_id 不同（上游把同一道题拆成两个 case，如 case-156/157）
    # 再按背景二次合并。
    out: dict[str, list[dict]] = {}
    seq: dict[str, int] = defaultdict(int)
    for (file, section), items in per_section.items():
        paper = paper_name(file, section)
        clusters: list[dict] = []
        for it in items:
            bg = it["bg"]
            cid = it.get("case_id") or ""
            target = None
            for cl in clusters:
                # 无背景的 block：靠 case_id 归并（上游同一道大题的多个小问）
                if not bg or not cl["bg"]:
                    if not bg and not cl["bg"] and cl["case_id"] == cid:
                        target = cl
                        break
                    continue
                if same_bg(bg, cl["bg"]):
                    target = cl
                    break
            if target is None:
                clusters.append(
                    {
                        "bg": bg,
                        "case_id": cid,
                        "items": [it],
                        "images": list(it["images"]),
                    }
                )
            else:
                target["items"].append(it)
                for h in it["images"]:
                    if h not in target["images"]:
                        target["images"].append(h)

        for cl in clusters:
            bg = cl["bg"]
            images = cl["images"]

            # 与真题重复 → 剔除（「章节练习」里抄了真题）
            if bg and any(same_bg(bg, r) for r in real_bgs):
                stats["dropped_real_dup"] += 1
                continue

            # 既没有背景、又没有配图 → 学生无法作答 → 丢弃。
            # 例外：**知识型问答**（题面自足，不引用案例上下文）——
            # 「从采购管理角度出发，采购管理的活动有哪些？」这种题
            # 本来就没有背景，丢了是白丢（上游「综合练习」里有一批）。
            if not bg and not images:
                if not _is_self_contained(cl["items"]):
                    stats["dropped_no_bg"] += 1
                    continue

            # ---- 合并同编号的小问（保留题面更长的，答案取更全的）----
            by_num: dict[int, dict] = {}
            for it in cl["items"]:
                for s in it["subs"]:
                    old = by_num.get(s["num"])
                    if old is None:
                        by_num[s["num"]] = dict(s)
                        continue
                    if len(s["text"]) > len(old["text"]):
                        old["text"] = s["text"]
                        if s["score"] is not None:
                            old["score"] = s["score"]
                    if len(s["answer"]) > len(old["answer"]):
                        old["answer"] = s["answer"]
            nums = sorted(by_num)
            if not nums:
                continue

            final = []
            for i, n in enumerate(nums, 1):
                s = by_num[n]
                if not (s["answer"] or "").strip():
                    stats["no_ans"] += 1
                ans = clean_answer(s["answer"])
                text = restore_blank_numbers(
                    drop_images(s["text"]), ans_enum_count(ans)
                )
                ans = strip_answer_images(ans)
                # 参考答案总清洗（JSON 残骸 / 小问标签 / 评分说明 / 检索引用）
                # —— 与真题卷共用 `app.core.case_answer` 的同一套口径。
                ans = clean_reference_answer(ans)
                # 答案开头把题面整句复读了一遍 → 去掉那一句（重复看着像卡壳）
                ans = drop_restated_question(ans, text)
                # 通用套话（「具体答案需根据原题…此处为解题思路」）不是这一小问
                # 的答案 → 留空，不给学生看同一段话。
                if is_generic_answer(ans):
                    ans = ""
                final.append(
                    {
                        "label": f"问题{i}",
                        "score": s["score"],
                        "text": text,
                        "answer": ans,
                    }
                )
            scores = distribute([s["score"] for s in final], UNIT_SCORE)
            for s, v in zip(final, scores):
                s["score"] = v

            seq[paper] += 1
            out.setdefault(paper, []).append(
                {
                    "title": f"试题{seq[paper]}",
                    "background": bg,
                    "images": images,
                    "sub_questions": final,
                    "_source": ",".join(it["raw_id"][:12] for it in cl["items"]),
                }
            )
    return out, stats


def main(dry: bool) -> None:
    out, stats = build()
    total_cases = sum(len(v) for v in out.values())
    total_subs = sum(len(c["sub_questions"]) for v in out.values() for c in v)
    no_bg = sum(1 for v in out.values() for c in v if not c["background"])
    no_ans = sum(
        1 for v in out.values() for c in v for s in c["sub_questions"] if not s["answer"]
    )
    img_only = sum(
        1 for v in out.values() for c in v if not c["background"] and c.get("images")
    )
    for paper in sorted(out):
        cases = out[paper]
        subs = sum(len(c["sub_questions"]) for c in cases)
        print(
            f"  {paper:24s} 大题 {len(cases):2d} · 小问 {subs:3d}"
            f" · 无背景 {sum(1 for c in cases if not c['background'])}"
        )
    print(
        f"合计：{len(out)} 卷 / {total_cases} 道大题 / {total_subs} 个小问；"
        f"无背景大题 {no_bg}（其中靠配图给数据 {img_only}）；无答案小问 {no_ans}"
    )
    print(
        f"block 统计：共 {stats['blocks']} 个，"
        f"无背景且无配图丢弃 {stats['dropped_no_bg']}，"
        f"与真题重复丢弃 {stats['dropped_real_dup']}"
    )
    if dry:
        print("（dry-run，未写入）")
        return
    payload = {
        "schema": 3,
        "subject": "信息系统项目管理师",
        "block": "案例分析（模拟/押题卷 + 章节练习）",
        "unit_score": UNIT_SCORE,
        "papers": out,
    }
    OUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"已写入 {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
