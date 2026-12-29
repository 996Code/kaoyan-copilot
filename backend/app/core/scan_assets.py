"""扫描件（MinerU / 信管网 PDF）里的配图路径映射。

背景（2026-12-18）
------------------
高项案例的**计算题表格/网络图**在扫描件里是图片：
MinerU 解析出的 markdown 里写的是 `![](images/<hash>.jpg)`（相对路径，
指向 `data/raw/mineru/<期次>/images/`），信管网 PDF 里则是
`![](图片/assets-xxx/<hash>.jpg)`。

前端 markdown 白名单只放行 `/paper-assets/` 与 `data:` 开头的图片
（见 frontend/src/markdown.js），所以入库时必须把图片引用改写成
`/paper-assets/mineru/<期次>/<hash>.jpg`，并把图片文件本身复制到
`data/assets/mineru/<期次>/`（素材目录被 .gitignore，按需重拉）。

与 `app/core/ruankao_assets.py`（上游题库 `/assets/images/<hash>.png`）
是同一套思路，只是来源目录与扩展名不同。
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

# MinerU markdown 里的相对引用：![](images/<hash>.jpg)
_MINERU_IMG_RE = re.compile(r"(!\[[^\]]*\]\()images/([^)\s]+\.(?:jpg|jpeg|png))(\))")
# 任何形式的裸 images/xxx.jpg
_BARE_IMG_RE = re.compile(r"(?<![\]\(])(images/[^)\s]+\.(?:jpg|jpeg|png))")

ASSET_SUBDIR = "mineru"
PUBLIC_PREFIX = "/paper-assets"


def project_root() -> Path:
    """项目根目录（本地/容器布局通用，见 `app/core/paths.py`）。"""
    from app.core.paths import project_root as _root

    return _root(__file__)


def asset_root() -> Path:
    return project_root() / "data" / "assets" / ASSET_SUBDIR


def source_images_dir(scan_id: str) -> Path:
    """扫描件原始图片目录：data/raw/mineru/<scan_id>/images/

    `scan_id` 是**扫描件目录名**（如 `2020b_case`），不是期次名 ——
    同一期次可能有多份扫描件（`2017a` 与 `2017a_case`）。
    """
    return project_root() / "data" / "raw" / "mineru" / scan_id / "images"


def _content_list(scan_id: str) -> list:
    """MinerU 的块级结构（content_list.json）——里面有每张图的**页码**。"""
    d = source_images_dir(scan_id).parent
    for p in sorted(d.glob("*content_list.json")):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return []


def promo_image_names(scan_id: str) -> set[str]:
    """首页（第 0 页）上的图片 = 推广二维码/封面图，不是题目内容。

    软考达人的扫描件第 1 页是「微信扫一扫，免费题库」的推广页，
    那两张图（每份扫描件都一样）跟真题无关 —— 之前被当成大题配图
    一起存进库，学生点开会看到一张二维码。
    """
    out: set[str] = set()
    for item in _content_list(scan_id):
        if item.get("type") != "image":
            continue
        if item.get("page_idx") != 0:
            continue
        path = item.get("img_path") or ""
        if path:
            out.add(path.split("/")[-1])
    return out


def copy_images(scan_id: str, names: list[str]) -> list[str]:
    """把用到的图片复制到 data/assets/mineru/<scan_id>/，返回复制成功的文件名。"""
    src_dir = source_images_dir(scan_id)
    if not src_dir.exists():
        return []
    dst_dir = asset_root() / scan_id
    dst_dir.mkdir(parents=True, exist_ok=True)
    ok: list[str] = []
    for name in names:
        src = src_dir / name
        if not src.exists():
            continue
        dst = dst_dir / name
        if not dst.exists():
            shutil.copy2(src, dst)
        ok.append(name)
    return ok


def public_src(scan_id: str, name: str) -> str:
    """`images/<hash>.jpg` → `/paper-assets/mineru/<scan_id>/<hash>.jpg`"""
    if not name:
        return ""
    if name.startswith(PUBLIC_PREFIX):
        return name
    return f"{PUBLIC_PREFIX}/{ASSET_SUBDIR}/{scan_id}/{name}"


def rewrite(text: str, scan_id: str) -> str:
    """把正文里的图片引用改写成前端放行的绝对路径。"""
    t = text or ""
    if not t:
        return t
    t = _MINERU_IMG_RE.sub(
        lambda m: f"{m.group(1)}{public_src(scan_id, m.group(2))}{m.group(3)}", t
    )
    t = _BARE_IMG_RE.sub(lambda m: public_src(scan_id, m.group(1).split("/")[-1]), t)
    return t


def image_names(text: str) -> list[str]:
    """正文里引用的图片文件名（去重保序）。"""
    out: list[str] = []
    for m in _MINERU_IMG_RE.finditer(text or ""):
        if m.group(2) not in out:
            out.append(m.group(2))
    for m in _BARE_IMG_RE.finditer(text or ""):
        name = m.group(1).split("/")[-1]
        if name not in out:
            out.append(name)
    return out
