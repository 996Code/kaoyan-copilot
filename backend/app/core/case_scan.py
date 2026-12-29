"""扫描件转出的文本 → 案例大题（背景 + 小问 + 参考答案）。

背景（2026-12-18）
------------------
高项案例分析的真题有三种「扫描件转文本」的形态，格式各不相同：

  A. **MinerU markdown**（`data/raw/mineru/<期次>/full.md`，质量最好）
     表格被还原成 HTML、小问标记规范：`## 试题二` / `## 【说明】` /
     `【问题 1】(10 分)` / `## 【参考答案】` / `## 【问题1】(10分)`。

  B. **信管网 PDF 的文本层**（`data/raw/xmb_itpm/ocr/<期次>_case_cnitpm.txt`）
     纯文本：`试题一(25 分)` / `[说明]` / `[问题 1](8 分)` /
     `信管网 2020 年…标准参考答案：` / `【问题 1】（8 分）`。

  C. **本地 Vision OCR 的文本**（`data/raw/xmb_itpm/ocr/<期次>.txt`，质量最差）
     错字连篇：「问题」→「同题」、「答案」→「答茶」、标签吞括号，
     而且**大题标题整行丢失**（只能靠「阅读下列说明」定位）。

三种形态的共性：
  * 大题 = 背景（`【说明】`/`[说明]` 之后）+ 若干**小问**；
  * 题面组的小问编号从 1 递增，**答案组的小问编号又从 1 开始** ——
    这个「编号重置」就是答案块的天然分界；
  * 分值写在标记后的括号里：`【问题1】（8 分）`。

本模块只做纯解析（无 IO、无 DB），输出的 `SubQuestion` 与
`app.core.case_split` 同构，下游的清洗 / 分发 / rubric 挂载 / 卷重建
全部复用现成口径。

对外接口：
  * `strip_noise(text)` —— 去页眉页脚 / 广告 / 页码
  * `split_cases(text)` —— 切成 [(大题名, 大题正文)]
  * `parse_case_block(block)` —— (背景, 小问列表)
"""

from __future__ import annotations

import re

from app.core.case_split import SubQuestion, _clean, _strip_lead

# ---------------------------------------------------------------- 噪声

_NOISE_PATTERNS = (
    re.compile(r"^<<<PAGE\s+\d+>>>$"),
    # 信网网的文本层用「===== PAGE 5 len 131」做分页标记（**行尾没有等号**）
    re.compile(r"^=+\s*PAGE\s+\d+\s+len\s+\d+\s*=*$"),
    # 代码块围栏（MinerU 把答案里的公式块包成 ```txt … ```）
    re.compile(r"^```+\s*\w*\s*$"),
    re.compile(r"^.*ruankaodaren\.com.*$"),
    re.compile(r"^.*cnitpm\.com.*$"),
    re.compile(r"^手机端题库[:：].*$"),
    re.compile(r"^PC端题库[:：].*$"),
    re.compile(r"^软考达人[:：].*$"),
    re.compile(r"^信管网\(www\.cnitpm\.com\).*$"),
    re.compile(r"^信管网资料库\(www\.cnitpm\.com/down/\).*$"),
    re.compile(r"^\d{1,3}$"),
)
_NOISE_EXACT = {
    "你", "劣", "daren", "uankao", "C）", "C", "c）", "ruankaodaren.com",
    "信管网——专业、专注、专心，成就你的项目管理师梦想！",
}

# ---------------------------------------------------------------- 广告 / 水印
#
# 扫描件（软考达人的 PDF）每一页都盖着水印与推广页眉：
#
#     ## >>> - 2020年11月信息系统项目管理师-案例分析真题解析（二）
#     软考达人：软考专业备考平台，免费提供6w+软考题库，1TB免费专业备考资料
#     手机端题库：微信搜索「软考达人」 / PC端题库：www.ruankaodaren.com
#     【江山老师点评】多次考了，太简单了，送分题
#
# 这些行**整行**从正文里剔掉 —— 之前只剔了「软考达人：」开头的一行，
# 结果「>>> - …真题解析（一）」直接留在了题干和答案里（学生看到的是
# 一句莫名其妙的「【2020年11月信息系统项目管理师-案例分析真题解析（一）】」）。
#
# 判据：这些行都是**页眉/水印/点评**，长度短、且含固定的推广词。
_AD_PATTERNS = (
    re.compile(r"^>>>\s*.*$"),
    re.compile(r"^.*真题解析.*$"),
    re.compile(r"^.*软考达人.*$"),
    re.compile(r"^.*题库[:：].*$"),
    re.compile(r"^.*微信搜索.*$"),
    re.compile(r"^.*端题库.*$"),
    re.compile(r"^.*承机.*$"),
    re.compile(r"^.*承札.*$"),
    re.compile(r"^【\s*(?:江山老师|老师|软考达人)[^】]*】.*$"),
    re.compile(r"^（?\s*(?:江山老师|老师)[^）】]*[)）].*$"),
    re.compile(r"^讲师[:：].*$"),
    re.compile(r"^软考资料免费获取$"),
    re.compile(r"^微信扫一扫.*$"),
    re.compile(r"^最新软考题库$"),
    re.compile(r"^\d+[WMwm+]?\+?免费题库$"),
    re.compile(r"^免费备考资料$"),
    re.compile(r"^PC版题库.*$"),
    re.compile(r"^考完答案解析$"),
    re.compile(r"^出成绩后投票$"),
    re.compile(r"^\d+票\s*\d+%$"),
    re.compile(r"^.*阅卷标准.*$"),
    re.compile(r"^EV计算采用.*$"),
    re.compile(r"^原题扫码查看$"),
)
# 「答案1：--第一列，建议这种进行作答！」既是**广告**（后半句）又是
# **答案块的起点标记**（前半句）→ 整行换成干净的标记，广告部分丢掉。
_ANS_NUM_LINE_RE = re.compile(r"^#{0,4}\s*答案\s*(\d+)\s*[:：].*$")
# 「## 参考答案:」/「## 【参考答案】」—— 答案块起点（标题行形式）
_ANS_HEAD_LINE_RE = re.compile(
    r"^#{0,4}\s*(?:【\s*参考答[案茶業紫谷]\s*】|参考答案\s*[:：]?)\s*$", re.M
)
# 「【说明:原题展示，此例前面说装修完成和后面的计算好像也不匹配】」
# —— 老师补充的**另一个例题**，既不是题面也不是答案，整块切掉。
_TEACHER_EXTRA_RE = re.compile(r"^#{0,4}\s*【\s*说明[:：][^】]*原题展示[^】]*】.*$")
# 老师的**点评/解析块**起点：
#     ## 江山老师解析：
#     ## 【江山老师点评】
#     【江山老师说明】…
#     【江山老师答案】D
#
# 块里的内容是**教辅补充**（口播讲解、考点闲聊），不是参考答案。
# 从这里一直跳到下一个小问标记 / 大题标题为止。
#
# 注意：案例背景里出现的「江山老师」是**题干人物**（2020 下半年「试题三」
# 里「产品经理江山老师兼任项目经理」）→ 不能按「含江山老师」来剔，
# 只认**块起始标记**。
_TEACHER_BLOCK_RE = re.compile(
    r"^#{0,4}\s*(?:"
    r"【\s*江山老师(?:点评|说明|提示|温馨提示|分析)[^】]*】"
    r"|江山老师(?:解析|点评|说明|提示|分析|总结)\s*[:：]?\s*$"
    r"|江山老师\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\s*$"
    r")"
)
# 老师的点评标题（行内带后缀）：「江山老师点评，这个在考前我们是精准预测到的：」
_TEACHER_INLINE_RE = re.compile(
    r"^#{0,4}\s*江山老师(?:点评|解析|说明|提示|分析|总结)[，,].*$"
)
# 正文里的来源标注：「【转自信管网(cnitpm.com)】」「【来源：…】」——不是题面内容。
# 三个坑：
#  ① 标注经常**没有右括号**（扫描件被截断）→ 右括号可选；
#  ② 标注里可能带**换行**（OCR 把「【转自信管网」和下一行拆开）→ 允许跨行；
#  ③ 标注后面紧跟小问标记 `【问题 1】` → 匹配范围里**不能含【**，
#     否则会把小问标记一起吃掉（2020 下半年「试题二」的问题1 就是这么丢的）。
_SOURCE_TAG_RE = re.compile(
    r"[【\[]\s*(?:转自|来源|出处)[^】\]\n【\[]{0,40}[】\]]?"
    # 「【转自信管网」后面**没有右括号**，下一行就是小问标记 →
    # 这时只能吃掉「【转自信管网」这几个字，不能碰下一行的【
    r"|【\s*转\s*(?:自信网)?(?:\s*\(\s*(?:www\.)?cnitpm\.com\s*\))?"
    r"(?![^】\n]*】)"
)
# 老师的点评/说明/知识点索引 —— 是**教辅补充**，不是参考答案：
#   【江山老师点评】… 【相关知识点解析】… 【江山老师说明】…
#   它们紧跟在答案后面，会被当成答案的一部分（「问题4」的答案里混进整段点评）。
_TEACHER_NOTE_RE = re.compile(
    r"(?:【\s*(?:江山老师|老师)(?:点评|说明|提示|温馨提示|分析)[^】\]]{0,60}】"
    r"|【\s*相关知识点解析[^】\]]{0,40}】)"
)


def strip_noise(text: str) -> str:
    """去掉页眉页脚 / 广告 / 水印 / 页码，保留正文换行结构。

    三类行被整行剔掉：
      ① **页眉页脚与页码**（`_NOISE_PATTERNS`）；
      ② **广告/水印**（`_AD_PATTERNS`）—— 软考达人每页盖的
         「>>> - …真题解析」「软考达人：…」「【江山老师点评】…」；
      ③ **老师补充的例题块**（`_TEACHER_EXTRA_RE` 起的整段）——
         「【说明:原题展示…】」之后是老师另举的例子，不是本题的答案。

    图片行（`![](images/xxx.jpg)`）**保留** —— 里面是网络图/正态分布图，
    是答题必需的。但首页的两张推广二维码图由 `scan_assets.is_promo_image`
    判定后剔除。
    """
    out: list[str] = []
    lines = (text or "").split("\n")
    i = 0
    n = len(lines)
    drop_next_image = False
    while i < n:
        line = lines[i]
        s = line.strip()
        i += 1
        if not s:
            continue
        if s in _NOISE_EXACT:
            continue
        if any(p.match(s) for p in _NOISE_PATTERNS):
            continue
        if any(p.match(s) for p in _AD_PATTERNS):
            # 「考完答案解析」「出成绩后投票」后面跟的是**投票二维码** ——
            # 广告行剔了，图也得剔（不然学生点开就是一张二维码）。
            drop_next_image = bool(_AD_IMAGE_HOST_RE.match(s))
            continue
        if drop_next_image:
            drop_next_image = False
            if _IMG_LINE_RE.match(s):
                continue
        if any(p.match(s) for p in _AD_PATTERNS):
            continue
        # 老师补充的例题块：从「【说明:原题展示…】」到下一个小问标记为止
        if _TEACHER_EXTRA_RE.match(s):
            while i < n:
                nxt = lines[i].strip()
                if _SUBQ_RE.match(nxt) or _CASE_TITLE_RE.match(nxt):
                    break
                i += 1
            continue
        # 老师的点评/解析块（教辅补充，不是答案）→ 整块跳到下一个小问标记
        #
        # 「江山老师解析：」块里还会出现「【问题1】…」这种**回顾性**的小问标记
        # （老师在点评里重述题目），不能拿它当块边界 —— 所以块的结束条件是
        # 「小问标记 + 该标记后面紧跟正文」之外的情况一律继续跳。
        if _TEACHER_BLOCK_RE.match(s) or _TEACHER_INLINE_RE.match(s):
            while i < n:
                nxt = lines[i].strip()
                if _CASE_TITLE_RE.match(nxt):
                    break
                # **答案块起点** → 点评到此为止，后面的答案是要留的
                if (
                    _ANS_HEAD_LINE_RE.match(nxt)
                    or _TEACHER_ANS_HEAD_RE.match(nxt)
                    or _ANS_NUM_HEAD_RE.match(nxt)
                ):
                    break
                # 新的**题面**小问：标记后必须跟正文（答案块里的标记不带正文）
                if _SUBQ_RE.match(nxt):
                    after = lines[i + 1].strip() if i + 1 < n else ""
                    if after and not after.startswith(("【", "[", "江山老师", "老师")):
                        break
                i += 1
            continue
        out.append(line.rstrip())
    return "\n".join(out)


# ---------------------------------------------------------------- 定位

# 大题标题行：「试题一」/「试题二（26分）」/「## 试题三」
_CASE_TITLE_RE = re.compile(
    r"^#{0,4}\s*试题\s*([一二三四五六七八九十\d]{1,3})\s*"
    r"(?:[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)])?\s*$"
)
# 论文标题行：「试题一 论信息系统项目的范围管理」——案例区到它为止
_ESSAY_TITLE_RE = re.compile(r"^#{0,4}\s*试题\s*[一二三四五六七八九十\d]{1,3}\s*论")
# 案例引导句：「阅读下列说明，回答问题 1 至问题 4」
_READ_RE = re.compile(r"^#{0,4}\s*阅读下列说明")
# 考试级别区段标题：「## 2017年上半年高项案例真题解析」/「## 2017年上半年中项案例真题解析」
#
# 一份扫描件里可能**同时含中项与高项**（软考达人的合集就是）——
# 中项（系统集成项目管理工程师）与高项（信息系统项目管理师）是两套卷，
# 混在一起会把别的考试的题当成高项的题。→ 只取「高项」区段。
_LEVEL_SECTION_RE = re.compile(
    r"^#{0,4}\s*.*?(高项|高级|信息系统项目管理师).*?(案例|下午|真题).*?$"
)
_CN_NUM = {
    "一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
    "六": "6", "七": "7", "八": "8", "九": "9", "十": "10",
}


def _case_index(title: str) -> int | None:
    m = re.search(r"([一二三四五六七八九十\d]{1,3})", title or "")
    if not m:
        return None
    raw = m.group(1)
    if raw.isdigit():
        return int(raw)
    return int(_CN_NUM[raw]) if raw in _CN_NUM else None


def _level_section(lines: list[str]) -> tuple[int, int] | None:
    """定位「高项区段」的起始行。

    一份扫描件里可能同时含**中项**（系统集成项目管理工程师）与**高项**
    （信息系统项目管理师）两套卷 —— 软考达人的合集就是这样。
    只取高项，否则会把别的考试的题当高项题入库。

    返回 (起, 止)；找不到高项区段返回 None（= 全文都当高项处理）。
    """
    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("#"):
            continue
        if _LEVEL_SECTION_RE.match(s):
            # 起点之后的「论文写作」标题 → 高项案例区结束
            end = len(lines)
            for j in range(i + 1, len(lines)):
                t = lines[j].strip()
                if t.startswith("#") and re.search(r"论文", t):
                    end = j
                    break
            return (i, end)
    return None


def split_cases(text: str) -> list[tuple[str, str]]:
    """全文 → [(大题名, 大题正文)]。

    大题起点有两种：大题标题行；标题整行丢失时用「阅读下列说明」引导句。

    **先切高项区段，再去广告**：区段标题（「## 2017年上半年高项案例真题解析」）
    本身也是水印行，去广告时会被剔掉 —— 若先去广告就再也找不到区段边界，
    中项（系统集成项目管理工程师）的三道大题会混进高项卷（2017 上半年）。
    """
    raw_lines = (text or "").split("\n")
    # 先切到高项区段（合集里中项/高项混排）
    level = _level_section(raw_lines)
    if level:
        raw_lines = raw_lines[level[0]: level[1]]
    # 再去广告 / 页眉 / 水印
    lines = strip_noise("\n".join(raw_lines)).split("\n")
    # 案例区起点
    begin = 0
    for i, line in enumerate(lines):
        if _CASE_TITLE_RE.match(line.strip()) or _READ_RE.match(line.strip()):
            begin = i
            break
    # 案例区终点：论文标题行
    end = len(lines)
    for i in range(begin + 1, len(lines)):
        if _ESSAY_TITLE_RE.match(lines[i].strip()):
            end = i
            break

    marks: list[tuple[int, int]] = []  # (行号, 题号)
    for i in range(begin, end):
        s = lines[i].strip()
        m = _CASE_TITLE_RE.match(s)
        if m:
            idx = _case_index(m.group(1))
            if idx:
                marks.append((i, idx))
                continue
        if _READ_RE.match(s):
            # 引导句 = 一道大题的开头。
            # 标题行整行丢失时（2017 上半年「试题一」），这是**第一道**大题；
            # 否则是上一道大题之后的下一道。
            marks.append((i, marks[-1][1] + 1 if marks else 1))

    # 合并「标题行 + 随后的引导句」——它们是同一道大题
    cleaned: list[tuple[int, int]] = []
    for line_no, idx in marks:
        if cleaned and line_no - cleaned[-1][0] <= 3:
            prev_is_title = bool(_CASE_TITLE_RE.match(lines[cleaned[-1][0]].strip()))
            cur_is_title = bool(_CASE_TITLE_RE.match(lines[line_no].strip()))
            if prev_is_title:
                continue
            if cur_is_title:
                cleaned[-1] = (line_no, idx)
                continue
        cleaned.append((line_no, idx))

    out: list[tuple[str, str]] = []
    for k, (line_no, idx) in enumerate(cleaned):
        stop = cleaned[k + 1][0] if k + 1 < len(cleaned) else end
        body = "\n".join(lines[line_no:stop]).strip()
        if body:
            out.append((f"试题{idx}", body))
    return _dedupe_same_title(out)


def _dedupe_same_title(cases: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """同名大题合并（扫描件里同一道大题可能因为水印/标题重复被切两段）。

    判据：题号相同 + 题面开头高度相似 → 合并（背景与题面取更长的那份）。
    """
    out: list[tuple[str, str]] = []
    for name, body in cases:
        if out and out[-1][0] == name:
            prev = out[-1][1]
            # 两段的开头 40 字相同 → 同一道题
            head = body[:40]
            if head and head[:20] in prev[:80]:
                out[-1] = (name, prev if len(prev) >= len(body) else body)
                continue
        out.append((name, body))
    return out


# ---------------------------------------------------------------- 小问解析

# 小问标记（容错 OCR / 不同来源的写法）：
#   【问题1】（10分）  【问题 1】(10 分)  [问题 1](8 分)  【问题1】（ 8 分）
#   【同题3】（8分）  【问题22（7分】  【问题3】
# 注意闭合括号要同时吃 `】` 与 `]`（信管网用方括号），否则 `[问题 1](8 分)`
# 会被切成「[问题 1」+「](8 分)」——分值就丢了。
_SUBQ_RE = re.compile(
    r"[【\[]\s*(?:问题|同题|部题|向题)\s*[:：]?\s*(\d{1,2})\s*[】\]]?"
    r"\s*(?:[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[）)]?)?"
)
# 答案块起点：「【参考答案】」「参考答案：」「信管网…标准参考答案：」
# 前缀可以是「江山老师参考答案：」→ 切题干时要把整个「江山老师」一起切掉，
# 否则题干末尾会挂一个光秃秃的「江山老师」。
_ANS_RE = re.compile(
    r"(?:【\s*参考答[案茶業紫谷]\s*】|(?:江山老师|老师)?\s*参考答案\s*[:：])"
)
# 「江山老师参考答案：」—— 也是答案块起点（老师版扫描件用这个写法）
# **必须带 re.M** —— 这一行在正文中间，`$` 要按行尾算（否则永远匹配不上，
# 于是答案块起点被识别成「参考答案:」三个字 → 题干末尾多出一个「江山老师」）。
_TEACHER_ANS_HEAD_RE = re.compile(
    r"^#{0,4}\s*江山老师参考答案\s*[:：]\s*$", re.M
)
# 「## 答案1：--第一列，建议这种进行作答！」—— 计算题的多解版式：
# 答案组从「答案N：」开始，之后才有【问题2】【问题3】这些标记。
# 没有这条判据，答案组里第一个「问题2」会被当成题面（题干里就出现答案）。
# 注意要 re.M —— 这行通常在正文中间，不是行首。
_ANS_NUM_HEAD_RE = re.compile(r"^#{0,4}\s*答案\s*\d+\s*[:：]", re.M)
# 广告行后面紧跟的图片 = 推广二维码
_AD_IMAGE_HOST_RE = re.compile(
    r"^(?:考完答案解析|出成绩后投票|扫码|二维码|免费题库|免费备考资料)"
)
# markdown 图片行（整行只有一张图）
_IMG_LINE_RE = re.compile(r"^!\[[^\]]*\]\(([^)\s]+)\)\s*$")
# 「【说明】」背景标记
_DESC_RE = re.compile(r"[【\[]\s*说\s*明\s*[】\]]")
# 「请将下面①~⑤处的答案填写在答题纸对应栏内」这类**答题卡填写说明** ——
# 它是**下一道小题**的开头（信管网版常把「问题4」的题干接在「问题3」后面，
# 只靠小问标记切不开，靠这句说明切）。
#
# **必须行首匹配**：同一句话也可能出现在题干中间（「在（1）～（5）中填写恰当内容
# （从候选答案中选择一个正确选项…）」——那还是上一题的一部分），只有**独占一行**
# 的才是新题的开头。
_FILL_IN_RE = re.compile(
    r"(?m)^(?:请将下面[^。\n]{0,80}处的答案填写在[^。\n]{0,40}[。.]?"
    r"|从候选答案中选择[^。\n]{0,80}[。.]?"
    r"|请在答题纸的对应栏内[^。\n]{0,60}[。.]?)"
)


def _norm_label(num: str) -> str:
    """「22」→「2」：OCR 把「问题2」写成「问题22」（数字重复了一次）。

    本考试最多 5 个小问，两位编号只可能是 OCR 重复，不可能是真的第 22 问。
    """
    if len(num) == 2 and num[0] == num[1]:
        return num[0]
    return num


def _score_of(m: re.Match) -> float | None:
    raw = m.group(2)
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _split_marks(body: str) -> tuple[list[re.Match], int | None]:
    """小问标记列表 + 答案块起点（字符偏移）。

    答案块起点有两条判据（**先命中先用**）：

    ① **显式答案头**：「【参考答案】」「## 参考答案:」「江山老师参考答案：」
       —— 题库/老师版扫描件里答案块都带这个头，最可靠。
    ② **小问编号重新从 1 开始**：题面组是 1,2,3,4，答案组又从 1,2,3,4
       来一遍；第二次出现「1」的位置就是答案块起点（信管网文本层没有
       显式答案头，只能靠这条）。

    判据 ① 优先：老师版扫描件的答案块里**也会**出现「1」（「【问题1】(8分)」），
    但在答案头**之后**；若先按 ② 判定，答案头之前那一段（老师的口播）
    会被误判成题面。
    """
    marks = list(_SUBQ_RE.finditer(body))
    if not marks:
        return ([], None)

    # ---- ① 显式答案头 ----
    head_at: int | None = None
    for m in _ANS_HEAD_LINE_RE.finditer(body):
        head_at = m.start()
        break
    if head_at is None:
        for m in _TEACHER_ANS_HEAD_RE.finditer(body):
            head_at = m.start()
            break
    if head_at is None:
        for m in re.finditer(r"参考答案\s*[:：]", body):
            head_at = m.start()
            break
    if head_at is None:
        # 计算题多解版式：「## 答案1：--第一列，建议这种进行作答！」
        for m in _ANS_NUM_HEAD_RE.finditer(body):
            head_at = m.start()
            break
    if head_at is not None:
        # 答案头**之前**的「问题N」是题面，之后的是答案
        q_marks = [m for m in marks if m.start() < head_at]
        a_marks = [m for m in marks if m.start() > head_at]
        if q_marks and a_marks:
            return (marks, head_at)
        if q_marks:
            # 只有题面（答案块被截断/没标出来）→ 退回判据 ②
            pass

    # ---- ② 编号重置 ----
    ans_at: int | None = None
    for i, m in enumerate(marks):
        if _norm_label(m.group(1)) != "1":
            continue
        if any(_norm_label(x.group(1)) == "1" for x in marks[:i]):
            ans_at = m.start()
            break
    return (marks, ans_at)


def _split_by_fill_in(
    subs: list[SubQuestion], a_marks: list[re.Match]
) -> list[SubQuestion]:
    """答题卡填写说明 = 下一道小题的开头（信管网版常见）。

    「请将下面①~⑤处的答案填写在答题纸对应栏内。」这句话**不是**上一小问的
    内容，而是**下一小问**（通常是最后一问「从候选答案中选择正确选项」）
    的题干开头 —— 但那题的小问标记在扫描件里丢了，只剩这句说明。

    处理：从最后一个含说明的小问里把说明部分切出来，单独成为一道新小问
    （标签沿用「问题N+1」），分值从答案组的同名标记取。

    **空的小问要顺延编号**：题面组里「问题4」只有说明句、正文全在说明之后，
    切完说明后「问题4」变成空壳、真正的小问是「问题5」—— 这时要把标签
    重新编号（4 → 5），否则卷面上出现一道 0 分的空题。
    """
    if not subs or not a_marks:
        return subs
    last = subs[-1]
    fm = _FILL_IN_RE.search(last.text)
    if not fm:
        return subs
    tail = last.text[fm.end():].strip()
    if len(tail) < 10:
        return subs
    head = last.text[: fm.start()].strip()
    last.text = head
    # 新小题：标签 = 最后一个 + 1
    try:
        n = int(re.sub(r"\D", "", last.label) or "0")
    except ValueError:
        n = 0
    new_label = f"问题{n + 1}"
    # 分值：答案组里同名标记带分值（信管网版答案块有「【问题 4】（4 分）」）
    score = None
    for m in a_marks:
        if f"问题{_norm_label(m.group(1))}" == new_label:
            score = _score_of(m)
            break
    subs.append(SubQuestion(label=new_label, score=score, text=tail))
    return _renumber_empty(subs, a_marks)


def _renumber_empty(subs: list[SubQuestion], a_marks: list[re.Match]) -> list[SubQuestion]:
    """把「只有说明句、正文在别处」的壳题并进下一题（不留 0 分空题）。

    形如：问题4 = 「请将下面（1）-（7）处的答案填写在答题纸的对应栏内。」（无正文），
    问题5 = 真正的小问正文。→ 问题4 的正文是空的 → 把问题5 的正文并进问题4，
    问题4 保留标签与分值，问题5 删掉。
    """
    out: list[SubQuestion] = []
    for s in subs:
        if out and not out[-1].text.strip() and s.text.strip():
            # 上一题是空壳 → 把本题的正文并进去（分值优先取本题的）
            prev = out[-1]
            prev.text = s.text
            if prev.score is None and s.score is not None:
                prev.score = s.score
            if not prev.answer and s.answer:
                prev.answer = s.answer
            continue
        out.append(s)
    # 空壳（题干只有说明句、正文真的为空）→ 丢掉
    return [s for s in out if s.text.strip()]


def parse_case_block(block: str) -> tuple[str, list[SubQuestion]]:
    """大题正文 → (背景, 小问列表)。小问的参考答案按编号对号入座。"""
    body = _clean(block)
    body = _SOURCE_TAG_RE.sub("", body)
    marks, ans_at = _split_marks(body)
    if not marks:
        return ("", [])
    # ---- 背景：说明标记之后 → 第一个小问标记之前 ----
    q_start = marks[0].start()
    bg_region = body[:q_start]
    dm = _DESC_RE.search(bg_region)
    if dm:
        bg_region = bg_region[dm.end():]
    background = _strip_lead(bg_region.strip())

    # ---- 题面组 / 答案组 ----
    if ans_at is None:
        q_marks = marks
        a_marks: list[re.Match] = []
        ans_region = ""
    else:
        q_marks = [m for m in marks if m.start() < ans_at]
        a_marks = [m for m in marks if m.start() >= ans_at]
        ans_region = body[ans_at:]

    subs: list[SubQuestion] = []
    for i, m in enumerate(q_marks):
        # 最后一题的正文到**答案块起点**为止（不是整篇结尾 —— 否则答案会
        # 被当成上一题的题干，2020 下半年「试题三」就是这么把答案吃进题面的）
        if i + 1 < len(q_marks):
            stop = q_marks[i + 1].start()
        else:
            stop = ans_at if ans_at is not None else len(body)
        text = body[m.end():stop].strip()
        subs.append(
            SubQuestion(
                label=f"问题{_norm_label(m.group(1))}",
                score=_score_of(m),
                text=text,
            )
        )
    # 题面里混进答案块标记 → 切掉（「【参考答案】」出现在题干里就是泄题）
    for sq in subs:
        sq.text = _ANS_RE.split(sq.text)[0].strip()
    subs = _split_by_fill_in(subs, a_marks)

    # ---- 答案：按答案组的标记切开，按编号对号入座 ----
    if a_marks:
        for i, m in enumerate(a_marks):
            # a_marks 的 start 是**整篇 body 的绝对偏移**，切片要用相对偏移
            rel_start = m.start() - ans_at
            rel_stop = (
                a_marks[i + 1].start() - ans_at if i + 1 < len(a_marks) else len(ans_region)
            )
            label = f"问题{_norm_label(m.group(1))}"
            ans = ans_region[rel_start:rel_stop].strip()
            # 答案块末尾可能带「【问题N解析---参考中级教材 P328】」这类教材引用
            ans = re.split(r"[【\[]\s*问题\s*\d+\s*解析[^\n]*", ans)[0].strip()
            # 老师的点评/说明/知识点索引不是答案 → 切掉
            ans = _TEACHER_NOTE_RE.split(ans)[0].strip()
            for sq in subs:
                if sq.label == label:
                    if len(ans) > len(sq.answer):
                        sq.answer = ans
                    break
    return (background, subs)
