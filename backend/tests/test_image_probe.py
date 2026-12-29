"""图片格式识别（`app/core/image_probe.py`）的单测。

钉死 2026-12-26 发现的第二个部署级 bug：拉图脚本用「文件体积 < 阈值 → 当成
占位图丢掉」来挡错误页，**误伤了合法的小图**：

  * `a165fec7….png`（18×39，399B）—— 高项案例参考答案里的**行内数学符号**；
  * `bdff5540….png`（1×1，43B）—— 上游自己的透明占位图；
  * soft 域最小的合法图 90×27，568B。

两张都被判成「失败」→ 服务器上不落盘 → 页面引用处**裂图**。
口径改成：**按内容识别**，只有「压根不是图片」才算失败。
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import image_probe  # noqa: E402


def _png(width: int, height: int) -> bytes:
    """造一张最小的合法 PNG。"""
    def chunk(typ: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + typ
            + data
            + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x00" * (width * 4) for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _gif(width: int, height: int) -> bytes:
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00"


def test_png_dimensions():
    assert image_probe.probe(_png(18, 39)) == ("png", 18, 39)


def test_gif_dimensions():
    assert image_probe.probe(_gif(1, 1)) == ("gif", 1, 1)


def test_small_but_valid_image_is_recognized():
    """体积很小**不能**作为判废依据 —— 关键回归点。"""
    tiny = _png(18, 39)
    assert len(tiny) < 1200
    assert image_probe.probe(tiny) is not None
    assert image_probe.describe(tiny).startswith("png 18×39")


def test_html_error_page_is_not_an_image():
    """HTML 错误页必须被识别出来（这才是要挡的东西）。"""
    html = b"<!DOCTYPE html><html><body>404 Not Found</body></html>"
    assert image_probe.probe(html) is None
    assert "not-image" in image_probe.describe(html)


def test_empty_bytes_is_not_an_image():
    assert image_probe.probe(b"") is None


def test_fetched_assets_on_disk_are_all_valid_images():
    """拉图脚本管的那两个目录里，现有素材都必须是可识别的图片。

    只查 `soft/` 与 `ruankao/`（这两个目录由拉图脚本写入并按内容校验）；
    `en2/`、`gwy/` 是别的管线产出的原始切片，不走这套校验。
    """
    from app.core import paths

    root = paths.project_root(Path(__file__).resolve())
    assets = root / "data" / "assets"
    if not assets.is_dir():
        return  # 本地没拉过素材，跳过
    checked = 0
    for sub in ("soft", "ruankao"):
        d = assets / sub
        if not d.is_dir():
            continue
        for p in d.iterdir():
            if not p.is_file() or p.name.startswith("."):
                continue
            assert image_probe.probe(p.read_bytes()) is not None, f"不是图片：{p.name}"
            checked += 1
    assert checked > 0
