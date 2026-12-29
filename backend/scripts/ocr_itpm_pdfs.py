"""把 xiaomabenten 的高项真题 PDF（扫描版）批量 OCR 成文本。

PDF 无文本层，必须靠 macOS Vision 识别（scripts/ocr/pdf_ocr.swift，编译好的 pdf_ocr）。
产物落 data/raw/xmb_itpm/ocr/<名>.txt（项目内，可随时重跑；不入 git）。

用法（backend 目录）：
  .venv/bin/python -I scripts/ocr_itpm_pdfs.py --list
  .venv/bin/python -I scripts/ocr_itpm_pdfs.py --only 2016a
  .venv/bin/python -I scripts/ocr_itpm_pdfs.py --all --scale 2.0
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "xmb_itpm"
OUT = SRC / "ocr"
BIN = Path(__file__).resolve().parent / "ocr" / "pdf_ocr"


def page_count(pdf: Path) -> int:
    try:
        import pypdf
        return len(pypdf.PdfReader(str(pdf)).pages)
    except Exception:  # noqa: BLE001
        return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--all", action="store_true", help="重跑全部（默认跳过已有 OCR 文本）")
    ap.add_argument("--scale", default="2.0")
    args = ap.parse_args()

    if not BIN.exists():
        print("缺少 OCR 二进制，请先编译：")
        print("  cd backend/scripts/ocr && swiftc -O pdf_ocr.swift -o pdf_ocr")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(SRC.glob("*.pdf"))
    if args.only:
        pdfs = [p for p in pdfs if p.stem == args.only]
    for pdf in pdfs:
        txt = OUT / f"{pdf.stem}.txt"
        if txt.exists() and not args.all:
            print(f"[{pdf.stem}] 已有 OCR 文本，跳过")
            continue
        n = page_count(pdf)
        if not n:
            print(f"[{pdf.stem}] 打不开 PDF，跳过")
            continue
        print(f"[{pdf.stem}] OCR {n} 页 …", flush=True)
        proc = subprocess.run(
            [str(BIN), str(pdf), "1", str(n), args.scale],
            capture_output=True, check=False,
        )
        text = proc.stdout.decode("utf-8", "ignore")
        if len(text) < 500:
            print(f"  失败：{proc.stderr.decode('utf-8', 'ignore')[:120]}")
            continue
        txt.write_text(text, encoding="utf-8")
        print(f"  → {txt.name}（{len(text)} 字符）")


if __name__ == "__main__":
    main()
