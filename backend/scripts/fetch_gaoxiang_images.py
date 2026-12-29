"""拉取高项案例/论文的配图，落到项目目录内的 data/assets/ruankao/。

背景（2026-12-17）：
  高项案例分析的计算题（「根据项目数据表，计算 EV/CV/SV」）的表格/网络图
  在上游题库里是 png（IHKYoung/RuanKao → public/assets/images/<hash>.png），
  题面里只留一行「图片：/assets/images/<hash>.png」。我们解析时把那行剥掉了，
  导致学生看到的题只有文字、没有表 → 整道题不可作答。

  素材不入 git（data/assets/ 在 .gitignore），按需拉取：
      .venv/bin/python -I scripts/fetch_gaoxiang_images.py

  出口（2026-12-26 改）：原先写死走 Clash 代理 127.0.0.1:7897 —— 服务器上
  没有 Clash → 一张都拉不下来。现改为**代理可用就走代理，否则直连**
  （GitHub raw 直连实测 200），见 `app/core/fetch_net.py`。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import fetch_net, ruankao_assets  # noqa: E402
from app.core.image_probe import describe, probe  # noqa: E402

RAW_BASE = (
    "https://raw.githubusercontent.com/IHKYoung/RuanKao/HEAD/public/assets/images/"
)
# 上游自己有一张 1×1 透明 GIF 占位图（bdff5540…）。它**不是**错误页，
# 落盘后浏览器渲染成「什么都没有」——比 404 裂图好，所以照样存。


def needed_hashes() -> list[str]:
    """fixture 里引用到的所有图片 hash。"""
    fixtures = Path(__file__).resolve().parent / "fixtures"
    hashes: list[str] = []
    for f in sorted(fixtures.glob("itpm*.json")):
        text = f.read_text(encoding="utf-8")
        for h in ruankao_assets.hashes_in(text):
            if h not in hashes:
                hashes.append(h)
    return hashes


def download_one(h: str, dest_dir: Path, dry: bool = False) -> tuple[str, str]:
    """下载一张图（代理不可用时自动走直连）。

    判定口径：**按内容识别**，不按体积（2026-12-26 改）。
    原先「< 1200B = 占位图 → 丢掉」误伤了高项案例答案里的**行内数学符号图**
    （18×39 的 PNG，399B）—— 服务器上落不下来 → 页面裂图。
    现在只有「压根不是图片」（错误页 / HTML）才算失败。

    `dry=True` 时**只探测不落盘**（文档里写的就是这个口径，原来却照样写盘）。
    """
    dest = dest_dir / f"{h}.png"
    if dest.exists():
        existing = dest.read_bytes()
        if probe(existing) is not None:
            return (h, "cached")
        # 本地那份不是图片 → 重新拉
    url = f"{RAW_BASE}{h}.png"
    data, why = fetch_net.fetch(url, timeout=45)
    if data is None:
        return (h, f"ERR {why}")
    if probe(data) is None:
        return (h, f"not-image({len(data)}B)")
    if not dry:
        dest.write_bytes(data)
    return (h, f"ok {describe(data)}")


def main(dry: bool) -> None:
    hashes = needed_hashes()
    dest_dir = ruankao_assets.asset_dir()
    print(f"fixture 引用图片 {len(hashes)} 张 → {dest_dir}")
    if not dry:
        dest_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda h: download_one(h, dest_dir, dry), hashes))
    ok = [r for r in results if r[1] == "cached" or r[1].startswith("ok")]
    bad = [r for r in results if r not in ok]
    print(f"成功 {len(ok)} / 失败 {len(bad)}")
    for h, why in bad[:20]:
        print(f"  {h}: {why}")
    if dry:
        print("（dry-run，未写入）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
