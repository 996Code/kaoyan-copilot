"""导出高项客观卷的补充题源 → backend/scripts/fixtures/itpm_extra.json。

`import_gaoxiang.py` 会把 fixtures/itpm_extra.json 里的题合并进对应期次的
「综合知识」卷（按题号填补缺口）。这个文件是**随 git 走**的，所以服务器部署时
不需要 data/raw 里的原始仓库也能补齐真题。

本脚本从本地数据源重新生成它：
  * data/raw/cnitpm/*.docx（信管网）——`import_cnitpm_docx.py` 的解析器
  * data/raw/cnitpm_emacle/*.docx（希赛网）——`import_emacle_docx.py` 的解析器
  * data/raw/xmb_itpm/ocr/*.json（扫描件 OCR 复原）——`parse_itpm_ocr.py` 的产物
  * data/raw/awesome-ruankao/真题/**/*.md（md 真题）——`import_awesome_md.py` 的解析器

去重口径与 `fix_gaoxiang_objective_papers.py` 一致：题干指纹（归一化后比对）。
只有「四选项齐全 + 有答案」的题才导出。

用法（backend 目录）：
  .venv/bin/python -I scripts/export_gaoxiang_extra_fixture.py [--dry]
"""

from __future__ import annotations

import argparse
import difflib
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = Path(__file__).resolve().parent / "fixtures" / "itpm_extra.json"
PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def _load(name: str):
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fingerprint(text: str) -> str:
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return PUNCT.sub("", t).lower()


def _clean_opts(opts: dict) -> dict[str, str]:
    return {k: (v or "").strip() for k, v in opts.items() if (v or "").strip()}


def _same_options(a: dict, b: dict) -> bool:
    """两组选项是不是同一组（按文本相似度一一对应）。

    合题的两个小问共用题干但**选项不同** → 只有选项能对上才算重复题。
    """
    if not a or not b or len(a) != len(b):
        return False
    fa = {k: fingerprint(v) for k, v in a.items()}
    fb = {k: fingerprint(v) for k, v in b.items()}
    used: set[str] = set()
    for ta in fa.values():
        best, best_r = None, 0.0
        for kb, tb in fb.items():
            if kb in used or not ta or not tb:
                continue
            r = difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio()
            ca, cb = set(ta), set(tb)
            if ca and cb and len(ca & cb) / len(ca) >= 0.85:
                r = max(r, 0.92)
            if r > best_r:
                best, best_r = kb, r
        if best is None or best_r < 0.75:
            return False
        used.add(best)
    return True


def collect_cnitpm() -> dict[str, list[dict]]:
    """信管网 docx → {期次: [题]}。"""
    mod = _load("import_cnitpm_docx")
    from docx import Document  # noqa: E402

    out: dict[str, list[dict]] = {}
    for path in sorted((RAW / "cnitpm").glob("*.docx")):
        term = {"2018a": "2018年上半年", "2018b": "2018年下半年",
                "2019a": "2019年上半年"}.get(path.stem)
        if not term:
            continue
        paras = [p.text.strip() for p in Document(str(path)).paragraphs if p.text.strip()]
        key = mod._tail_answer_key(paras)
        for q in mod.parse_docx(path):
            opts = _clean_opts(q["options"])
            ans = q.get("answer") or key.get(q["no"])
            if len(opts) != 4 or not ans:
                continue
            out.setdefault(term, []).append({
                "no": q["no"], "stem": q["stem"].strip(),
                "options": opts, "answer": ans,
                "analysis": (q.get("analysis") or "").strip()[:1500] or None,
            })
    return out


def collect_emacle() -> dict[str, list[dict]]:
    """希赛网 docx（2020 上午）→ {期次: [题]}。"""
    mod = _load("import_emacle_docx")
    out: dict[str, list[dict]] = {}
    for path in sorted((RAW / "cnitpm_emacle").glob("*.docx")):
        questions, key = mod.parse_docx(path)
        for q in questions:
            opts = _clean_opts(q["options"])
            ans = q.get("answer") or key.get(q["no"])
            if len(opts) != 4 or not ans:
                continue
            out.setdefault("2020年下半年", []).append({
                "no": q["no"], "stem": q["stem"].strip(),
                "options": opts, "answer": ans,
                "analysis": (q.get("analysis") or "").strip()[:1500] or None,
            })
    return out


def collect_ocr() -> dict[str, list[dict]]:
    """扫描件 OCR 复原 → {期次: [题]}。"""
    mod = _load("parse_itpm_ocr")
    terms = {
        "2016a": "2016年上半年", "2016b": "2016年下半年",
        "2017a": "2017年上半年", "2017b": "2017年下半年",
        "2018a": "2018年上半年", "2018b": "2018年下半年",
        "2019a": "2019年上半年", "2019b": "2019年下半年",
        "2021a": "2021年上半年", "2021b": "2021年下半年",
        "2022a": "2022年上半年", "2022b": "2022年下半年",
        "2023a": "2023年上半年",
        "2023d1": "2023年下半年 第1批次", "2023d2": "2023年下半年 第2批次",
        "2023d3": "2023年下半年 第3批次", "2023d4": "2023年下半年 第4批次",
    }
    out: dict[str, list[dict]] = {}
    for stem_name, term in terms.items():
        f = RAW / "xmb_itpm" / f"{stem_name}.json"
        if not f.exists():
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        for no_s, item in data.items():
            opts = _clean_opts(item.get("options") or {})
            ans = item.get("answer")
            if len(opts) != 4 or not ans:
                continue
            out.setdefault(term, []).append({
                "no": int(no_s), "stem": item["stem"],
                "options": opts, "answer": ans,
                "analysis": (item.get("analysis") or "").strip()[:1500] or None,
            })
    return out


def collect_awesome_md() -> dict[str, list[dict]]:
    """awesome-ruankao 的 md 真题 → {期次: [题]}。"""
    mod = _load("import_awesome_md")
    base = RAW / "awesome-ruankao" / "真题" / "信息系统项目管理师"
    out: dict[str, list[dict]] = {}
    if not base.exists():
        return out
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        for sub in ("", "第一批次", "第二批次"):
            f = (d / sub / "综合知识.md") if sub else (d / "综合知识.md")
            if not f.exists():
                continue
            term = f"{d.name}{(' ' + sub) if sub else ''}"
            for q in mod.parse_md(f):
                opts = _clean_opts(q["options"])
                if len(opts) != 4 or not q.get("answer"):
                    continue
                out.setdefault(term, []).append({
                    "no": q["no"], "stem": q["stem"],
                    "options": opts, "answer": q["answer"],
                    "analysis": q.get("analysis"),
                })
    return out


def main(dry: bool) -> None:
    merged: dict[str, list[dict]] = {}
    for name, fn in (("cnitpm", collect_cnitpm), ("emacle", collect_emacle),
                     ("ocr", collect_ocr), ("awesome", collect_awesome_md)):
        got = fn()
        for term, items in got.items():
            merged.setdefault(term, []).extend(items)
        print(f"  {name}: {sum(len(v) for v in got.values())} 道")

    # 去重（题干指纹 **+ 选项组**）
    #
    # **只看题干指纹会误杀合题**：一道大题的两个小问共用同一段公共题干
    # （`36~37、`），指纹完全一样但**选项各自不同** → 只留第一个 → 另一个小问
    # 直接丢了（实测 2016 上半年第 2~3 / 36~37 / 61~62 三组合题各丢一半，
    # 2017 下半年第 37~38 / 51~52 / 58~60 / 61~62 / 66~67 五组合题全丢）。
    # 判据：题干指纹相同 **且** 四选项一一对应（按文本相似度映射）→ 才是重复。
    result: dict[str, list[dict]] = {}
    for term, items in merged.items():
        seen: list[dict] = []
        kept: list[dict] = []
        for q in items:
            fp = fingerprint(q["stem"])
            if not fp:
                continue
            dup = None
            for prev in seen:
                if prev["fp"] != fp:
                    continue
                if _same_options(prev["options"], q["options"]):
                    dup = prev
                    break
            if dup is not None:
                continue
            seen.append({"fp": fp, "options": q["options"]})
            kept.append(q)
        kept.sort(key=lambda x: x["no"])
        result[term] = kept
        print(f"  {term}: {len(kept)} 道（去重后）")

    payload = json.dumps(result, ensure_ascii=False, indent=1)
    if dry:
        print(f"（dry-run，未写入 {OUT}；共 {sum(len(v) for v in result.values())} 道）")
        return
    OUT.write_text(payload, encoding="utf-8")
    print(f"已写入 {OUT}（{OUT.stat().st_size // 1024} KB，"
          f"{sum(len(v) for v in result.values())} 道）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
