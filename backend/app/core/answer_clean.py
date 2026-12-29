"""参考答案的**溯源段清洗**（全站通用）。

背景（2026-12-22）
------------------
上游题库把「这道题是从哪儿抄来的」也写进了参考答案，形态有三种：

    ## 数据来源

    | 来源 | URL | 说明 |
    |------|-----|------|
    | 信管网 | https://www.cnitpm.com/pm1/103944.html | 2021下半年论文真题+评分标准 |

    参考链接：https://www.cnitpm.com/pm1/1528823xu626em3d.html

    | 启码笔记 | https://ebook.qicoder.com/... | 2020年论文真题 |

学生看到的应该是**答案本身**，不是一表格的网址 —— 报告页上这张表既占版面
又容易被当成「答案的一部分」。这些段**永远在答案末尾**，所以从标记处删到文末
即可（只删一行会留下表格）。

另外，AI 阅卷用的**采分点**里也不能混进这些表格 —— 采分点是要给模型看的
「要点列表」，里面出现「| 来源 | URL | 说明 |」这种行只会干扰判分。
"""

from __future__ import annotations

import re

# 答案尾部的溯源段标题（「## 数据来源」「参考来源」「来源说明」…）
SOURCE_SECTION_RE = re.compile(
    r"(?:\n|^)[ \t]*(?:#{1,6}[ \t]*)?(?:"  # 可选的 markdown 标题前缀
    r"数据来源|参考来源|来源说明|资料来源|参考链接|来源链接"
    r")[ \t]*[:：]?[ \t]*(?:\n|$)"
)
# 单行溯源：「参考链接：https://…」「来源：https://…」
SOURCE_LINE_RE = re.compile(
    r"(?:\n|^)[ \t]*(?:#{1,6}[ \t]*)?(?:"  # 可选的 markdown 标题前缀
    r"参考链接|来源链接|来源URL|来源地址|原文链接|溯源"
    r")[ \t]*[:：][ \t]*(?:https?://\S+)?[ \t]*(?:\n|$)"
)
# markdown 表格里的 URL 行（`| 来源 | https://… | 说明 |`）
URL_TABLE_ROW_RE = re.compile(r"(?:\n|^)[ \t]*\|[^|\n]*https?://[^|\n]*\|[^\n]*\n?")


def strip_source_section(text: str) -> str:
    """删掉答案尾部的溯源段（标题段 + URL 表格行 + 单行参考链接）。"""
    t = text or ""
    if not t:
        return t
    # ① 标题段 → 从标记处删到文末（上游的溯源段都在末尾）
    m = SOURCE_SECTION_RE.search(t)
    if m:
        t = t[: m.start()]
    # ② 单行溯源
    t = SOURCE_LINE_RE.sub("", t)
    # ③ markdown 表格里的 URL 行
    t = URL_TABLE_ROW_RE.sub("", t)
    # ④ 尾部残留的分隔线（「---」）与空行
    t = re.sub(r"(?:\n|^)[ \t]*(?:-{3,}|={3,}|\*{3,})[ \t]*(?:\n|$)", "\n", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def strip_external_urls(text: str) -> str:
    """把正文里的裸外链 URL 换成一个中性说明（保留语义，去掉噪音）。

    用于**采分点**：AI 阅卷不关心网址，但「见 https://…」这种残句会干扰拆条。
    """
    t = text or ""
    if not t:
        return t
    t = re.sub(r"https?://\S+", "（参考链接）", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()
