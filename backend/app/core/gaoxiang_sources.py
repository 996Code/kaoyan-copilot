"""高项题目**原始题干**的还原：把库里的题干恢复成源文件里的样子。

背景（2026-12-17）
------------------
高项客观题的题干来自 6 个互相独立的源，每个源在库里都留了「来源坐标」：

    ruankao:itpm-<原始id>      → scripts/fixtures/itpm.json 的 choices
    extra:<期次>:<题号>        → scripts/fixtures/itpm_extra.json
    ocr:<扫描件名>:<题号>      → data/raw/xmb_itpm/<名>.json
    awesome:<期次>:<题号>      → data/raw/awesome-ruankao/真题/…/综合知识.md
    cnitpm:<期次>:<题号>       → data/raw/cnitpm/<期次>.docx
    gx:<期次>:<题号>           → 重建脚本造的（题干取自上面两支 fixture）

题干被改写过（多空题归一化等）之后，**原始坐标还在** → 可以随时还原回去，
「归一化」这类加工就能做成**幂等**的流水线：还原 → 加工 → 写回。

用法：
    from app.core.gaoxiang_sources import restore_stems
    restore_stems(session)     # 就地改 session 里 Question.stem
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# backend/app/core/gaoxiang_sources.py → 仓库根 = 上溯 3 层
ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
FIXTURES = ROOT / "backend" / "scripts" / "fixtures"

PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """题干归一化指纹：去空白/标点/空位括号 → 小写（空括号换成占位符「◻」）。

    与 `scripts/rebuild_gaoxiang_objective_papers.py` 的口径一致 —— 两边必须
    一样，否则「按指纹回找原题干」会找不到。
    """
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    return PUNCT.sub("", t).lower()


def _load_script(name: str):
    """加载 backend/scripts/<name>.py（导入期脚本在包外，用文件路径加载）。"""
    path = ROOT / "backend" / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- 各源索引

def _index_itpm() -> dict[str, str]:
    """ruankao:itpm-<id> → 原始题干。"""
    f = FIXTURES / "itpm.json"
    if not f.exists():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    return {c["id"]: c.get("stem") or "" for c in data.get("choices") or []}


def _index_extra() -> dict[tuple[str, int], str]:
    """extra:<期次>:<题号> → 原始题干。"""
    f = FIXTURES / "itpm_extra.json"
    if not f.exists():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    out: dict[tuple[str, int], str] = {}
    for term, items in data.items():
        for it in items:
            if it.get("no") is not None:
                out[(term, int(it["no"]))] = it.get("stem") or ""
    return out


def _index_ocr() -> dict[tuple[str, int], str]:
    """ocr:<扫描件名>:<题号> → 原始题干。"""
    out: dict[tuple[str, int], str] = {}
    d = RAW / "xmb_itpm"
    if not d.exists():
        return out
    for f in sorted(d.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for k, v in data.items():
            if isinstance(v, dict) and v.get("stem"):
                try:
                    out[(f.stem, int(k))] = v["stem"]
                except ValueError:
                    continue
    return out


def _index_awesome() -> dict[tuple[str, int], str]:
    """awesome:<期次>:<题号> → 原始题干。"""
    out: dict[tuple[str, int], str] = {}
    base = RAW / "awesome-ruankao" / "真题" / "信息系统项目管理师"
    if not base.exists():
        return out
    try:
        mod = _load_script("import_awesome_md")
    except Exception:
        return out
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        for sub in ("", "第一批次", "第二批次"):
            f = (d / sub / "综合知识.md") if sub else (d / "综合知识.md")
            if not f.exists():
                continue
            term = f"{d.name}{(' ' + sub) if sub else ''}"
            try:
                for q in mod.parse_md(f):
                    out[(term, int(q["no"]))] = q.get("stem") or ""
            except Exception:
                continue
    return out


def _index_cnitpm() -> dict[tuple[str, int], str]:
    """cnitpm:<期次>:<题号> → 原始题干。"""
    out: dict[tuple[str, int], str] = {}
    d = RAW / "cnitpm"
    if not d.exists():
        return out
    terms = {"2018a": "2018年上半年", "2018b": "2018年下半年", "2019a": "2019年上半年"}
    try:
        mod = _load_script("import_cnitpm_docx")
    except Exception:
        return out
    for f in sorted(d.glob("*.docx")):
        term = terms.get(f.stem)
        if not term:
            continue
        try:
            for q in mod.parse_docx(str(f)):
                out[(term, int(q["no"]))] = q.get("stem") or ""
        except Exception:
            continue
    return out


# ---------------------------------------------------------------- 归一

_RE_ITPM = re.compile(r"^ruankao:itpm-(.+)$")
_RE_EXTRA = re.compile(r"^extra:(.+):(\d+)$")
_RE_OCR = re.compile(r"^ocr:([^:]+):(\d+)$")
_RE_AWESOME = re.compile(r"^awesome:(.+):(\d+)$")
_RE_CNITPM = re.compile(r"^cnitpm:(.+):(\d+)$")
_RE_GX = re.compile(r"^gx:(.+):(\d+)$")


def build_index() -> dict[str, str]:
    """把所有源的「原始题干」按 source_note 建索引。"""
    idx: dict[str, str] = {}
    for src_id, stem in _index_itpm().items():
        idx[f"ruankao:itpm-{src_id}"] = stem
    for (term, no), stem in _index_extra().items():
        idx[f"extra:{term}:{no}"] = stem
    for (name, no), stem in _index_ocr().items():
        idx[f"ocr:{name}:{no}"] = stem
    for (term, no), stem in _index_awesome().items():
        idx[f"awesome:{term}:{no}"] = stem
    for (term, no), stem in _index_cnitpm().items():
        idx[f"cnitpm:{term}:{no}"] = stem
    return idx


def _pool_by_fp(itpm: dict[str, str], extra: dict[tuple[str, int], str]) -> dict[str, str]:
    """itpm + extra 里所有题干的指纹 → 题干（给 gx: 开头的题用）。"""
    pool: dict[str, str] = {}
    for stem in itpm.values():
        pool.setdefault(fingerprint(stem), stem)
    for stem in extra.values():
        pool.setdefault(fingerprint(stem), stem)
    return pool


def restore_stems(session, questions) -> int:
    """把 questions（Question 列表）的题干还原成源文件里的原样。返回还原条数。"""
    idx = build_index()
    itpm = _index_itpm()
    extra = _index_extra()
    pool = _pool_by_fp(itpm, extra)

    n = 0
    for q in questions:
        sn = q.source_note or ""
        orig: str | None = None
        if sn.startswith("ruankao:itpm-"):
            orig = idx.get(sn)
        elif _RE_EXTRA.match(sn):
            orig = idx.get(sn)
        elif _RE_OCR.match(sn):
            orig = idx.get(sn)
        elif _RE_AWESOME.match(sn):
            orig = idx.get(sn)
        elif _RE_CNITPM.match(sn):
            orig = idx.get(sn)
        elif _RE_GX.match(sn):
            # 重建脚本造的题：题干取自 fixture → 按指纹回找
            m = _RE_GX.match(sn)
            term, no = m.group(1), int(m.group(2))
            cand = pool.get(fingerprint(q.stem or ""))
            if cand:
                orig = cand
        if orig and orig != q.stem:
            q.stem = orig
            n += 1
    return n
