"""拉取软考四科配图（外链 URL → 本地素材 data/assets/soft/）。

背景（2026-12-21）
------------------
软考案例分析的计算题依赖图表（网络拓扑图、数据流图、机房布线图…），上游
题库里只是一行外链 URL：

    图片：https://image-t.chaiding.com/ruankao/xxx.jpg-ruankao

前端只放行 `/paper-assets/` 与 `data:` 开头的图片（frontend/src/markdown.js），
外链图**不会渲染** —— 学生看到的是一行看不懂的文本；而且上游站点会挂
（实测 `doquestion.docdev.cn` 的图片大多已 404）。

所以要把这些图拉到本地，落到项目目录内的 `data/assets/soft/`（不入 git），
题面里改写成 `/paper-assets/soft/<hash><ext>`。

上游有 5 个镜像站，互为副本；一个 404 就换下一个（回退顺序见 `_FALLBACKS`）。
下载走 `app/core/fetch_net.py`：代理可用就走代理，否则直连（2026-12-26 改 ——
原先写死 Clash 代理，服务器上没有 Clash → 一张都拉不下来）。

有效性判据：**按内容识别**（`app/core/image_probe.py`），不按体积 ——
原先「< 1500B = 占位图 → 丢掉」会误伤合法的小图（soft 里最小的一张是
90×27 的 PNG，568B）。只有「压根不是图片」（HTML 错误页）才算失败。

**取图范围**：四科 fixture 里引用的**全部**图片 —— 案例背景、案例小问、
单选题干/选项/解析、论文题面/写作要点（2026-12-22 补：单选与论文里的图
之前根本没被拉过，页面上是纯文本）。

用法（backend 目录）：
    .venv/bin/python -I scripts/fetch_soft_images.py            # 拉取
    .venv/bin/python -I scripts/fetch_soft_images.py --dry      # 只探测
    .venv/bin/python -I scripts/fetch_soft_images.py --prune    # 删掉没被引用的旧素材
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import fetch_net, soft_assets  # noqa: E402
from app.core.image_probe import describe, probe  # noqa: E402

MIN_BYTES = 1500  # 体积下限（只当**缓存命中**的门槛，不再当有效性判据）
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SOURCES_FILE = FIXTURES / "soft_image_sources.json"

# 上游镜像站回退：原址 → https → %20 → rkpass → rkpass 根路径 → lightsoft
_FALLBACKS = [
    ("origin", lambda u: u),
    ("https", lambda u: u.replace("http://", "https://")),
    ("pct20", lambda u: u.replace(" ", "%20")),
    ("rkpass", lambda u: re.sub(r"^https?://[^/]+", "https://www.rkpass.cn", u)),
    ("rkpass-root", lambda u: re.sub(r"^https?://[^/]+/[^/]+/[^/]+/", "https://www.rkpass.cn/", u)),
    ("lightsoft", lambda u: re.sub(r"^https?://[^/]+", "https://files.lightsoft.tech/rkfiles", u)),
    ("chaiding", lambda u: re.sub(r"^https?://[^/]+/[^/]+", "https://image-t.chaiding.com/ruankao", u)),
]


def _collect(obj, out: list[str]) -> None:
    """递归收集对象里出现的所有图片 URL（去重保序）。"""
    if isinstance(obj, str):
        for u in soft_assets.urls_in(obj):
            if u not in out:
                out.append(u)
    elif isinstance(obj, list):
        for x in obj:
            _collect(x, out)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect(v, out)


def needed_urls() -> list[str]:
    """四科 fixture 里引用到的全部图片 URL（去重保序）。

    **全量扫描**（不再只看 cases）—— 单选的题干/选项/解析、论文的题面/写作要点
    里也有图（2026-12-22 实测：单选 119 处、论文 0 处但解析里有）。

    另加 `soft_image_sources.json` 里的**公式图**（原卷选项就是一张公式图片，
    来自 qicoder 原卷页 → 那批 URL 不在 fixture 里，只在来源映射表里）。
    """
    out: list[str] = []
    for f in sorted(FIXTURES.glob("ruankao_*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        _collect(data, out)
    for u in source_urls():
        if u not in out:
            out.append(u)
    return out


def source_urls() -> list[str]:
    """来源映射表里的外链 URL（去重保序）。"""
    if not SOURCES_FILE.exists():
        return []
    data = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    out: list[str] = []
    for name, url in (data.get("sources") or {}).items():
        u = (url or "").strip()
        if not u:
            continue
        # 文件名必须与 URL 的 hash 一致 —— 不一致说明表写错了，跳过（宁可少图也不错图）
        if f"{soft_assets.url_hash(u)}{soft_assets.ext_of(u)}" != name:
            print(f"⚠️  来源映射表文件名与 URL 不符，已跳过：{name}")
            continue
        out.append(u)
    return out


def _try(url: str) -> tuple[bytes | None, str]:
    """下载一个候选 URL → (数据, 说明)。代理不可用时自动走直连。

    判定口径：**按内容识别**，不按体积（2026-12-26 改）。
    原先「< 1500B = 占位图 → 丢掉」会误伤合法的小图
    （实测 soft 里最小的一张是 90×27 的 PNG，568B —— 是公式/符号图，不是垃圾）。
    现在只有「压根不是图片」（HTML 错误页 / 404 页）才算失败。
    """
    data, why = fetch_net.fetch(url, timeout=30)
    if data is None:
        return None, why
    ctype = why.split(":", 1)[-1]
    if probe(data) is None:
        return None, f"not-image({len(data)}B ctype={ctype})"
    return data, f"ok {describe(data)}"


def download_one(url: str, dest_dir: Path, dry: bool = False) -> tuple[str, str]:
    dest = dest_dir / f"{soft_assets.url_hash(url)}{soft_assets.ext_of(url)}"
    if dest.exists():
        existing = dest.read_bytes()
        if probe(existing) is not None:
            return (url, "cached")
        # 本地那份不是图片 → 重新拉
    last = "?"
    for name, fn in _FALLBACKS:
        cand = fn(url)
        data, why = _try(cand)
        if data is not None:
            if not dry:
                dest.write_bytes(data)
            return (url, f"ok:{name} {why}")
        last = why
    return (url, f"ERR {last}")


def prune(dest_dir: Path, keep: set[str]) -> int:
    """删掉没被任何 URL 引用的旧素材（换算命名口径后会有残留）。"""
    removed = 0
    for p in sorted(dest_dir.iterdir()):
        if p.is_file() and p.name not in keep:
            p.unlink()
            removed += 1
    return removed


def main(dry: bool, do_prune: bool) -> None:
    urls = needed_urls()
    dest_dir = soft_assets.asset_dir()
    print(f"fixture 引用图片 {len(urls)} 张 → {dest_dir}")
    if not dry:
        dest_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda u: download_one(u, dest_dir, dry), urls))
    ok = [r for r in results if r[1] == "cached" or r[1].startswith("ok:")]
    bad = [r for r in results if r not in ok]
    print(f"成功 {len(ok)} / 失败 {len(bad)}")
    for u, why in bad[:30]:
        print(f"  {why}  {u}")
    if do_prune and not dry:
        keep = {
            f"{soft_assets.url_hash(u)}{soft_assets.ext_of(u)}" for u in urls
        }
        removed = prune(dest_dir, keep)
        print(f"清理无引用素材 {removed} 个（现共 {len(list(dest_dir.iterdir()))} 个）")
    if dry:
        print("（dry-run，未写入）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--prune", action="store_true", help="删掉没被引用的旧素材")
    args = ap.parse_args()
    main(args.dry, args.prune)
