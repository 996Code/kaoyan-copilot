"""高项案例配图的路径映射（data/assets/ruankao/*.png）。

上游题库（IHKYoung/RuanKao）把图表放在 `public/assets/images/<hash>.png`，
题面里写成「图片：/assets/images/<hash>.png」。本项目的前端只放行
`/paper-assets/` 与 `data:` 开头的图片（见 frontend/src/markdown.js），
所以入库时必须把 `/assets/images/...` 改写成 `/paper-assets/ruankao/...`，
否则正文里只会留下一行看不懂的「图片：/assets/images/xxx.png」。

素材本身不入 git（data/assets/ 被 .gitignore），由
scripts/fetch_gaoxiang_images.py 经 Clash 代理（127.0.0.1:7897）拉取，
落在项目目录内的 data/assets/ruankao/。
"""

from __future__ import annotations

import re
from pathlib import Path

# 上游题面里的图片引用
SRC_RE = re.compile(r"/assets/images/([0-9a-f]{8,})\.png")
# 独占一行的图片引用（「图片：/assets/images/x.png」）
IMAGE_LINE_RE = re.compile(r"^\s*图片：\s*/assets/images/([0-9a-f]{8,})\.png\s*$", re.M)
# **已经是 markdown 图片**的引用：`![alt](/assets/images/x.png)` —— 只改写路径
_MD_IMG_RE = re.compile(r"(!\[[^\]]*\]\()(/assets/images/([0-9a-f]{8,})\.png)(\))")
# 裸路径（前面不是 `](` / `![`）→ 说明还没被包成 markdown 图片
_BARE_IMG_RE = re.compile(r"(?<![\]\(])(/assets/images/([0-9a-f]{8,})\.png)")

ASSET_SUBDIR = "ruankao"
# 前端素材挂载点（后端 app.mount("/paper-assets", data/assets)）
PUBLIC_PREFIX = "/paper-assets"


def project_root() -> Path:
    """项目根目录（本地/容器布局通用，见 `app/core/paths.py`）。"""
    from app.core.paths import project_root as _root

    return _root(__file__)


def asset_dir() -> Path:
    return project_root() / "data" / "assets" / ASSET_SUBDIR


def public_src(hash_or_path: str) -> str:
    """`/assets/images/<hash>.png` 或 `<hash>` → `/paper-assets/ruankao/<hash>.png`"""
    m = SRC_RE.search(hash_or_path or "")
    h = m.group(1) if m else (hash_or_path or "").strip().split("/")[-1]
    if not h:
        return ""
    return f"{PUBLIC_PREFIX}/{ASSET_SUBDIR}/{h}.png"


def hashes_in(text: str) -> list[str]:
    """正文里引用的图片 hash（去重保序）。"""
    out: list[str] = []
    for h in SRC_RE.findall(text or ""):
        if h not in out:
            out.append(h)
    return out


def embed(text: str) -> str:
    """把「图片：/assets/images/x.png」改写成可渲染的 markdown 图片。

    独占一行的 → 独立成段（`<img>` 块级显示）；夹在句中的 → 行内图片。

    上游答案里有时已经是 markdown 图片（`![](/assets/images/x.png)`）——
    这种**只换路径、不再包一层**，否则会变成 `![](![](…))`，图片直接不显示。
    """
    t = text or ""
    if not t:
        return t
    # ① 已是 markdown 图片 → 只把路径改写成前端放行的 /paper-assets/...
    t = _MD_IMG_RE.sub(lambda m: f"{m.group(1)}{public_src(m.group(3))}{m.group(4)}", t)
    # ② 裸路径 → 包成 markdown 图片
    t = _BARE_IMG_RE.sub(lambda m: f"![]({public_src(m.group(2))})", t)
    # ③ 「图片：」前缀清掉（图片已单独成 markdown）
    t = re.sub(r"图片：\s*(?=\!\[)", "", t)
    return t
