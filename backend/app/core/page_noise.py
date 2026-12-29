"""页面上**学生直接能看到的噪声**清洗（全站通用）。

背景（2026-12-22，页面截图评审）
----------------------------------
逐页评审时抓到几类"学生看得见、上游不该带出来"的残渣：

1. **粉笔网页的 UI 文本混进解析**（行测 Q597084）
   上游把整页网页抓下来，解析里留着按钮和运营位：

       A正确答案 / 未作答你的答案 / 34 %全站正确率 / D易错项
       解析视频 / 粉笔 行测 会员 / 21667984人已开通

   学生看到的是"解析"里夹着一堆网页控件文字。

2. **申论「粉笔页面只提供参考答案」占位解析**（213 条）
   上游没有文字解析时，导入器写了一句说明：

       > 粉笔页面在本题只提供参考答案与「考点 / 来源」，没有单独的文字解析。

   这不是解析，是**我们对上游的抱怨** —— 学生看到只会觉得"这题没解析"。
   正确做法是**置空**（前端本来就有「本题暂无解析」空态）。

3. **我们自己的采集管线调试信息混进答案**（申论 2 条）

       **证明**：题干 3-gram 覆盖 1（≥0.90 门禁）；来自本地采集缓存 粉笔 paperId …

   这是抓取时的去重门禁日志，跟答题内容毫无关系。

4. **答案末尾的外链行**：「原文网址：https://www.sohu.com/…」

5. **溯源 blockquote**（架构师 21 处）：「固定 PDF 第 12 页」「本地整理版」
   「底稿」「未自动裁决」「访问日期」… 这些是**我们内部的取数过程**，
   学生只关心题面与答案；少数确有教学价值的免责说明要**保留**。

**误删比留噪声更糟** —— 所以本模块的规则刻意收窄：

  * 网页 UI 清洗**只对解析/答案**生效，且**只在该文本确实像网页抓取时才生效**
    （`looks_like_web_scrape`）；题面与选项**绝不**做 UI 清洗
    （否则「粉笔：黑板」「72%」这种真选项会被误删）；
  * 采集日志只认**带我们管线特征**的证明块（gram 覆盖 / 门禁 / 采集缓存…）；
  * 溯源清洗**只删引用块行**（以 `>` 开头），正文里的「审计工作底稿」
    这类正常术语不受影响。
"""

from __future__ import annotations

import re

from app.core.vendor_noise import strip_vendor_noise, truncate_after_next_paper

# ---------------------------------------------------------------- 1. 网页 UI 残渣
# 判定「这段文本是从粉笔/华图网页整页扒下来的」的特征
_WEB_SCRAPE_RE = re.compile(
    r"全站正确率|人已开通|易错项|解析视频|未作答你的答案|正确答案\s*$"
)
# 纯 UI 标签行：`A正确答案` / `D易错项` / `解析视频` …
_UI_LINE_RE = re.compile(
    r"(?m)^[ \t]*(?:[A-Za-z0-9]{1,2}[ \t]*)?(?:"
    r"正确答案|未作答你的答案|未作答|你的答案|易错项|解析视频|全站正确率"
    r"|答案解析|加入题库|扫码"
    r")[ \t]*$"
)
# 「粉笔 行测 会员」这类运营位（整行）
_PROMO_LINE_RE = re.compile(
    r"(?m)^[ \t]*(?:粉笔|华图|中公|华图在线)[ \t]+[^\n]{0,30}会员[ \t]*$"
)
_PROMO_INLINE_RE = re.compile(r"(?m)^[ \t]*\d{4,}\s*人已开通[ \t]*$")
# 「34 %全站正确率」这种带百分号的统计
_RATE_LINE_RE = re.compile(r"(?m)^[ \t]*\d{1,3}\s*%[^\n]{0,20}$")
# 单独成行的「解析」/「来源」/「笔记」小标题（网页版式残留）
_SECTION_LABEL_RE = re.compile(r"(?m)^[ \t]*(?:解析|来源|笔记)[ \t]*$")


def looks_like_web_scrape(text: str) -> bool:
    """这段文本是不是从题库网页整页扒下来的（含按钮/运营位）？"""
    return bool(_WEB_SCRAPE_RE.search(text or ""))


def strip_web_ui(text: str) -> str:
    """删掉解析里混进来的网页按钮/运营位文案。

    **只在 `looks_like_web_scrape()` 为真时生效** —— 否则「解析」这种
    正常的行首小标题也会被误删。
    """
    t = text or ""
    if not t or not looks_like_web_scrape(t):
        return t
    t = _UI_LINE_RE.sub("", t)
    t = _PROMO_LINE_RE.sub("", t)
    t = _PROMO_INLINE_RE.sub("", t)
    t = _RATE_LINE_RE.sub("", t)
    t = _SECTION_LABEL_RE.sub("", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- 2. 占位解析
# 「没有单独的文字解析」这类**说明我们抱怨上游**的句子 → 整条判为无解析。
PLACEHOLDER_ANALYSIS_PATTERNS = (
    re.compile(r"粉笔页面在本题只提供参考答案"),
    re.compile(r"粉笔申论页面对本题只提供"),
    re.compile(r"粉笔.*只提供.*解析视频"),
    re.compile(r"页面无视频地址与文字解析"),
    re.compile(r"没有单独的文字解析"),
)


def is_placeholder_analysis(text: str) -> bool:
    """这条「解析」是不是只是说明上游没有解析？→ 是则应置空。"""
    t = (text or "").strip()
    if not t:
        return False
    # 去掉 markdown 引用/加粗标记后比对
    bare = re.sub(r"[ \t>*#`]", "", t)
    for rx in PLACEHOLDER_ANALYSIS_PATTERNS:
        if rx.search(bare):
            return True
    return False


# ---------------------------------------------------------------- 3. 采集管线日志
# 只认**带我们管线特征**的证明块，避免误伤数学题里的「证明：…」
_PIPELINE_MARK_RE = re.compile(
    r"gram\s*覆盖|≥\s*0\.9\d\s*门禁|采集缓存|非生成内容|paperId"
)
_PROOF_BLOCK_RE = re.compile(
    r"(?:\n|^)[ \t]*(?:\*\*|__)?证明(?:\*\*|__)?[ \t]*[:：][^\n]*(?:\n|$)"
)


def strip_pipeline_log(text: str) -> str:
    """删掉「**证明**：题干 3-gram 覆盖 …」这类采集门禁日志。"""
    t = text or ""
    if not t:
        return t
    if not _PIPELINE_MARK_RE.search(t):
        return t
    t = _PROOF_BLOCK_RE.sub("\n", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- 4. 答案末尾外链行
_URL_LINE_RE = re.compile(
    r"(?:\n|^)[ \t]*(?:#{1,6}[ \t]*)?(?:原文网址|原文链接|原文地址|题目原文|来源网址)"
    r"[ \t]*[:：][ \t]*https?://\S*[ \t]*(?:\n|$)"
)


def strip_url_tail(text: str) -> str:
    """删掉答案/解析末尾的「原文网址：…」行。"""
    t = text or ""
    if not t:
        return t
    t = _URL_LINE_RE.sub("\n", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- 5. 溯源 blockquote
# 题面里的引用块有两类：
#   ① **取数过程说明**（「来源说明：…」「技术核对：…」「访问日期…」）→ 整行删掉，
#      学生不需要知道我们从哪个 PDF 第几页转录的；
#   ② **有教学价值的免责/重绘提示**（「不是原图」「结构化重绘示意」…）→ **保留**，
#      只把里面的内部来源名（固定 PDF / 底稿 / rkpass.cn）换成中性说法。
#
# 误删比留噪声更糟 → ②必须留下。

# ① 整行删掉的过程说明
_DROP_LINE_MARKERS = (
    "来源说明：",
    "来源说明:",
    "访问日期",
    "SHA-256",
    "技术核对：",
    "技术核对:",
    "数据来源:",
    "数据来源：",
    "现有解析意见（非官方，未自动裁决）",
)

# ② 内部来源名 → 中性说法（保留句子结构，只换词）
_NEUTRAL_TOKENS = (
    ("固定第三方 PDF", "第三方 PDF"),
    ("固定 PDF", "原卷"),
    ("固定PDF", "原卷"),
    ("文件头所列", "所附"),
    ("本地两份底稿", "两份来源"),
    ("本地两份来源", "两份来源"),
    ("本地整理版", "本地整理"),
    ("本地底稿", "原解析"),
    ("沿用底稿中的解析", "沿用原解析"),
    ("底稿", "原解析"),
    ("来源非官方", "非官方"),
    ("rkpass.cn", ""),
    ("CSDN", ""),
)


def _neutralize_provenance(line: str) -> str:
    """把内部来源名换成中性说法（保留其余文字）。"""
    out = line
    for src, dst in _NEUTRAL_TOKENS:
        if src in out:
            out = out.replace(src, dst)
    # 去掉替换后残留的悬空标点（「（ ）」）
    out = re.sub(r"（\s*）", "", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"[：:]\s*[，,]\s*", "。", out)
    # 「原卷 第 3 页」→「原卷第 3 页」
    out = re.sub(r"(原卷|原解析|第三方 PDF)\s+(?=第)", r"\1", out)
    return out.strip()


def strip_provenance_blocks(text: str) -> str:
    """清理题面/解析里的**取数过程痕迹**。

    * 纯过程说明行 → 整行删掉；
    * 含教学价值的引用块 → 保留，只把内部来源名中性化；
    * 正文（非引用块）里的「审计工作底稿」这类正常术语**不受影响**。
    """
    t = text or ""
    if not t:
        return t
    out: list[str] = []
    for line in t.split("\n"):
        stripped = line.strip()
        if stripped.startswith(">"):
            body = stripped.lstrip(">").strip()
            if any(k in body for k in _DROP_LINE_MARKERS):
                continue
            out.append(_neutralize_provenance(line))
            continue
        out.append(line)
    t = "\n".join(out)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- 6. 上游的「元数据前缀 / 标记」
#
# 上游把**题库自己的标注**留在正文里，学生看到的是：
#
#     题面：翻译：（）laaS向用户提供计算机能力、存储空间等基础设施方面的服务。（72）
#     题面：请作答第1空。结构化方法属于(36)的开发方法。
#     题面：题目: 在Linux操作系统中通常使用（ ） 作为Web服务器
#     解析：翻译：（）laaS……服务。（72）A.设施即服务B.平台即服务 C.软件即服务D.数据即服务
#
# 三类都是**元数据**，不是题干的一部分：
#   ① 「翻译：」「解析：」前缀 —— 上游题库的分类标签；
#   ② 「请作答第N空。」「选项（第一空）:」「（第66空）」—— 上游的**空位编号标记**；
#   ③ 「题目: 」前缀 —— 题库的题型标签；
#   ④ 解析末尾的**选项串**（「A.xxx B.xxx C.xxx D.xxx」）—— 选项已经在选项区里
#      单独显示，解析里再抄一遍只是噪声（但「A. 正确」这种**解析里的引用**要留着）。
#
# 误删比留噪声更糟 → 全部要求**精确形态**匹配，不做模糊猜测。

# ① 「翻译：」「解析：」前缀
_LABEL_PREFIX = re.compile(r"^\s*(?:解析\s*[:：]\s*)?翻译\s*[:：]\s*")
# ③ 「题目: 」前缀（**只认半角冒号** —— 申论答案里「题目：文化综合国力竞争地位…」
#    是**范文标题**，用全角冒号，不能被当成标签删掉）
_QUESTION_LABEL = re.compile(r"^\s*题目\s*:\s*")
# ① 题干**末尾**的「（72）」—— 原卷题号（印在最后，不是空位）
_TRAIL_PAPER_NO = re.compile(r"[。！？；][ \t]*[（(]\s*\d{1,3}\s*[)）][ \t]*$")
# ② 前缀标记「请作答第N空。」「请作答第N个空。」
_LEAD_BLANK_MARK = re.compile(
    r"^\s*请作答第\s*(?:[0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*(?:个)?\s*空[。．.]?\s*"
)
# ② 行尾标记「选项（第一空）:」「（第66空）:」「（第1空）」
_TAIL_BLANK_MARK = re.compile(
    r"(?:\n|^)[ \t]*(?:选项\s*[（(]\s*第\s*(?:[0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*空\s*[)）]"
    r"|[（(]\s*第\s*(?:[0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*空\s*[)）])\s*[:：]?\s*$"
)
# ② 行内标记「（第1空）」—— 出现在正文中间
_INLINE_BLANK_MARK = re.compile(
    r"[（(]\s*第\s*(?:[0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*空\s*[)）]"
)
# ④ 解析末尾的选项串：连续 ≥2 个「A.xxx B.xxx」形态
#    **只认「A.」「B.」这种带点号的标记** —— 「综上，应该选择选项A、B、C、D」
#    是**解析正文**，用的是顿号，不是选项串，不能删
_TRAIL_OPTION_STR = re.compile(
    r"(?:\s*[A-D]\s*[.．]\s*[^\s。；;、]{1,40}){2,}\s*$"
)


def strip_question_label(text: str) -> str:
    """去掉题面开头的「翻译：」「解析：」「题目: 」这类**题库标签**。

    末尾的「（72）」**原卷题号**也一并去掉 —— 它印在题干最后，
    学生看到只会以为少了一截。
    """
    t = text or ""
    if not t.strip():
        return t
    t = _LEAD_BLANK_MARK.sub("", t)
    t = _LABEL_PREFIX.sub("", t)
    t = _QUESTION_LABEL.sub("", t)
    t = _TRAIL_PAPER_NO.sub("", t).rstrip()
    return t.strip()


def strip_blank_markers(text: str) -> str:
    """去掉题面/解析里的**空位编号标记**（「（第1空）」「请作答第1空。」…）。"""
    t = text or ""
    if not t.strip():
        return t
    if "第" not in t or "空" not in t:
        return t
    t = _TAIL_BLANK_MARK.sub("", t)
    t = _INLINE_BLANK_MARK.sub("", t)
    t = _LEAD_BLANK_MARK.sub("", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def strip_translation_option_tail(text: str) -> str:
    """去掉解析末尾**重复的选项串**（「… A.甲 B.乙 C.丙 D.丁」）。

    只在末尾连续出现 ≥2 个「A./B./C./D.」形态时才删 —— 解析正文里引用
    「选项A 正确」这种**不在末尾**的表述不受影响。
    """
    t = text or ""
    if not t.strip():
        return t
    if not re.search(r"[A-D]\s*[.．、]\s*\S", t):
        return t
    m = _TRAIL_OPTION_STR.search(t)
    if not m:
        return t
    tail = m.group(0)
    # 至少要 2 个选项标记才删
    marks = re.findall(r"[A-D]\s*[.．、]\s*\S", tail)
    if len(marks) < 2:
        return t
    # 「选项A、B、C、D」这种**不是**选项串（没有「.」/「、」分隔的选项文本）——
    # 上面已经要求有分隔符了，但保险起见再挡一次
    if re.search(r"选项\s*[A-D]", tail):
        return t
    # 选项串前面若紧跟着「选择」「故选」这类**动词**，说明这是解析正文
    #（「综上，应该选择选项A、B、C、D」）而不是抄过来的选项列表
    head = t[: m.start()].rstrip()
    if head.endswith(("选择", "故选", "选择为", "应选", "答案为")):
        return t
    return head


def clean_question_text(text: str) -> str:
    """**题面 / 选项**的清洗（保守：不做网页 UI 清洗）。

    题面里的「72%」「粉笔：黑板」都是真内容，绝不能被当成噪声删掉。
    """
    t = strip_pipeline_log(text)
    t = strip_url_tail(t)
    t = strip_provenance_blocks(t)
    t = strip_vendor_noise(t)
    t = strip_blank_markers(t)
    t = strip_question_label(t)
    return t.strip()


def clean_explanation_text(text: str) -> str:
    """**解析 / 答案**的清洗（可删网页 UI 残渣）。"""
    t = strip_web_ui(text)
    t = strip_pipeline_log(t)
    t = strip_url_tail(t)
    t = strip_provenance_blocks(t)
    t = strip_vendor_noise(t)
    t = truncate_after_next_paper(t)
    t = strip_translation_option_tail(t)
    t = strip_blank_markers(t)
    t = strip_question_label(t)
    return t.strip()
