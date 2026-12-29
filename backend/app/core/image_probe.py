"""图片字节的格式/尺寸识别（不依赖 Pillow）。

背景（2026-12-26）
------------------
拉图脚本原先用「文件体积 < 阈值 → 当成占位图丢掉」来挡错误页。实测这个口径
**误伤了合法的小图**：

  * `a165fec7….png`（18×39，399B）—— 高项案例参考答案里**行内的数学符号**
    （上游把「<」这种符号做成了内联图片）。体积小但**是完整有效的 PNG**。
  * `bdff5540….png`（1×1，43B）—— 上游自己给的一张**透明占位图**。

体积阈值（1200B / 1500B）把这两张都判成「失败」→ 服务器上不会落盘 →
页面里引用它们的题目出现**裂图**。所以口径改成：**按内容识别，不按体积**。

识别失败（不是 PNG/JPEG/GIF/WEBP）才当成错误页丢掉 —— 那才是阈值原本要挡的。
"""

from __future__ import annotations

# JPEG 的 SOF 段（帧头里带尺寸）
_JPEG_SOF = {
    0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
}


def probe(data: bytes) -> tuple[str, int, int] | None:
    """识别图片 → (格式, 宽, 高)；不是可识别的图片则返回 None。

    尺寸取不到时宽高给 0（比如某些 WEBP 变体）。
    """
    if not data:
        return None
    # PNG：8 字节签名 + IHDR
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return ("png", int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
    # GIF：文件头 + 逻辑屏尺寸（小端）
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return ("gif", int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little"))
    # JPEG：扫段找 SOF
    if data[:2] == b"\xff\xd8":
        i = 2
        n = len(data)
        while i + 9 < n:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if marker == 0xD9:  # EOI
                break
            seglen = int.from_bytes(data[i + 2:i + 4], "big")
            if marker in _JPEG_SOF:
                h = int.from_bytes(data[i + 5:i + 7], "big")
                w = int.from_bytes(data[i + 7:i + 9], "big")
                return ("jpeg", w, h)
            i += 2 + seglen
        return ("jpeg", 0, 0)
    # WEBP：RIFF....WEBP
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ("webp", 0, 0)
    return None


def describe(data: bytes) -> str:
    """人读的说明（给脚本日志用）。"""
    info = probe(data)
    if info is None:
        return f"not-image({len(data)}B)"
    fmt, w, h = info
    size = f"{w}×{h}" if w and h else "?"
    return f"{fmt} {size} ({len(data)}B)"
