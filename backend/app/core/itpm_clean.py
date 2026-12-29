"""客观题题干里的「解析/点评残渣」清理。

背景（2026-12-18）
------------------
高项综合知识卷的题干来自 6 个互相独立的源（ruankao 题库 / 信管网 docx /
老师扫描件 OCR / awesome md / extra fixture）。其中**老师扫描件 OCR** 的题干
经常把【解析】之后的知识点列表、以及【江山老师点评】一起吞进题干：

    老于是某银行的系统架构师……该软件架构风格属于（） 数据流风格：数据流风格
    包括批处理序列知管道/过滤器两种风格。…… 【江山老师点评】新版教材新增知识点

学生看到的不是一道选择题，而是一段知识点讲解 + 一句老师的口播。

三类根因：

  ① **解析正文里的「（1） xxx」被当成「小问前缀」**
     —— `scripts/parse_itpm_ocr.py` 的 `SUB_Q` 会命中任何 `（数字）` 开头的行。
     解析正文恰好大量使用这种编号（`（1）数据流风格：…`）→ 命中后该分支
     **无条件把 stage 重置成 "stem"** → 之后所有解析文字都灌进题干。
     （已在 `parse_itpm_ocr.py` 里治本。）
  ② **【江山老师点评】等点评块没有被识别**
     —— `MARK` 只认「点评/分析/来源/备注/考点」，**不认带前缀的**
     「江山老师点评」→ 点评正文落到普通文本分支 → 进题干。
  ③ **【江山老师解析】既是标记、也是内容**
     —— 2022 上半年那批扫描件**只有**「【江山老师解析】」这一个解析标记，
     它的后面**就是正经的参考解析** → 不能整块删，只能去掉标签。

本模块提供**一处**清理口径，供三条链路共用：

  * `scripts/parse_itpm_ocr.py` —— 解析期就把点评块切掉（治本）
  * `scripts/export_gaoxiang_extra_fixture.py` —— 导出 fixture 前清一遍（治标）
  * `scripts/rebuild_gaoxiang_objective_papers.py` —— 落库前再清一遍（兜底）

**清理口径**：

* **题干**：老师的点评整块切掉（标记 + 其后折行的口播正文），切到下一个
  锚点（题号行 / 答案行 / 解析行）为止 —— 点评总是紧跟在本题内容之后、
  下一题之前。
* **解析**：点评（点评/说明/提示/温馨提示…）整块切掉；「【江山老师解析】」
  只**去标签、留正文**；正文里夹带的老师口播（「江山老师曾经上课讲过…」）
  整行去掉。

用法：
    from app.core.itpm_clean import clean_stem, clean_analysis
    clean_stem("……属于（） 数据流风格：…… 【江山老师点评】……")
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- 老师点评
#
# 老师的点评/说明/提示是**教辅补充**（口播讲解、考点闲聊），不是题干、也不是
# 参考答案。三种写法都要认：
#
#     【江山老师点评】新版教材新增知识点，首次考，注意下
#     【江山老师说明】项目实际完成的工作量仅为应完成工作的60%……
#     【江山老师温馨提示】此题与 2012 年下半年中级系统集成项目管理工程师基本一样
#
# 块内文字可能**折行**，所以不能只删标记那一行。
_TEACHER_TAG = re.compile(
    r"[【\[]\s*(?:江山\s*老师|老师|软考\s*达人)\s*"
    r"(?:点评|说明|提示|温馨提示|解读|补充|总结)\s*[】\]]"
)
# 「【江山老师解析】」——**解析标记**，后面是正经解析 → 只去标签，留正文
_TEACHER_EXPLAIN = re.compile(
    r"[【\[]\s*(?:江山\s*老师|老师|软考\s*达人)\s*解析\s*[】\]]"
)
# 「【江山老师答案】B」——**答案**标记，不是点评 → 不能在这里处理
_TEACHER_ANSWER = re.compile(
    r"^\s*[【\[]\s*(?:江山\s*老师|老师)\s*答案\s*[】\]]"
)
# 标题行形式：「## 江山老师点评：」/「江山老师解析：」
_TEACHER_HEAD_TITLE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:江山\s*老师|老师)\s*"
    r"(?:点评|说明|提示|温馨提示|解读|补充|总结)\s*[：:]"
)
# 行内写法：「江山老师点评，这个在考前我们是精准预测到的：」
_TEACHER_INLINE = re.compile(
    r"^\s*(?:江山\s*老师|老师)\s*(?:点评|说明|提示|温馨提示|总结)\s*[，,]"
)

# 正文里顺带提到老师（「在江山老师冲刺里面里面有列出」）——只认**带上下文**的
# 提及，避免误伤把「江山老师」当**人名**的情形（案例背景里就有）。
_TEACHER_MENTION = re.compile(
    r"^\s*(?:在\s*)?江山\s*老师(?:的)?"
    r"(?:冲刺|讲课|上课|预测|资料|课程|总结|说过|讲过|曾经)"
)
# **老师口播**：正文里夹带的「江山老师 + 讲课/听过/押题」等 → 整行去掉
_TEACHER_VOICE = re.compile(
    r"江山\s*老师.{0,12}(?:讲课|上课|讲过|说过|听过|冲刺|押题|预测|资料|"
    r"讲义|听过|记得|以前|之前|这次|哈哈)"
)

# ---------------------------------------------------------------- 广告 / 水印
#
# 扫描件（软考达人的 PDF）每一页都盖着推广页眉：
#
#     软考达人：软考专业备考平台，免费提供6w+软考题库，1TB免费专业备考资料
#     手机端题库：微信搜索「软考达人」/PC端题库：www.ruankaodaren.com
#     <<<PAGE 4>>>
#
# OCR 解析时页眉常常**和题目正文粘在同一行**（换行被吃掉）→
# 「2 / PC端题库：www.ruankaodaren.com 某项目包含 ABCDBFGHIJ共10个活动…」
# → 学生看到题干第一句就是广告。
#
# 所以口径是「**先摘片段，再看剩什么**」：
#   * 摘掉广告片段后这一行**空了** → 整行是广告，删掉；
#   * 摘掉后**还有正文** → 只删广告部分，正文保留。
_AD_INLINE = re.compile(
    # 「/ PC端题库：www.ruankaodaren.com」「2 / PC端题库：…」
    r"(?:\d+\s*)?/?\s*PC(?:端|版)\s*[題题]库\s*[:：]\s*(?:www\.)?ruankaodaren\.com"
    # 「软考达人：软考专业备考平台，免费提供6w+软考题库，1TB免费专业备考资料」
    r"|(?:软考达人|ruankaodaren)\s*[:：][^\n]*"
    # 「手机端题库：微信搜索「软考达人」/…」
    r"|手机端题库\s*[:：][^\n]*"
    # 「PC版題库：ruankaodaren.com」
    r"|PC(?:端|版)\s*[題题]库\s*[:：]\s*(?:www\.)?ruankaodaren\.com"
    # 「ruankaodaren.com」（裸域名，单独一行时）
    r"|(?:www\.)?ruankaodaren\.com"
    # 「软考资料免费获取」「最新软考题库」「免费备考资料」「微信扫一扫，立马获取」
    r"|(?:软考资料免费获取|最新软考题库|免费备考资料|获取免费资料|加\s*Q\s*[:：])"
    r"|微信扫一扫[^\n]*"
)
# 页码标记：「<<<PAGE 4>>>」「===== PAGE 5 len 131」—— 纯噪声
_PAGE_MARK = re.compile(r"(?:<{3}PAGE\s+\d+>|=+\s*PAGE\s+\d+\s+len\s+\d+\s*=*)")

# 题号行 / 答案行 / 解析行 —— 点评块的结束锚点
_ANSWER_LINE = re.compile(r"^\s*[【\[]\s*[^】\]]{0,10}[答谷案][^】\]]{0,10}[】\]]")
_ANALYSIS_LINE = re.compile(r"^\s*(?:【\s*解\s*[析析]|解\s*[析析]\s*[:：])")
_QNO_LINE = re.compile(
    r"^\s*(?:\d{1,3}\s*[~～\-－—.．、]|第\s*\d{1,3}\s*题|试题\s*\d{1,3})"
)

# 公开别名（供 scripts/parse_itpm_ocr.py 等复用同一口径）
TEACHER_TAG = _TEACHER_TAG
TEACHER_EXPLAIN_TAG = _TEACHER_EXPLAIN
TEACHER_ANSWER_TAG = _TEACHER_ANSWER


def _is_anchor(line: str) -> bool:
    """这一行是不是「新内容开始了」的锚点（题号/答案/解析）。"""
    s = (line or "").strip()
    if not s:
        return False
    if _TEACHER_ANSWER.match(s):
        return False        # 【江山老师答案】属于当前题，不算锚点
    if _TEACHER_TAG.search(s) or _TEACHER_HEAD_TITLE.match(s) \
            or _TEACHER_INLINE.match(s):
        return False        # 点评块本身也不算锚点
    return bool(
        _ANSWER_LINE.match(s) or _ANALYSIS_LINE.match(s) or _QNO_LINE.match(s)
    )


# 公开别名（供 scripts/parse_itpm_ocr.py 复用同一口径）
is_teacher_block_anchor = _is_anchor


def strip_teacher_notes(text: str) -> str:
    """去掉老师点评块（标记 + 其后折行的口播正文）。

    规则：从点评标记所在行起，**切到下一个锚点**（题号行 / 答案行 / 解析行）
    为止。点评总是紧跟在本题内容之后、下一题之前，所以这个边界是可靠的。
    """
    lines = (text or "").split("\n")
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        i += 1
        s = line.strip()
        if not s:
            out.append("")
            continue

        # 行首就是点评标题（`【江山老师点评】…` / `## 江山老师点评：` / `江山老师点评，…`）
        if (_TEACHER_TAG.match(s) or _TEACHER_HEAD_TITLE.match(s)
                or _TEACHER_INLINE.match(s)) and not _TEACHER_ANSWER.match(s):
            # 切到下一个锚点
            while i < n and not _is_anchor(lines[i]):
                i += 1
            continue

        # 点评标记出现在行内 → 从标记处截断本行，再切到下一个锚点
        m = _TEACHER_TAG.search(line)
        if m and not _TEACHER_ANSWER.match(s):
            out.append(line[: m.start()].rstrip())
            while i < n and not _is_anchor(lines[i]):
                i += 1
            continue

        out.append(line.rstrip())
    return "\n".join(out)


def _drop_mention_lines(text: str) -> str:
    """删掉「在江山老师冲刺里面里面有列出」这类整行提及。"""
    return "\n".join(
        ln for ln in text.split("\n")
        if not _TEACHER_MENTION.match(ln.strip())
    )


def _drop_voice_lines(text: str) -> str:
    """删掉夹带老师口播的行（「江山老师曾经上课讲过区块链…」）。"""
    return "\n".join(
        ln for ln in text.split("\n")
        if not _TEACHER_VOICE.search(ln)
    )


def _strip_ads(text: str) -> str:
    """去掉扫描件的推广页眉 / 水印 / 页码标记。

    两种形态：
      ① **整行**是广告（「手机端题库：微信搜索「软考达人」/PC端题库：…」）→ 整行删
      ② **行内**粘着广告（「2 / PC端题库：www.ruankaodaren.com 某项目包含…」）
         → 只把广告片段摘掉，正文保留
    """
    out: list[str] = []
    for line in (text or "").split("\n"):
        # 页码标记（可能与正文同行）
        t = _PAGE_MARK.sub(" ", line)
        # 行内广告片段
        t = _AD_INLINE.sub(" ", t)
        t = re.sub(r"[ \t]{2,}", " ", t).strip()
        if t:
            out.append(t)
        elif line.strip():
            # 整行都是广告 → 丢掉（不占位）
            continue
        else:
            out.append("")
    return "\n".join(out)


def clean_stem(text: str) -> str:
    """题干清洗：去点评残渣 + 去广告 + 压空白。

    - 行内出现的「【江山老师点评】……」→ 从标记处截断
    - 独立的点评块（标题行 + 折行口播正文）→ 整块删除
    - 「在江山老师冲刺里面里面有列出」这类正文提及 → 整行删除
    - 扫描件推广页眉（「/ PC端题库：www.ruankaodaren.com …」）→ 摘掉
    """
    t = text or ""
    if not t:
        return t
    t = strip_teacher_notes(t)
    t = _drop_mention_lines(t)
    t = _drop_voice_lines(t)
    t = _strip_ads(t)
    return re.sub(r"[ \t]{2,}", " ", t).strip()


def clean_analysis(text: str) -> str:
    """解析清洗。

    - 点评块（点评/说明/提示/温馨提示…）→ 整块删掉
    - 「【江山老师解析】」→ **只去标签，留正文**（2022 上半年那批扫描件
      只有这一个解析标记，后面就是正经解析）
    - 正文里夹带的老师口播 → 整行去掉
    - 扫描件推广页眉 → 摘掉
    """
    t = text or ""
    if not t:
        return t
    t = strip_teacher_notes(t)
    t = _drop_mention_lines(t)
    t = _drop_voice_lines(t)
    t = _strip_ads(t)
    # 「【江山老师解析】」去标签，留正文
    t = _TEACHER_EXPLAIN.sub("", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()
