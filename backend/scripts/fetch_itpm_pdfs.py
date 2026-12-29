"""批量拉取 xiaomabenten/ruankao_itpm 的高项历年真题 PDF（经 Clash 代理）。

上游把 2009~2024 各期「上午 + 案例 + 论文」的完整试题与答案解析打包成扫描版 PDF，
是当前唯一能覆盖 2016~2023 全部期次的免费来源（信管网付费墙、awesome 只收了 2021+ 的一部分）。
PDF 是纯扫描图（无文本层），需用 scripts/ocr/pdf_ocr（macOS Vision）转文本后再入库。

产物落在项目内 data/raw/xmb_itpm/（.gitignore，按需重拉），OCR 文本落同目录 ocr/。

用法（backend 目录）：
  .venv/bin/python -I scripts/fetch_itpm_pdfs.py --list
  .venv/bin/python -I scripts/fetch_itpm_pdfs.py --only 2023下
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "data" / "raw" / "xmb_itpm"
PROXY = os.environ.get("HTTPS_PROXY") or "http://127.0.0.1:7897"
REPO = "xiaomabenten/ruankao_itpm"
BRANCH = "master"
TREE_API = f"https://api.github.com/repos/{REPO}/git/trees/{BRANCH}?recursive=1"
RAW = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/"

# 期次 → (上游目录关键词, 输出文件名)。上游把年份写成了 20022 这种两位错位目录名。
PERIODS: dict[str, tuple[str, str]] = {
    "2016上": ("20016年上半年", "2016a"),
    "2016下": ("20016年下半年", "2016b"),
    "2017上": ("20017年上半年", "2017a"),
    "2017下": ("20017年下半年", "2017b"),
    "2018上": ("20018年上半年", "2018a"),
    "2018下": ("20018年下半年", "2018b"),
    "2019上": ("20019年上半年", "2019a"),
    "2019下": ("20019年下半年", "2019b"),
    "2021下": ("20021年下半年", "2021b"),
    "2022上": ("20022年上半年", "2022a"),
    "2022下": ("20022年下半年", "2022b"),
    "2023上": ("2023年上半年/23.05高项上午", "2023a"),
    "2023下1": ("23年11月回忆版/2023年5月+11月选择题真题/2023年下半年考试试题（第1批）", "2023d1"),
    "2023下2": ("23年11月回忆版/2023年5月+11月选择题真题/2023年下半年考试试题（第2批）", "2023d2"),
    "2023下3": ("23年11月回忆版/2023年5月+11月选择题真题/2023年下半年考试试题（第3批）", "2023d3"),
    "2023下4": ("23年11月回忆版/2023年5月+11月选择题真题/2023年下半年考试试题（第4批）", "2023d4"),
}


def fetch(url: str, timeout: int = 60) -> bytes:
    """下载 GitHub 内容：先走 Clash 代理，代理不通再直连。

    代理偶发 SSL 断流（curl exit 35），直连时 GitHub API/raw 也能通，
    所以两条路都试一遍，谁先成功用谁。
    """
    cmd = ["curl", "-sL", "--max-time", str(timeout),
           "-H", "User-Agent: kaoyan-copilot", url]
    last = ""
    for use_proxy in (True, False):
        env = dict(os.environ)
        if use_proxy:
            env["https_proxy"] = PROXY
            env["http_proxy"] = PROXY
        else:
            env.pop("https_proxy", None)
            env.pop("http_proxy", None)
        out = subprocess.run(cmd, capture_output=True, env=env, check=False)
        if out.returncode == 0 and out.stdout:
            return out.stdout
        last = out.stderr.decode("utf-8", "ignore")[:120] or f"curl exit {out.returncode}"
    raise RuntimeError(last)


def tree() -> list[str]:
    """上游 tree 拉一次缓存到项目内（代理偶发 SSL 断流，重试要有落点）。"""
    cache = DEST / "tree.json"
    if cache.exists() and cache.stat().st_mtime > time.time() - 86400:
        data = json.loads(cache.read_text(encoding="utf-8"))
    else:
        data = json.loads(fetch(TREE_API, timeout=180).decode("utf-8"))
        DEST.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return [t["path"] for t in data.get("tree", []) if t.get("type") == "blob"]


def pick(paths: list[str], folder: str) -> str | None:
    """在该目录里挑 PDF：三科齐全的整卷 > 单科；带「有答案版」优于「无答案版」。"""
    cands = [p for p in paths if p.endswith(".pdf") and folder in p]
    if not cands:
        return None
    cands.sort(key=lambda p: (
        0 if "（上午、案例和论文写作）" in p else 1,
        0 if "有答案版" in p else 1,
        len(p),
    ))
    return cands[0]


def download(rel: str, out: Path) -> bool:
    if out.exists() and out.stat().st_size > 200_000:
        print(f"  已有 {out.name}（{out.stat().st_size // 1024} KB）")
        return True
    enc = urllib.parse.quote(rel)
    try:
        blob = fetch(RAW + enc, timeout=600)
    except Exception as e:  # noqa: BLE001
        print(f"  下载失败 {rel}: {e}")
        return False
    if len(blob) < 200_000:
        print(f"  内容异常（{len(blob)} 字节）{rel}")
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(blob)
    print(f"  已下载 {out.name}（{len(blob) // 1024} KB）")
    return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="只打印可下载清单")
    ap.add_argument("--only", help="只处理某个期次标签")
    args = ap.parse_args()

    print(f"拉取上游 tree（{REPO}@{BRANCH}）…")
    paths = tree()
    print(f"  {len(paths)} 个文件")
    labels = list(PERIODS) if not args.only else [args.only]
    for label in labels:
        folder, stem = PERIODS[label]
        rel = pick(paths, folder)
        if not rel:
            print(f"[{label}] 上游未收录")
            continue
        print(f"[{label}] {rel}")
        if args.list:
            continue
        download(rel, DEST / f"{stem}.pdf")


if __name__ == "__main__":
    main()
