"""采分点（rubric point）的**按句切分**共用实现。

背景（2026-12-22，页面截图评审）
----------------------------------
采分点是给 **AI 阅卷**看的文本 —— 一句被硬切的残句（截到句中的半截）
既读不懂也判不了分。所以过长的采分点必须**按句末切成子采分点**。

**为什么单独一份**
四个生成器（软考 / 跨域 / 高项案例 / 高项论文）都需要切分，但之前各写
一份 —— 而且**四份都写错了**：

    re.findall(r"[^。！？；\\n]*[。！？；]?[^。！？；\\n]*", t)

这个正则的**第二个字符组是贪婪的**，句末标点会被下一段的正文吞掉：

    >>> re.findall(r"[^。！？；\\n]*[。！？；]?[^。！？；\\n]*", "第一句。第二句。第三句。")
    ['第一句。第二句', '。第三句', '。', '']

于是「按句切」实际上**从来没切过** —— 攒块时长度只会越滚越大，最后落到
`buf[:limit]` 的**硬截断**兜底。审计结果：全库 45 条 ≥215 字的采分点，
其中 35 条**不以句末标点结尾**（句中被砍断）。

所以这里把切分收敛到**一个**实现（`split_points_by_length`），
四个生成器都从这里取，避免再各自写一份错版本。

切分规则（按优先级）
-------------------
1. **句末标点**（。！？；）后切开 —— 标点跟着前一句；
2. 换行也是分隔符（上游答案常按行分段）；
3. 单句仍超长 → 先按**次级标点**（，、：）切；
4. 再超长 → 才按长度硬切（实在没有切点，极少见）。

**不丢内容** —— 切分前后拼起来必须等于原文（只差空白）。
"""

from __future__ import annotations

import re

# 句末标点（跟着前一句走）
_SENT_END = "。！？；"
# 次级标点（单句超长时的第二刀）
_SUB_END = "，、：,:"


def _join_hard_wraps(text: str) -> str:
    """把上游的**硬折行**接回一行。

    背景（2026-12-22）：扫描件/PDF 抽出来的答案，正文里到处是「按纸宽硬折行」——
    上一行末尾没有句末标点，下一行接着往下写：

        MPLS 边缘路由器分析 IP 包的内容并
        且为这些 IP 包选择合适的标签；以后所有 MPLS 网络中的节点都是依据这个标签作为转发依
        据；

    之前的 `_split_sentences` 把**换行**当句界 → 采分点在「…内容并」这种**句中**
    被截断（实测 63 条 ≥215 字的采分点里有 17 条是这种句中截断）。

    判据：上一行**不以句末标点收尾**，且下一行**不是**新的段落（列表项 / 标题 /
    图片 / 表格行）→ 两行之间是硬折行，接起来。

    **只接「上一行没有收尾标点」的** —— 「一、核心考点：…」这种以「、」收尾的
    是编号条目，不能接。
    """
    t = (text or "").strip()
    if not t or "\n" not in t:
        return t
    lines = t.split("\n")
    out: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            out.append("")
            continue
        if out and out[-1] and not _ends_sentence(out[-1]) and not _is_new_block(line):
            out[-1] = out[-1] + line
        else:
            out.append(line)
    return "\n".join(out)


# 行末是句末标点 → 这一行说完了
_SENT_ENDS = "。！？；：!?;:"
# 看起来是**新的一段**（不该接到上一行后面）
_NEW_BLOCK = re.compile(
    r"^(?:[-*•>#]|\d+[.、．)）]|[①-⑳]|[一二三四五六七八九十]+[、.．]|\|)"
)


def _ends_sentence(line: str) -> bool:
    """行末是否是句末标点（含右括号收尾）。"""
    s = (line or "").rstrip()
    if not s:
        return True
    if s[-1] in _SENT_ENDS:
        return True
    # 以「）」/「」」等收尾的也算说完
    return s[-1] in "）】」』”’"


def _is_new_block(line: str) -> bool:
    """这一行是不是新段落的开头。"""
    return bool(_NEW_BLOCK.match((line or "").lstrip()))


def _split_sentences(text: str) -> list[str]:
    """按句末标点 + 换行切句（保留标点）。

    先把**硬折行**接回去（`_join_hard_wraps`），再按句末标点切 ——
    否则纸宽折行会把句子拦腰截断。
    """
    t = _join_hard_wraps((text or "").strip())
    if not t:
        return []
    out: list[str] = []
    for chunk in re.split(r"(?<=[。！？；])", t):
        for line in chunk.split("\n"):
            line = line.strip()
            if line:
                out.append(line)
    return out


def _split_sub(sent: str) -> list[str]:
    """单句超长 → 按次级标点切（标点跟着前一段）。"""
    parts = re.split(rf"(?<=[{re.escape(_SUB_END)}])", sent)
    return [p.strip() for p in parts if p.strip()]


def _hard_split(s: str, limit: int) -> list[str]:
    """实在没切点 → 按长度硬切（尽量断在标点处）。"""
    out: list[str] = []
    buf = ""
    for ch in s:
        buf += ch
        if len(buf) >= limit:
            cut = max(buf.rfind(c) for c in _SENT_END + _SUB_END)
            if cut >= limit // 2:
                out.append(buf[: cut + 1].strip())
                buf = buf[cut + 1 :].strip()
            else:
                out.append(buf.strip())
                buf = ""
    if buf.strip():
        out.append(buf.strip())
    return [x for x in out if x]


def _expand(s: str, limit: int) -> list[str]:
    """把一条句子拆成若干条 ≤ limit 的片段（必要时二级切分）。"""
    if len(s) <= limit:
        return [s]
    subs = _split_sub(s)
    if len(subs) <= 1:
        return _hard_split(s, limit)
    out: list[str] = []
    for sub in subs:
        if len(sub) <= limit:
            out.append(sub)
        else:
            out.extend(_hard_split(sub, limit))
    return out


def split_points_by_length(text: str, limit: int = 220) -> list[str]:
    """把一条过长文本切成**若干条 ≤ limit 的子串**（尽量在句末断开）。

    与旧实现的关键差别：**真的按句切**，不再吞标点、不再句中硬截。
    """
    t = (text or "").strip()
    if not t:
        return []
    if len(t) <= limit:
        return [t]

    pieces: list[str] = []
    for sent in _split_sentences(t):
        pieces.extend(_expand(sent, limit))

    out: list[str] = []
    buf = ""
    for s in pieces:
        if not buf:
            buf = s
        elif len(buf) + len(s) + 1 <= limit:
            buf = f"{buf}\n{s}"
        else:
            out.append(buf)
            buf = s
    if buf:
        out.append(buf)
    return [x for x in out if x.strip()]


def ends_mid_sentence(text: str) -> bool:
    """这条文本是不是**句中被截断**（不以句末标点收尾）？

    用于审计 —— 采分点应该以句末标点收尾。
    """
    t = (text or "").rstrip()
    if not t:
        return True
    return t[-1] not in _SENT_END + "\n、）)】」』"
