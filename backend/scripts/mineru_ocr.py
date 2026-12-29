"""MinerU 云端 OCR：把扫描版 PDF 解析成 markdown（比本地 Vision OCR 准得多）。

背景（2026-12-18）
------------------
高项真题的扫描版 PDF 用本地 macOS Vision OCR 会错字连篇（「问题」→「同题」、
「答案」→「答茶」、表格串行），解析器要写一堆容错规则还容易漏内容。
MinerU 的 vlm 模型能把同一份 PDF 直接还原成结构化 markdown（表格、公式都对），
解析端几乎不用写容错。

用法（backend 目录）：
  # 密钥放环境变量 MINERU_API_KEYS（逗号分隔，轮转用），或直接读本机 md：
  MINERU_API_KEYS="sk-xxx,sk-yyy" .venv/bin/python -I scripts/mineru_ocr.py \
      data/raw/xmb_itpm/2017a.pdf data/raw/xmb_itpm/2017b.pdf

产物（落在项目目录内，不入 git —— data/raw 已被 .gitignore）：
  data/raw/mineru/<pdf名>/full.md        正文 markdown
  data/raw/mineru/<pdf名>/content_list.json  块级结构
  data/raw/mineru/<pdf名>/images/         图片

**密钥不入库**：优先读环境变量 MINERU_API_KEYS；没有时读本机
`~/Downloads/mineru_cloud_ocr_info.md`（用户本地文件，不在仓库里）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

API = "https://mineru.net/api/v4"
_ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = _ROOT / "data" / "raw" / "mineru"
KEY_FILE = Path.home() / "Downloads" / "mineru_cloud_ocr_info.md"


def load_keys() -> list[str]:
    """取 API Key：环境变量优先，其次本机 md 文件。"""
    env = os.environ.get("MINERU_API_KEYS", "").strip()
    keys = [k.strip() for k in env.split(",") if k.strip()]
    if keys:
        return keys
    if KEY_FILE.exists():
        keys = re.findall(r"sk-[A-Za-z0-9]{30,}", KEY_FILE.read_text(encoding="utf-8"))
    return keys


def _request(url: str, method: str = "GET", headers: dict | None = None,
             data: bytes | None = None, timeout: int = 60) -> dict:
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
    try:
        return json.loads(body)
    except ValueError:
        return {"raw": body[:400].decode("utf-8", "ignore")}


def apply_batch(path: Path, keys: list[str], wait: int = 900) -> dict | None:
    """申请上传地址 → 上传 PDF → 轮询 → 下载 zip 解包。返回解包目录。"""
    out_dir = OUT_ROOT / path.stem
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---- 1) 申请上传地址（401/429 就换 key） ----
    payload = json.dumps({
        "files": [{"name": path.name, "return_content_list": True}],
        "model_version": "vlm",
        "layout_config": {"enable_header_footer": True},
    }).encode()
    upload_url = None
    batch_id = None
    last_err = ""
    for key in keys:
        try:
            r = _request(f"{API}/file-urls/batch", "POST",
                         {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                         payload)
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {e}"
            continue
        if r.get("code") == 0 and r.get("data", {}).get("file_urls"):
            upload_url = r["data"]["file_urls"][0]
            batch_id = r["data"]["batch_id"]
            break
        last_err = str(r)[:200]
    if not upload_url:
        print(f"  ✗ 申请上传地址失败：{last_err}")
        return None

    # ---- 2) 上传（预签名地址：不要带 Authorization 头） ----
    # 注意：**必须清空 Content-Type** —— OSS 预签名 URL 的签名里不含
    # Content-Type，带上（哪怕是 application/pdf）会算成 SignatureDoesNotMatch。
    req = urllib.request.Request(upload_url, data=path.read_bytes(), method="PUT")
    req.add_header("Content-Type", "")
    with urllib.request.urlopen(req, timeout=300) as resp:
        resp.read()

    # ---- 3) 轮询 ----
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(5)
        r = _request(f"{API}/extract-results/batch/{batch_id}", "GET",
                     {"Authorization": f"Bearer {key}"})
        results = (r.get("data") or {}).get("extract_result") or []
        state = (results[0] or {}).get("state") if results else None
        if state == "done":
            zip_url = (results[0] or {}).get("full_zip_url")
            if not zip_url:
                print("  ✗ done 但没有 zip 地址")
                return None
            _download_zip(zip_url, out_dir)
            return out_dir
        if state == "failed":
            print(f"  ✗ 解析失败：{str(results[0])[:200]}")
            return None
        print(f"  … {state}（{int(time.time() - t0)}s）")
    print("  ✗ 超时")
    return None


def _download_zip(zip_url: str, out_dir: Path) -> None:
    """下载结果 zip 并解包。

    用 curl 子进程而不是 urllib：MinerU 的 CDN（cdn-mineru.openxlab.org.cn）
    在 Python 的 urllib 上会 SSL UNEXPECTED_EOF，curl 正常。
    """
    zip_path = out_dir / "_result.zip"
    proc = subprocess.run(
        ["curl", "-sL", "--max-time", "600", "-o", str(zip_path), zip_url],
        capture_output=True,
    )
    if proc.returncode != 0 or not zip_path.exists() or zip_path.stat().st_size < 1024:
        raise RuntimeError(f"下载 zip 失败：{proc.stderr.decode('utf-8', 'ignore')[:200]}")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(out_dir)
    zip_path.unlink(missing_ok=True)
    # 目录里通常多一层 <pdf名>/，把内容提到 out_dir 根部
    inner = [p for p in out_dir.iterdir() if p.is_dir() and p.name != "images"]
    for d in inner:
        if (d / "full.md").exists():
            for child in d.iterdir():
                target = out_dir / child.name
                if not target.exists():
                    child.rename(target)
            try:
                d.rmdir()
            except OSError:
                pass
    # 原图 PDF 与 layout.json 体积大且用不上（正文 md + images 已经够了）
    for junk in out_dir.glob("*_origin.pdf"):
        junk.unlink(missing_ok=True)
    (out_dir / "layout.json").unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdfs", nargs="+")
    args = ap.parse_args()
    keys = load_keys()
    if not keys:
        print("找不到 MinerU API Key：设 MINERU_API_KEYS 环境变量，或准备 "
              f"{KEY_FILE}")
        return
    print(f"可用 Key {len(keys)} 个")
    for p in args.pdfs:
        path = Path(p).resolve()
        print(f"→ {path.name}")
        out = apply_batch(path, keys)
        if out:
            md = out / "full.md"
            txt = md.read_text(encoding="utf-8") if md.exists() else ""
            print(f"  ✓ {out}（full.md {len(txt)} 字）")


if __name__ == "__main__":
    main()
