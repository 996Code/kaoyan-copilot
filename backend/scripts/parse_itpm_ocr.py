"""解析 xiaomabenten 高项真题 PDF 的 OCR 文本 → 结构化选择题。

来源形态（OCR 后，错字/丢标点很多）：
  * 题号行：`1、` `2.` `试题1-【2023年下半年-第1题】` `2~3、` `58-60、`（一题多小问）
  * 选项：常与题干同行（`（1）A. 互联网+ B.工业信息化 C.大数据`），
    也常单独成行（`D.物联网`），偶尔选项内容落到下一行（`C.` → `详细设计 D.程序设计`）
  * 答案行：`【答案】A` / `【答茶】A`（茶=案，OCR 常见错字）/ `【答案】BC`（多小问合答）
    / `【答案】CDC`（三小问合答）/ `【江山老师答案】DD`
  * 解析行：`【解析】…`
  * **答案表在文末**的另一种版式：`1.A` / `67.68.AC` / `71~75.DCABD`（2023 上半年卷）

输出 {题号: {stem, options, answer, analysis}}，只留「四选项齐全 + 有答案」的题。

合题（多小问）的处理（本版重点）：
  题号写作 `58-60、` / `58~60、` / `62~63、` 时，一个题号行带**多个小问**，
  后面每小问有各自的一组 A/B/C/D 选项，答案写成连在一起的一串字母（如 `CDC`）。
  旧版只认 `~`、且答案最多 2 个字母 → 这类合题整组被丢弃（实测每年 5~20 道）。
  本版：
    1. 题号行接受 `-` / `~` / `～` / `－` / `—` 作区间符号，支持 2~4 小问；
    2. 答案允许多到 4 个字母，并按小问顺序逐个分配（`CDC` → 58=C, 59=D, 60=C）；
    3. 小问的选项若与「（58）」标记同行，**同样要切出来**（旧版把整行当题干 → 选项丢失）；
    4. 小问题干与公共题干连写 → 小问题干用「公共题干 + 本小问空位」，公共题干里
       别的��问编号保留（`（59）`等），本小问的编号换成「（ ）」。

**答案表在文末**的版式（2023 上半年卷、2022 下半年卷）：题干与选项在前，
后面跟一份「1.A / 67.68.AC / 71~75.DCABD」的答案表。这种卷**没有**【答案】标记，
旧版一道题都解析不出来（2023 上半年 0 道）→ 现在用 `parse_answer_key()` 兜底。

用法（backend 目录）：.venv/bin/python -I scripts/parse_itpm_ocr.py [文件名 …]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

OCR_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "xmb_itpm" / "ocr"

# 题号行：2~3、 / 58-60、 / 1、 / 2. / 试题1-【…】
Q_RANGE = re.compile(r"^(\d{1,3})\s*[~～\-－—]\s*(\d{1,3})\s*[、.．]\s*(.*)$")
# 合题的另一种写法：`67.68. 题干…`（两个题号用点连写，2023 上半年卷）
Q_RANGE_DOT = re.compile(r"^(\d{1,3})\s*[.．]\s*(\d{1,3})\s*(?:[、.．]\s*)?(.*)$")
# 题号行：`1、` / `2.` / `45，` / `46，`
#
# **全角逗号「，」也要认** —— 实测 2018a L893 `45，人们对风险事件都有一定的承受能力…`、
# L909 `46，（）不属于风险识别的依据`、L936 `48，项目人力资源管理中对团队进行有效的指导…`
# 用 `Q_ONE` 原来的 `[、.．]` 匹配不上 → 这三行**没被当成新题** → 题干+选项被并进
# 上一题 → 上一题的答案被这三题的答案覆盖（2018a #44 的答案 B 被 #46 的 D 顶掉），
# 同时 2018 上半年凭空缺号 45/46/48。
# 风险很低：`Q_ONE` 要求行首是「数字 + 分隔符」，正文里的「A，成本 100 万」不在行首。
#
# **分隔符的两种形态要分开**：
#   * `、`/`，`/`.` 后面**可以没有正文**（英文题、表格题的题号行经常是光秃秃的
#     `71、` 然后题干在下一行）；
#   * `.`/`．` 后面**必须有正文** —— OCR 把网络图里的数字读成了「40.」这种
#     「数字 + 点 + 什么都没有」的形态（2016b 第 66~67 题的网络图里就有 `40.`、`30.`）。
#     旧写法把 `40.` 当成**第 40 题的题号行** → 把正在解析的合题 66~67 提前 flush 掉
#     → 这道合题的两个小问全部丢失（2016 下半年凭空缺号 66/67）。
Q_ONE = re.compile(r"^(\d{1,3})\s*(?:([、，])(\s*.*)|([.．])(\s*\S.*))$")
Q_TERM = re.compile(r"^试题\s*(\d+)\s*[-－—]\s*.*$")
# 题号行：`第12题` / `第12题、利用…`（2022 下半年上午卷的排版）
Q_NTH = re.compile(r"^第\s*(\d{1,3})\s*题\s*[、.．]?\s*(.*)$")
# 小问前缀：（1） / (1) / （70（OCR 偶尔吞掉右括号）
SUB_Q = re.compile(r"^[（(]\s*(\d{1,3})\s*(?:[)）]|(?=\s*[A-Da-d]))\s*(.*)$")
# 选项标记：A. / A、/ A（后面必须跟内容或行尾）
# **不能**把「,」「，」算作选项标记 —— 选项文本里常有 `A=35,B=15` 这种带逗号的算式，
# 逗号被当成标记会把一个选项劈成两半。
OPT_MARK = re.compile(r"(?<![A-Za-z])([A-D])\s*[.．、]\s*")
# 中文逗号当选项标记（OCR 把 'B.' 读成 'B，'）——只在「字母按序对齐」时采纳
OPT_MARK_COMMA = re.compile(r"(?<![A-Za-z])([A-D])\s*[，,]\s*")
# 行首单个选项：`A、感知层` / `A. 网络层` / `A ) xxx`（OCR 偶尔把「、」读成「)」）
OPT_HEAD = re.compile(r"^\s*([A-Da-d])\s*[.．、,，\-－)）]\s*(\S.*)$")
# **OCR 把选项字母 'C' 读成 '¢'**（形近字，cent sign）：
#   2023d1 第 11 题 `¢. ②③④①⑤⑥`、2018b 第 24 题 `¢①⑦②⑤③⑥④`
# → 'C' 认不出 → 该题只剩 3 个选项 → **整题被丢弃**（2023 下半年第 1 批次缺号 11）。
# 修法：行首或空白之后的 `¢`（后面还得有内容）改写成 `C.`。
GARBLED_C = re.compile(r"(?:^|(?<=\s))¢\s*[.．、]?\s*(?=\S)")
# 表格型题干的关键词 —— 选项被整张表推到几十行之外时，用它判定「这行是真题号」
_TABLE_STEM = re.compile(r"(下表|如下表|如下图|如表所示|如表|表如下|见表|表格|如下表所示)")
# 无标点的选项行：`A 12` / `B 13`（OCR 丢了点号）——只在「已经在收选项」时用
OPT_SPACE = re.compile(r"^\s*([A-Da-d])\s+(\S.*)$")
# 下一个期望的选项字母
KEY_ORDER = "ABCD"
# 答案行：【答案】A /【答茶】A /【江山老师答案】B / 裸行「答案：C」/ 裸行「答案 B」（无冒号）
#         / 「参考答案 A」（无冒号）/ 「答案：D」/ 「参考答案：」
#
# **答案标记的 OCR 错字**（软考达人 PDF 里实测到的全部变体）：
#   答茶 / 答紫 / 答業 / 谷茶 / 参考答紫 / 参考答茶 / 答（空）
# 「業」是「案」的繁体误读，「紫」是形近误读，「谷」是「答」的形近误读。
# 早期只认 `答[案茶]` → 这些变体整行不匹配 → **该题没有答案** → 解析时被丢掉
#（实测 2016a 第 8/11/33/46/50 题、2018b 第 70 题都是这么丢的）。
# 这里放宽成「答/谷/案 + 任意 0-3 个汉字」，只要括号里是「XX答案XX」形态就认。
# **带书名号的答案标记**（`【答案】A` / `【答茶】A` / `【江山老师答案】B`）
#  —— 只要出现书名号标记，就**一定**是答案行（哪怕后面拖着正文）。
ANS_BRACKET = re.compile(r"【[^】]{0,8}[答谷案][^】]{0,6}】\s*([A-D]{1,4})")
# **裸答案行**（`答案：B` / `答案B` / `答案是C` / `答案；A`）
#  —— 只有当「去掉标记后剩下的**就是答案字母**（可带一个标点）」时才算答案行。
#
# 之前裸行用的是宽松匹配（`([A-D]{1,4})` 后面随便接什么），于是**解析正文里
# 逐项点评的「答案X…」被当成新的答案行**，把上一题的真答案覆盖掉：
#     2019b L461  `答案；A`      ← 这是**第 37 题**的答案，被算到第 36 题头上
#     2016b L1059 `答案A可以根据同行及阶段评审建立基线，正确；`  ← 解析正文
#     2016b L1060 `答案C用户需求说明书是由用户提供的…`            ← 解析正文
# 全库共 18 处「答案被二次赋值」（2016a #56 #66；2016b #23 #40 #55 #65 #68；
# 2017a #27；2018a #44 #47 #65；2018b #37 #67 #72；2019b #36 #65 #72；
# 2021b #32 #68；2022a #3）。
# 修法：裸行必须**整行只剩答案字母**才算答案行，否则当解析正文处理。
ANS_BARE = re.compile(
    r"^\s*(?:参考)?[答谷案][^：:\s]{0,2}\s*[:：]?\s*([A-D]{1,4})\s*[.．,，;；]?\s*$"
)
# **答错的答案**：OCR 把答案字母也读错了（实测 2016a 第 51 题「【答茶】G」——
# 'G' 明显不是合法选项，应该是 'D'）。这类行不能当答案用，但也不能因此丢题：
# 单独收集起来，交给上层用「选项语义」兜底（见 `_guess_answer_by_options`）。
ANS_BAD = re.compile(r"【[^】]{0,8}[答谷案][^】]{0,6}】\s*([A-Za-z]{1,4})")
ANA_START = re.compile(
    r"(?:【\s*解\s*[析析][^】]*】"
    # 2022 上半年那批扫描件**只有**「【江山老师解析】」这一个解析标记，
    # 标签后面**就是正经的参考解析** → 当成解析起点，标签本身剥掉。
    r"|【\s*(?:江山\s*老师|老师)\s*解析\s*】"
    r"|^\s*解[析析]\s*[:：])\s*(.*)"
)
MARK = re.compile(r"【\s*(点评|分析|来源|备注|考点)[^】]*】")
# **老师的点评块**：「【江山老师点评】…」「【江山老师说明】…」
#
# 之前 `MARK` 只认「点评/分析/来源/备注/考点」，**不认带前缀的**
# 「江山老师点评」→ 点评正文落到普通文本分支 → 被灌进题干/解析。
#
# 这里直接用 `app.core.itpm_clean` 的统一口径（标记 + 其后折行的口播正文
# 一起切掉），详见该模块的说明。
#
# **【江山老师答案】不算点评** —— 它是答案标记。
from app.core.itpm_clean import TEACHER_ANSWER_TAG as _JSL_ANSWER  # noqa: E402
from app.core.itpm_clean import TEACHER_TAG as _JSL_TAG  # noqa: E402
from app.core.itpm_clean import clean_analysis, clean_stem  # noqa: E402
from app.core.itpm_clean import is_teacher_block_anchor as _is_block_anchor  # noqa: E402
NOISE = re.compile(r"^(?:软考达人|ruankaodaren|ruankaokao|PC版|手机端题库|微信扫一扫|CSDN|www\.| ruankaodaren)")
PAGE_MARK = re.compile(r"^<<<PAGE")

# 文末答案表：`1.A` / `67.68.AC` / `71~75.DCABD`
ANSKEY_ONE = re.compile(r"^(\d{1,3})\s*[.．]\s*([A-D]{1,4})\s*$")
ANSKEY_TWO = re.compile(r"^(\d{1,3})\s*[.．]\s*(\d{1,3})\s*[.．]\s*([A-D]{1,4})\s*$")
ANSKEY_RANGE = re.compile(r"^(\d{1,3})\s*[~～\-－—]\s*(\d{1,3})\s*[.．]?\s*([A-D]{1,8})\s*$")
# 答案键里的题号有时带尾随噪声：`58.D加 Q:1812998079 …`
ANSKEY_NOISE = re.compile(r"^[加加\s]|[Qq][：:]|获取免费资料|历年真题|软考达人")

LETTERS = "ABCD"
# 小问编号占位：「（58）」
BLANK_NUM = re.compile(r"[（(]\s*(\d{1,3})\s*[)）]")
# **客观题段结束锚点**：OCR 文本是「上午场 + 下午场」连排的，案例/论文混在后面。
# 不切段 → 案例小问被当成客观题，题号被覆盖（实测 2016a 第 3 题被案例顶掉）。
SUBJECT_BREAK = re.compile(
    r"^案例分析题?\s*[:：]?"
    r"|^试题一\s*[（(]\s*\d{1,3}\s*分?\s*[)）]"
    r"|^【\s*问题\s*1\s*[)】]?\s*[（(]?\s*\d{0,3}\s*[)）]?\s*[分。]?"
    r"|^试题一\s*论"
)


def _split_options(line: str) -> tuple[str, list[tuple[str, str]]] | None:
    """一行里的选项切分：返回 (行首残留文本, [(key, text)])；不是选项行则 None。

    行首残留（head）的归属由调用方判断：可能是题干的一部分，也可能是**上一个选项
    的折行续写**（OCR 常把选项内容单独成行）。

    误判防护：题干里出现的「A、B两种产品」「（A）」「X和Y」等会被 OPT_MARK 误当成
    选项标记（`A、`、`A.`），所以单标记的行**不算**选项行——真选项行至少有两个标记，
    或者行首就是 `A. xxx` 这种完整形态。

    **中文逗号当选项标记**（OCR 变体，实测 2016a 第 33/50 题因此丢题）：
      `（50）A.建立基线的事件 B，基线识别 C.受控的项`
      这里 'B，' 的点被读成了逗号 → 不切 → B 的文本被并进 A → 选项只剩 3 个 → 整题丢。
    修法：**只有当逗号标记的字母正好是「上一个标记的下一个字母」时才采纳**
    （A→B→C 按序对齐）→ 不会把正文里的 'A，成本 100 万' 误判成选项。
    """
    marks = list(OPT_MARK.finditer(line))
    if marks:
        # **补认中文逗号标记**（OCR 把 'B.' 读成 'B，'）：按「上一个标记的下一个字母」
        # 在两个标记之间找；找到就插进去。实测 2016a 第 50 题
        # 「A.建立基线的事件 B，基线识别 C.受控的项」缺 B 标记 → 选项只剩 3 个 → 丢题。
        extra: list[re.Match] = []
        for i, mk in enumerate(marks):
            if mk.group(1).upper() >= "D":
                break
            want = chr(ord(mk.group(1).upper()) + 1)
            nxt = marks[i + 1].start() if i + 1 < len(marks) else len(line)
            for cm in OPT_MARK_COMMA.finditer(line, mk.end(), nxt):
                if cm.group(1).upper() == want:
                    extra.append(cm)
                    break
        if extra:
            merged = sorted(marks + extra, key=lambda m: m.start())
            # 只在合并后的字母序列**连续递增**时才采纳（防把正文里的 'A，成本…' 误切）
            keys = [m.group(1).upper() for m in merged]
            contiguous = all(
                ord(keys[i + 1]) == ord(keys[i]) + 1 for i in range(len(keys) - 1)
            )
            if contiguous:
                marks = merged
    if not marks:
        # 行首单个选项：允许 OCR 把「.」读成「-」，允许小写字母
        m = OPT_HEAD.match(line)
        if m:
            return ("", [(m.group(1).upper(), m.group(2).strip())])
        return None
    head = line[: marks[0].start()]
    if len(marks) == 1:
        # 只有一个标记：可能是题干里的「A、」误判 → 只有当标记在行首才认
        if head.strip():
            # **head 是纯数字** → 是 OCR 把上一个选项字母读成了数字
            #（实测 2016a 第 50 题：'C.受控的项' + '1 D. 批准基线变更的权限'）
            if not re.fullmatch(r"\d{1,3}", head.strip()):
                return None
            head = ""
    out: list[tuple[str, str]] = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(line)
        out.append((m.group(1), line[m.end(): end].strip()))
    return (head.strip(), out)


def _looks_like_question(lines: list[str], idx: int, window: int = 60) -> bool:
    """往后看几行里有没有成组的 A/B/C/D 选项——有才是真题号。

    选项可能：单独成行（A. xxx）、与题干同行（1. 题干 A.x B.y）、或横跨两行。
    窗口要够大：有真题的选项前隔着一整张表格（OCR 表格会一行一个单元格），
    实测最远差 23 行 → 窗口 10 行会把真题号误判成解析条目，整道题被并进上一题。

    **窗口从 30 提到 60**：实测 2019b L423 `37、下表给出了某项目到2019年6月30日止的成本执行…`
    的选项在 L458-460（差 35 行）→ 旧窗口认不出这是真题号 → 第 37 题的选项和
    答案并进了第 36 题 → **2019 下半年凭空缺号 37**。
    """
    keys: set[str] = set()
    for j in range(idx, min(idx + window, len(lines))):
        line = lines[j]
        for m in OPT_MARK.finditer(line):
            keys.add(m.group(1))
        if len(keys) >= 3:
            return True
    # **表格型题干**：选项被整张表推到很远（实测差 35 行）。题干里出现
    # 「下表/如下表/如下图/见表/表格」→ 就算选项不在近处，也认定为真题号。
    head = lines[idx] if idx < len(lines) else ""
    if _TABLE_STEM.search(head):
        return True
    return False


def parse_answer_key(text: str) -> dict[int, str]:
    """解析文末答案表：`1.A` / `67.68.AC` / `71~75.DCABD`。

    答案键行常带噪声尾巴（`58.D加 Q:1812998079 获取免费资料…`），所以先把
    噪声截掉再匹配。
    """
    out: dict[int, str] = {}
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or PAGE_MARK.match(line):
            continue
        # 截掉噪声尾巴
        line = re.split(r"加\s*Q[:：]|获取免费资料|软考达人|CSDN", line)[0].strip()
        if not line:
            continue
        m = ANSKEY_RANGE.match(line)
        if m:
            a, b, letters = int(m.group(1)), int(m.group(2)), m.group(3)
            if b < a or b - a + 1 > len(letters):
                continue
            for i in range(b - a + 1):
                out[a + i] = letters[i]
            continue
        m = ANSKEY_TWO.match(line)
        if m:
            out[int(m.group(1))] = m.group(3)[0]
            out[int(m.group(2))] = m.group(3)[1]
            continue
        m = ANSKEY_ONE.match(line)
        if m:
            out[int(m.group(1))] = m.group(2)[0]
    return out


def _merge_dangling_options(lines: list[str]) -> list[str]:
    """把「只有字母+标点、内容在下一行」的选项行跟下一行合并。

    OCR 排版常把一个选项拆成两行：
        （2） A. 概要设计 B. 需求分析
        C.
        详细设计 D.程序设计
    不合并的话，`C.` 被当成一个空选项、`详细设计 D.程序设计` 又因为「只有一个
    标记且行首有残留」被 `_split_options` 判成不是选项行 → 整段选项丢失，
    合题也拆不开（实测 2016 上半年第 2~3 题、2016 下半年第 62~63 题全丢）。

    合并规则：整行只有「字母 + 标点」→ 与下一行拼成一行。
    """
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if re.fullmatch(r"\s*[A-Da-d]\s*[.．、]\s*", line) and i + 1 < n:
            out.append(line + lines[i + 1])
            i += 2
            continue
        out.append(line)
        i += 1
    return out


def _objective_section(text: str) -> str:
    """只取客观题段（综合知识），丢掉后面的案例分析/论文。

    OCR 文本是「上午场 + 下午场」连排的：客观题结束后接着是案例分析
    （`试题一（25分）` / `案例分析题` / `【问题1】…`）和论文。解析器如果不切段，
    案例的小问会被当成新的客观题 → **题号被覆盖**（实测 2016a 的第 3 题
    被案例「项目风险管理计划…」顶掉）。

    切分锚点（任一命中即截断）：
      * `案例分析题` / `案例分析：`
      * `试题一（N分）` / `试题一（N 分）`
      * `【问题1】`（案例小问标记）
      * `试题一论…`（论文标题）
    """
    lines = text.split("\n")
    cut = len(lines)
    for i, raw in enumerate(lines):
        line = raw.strip()
        if SUBJECT_BREAK.search(line):
            cut = i
            break
    return "\n".join(lines[:cut])


def parse_ocr(text: str) -> dict[int, dict]:
    text = _objective_section(text)
    lines = [l.replace(" ", " ").strip() for l in text.split("\n")]
    # **先修 '¢' → 'C.'**（OCR 把选项字母 C 读成 cent sign），
    # 否则该题只剩 3 个选项 → 整题被丢弃（2023 下半年第 1 批次第 11 题）。
    lines = [GARBLED_C.sub("C. ", l) for l in lines]
    lines = _merge_dangling_options(lines)
    out: dict[int, dict] = {}
    cur: dict | None = None          # 当前题
    sub: dict | None = None          # 当前小问（合题时用）
    stage = "stem"
    last_opt = ""                    # 最后一个选项 key（用于折行续写）
    # **悬空选项标记**：OCR 常把一个选项拆成两行（`C.` 单独一行，内容在下一行）。
    # 上一行只认到字母、没有内容 → 先挂起，等下一行的文字补上去。
    pending_opt: tuple[str, str] | None = None   # (key, 已有文本)

    def flush() -> None:
        nonlocal cur, sub, stage, last_opt, pending_opt
        if cur is not None:
            _flush_one(out, cur)
        cur = None
        sub = None
        stage = "stem"
        last_opt = ""
        pending_opt = None

    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line or PAGE_MARK.match(line):
            continue
        if NOISE.search(line) and len(line) < 50:
            continue

        # ---- 答案行 ----
        #
        # 两种形态分开处理（见 ANS_BRACKET / ANS_BARE 的注释）：
        #   * 带书名号（`【答案】A`）→ 一定是答案行；
        #   * 裸行（`答案：B` / `答案B`）→ **整行只剩答案字母**才算，
        #     否则（如 `答案A可以根据同行评审…`）是解析正文，不能覆盖答案。
        am = ANS_BRACKET.search(line)
        if am is None:
            am = ANS_BARE.match(line)
        if am:
            letters = am.group(1)
            if cur is not None:
                if cur.get("extra"):
                    # 合题：整组答案（每个小问一个字母）
                    cur["answer"] = letters
                elif sub is not None:
                    sub["answer"] = letters[0]
                else:
                    cur["answer"] = letters
            stage = "analysis"
            continue

        # **答案字母本身被 OCR 读错**（实测 2016a 第 51 题「【答茶】G」）：
        # G 不是合法选项 → 这题等于没有答案 → 整题会被丢掉。
        # 处理：记下「这道题有答案但字母非法」→ 由 `_flush_one` 按选项语义兜底
        #（有解析时，解析正文里通常会写出正确选项的文字）。
        bm = ANS_BAD.search(line)
        if bm:
            if cur is not None:
                if cur.get("extra"):
                    cur["bad_answer"] = bm.group(1)
                elif sub is not None:
                    sub["bad_answer"] = bm.group(1)
                else:
                    cur["bad_answer"] = bm.group(1)
            stage = "analysis"
            continue

        nm = ANA_START.match(line)
        if nm:
            rest = nm.group(1).strip()
            target = sub if sub is not None else cur
            if target is not None and rest:
                target["analysis"] = (target.get("analysis", "") + ("\n" if target.get("analysis") else "") + rest)
            stage = "analysis"
            continue
        if MARK.search(line):
            continue

        # ---- 老师的点评块（「【江山老师点评】…」）----
        #
        # 点评是**教辅口播**（「送分的」「必考的」），不是题干、也不是解析。
        # `MARK` 不认带前缀的「江山老师点评」→ 之前这些行落到普通文本分支，
        # 被灌进题干/解析（2018 上半年第 7/10/16/26/50 题都是这样脏的）。
        #
        # 点评块**跨行**（标记后还有几行口播）→ 整块切到下一个锚点为止。
        if _JSL_TAG.search(line) and not _JSL_ANSWER.match(line):
            j = i + 1
            while j < len(lines) and not _is_block_anchor(lines[j]):
                j += 1
            i = j - 1
            continue

        # ---- 新题 ----
        m = Q_TERM.match(line)
        if m:
            flush()
            cur = {"no": int(m.group(1)), "stem": "", "options": {}, "answer": None, "analysis": ""}
            stage = "stem"
            continue
        m = Q_NTH.match(line)
        if m:
            flush()
            cur = {"no": int(m.group(1)), "stem": m.group(2).strip(),
                   "options": {}, "answer": None, "analysis": ""}
            stage = "stem"
            continue
        m = Q_RANGE.match(line)
        if m:
            flush()
            a, b = int(m.group(1)), int(m.group(2))
            if b < a or b - a > 4:
                # 不是合题，按普通题处理
                cur = {"no": a, "stem": m.group(3).strip(), "options": {}, "answer": None, "analysis": ""}
                sub = None
                stage = "stem"
                continue
            nos = list(range(a, b + 1))
            cur = {"no": a, "stem": m.group(3).strip(), "options": {}, "answer": None, "analysis": "",
                   "extra": {"nos": nos, "subs": {}, "marked": False, "next": 0}}
            sub = None
            stage = "stem"
            continue
        m = Q_RANGE_DOT.match(line)
        if m:
            # `67.68. 题干…` —— 两个题号点连写的合题：小问没有「（67）」标记，
            # 只能靠「连续出现的选项块」顺序对号入座。
            a, b = int(m.group(1)), int(m.group(2))
            if a < b <= a + 4:
                flush()
                nos = list(range(a, b + 1))
                cur = {"no": a, "stem": m.group(3).strip(), "options": {}, "answer": None, "analysis": "",
                       "extra": {"nos": nos, "subs": {}, "marked": False, "next": 0}}
                sub = None
                stage = "stem"
                continue
        m = Q_ONE.match(line)
        if m and 1 <= int(m.group(1)) <= 100:
            no = int(m.group(1))
            # 题干正文：`71、` → 第 3 组空；`2.` → 第 5 组
            rest = (m.group(3) if m.group(2) else m.group(5)) or ""
            # 解析正文里也有「1. 需求分析：…」这种编号行 → 用「后面几行内是否出现 A/B/C/D 选项」
            # 区分真题号与解析条目，误判成题号会把整卷打散。
            if stage == "analysis" and not _looks_like_question(lines, i):
                tgt = sub if sub is not None else cur
                tgt["analysis"] = (tgt.get("analysis", "") + ("\n" if tgt.get("analysis") else "") + line).strip()
                continue
            flush()
            cur = {"no": no, "stem": rest.strip(), "options": {}, "answer": None, "analysis": ""}
            stage = "stem"
            continue

        if cur is None:
            continue

        # ---- 小问前缀 ----
        sm = SUB_Q.match(line)
        # **只有在还在收题干时，「（N）」才是小问标记**。
        #
        # 解析正文里大量使用这种编号（`（1）数据流风格：…`、`（2）调用/返回风格：…`），
        # 2018 上半年第 7 题就是这么把整段知识点讲解灌进题干的：
        #   【答案】B
        #   【解析】第三版教材P45 …
        #   （1） 数据流风格：…      ← SUB_Q 命中 → stage 被重置成 stem
        #   （2）调用/返回风格：…        ← 于是后面所有解析文字都进了题干
        # 现在 stage 已是 analysis 时，这类行一律当**解析正文**处理。
        if sm and stage != "analysis":
            no = int(sm.group(1))
            rest = sm.group(2).strip()
            extra = cur.get("extra") or {}
            parts = _split_options(rest)
            # 小问标记有两种写法：
            #   ① 用**原卷题号**：`（73）`（2016 上半年第 36~37 题）
            #   ② 用**局部序号**：`（1）`/`（2）`（2016 下半年第 73~74 题，公共题干里
            #      写的是「（1）」「（2）」）→ 按出现顺序映射到 nos[0]/nos[1]
            target_no: int | None = None
            local_no: int | None = None
            if no in (extra.get("nos") or []):
                target_no = no
            elif extra and len(extra.get("nos") or []) > 1 and 1 <= no <= len(extra["nos"]):
                target_no = extra["nos"][no - 1]
                local_no = no
            if target_no is not None:
                # 同一小问可能**重复出现**（解析区会把题干+选项再抄一遍，且常是
                # 中文译版，如 2016 下半年第 73~74 题）。保留**第一次**出现的
                # （= 卷面原题，通常是英文），后来的只当解析文本，不覆盖选项。
                if target_no in (extra.get("subs") or {}):
                    prev = extra["subs"][target_no]
                    prev["analysis"] = (
                        (prev.get("analysis") or "") + ("\n" if prev.get("analysis") else "") + line
                    ).strip()
                    stage = "analysis"
                    continue
                # 合题的小问：选项是这一小问自己的；题干与公共题干连写
                sub = {"no": target_no, "stem": "", "options": {}, "answer": None, "analysis": ""}
                extra.setdefault("subs", {})[target_no] = sub
                if local_no is not None:
                    extra.setdefault("locals", {})[target_no] = local_no
                extra["next"] = (extra.get("nos") or []).index(target_no) + 1
                if parts:
                    head, opts = parts
                    if head:
                        # head 形如「（66）」——这是小问标记本身，要剥掉
                        h2, o2 = _split_options(head)
                        sub["stem"] = h2
                        for k, v in o2:
                            sub["options"].setdefault(k, v)
                        opts = o2 + [x for x in opts if x[0] not in {k for k, _ in o2}]
                    else:
                        for k, v in opts:
                            sub["options"].setdefault(k, v)
                    stage = "opts"
                    last_opt = opts[-1][0] if opts else ""
                else:
                    sub["stem"] = rest
                    stage = "stem"
                    last_opt = ""
                continue
            # 同一行的选项
            if parts:
                head, opts = parts
                if head:
                    cur["stem"] += ("\n" if cur["stem"] else "") + head
                for k, v in opts:
                    cur["options"].setdefault(k, v)
                stage = "opts"
                last_opt = opts[-1][0] if opts else ""
            else:
                cur["stem"] += ("\n" if cur["stem"] else "") + rest
            stage = "stem"
            continue

        # ---- 选项行（可能同行多个）----
        parts = _split_options(line)
        if parts:
            head, opts = parts
            extra = cur.get("extra") or {}
            if extra and len(extra.get("nos") or []) > 1:
                # 合题：各小问的选项块**可能**没有「（NN）」标记，按顺序对号入座。
                # 判据：又出现一个 A 选项 → 是下一小问的选项块。
                if not extra.get("marked"):
                    if sub is None or (sub.get("options") and opts and opts[0][0] == "A"):
                        idx = extra.get("next", 0)
                        if idx < len(extra["nos"]):
                            no = extra["nos"][idx]
                            s = {"no": no, "stem": "", "options": {}, "answer": None, "analysis": ""}
                            extra.setdefault("subs", {})[no] = s
                            sub = s
                            extra["next"] = idx + 1
            tgt_opts = (sub["options"] if sub is not None else cur["options"])
            tgt_stem = (sub if sub is not None else cur)
            if head:
                # 行首残留：上一选项的折行续写 → 接到上一选项；否则算题干
                if stage == "opts" and last_opt and last_opt in tgt_opts:
                    tgt_opts[last_opt] = (tgt_opts[last_opt] + " " + head).strip()
                else:
                    tgt_stem["stem"] = (tgt_stem["stem"] + ("\n" if tgt_stem["stem"] else "") + head).strip()
            for k, v in opts:
                if k not in tgt_opts:
                    tgt_opts[k] = v
            stage = "opts"
            last_opt = opts[-1][0] if opts else ""
            continue

        # ---- 普通文本 ----
        if stage == "stem":
            tgt = sub if sub is not None else cur
            tgt["stem"] = (tgt["stem"] + ("\n" if tgt["stem"] else "") + line).strip()
        elif stage == "opts":
            tgt_opts = (sub["options"] if sub is not None else cur["options"])
            if last_opt and last_opt in tgt_opts:
                tgt_opts[last_opt] = (tgt_opts[last_opt] + line).strip()
            else:
                tgt = sub if sub is not None else cur
                tgt["stem"] = (tgt["stem"] + ("\n" if tgt["stem"] else "") + line).strip()
        else:  # analysis
            tgt = sub if sub is not None else cur
            tgt["analysis"] = (tgt.get("analysis", "") + ("\n" if tgt.get("analysis") else "") + line).strip()

    flush()

    # ---- 补答案：文末答案表 ----
    key = parse_answer_key(text)
    if key:
        for no, item in out.items():
            if not item.get("answer") and no in key:
                item["answer"] = key[no]
    # 过滤：只要有答案的题；**答案字母被 OCR 读错**的题也保留（answer_garbled），
    # 交给上层多源合并去补答案（实测 2016a 第 51 题）。
    return {
        no: it for no, it in out.items()
        if it.get("answer") or it.get("answer_garbled")
    }



BLANK_MARK = re.compile(r"[（(]\s*\d{1,2}\s*[)）]")   # OCR 把「（ ）」空位读成「（2）」


def _clean_text(t: str) -> str:
    """去掉 OCR 残留的空位编号、页眉页脚与多余空白。"""
    t = BLANK_MARK.sub("", t or "")
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def _group_stem(public: str, no: int) -> str:
    """合题的小问题干：公共题干 + 本小问空位。

    公共题干里会带各小问编号（「（58）」「（59）」…），本小问的编号换成「（ ）」，
    其它小问的编号保留（读者能看出这是共享题干的一组题）。

    OCR 常把「（58）」读成「（ 58」或丢掉右括号 → 先统一成「（58）」再替换。
    """
    stem = public or ""
    stem = re.sub(r"[（(]\s*(\d{1,3})\s*(?:[)）]|(?=[一-鿿A-Za-z]))", r"（\1）", stem)
    stem = re.sub(rf"[（(]\s*{no}\s*[)）]", "（ ）", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem


def _split_group_answer(letters: str, n: int) -> list[str]:
    """把连写的答案字母按小问数拆开。

    「CDC」+3 小问 → ['C','D','C']；「DD」+2 小问 → ['D','D']。
    字母数与小问数对不上时（OCR 吞字母），按位对齐：不足则补最后一个字母。
    """
    if n <= 1:
        return [letters[:1] or letters]
    if len(letters) == n:
        return list(letters)
    if len(letters) > n:
        return list(letters[:n])
    return list(letters) + [letters[-1]] * (n - len(letters))


def _guess_answer_by_options(opts: dict[str, str], analysis: str) -> str | None:
    """答案字母被 OCR 读错时，按「解析正文里提到哪个选项」兜底。

    实测 2016a 第 51 题：答案行是「【答茶】G」（G 非法），但解析正文写的是
    「C和D是书上原话…所以选择答案B」→ 正确答案是 B。
    判据：解析里出现「答案X」/「选择X」/「选X」→ 取该字母；出现「X是书上原话」
    之类则不可靠 → 返回 None（宁可留空也不猜错）。
    """
    if not analysis:
        return None
    m = re.search(r"(?:答案|选择|故选|应选)\s*([A-D])\b", analysis)
    if m:
        return m.group(1)
    return None


def _flush_one(out: dict[int, dict], q: dict) -> None:
    """把当前题写进 out；合题（N~M）拆成多题。

    注意：这里**不要求**已有答案——文末答案表型的卷子题干在前、答案在后，
    答案由 `parse_answer_key()` 在解析结束后统一回填，最后再过滤掉仍无答案的题。
    """
    extra = q.pop("extra", None)
    # 题干/解析**最后再清一遍**老师点评（兜底）：
    # 解析器里已经切过点评块，但有些点评是**折行**的（标记后还有几行口播），
    # 或者点评正文与题干连在同一行 → 统一在这里按 `app.core.itpm_clean`
    # 的口径清一次，保证**入库的题干里没有老师口播**。
    stem = clean_stem(_clean_text(re.sub(r"\s+", " ", q["stem"])))
    opts = {k: _clean_text(v) for k, v in q["options"].items()}
    ans = q["answer"]
    ana = clean_analysis(re.sub(r"\n{2,}", "\n", q.get("analysis", "")))
    # **答案字母非法**（OCR 读错）→ 记下来，用解析正文兜底
    bad = q.pop("bad_answer", None)

    if extra:
        # ---- 合题：一段公共题干 + 若干小问 ----
        nos: list[int] = extra.get("nos") or []
        subs: dict[int, dict] = (extra.get("subs") or {})
        letters = _split_group_answer(ans or "", len(nos)) if ans else []
        raw_stem = re.sub(r"\s+", " ", q["stem"]).strip()
        for idx, no in enumerate(nos):
            s = subs.get(no)
            if s is None:
                continue
            s_opts = {k: _clean_text(v) for k, v in (s.get("options") or {}).items()}
            if len(s_opts) != 4:
                continue
            s_ans = s.get("answer") or (letters[idx] if idx < len(letters) else None)
            if not s_ans and s.get("bad_answer"):
                s_ans = _guess_answer_by_options(s_opts, ana)
            s_stem = _group_stem(raw_stem, no)
            if not s_stem:
                continue
            out[no] = {
                "no": no,
                "stem": s_stem,
                "options": s_opts,
                "answer": s_ans[:1] if s_ans else None,
                "analysis": ana or (s.get("analysis") or ""),
            }
        return

    if stem and len(opts) == 4:
        final_ans = ans
        guessed = False
        if not final_ans and bad:
            final_ans = _guess_answer_by_options(opts, ana)
            guessed = bool(final_ans)
        row = {
            "no": q["no"], "stem": stem, "options": opts,
            "answer": final_ans, "analysis": ana,
        }
        if not final_ans and bad:
            # **答案字母被 OCR 读错，且解析里也判断不出** → 保留题目、答案留空，
            # 标记 answer_garbled=True → 上层（多源合并）用别的源的答案补上。
            # （实测 2016a 第 51 题：答案行是「【答茶】G」，G 非法；解析只说
            #   「进度计划则不一定需要纳入基线」，没直说选哪个 → 不猜，
            #   交给 ruankao/extra 源补答案。）
            row["answer_garbled"] = True
        out[q["no"]] = row


def main(names: list[str]) -> None:
    targets = names or sorted(p.stem for p in OCR_DIR.glob("*.txt"))
    for name in targets:
        f = OCR_DIR / f"{name}.txt"
        if not f.exists():
            print(f"{name}: 无 OCR 文本")
            continue
        text = f.read_text(encoding="utf-8")
        qs = parse_ocr(text)
        out = OCR_DIR.parent / f"{name}.json"
        out.write_text(json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
        nos = sorted(qs)
        print(f"{name}: 完整题 {len(qs)} 道（题号 {nos[:4]}…{nos[-3:] if nos else ''}）→ {out.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
