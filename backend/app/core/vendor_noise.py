"""**题库厂商的水印 / 广告残渣**清洗（软考域为主，全站通用）。

背景（2026-12-22，页面截图评审）
----------------------------------
软考题库的四个上游（51CTO / 软考达人 ruankaodaren / 信管网 cnitpm /
希赛点拨 / 无忧考培）都会把**自己的推广信息**塞进题目内容里。学生点开
一道题，看到的却是：

    题面：……通过识别、定义、定约、监控、报告和 软考达人：软考专业备考平台，
          免费提供6w+软考题库，1TB免费专业备考资料 手机端题库：微信搜索「软考达人」
          / PC端题库：www.ruankaodaren.com 信管网(www.cnitpm.com)：专业高级系统
          规划与管理师考试网站、培训机构、服务商 ……
    答案：， 软考网站
           51CTO 软考：rk.51cto.com8          ← **整道题的答案只有这一行**
    选项：Requirements analysis无忧考T劣23/ PC端题库：www.ruankaodaren.com2016
          年下半年信息系统项目管理师下午试题1及分析

更糟的是它**污染到采分点**（rubric）里 —— AI 阅卷拿到的采分点是

    1. （0.6 分）51CTO 软考：rk.51cto.com10
    2. （0.6 分）热点商品大量缓存同时失效导致数据库被打爆，可用两种方案：

即「厂商水印」在 AI 眼里是**一个 0.6 分的采分点**。

**误删比留噪声更糟** —— 所以规则刻意收窄：

  * **只认精确的广告签名**（品牌名 + 固定话术 + 域名），**不认泛泛的品牌词**。
    「中公」出现在「ISSE-CMM中公共特性」「材料中公文的标题」里是**正文**；
    「粉笔：黑板」是**真题选项**；「微信公众号」是**申论材料**（政务微信）
    —— 这些一个字都不动。
  * **水印是「前缀」而不是「整块」** —— 上游的真实形态是
    `reference_answer = "非学员版本…\\n51CTO 软考教研团队出品 51CTO 软考：rk.51cto.com8\\n<真答案>"`，
    所以要删的是**前缀行**，不是整段。
  * **付费墙答案（真答案为空）** → 整条答案置空（前端本来就有「本题暂无
    参考答案」空态），**不能留一句「， 软考网站」当答案**。
  * 「希赛点拨：」后面是**真的知识点讲解**（有用）→ 只摘掉「希赛点拨：」这
    个标签，正文留着。

**接入点**（多处共用同一口径，避免各自维护）：
  * `app/core/page_noise.py` —— 页面上所有可见文本（题面/选项/答案/解析）
  * `app/core/soft_exam.py` —— 导入期的参考答案
  * `app/core/soft_case_parse.py` —— 导入期的案例题面
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- 签名表
#
# **行级**规则统一用 `(?m)^…$` 表达（逐行判断），**不要**用 `(?:^|\n)` ——
# 后者会把换行吃掉，导致**下一行**的签名匹配不到（`re.sub` 从匹配末尾继续
# 扫描，而 `^` 不再匹配得到）。这正是第一版「51CTO 水印只清掉一行、下一行
# 留残渣」的根因。

# ① 51CTO 付费墙前缀（上游 reference_answer 的开头）
_PAYWALL_51CTO = re.compile(
    r"(?m)^[ \t]*(?:非学员版本[，,]?[ \t]*)?学员专属版本请进入\s*51CTO\s*软考网站[ \t]*$"
)

# ② 51CTO 水印行（完整形态 + 被截断后的孤儿形态）
_WATERMARK_51CTO = re.compile(
    r"(?m)^[ \t]*(?:"
    r"51CTO\s*软考教研团队出品\s*51CTO\s*软考\s*[:：]\s*rk\.51cto\.com\d*"
    r"|51CTO\s*软考\s*[:：]\s*rk\.51cto\.com\d*"
    r"|(?:CTO\s*)?软考\s*[:：]\s*rk\.51cto\.com\d*"
    r"|[，,]\s*软考网站"
    r")[ \t]*$"
)

# ③ 软考达人 / ruankaodaren 推广整块
#    完整形态（上游原文，块尾固定是「所有资料免费下载。」）：
#      软考达人：软考专业备考平台，免费提供6w+软考题库，1TB免费专业备考资料
#      手机端题库：微信搜索「软考达人」 / PC端题库：www.ruankaodaren.com
#      信管网(www.cnitpm.com)：专业高级系统规划与管理师考试网站、培训机构、服务商
#      信管网资料库(www.cnitpm.com/down/)：…所有资料免费下载。
_AD_BLOCK_RUANKAODAREN = re.compile(
    r"软考达人\s*[:：][^\n]*?所有资料免费下载[。\.]?"
)
# ④ 软考达人推广的**碎片**（页眉被切开后只剩其中一段）
#    「PC端题库：www.ruankaodaren.com」前面常带页码（「3/」）—— 一起摘掉。
_AD_FRAG_RUANKAODAREN = re.compile(
    r"(?:\d{1,3}\s*)?/\s*PC(?:端|版)\s*题库\s*[:：]\s*(?:www\.)?ruankaodaren\.com"
    r"|(?:手机端|PC端|PC版)\s*题库\s*[:：][^\n。；]*"
    r"|软考达人\s*[:：][^\n。；]*"
    r"|信管网\s*\([^\n）]*\)[^\n。；]*"
    r"|信管网资料库\s*\([^\n）]*\)[^\n。；]*"
    r"|(?:www\.)?ruankaodaren\.com"
)

# ⑤ 无忧考培页眉（上游扫描件每页盖一次；OCR 会把竖排字挤在正文里）
_WATERMARK_WUYOUKAO = re.compile(
    r"(?m)^[ \t]*(?:[｛{（(]?[A-D]?[）)]?[ \t]*)?"
    r"无忧考培(?:网络辅导|教育学院命题组编)?[ \t]*$"
)
# 行内形态：「……利益心 无忧考培网络辅导」
_AD_INLINE_WUYOUKAO = re.compile(r"无忧考培(?:网络辅导|教育学院命题组编)")

# ⑥ 扫描件页脚：「2016年下半年信息系统项目管理师下午试题1及分析」
_FOOTER_ITPM = re.compile(
    r"20\d{2}\s*年[上下]半年信息系统项目管理师(?:上午|下午)试题\d*及(?:答案|分析)?"
)

# ⑦ OCR 竖排残渣：「无忧考T劣23」（无忧考 / T / 劣 / 23 四个竖排字符被拉平）
_OCR_COLUMN_JUNK = re.compile(r"无忧考\s*T?\s*[优劣]\s*\d{1,3}")

# ⑧ 信管网「参考答案：X」尾巴（「……（1-(1-R)3）信管网参考答案：C」）
_TAIL_CNITPM_ANSWER = re.compile(r"信管网参考答案\s*[:：]\s*[A-Da-d]")

# ⑨ 希赛「点拨」标签（**只摘标签，正文留着** —— 后面是知识点讲解）
_TAG_XISAI = re.compile(r"(?:^|\n|[ \t])希赛点拨\s*[:：][ \t]*")

# ⑩ 溯源表格行（`| 信管网 | https://… | 说明 |`）—— 归 `answer_clean` 管，
#    这里只处理「表格已经不在末尾、夹在正文中间」的形态。
_TABLE_ROW_URL = re.compile(r"(?m)^[ \t]*\|[^|\n]*(?:https?://)[^|\n]*\|[^\n]*$")

# ⑪ 下一份试卷的正文被 OCR 接到了答案后面（ITPM 扫描件的页眉分页）
#    「2016 年下半年信息系统项目管理师 下午试卷 II」之后是**另一份卷子**的题面
_NEXT_PAPER_HEADER = re.compile(
    r"20\d{2}\s*年[上下]半年信息系统项目管理师\s*(?:上午|下午)\s*试卷\s*(?:I{1,3}|Ⅰ{1,3}|\d+)"
)

# 出现这些词才值得跑清洗（省一次全文正则）
_VENDOR_HINT = re.compile(
    r"非学员版本|学员专属版本|51CTO|51cto\.com|软考达人|ruankaodaren"
    r"|无忧考|信管网参考答案|希赛点拨|信管网资料库|信息系统项目管理师(?:上午|下午)试题"
)


def _tidy(text: str) -> str:
    """清洗后的收尾：压空白、去悬空标点、去空行。"""
    t = re.sub(r"[ \t]+$", "", text, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    # 删空行（整行被删掉后留下的）
    t = re.sub(r"(?m)^\s*$\n?", "", t)
    t = t.strip()
    # 行首的悬空标点（「， 软考网站」删完只剩逗号）
    t = re.sub(r"^[，,、；;：:\s]+", "", t)
    return t


def strip_vendor_noise(text: str) -> str:
    """去掉题面/答案/解析里的厂商水印与广告。

    **幂等** —— 跑第二遍不会产生新变化。
    """
    t = text or ""
    if not t:
        return t
    if not _VENDOR_HINT.search(t):
        return t

    # ① 51CTO 付费墙前缀（可能带「非学员版本，」前缀）
    t = _PAYWALL_51CTO.sub("", t)
    # ② 51CTO 水印行 / 孤儿行
    t = _WATERMARK_51CTO.sub("", t)
    # ③ 无忧考培页眉（独占一行）
    t = _WATERMARK_WUYOUKAO.sub("", t)
    # ④ 无忧考培（行内）
    t = _AD_INLINE_WUYOUKAO.sub("", t)
    # ⑤ OCR 竖排残渣
    t = _OCR_COLUMN_JUNK.sub("", t)
    # ⑥ 软考达人整块 + 碎片
    t = _AD_BLOCK_RUANKAODAREN.sub("", t)
    t = _AD_FRAG_RUANKAODAREN.sub("", t)
    # ⑦ 扫描件页脚
    t = _FOOTER_ITPM.sub("", t)
    # ⑧ 「信管网参考答案：C」尾巴
    t = _TAIL_CNITPM_ANSWER.sub("", t)
    # ⑨ 希赛点拨标签（正文留着）
    t = _TAG_XISAI.sub("\n", t)
    # ⑩ 夹在正中的溯源表格行
    t = _TABLE_ROW_URL.sub("", t)

    t = _tidy(t)
    # 摘广告后行首可能多出空格
    t = re.sub(r"(?m)^[ \t]{2,}", "", t)
    return t.strip()


def truncate_after_next_paper(text: str) -> str:
    """答案后面**接上了下一份试卷的题面** → 在卷头处截断。

    上游形态（ITPM 扫描件分页处）：

        …⑦意见和建议 (答案包括但不限于以上内容…)
        2016 年下半年信息系统项目管理师 下午试卷 II
        试题一、论信息系统项目的绩效管理
        绩效管理是任何组织都必须要面对的问题，……

    后面的内容属于**另一道题**（论文题），留在答案里会误导学生与 AI 阅卷。
    """
    t = text or ""
    if not t:
        return t
    m = _NEXT_PAPER_HEADER.search(t)
    if not m:
        return t
    return t[: m.start()].rstrip()


def is_paywalled(text: str) -> bool:
    """这段文本是不是**只有付费墙水印、没有真答案**？

    上游形态：`reference_answer` = 水印前缀（+ 可选真答案）。
    判据：剥掉水印后**正文为空**。
    """
    t = (text or "").strip()
    if not t:
        return False
    stripped = strip_vendor_noise(t)
    # 剥完只剩标点/空白 → 真答案为空
    return not re.sub(r"[\s，,、；;：:。．.·…—\-~～（）()【】\[\]「」《》\"']", "", stripped)


def has_vendor_noise(text: str) -> bool:
    """这段文本里有没有厂商签名（用于审计）。"""
    return bool(_VENDOR_HINT.search(text or ""))
