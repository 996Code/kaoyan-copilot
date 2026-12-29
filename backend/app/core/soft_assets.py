"""软考四科配图的本地化路径映射（data/assets/soft/*）。

背景（2026-12-21）
------------------
软考四科（分析师 / 架构师 / 网规师 / 规管师）的案例大题里，**计算题的图表**
（网络拓扑图、数据流图、机架图、机房布线图…）都只是上游的一行 URL：

    图片：https://image-t.chaiding.com/ruankao/xxx.jpg-ruankao
    图片：https://www.rkpass.cn/ruankao_work_version_0103/userfile/image/xxx.png

这些图不进 git（`data/assets/` 被 .gitignore），但**必须本地化**：
  * 前端只放行 `/paper-assets/` 与 `data:` 开头的图片（见 frontend/src/markdown.js），
    外链图一律不渲染 —— 学生看到的是一行「图片：https://…」的纯文本；
  * 上游站点随时可能挂（实测 `doquestion.docdev.cn` 的部分图已 404）。

所以入库时把外链 URL 换成 `/paper-assets/soft/<hash>.<ext>`，
素材由 `scripts/fetch_soft_images.py` 拉取（经 Clash 代理 127.0.0.1:7897）。

**文件名 = 规范化 URL 的 sha1 前 16 位 + 原扩展名** —— 确定性映射：
同一个 URL 永远落到同一个文件，重建题目时路径不变（不用再查映射表）。

**规范化（canonical_url）—— 同一张图只有一个文件名**
-------------------------------------------------
上游同一个图会以两种 URL 形态出现在题库里：

    https://image-t.chaiding.com/ruankao/xxx.jpg-ruankao   ← 带后缀
    https://image-t.chaiding.com/ruankao/xxx.jpg            ← 不带后缀

两者是同一张图（尺寸一致、字节略有差异）。之前 `soft_assets` 保留后缀、
`soft_case_parse` 去掉后缀 → **hash 不一致** → 素材下载了一份、库里引用另一份
→ 页面上 63 张图全是 404（2026-12-22 实测）。

还有两类 URL 会让正则漏掉：

  * 文件名带括号：`…/userfile/image/q9(1).jpg` —— 旧的字符类排除了 `)`；
  * 扩展名前有空格：`…/wlghsjs-09-x-x-1-1 .jpg` —— 上游 PDF 抽取的空格。

所以：解析用的 URL 正则**只有这一份**（本模块），带括号、允许空格；
hash 一律取**规范化 URL**（去 `-ruankao` 后缀、空格转 %20）。
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

# ---------------------------------------------------------------- URL 形态
# URL 主体：一个普通字符，或一组括号（上游文件名里的 "(1)"）
#   * 右括号必须成对出现 → 不会把 markdown 的 `![alt](url)` 的收尾括号吃掉；
#   * 允许 ASCII 括号，但不吃中文全角括号（那是正文标点）。
_URL_CORE = r"(?:[^\s\"'<>，。、；【】（）]|\([^\s()（）]*\))*"
# 图片扩展名 + 可选的 chaiding 后缀（`-ruankao`）
_IMAGE_EXT = r"\.(?:jpg|jpeg|png|webp|gif)(?:-ruankao)?"
# **全站唯一的图片 URL 正则**（不带内联 flag —— 便于被别的正则内嵌）
IMAGE_URL_RE = re.compile(
    rf"https?://{_URL_CORE}?[ \t]*{_IMAGE_EXT}",
    re.IGNORECASE,
)
# 「图片：<url>」前缀（独占行或行内都行）—— 只抓前缀，URL 交给上面的正则
IMAGE_LABEL_RE = re.compile(
    r"^[ \t]*图片[:：][ \t]*(?P<url>" + IMAGE_URL_RE.pattern + r")",
    re.M,
)

# 「[图片: <url>]」**方括号包裹**的写法（上游网规师客观题的选项就是这么写的，
# 共 8 处）。上游的清洗脚本只处理了行首的「图片：」，没管方括号这一支 →
# 本地化后残留成 `[图片: ![](/paper-assets/soft/xxx.jpg)]`，
# 页面上会显示一行「[图片:」的字样（2026-12-26 移动端评审发现）。
_BRACKET_IMG_RE = re.compile(
    r"\[[ \t]*图片[ \t]*[:：][ \t]*(?P<url>" + IMAGE_URL_RE.pattern + r")[ \t]*\]"
)
# 已经本地化过的形态：`[图片: ![](/paper-assets/soft/xxx.jpg)]`
_BRACKET_MD_RE = re.compile(
    r"\[[ \t]*图片[ \t]*[:：][ \t]*!\[(?P<alt>[^\]]*)\]\((?P<src>[^)]*)\)[ \t]*\]"
)

ASSET_SUBDIR = "soft"
PUBLIC_PREFIX = "/paper-assets"
_EXT_BY_CTYPE = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
# chaiding 的 CDN 后缀（同一个图的两种形态之一）
_SUFFIX_RE = re.compile(r"-ruankao$", re.IGNORECASE)


def project_root() -> Path:
    """项目根目录（本地/容器布局通用，见 `app/core/paths.py`）。"""
    from app.core.paths import project_root as _root

    return _root(__file__)


def asset_dir() -> Path:
    return project_root() / "data" / "assets" / ASSET_SUBDIR


def canonical_url(url: str) -> str:
    """URL → 规范化形态（同一张图只有一个规范形态）。

    * 去掉 chaiding 的 `-ruankao` 后缀；
    * 空格转 `%20`（上游 PDF 抽取在扩展名前留了空格，直接发请求会 400）。
    """
    u = (url or "").strip()
    u = _SUFFIX_RE.sub("", u)
    u = re.sub(r"\s+", "%20", u)
    return u


def url_hash(url: str) -> str:
    """URL → 稳定短 hash（文件名主体）。基于**规范化 URL**。"""
    return hashlib.sha1(canonical_url(url).encode("utf-8")).hexdigest()[:16]


def ext_of(url: str) -> str:
    """URL 的图片扩展名（缺省 .jpg）。"""
    u = canonical_url(url)
    m = re.search(r"\.(jpg|jpeg|png|webp|gif)", u, re.IGNORECASE)
    if not m:
        return ".jpg"
    e = m.group(1).lower()
    return ".jpeg" if e == "jpeg" else f".{e}"


def public_src(url: str) -> str:
    """外链图片 URL → 站内放行路径 `/paper-assets/soft/<hash><ext>`。"""
    u = (url or "").strip()
    if not u:
        return ""
    if u.startswith(PUBLIC_PREFIX + "/"):
        return u
    return f"{PUBLIC_PREFIX}/{ASSET_SUBDIR}/{url_hash(u)}{ext_of(u)}"


def urls_in(text: str) -> list[str]:
    """正文里引用到的外链图片 URL（去重保序）。"""
    out: list[str] = []
    for m in IMAGE_URL_RE.finditer(text or ""):
        u = m.group(0)
        if u not in out:
            out.append(u)
    return out


def embed(text: str) -> str:
    """把正文里的外链图片 URL 换成可渲染的站内 markdown 图片。

    * 「图片：<url>」→ 去掉前缀 + 换成本站图片（独占行时单独成段）；
    * 夹在句中的裸 URL → 行内 markdown 图片；
    * 已经是站内路径的原样保留（幂等）。
    """
    t = text or ""
    if not t:
        return t

    # ① 「图片：<url>」→ 换成本站图片（前缀一并吃掉）
    t = IMAGE_LABEL_RE.sub(
        lambda m: f"![]({public_src(m.group('url'))})", t
    )
    # ①b 「[图片: <url>]」→ 同上，外加拆掉方括号壳子
    t = _BRACKET_IMG_RE.sub(
        lambda m: f"![]({public_src(m.group('url'))})", t
    )
    # ② 其余裸 URL
    t = IMAGE_URL_RE.sub(lambda m: f"![]({public_src(m.group(0))})", t)
    return t


def strip_images(text: str) -> str:
    """把正文里的图片引用**整段删掉**（生成 rubric 采分点时用）。

    采分点是给 AI 阅卷看的文字要点 —— 里面混进 `![](…)` 或「图片：…」纯属噪声。
    """
    t = text or ""
    if not t:
        return t
    t = IMAGE_LABEL_RE.sub("", t)
    t = _BRACKET_IMG_RE.sub("", t)
    t = IMAGE_URL_RE.sub("", t)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------- markdown 图片
# `![alt](src)` —— 需要按**括号配对**扫描（src 里可能含括号：`q9(1).jpg`）
_MD_IMG_START_RE = re.compile(r"!\[(?P<alt>[^\]]*)\]\(")
_MD_IMG_INNER_RE = re.compile(r"^!\[([^\]]*)\]\((.*)\)$", re.S)


def _match_paren(text: str, open_idx: int) -> int:
    """`(open_idx` 处左括号的配对右括号下标（找不到返回 -1）。"""
    depth = 0
    for i in range(open_idx, len(text)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _innermost_src(inner: str) -> tuple[str, str]:
    """markdown 图片的内层内容 → (alt, 真正的 src)。

    处理**嵌套**：`![](![](x.png))` → alt=''、src='x.png'（外层的 alt 保留）。
    """
    alt = ""
    src = (inner or "").strip()
    while True:
        m = _MD_IMG_INNER_RE.match(src)
        if not m:
            break
        alt = m.group(1) or alt
        src = (m.group(2) or "").strip()
    return alt, src


def rewrite_images(text: str, resolve=None) -> tuple[str, int]:
    """把正文里的图片引用统一改写成站内路径（幂等）。

    处理三种写法：
      * markdown 图片 `![alt](src)`（含**嵌套** `![](![](src))`）；
      * 裸 URL；
      * 「图片：<url>」前缀。

    `resolve` 是可选回调 `(src) -> str | None`：**历史站内路径 → 外链 URL**。
    旧路径是按旧命名口径算出来的 hash，与新口径不一致 → 必须先还原成外链
    再按新口径重算，否则素材文件对不上（2026-12-22 实测 63 张图 404）。

    返回 (新文本, 改动处数)。
    """
    t = text or ""
    if not t:
        return t, 0
    changed = 0

    # ① markdown 图片（含嵌套）：先把 src 归一，再重写
    out: list[str] = []
    pos = 0
    for m in _MD_IMG_START_RE.finditer(t):
        if m.start() < pos:
            continue
        open_idx = m.end() - 1
        close_idx = _match_paren(t, open_idx)
        if close_idx < 0:
            continue
        inner = t[open_idx + 1: close_idx]
        alt, src = _innermost_src(inner)
        new_src = src
        if src.startswith(PUBLIC_PREFIX + "/"):
            # 历史站内路径 → 先还原成外链，再按新口径重算
            url = resolve(src) if resolve else None
            if url:
                new_src = public_src(url)
                changed += 1
        elif IMAGE_URL_RE.fullmatch(src):
            new_src = public_src(src)
            changed += 1
        out.append(t[pos: m.start()])
        out.append(f"![{alt}]({new_src})")
        pos = close_idx + 1
    out.append(t[pos:])
    t = "".join(out)

    # ② 裸外链 URL（markdown 图片之外的）
    def repl(m: "re.Match[str]") -> str:
        nonlocal changed
        changed += 1
        return f"![]({public_src(m.group(0))})"

    t = IMAGE_URL_RE.sub(repl, t)

    # ③ 「图片：<url>」前缀（URL 已在 ② 变成 markdown 图，前缀要吃掉）
    t = re.sub(r"^[ \t]*图片[:：][ \t]*(?=!\[)", "", t, flags=re.M)

    # ④ `[图片: <url>]` / `[图片: ![](站内路径)]` —— 方括号那一支
    #    （上游网规师客观题选项的写法；② 已把里面的 URL 换成了 markdown 图，
    #      这里把整个 `[图片: …]` 壳子拆掉，只留图片本身）
    def _strip_bracket(m: "re.Match[str]") -> str:
        nonlocal changed
        changed += 1
        return f"![{m.group('alt')}]({m.group('src')})"

    t = _BRACKET_MD_RE.sub(_strip_bracket, t)
    t = _BRACKET_IMG_RE.sub(
        lambda m: f"![]({public_src(m.group('url'))})", t
    )
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip(), changed
