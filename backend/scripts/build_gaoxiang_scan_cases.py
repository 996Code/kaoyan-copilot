"""扫描件里的高项案例 → fixture（`itpm_scan_cases.json`）。

背景（2026-12-18）
------------------
高项案例分析有 5 期（2017 上/下、2018 上、2019 上、2020 下）在 md 题库
（awesome-ruankao）里**缺失**，2018 下/2019 下虽然有，但背景被截断、题面分值全空。

这些期次的真题来自扫描版 PDF，三种来源：

  ① **MinerU markdown**：`data/raw/mineru/<期次>/full.md`
     —— 云端 vlm 解析，表格还原成 HTML、答案与题面分得很清（质量最好）；
     用 `scripts/mineru_ocr.py` 生成（Key 走环境变量，不入库）。
  ② **信管网 PDF 的文本层**：`data/raw/xmb_itpm/ocr/<期次>_case_cnitpm.txt`
     —— 带**官方标准答案**（信管网题库口径），最权威。
  ③ **本地 Vision OCR**：`data/raw/xmb_itpm/ocr/<期次>_case.txt`
     —— 错字最多，只当兜底。

本脚本把三种来源解析成统一的「大题（背景 + 小问 + 参考答案）」结构，
按期次去重合并（同期次多来源 → 取信息更全的：题面分值、背景长度、答案长度
三项综合评分），输出随 git 走的 fixture：

    backend/scripts/fixtures/itpm_scan_cases.json
      {"schema":1,"subject":"信息系统项目管理师","block":"案例分析",
       "terms":{"2017年上半年":[{title,background,images,sub_questions}], ...}}

用法（backend 目录）：
  .venv/bin/python -I scripts/build_gaoxiang_scan_cases.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import scan_assets  # noqa: E402
from app.core.case_answer import clean_reference_answer  # noqa: E402
from app.core.case_scan import parse_case_block, split_cases, strip_noise  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
MINERU_DIR = _ROOT / "data" / "raw" / "mineru"
OCR_DIR = _ROOT / "data" / "raw" / "xmb_itpm" / "ocr"
OUT = Path(__file__).resolve().parent / "fixtures" / "itpm_scan_cases.json"

# 扫描件目录名 → 期次
#
# ① **整卷 PDF**（`2016a` … `2023d4`）：上午选择题 + 下午案例 + 论文；
#    案例部分要靠「高项区段标题」定位，噪声大。
# ② **案例专项 PDF**（`2017a_case` … `2020b_case`）：只有下午案例，干净得多。
#    同一期次两者都有时**以专项 PDF 为准**（标题/题号更准、答案更全）。
SCAN_TERMS = {
    "2016a": "2016年上半年",
    "2016b": "2016年下半年",
    "2017a": "2017年上半年",
    "2017b": "2017年下半年",
    "2018a": "2018年上半年",
    "2018b": "2018年下半年",
    "2019a": "2019年上半年",
    "2019b": "2019年下半年",
    "2020b": "2020年下半年",
    "2021b": "2021年下半年",
    "2022a": "2022年上半年",
    "2022b": "2022年下半年",
    "2023a": "2023年上半年",
    "2023d1": "2023年下半年 第1批次",
    "2023d2": "2023年下半年 第2批次",
    "2023d3": "2023年下半年 第3批次",
    "2023d4": "2023年下半年 第4批次",
}
# 案例专项扫描件（优先）
SCAN_CASE_TERMS = {
    "2017a_case": "2017年上半年",
    "2017b_case": "2017年下半年",
    "2018a_case": "2018年上半年",
    "2018b_case": "2018年下半年",
    "2019a_case": "2019年上半年",
    "2019b_case": "2019年下半年",
    "2020b_case": "2020年下半年",
}
# 信管网文本层文件 → 期次（**官方标准答案**，最权威）
CNITPM_TERMS = {
    "2017a_case_cnitpm": "2017年上半年",
    "2018a_case_cnitpm": "2018年上半年",
    "2018b_case_cnitpm": "2018年下半年",
    "2020b_case_cnitpm": "2020年下半年",
}

# 「试题一」的中文序号
_CN_NUM = {
    "一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
    "六": "6", "七": "7", "八": "8", "九": "9", "十": "10",
}


def _title_index(title: str) -> int | None:
    m = re.search(r"([一二三四五六七八九十\d]{1,3})", title or "")
    if not m:
        return None
    raw = m.group(1)
    if raw.isdigit():
        return int(raw)
    return int(_CN_NUM[raw]) if raw in _CN_NUM else None


def _quality(case: dict) -> tuple:
    """合并时的取舍依据：分值完整度 > 答案长度 > 背景长度。

    分值最关键 —— 题面分值缺了，卷面就分不对（md 题库的 2018 下/2019 下
    就是「有答案但全部分值为空」）。

    **来源权威度**排在最前：信管网（官方标准答案）> 老师扫描件。
    老师扫描件的答案里混着口播讲解（老师版扫描件独有），信管网那份是
    干净的官方答案 —— 同一个大题两份都有时取信网网的。
    """
    subs = case.get("sub_questions") or []
    scored = sum(1 for s in subs if s.get("score") is not None)
    ans_len = sum(len(s.get("answer") or "") for s in subs)
    official = 1 if any(
        str(src).startswith("scan:cnitpm") for src in (case.get("sources") or [])
    ) else 0
    return (
        official,
        1 if scored == len(subs) and subs else 0,
        scored,
        ans_len,
        len(case.get("background") or ""),
    )


def _merge_case(a: dict, b: dict) -> dict:
    """两道同号大题合并。

    **主来源（_quality 更高的那份）优先**：它的题干、答案、分值都保留；
    另一份只用来**填空**（主来源没有的小问 / 空答案）。

    之前是「取更长的」—— 老师扫描件里答案块的小问（题干其实是答案）
    比信网网的题干长，一比就把**答案塞进了题干**（2020 下半年「试题二」
    的问题2 曾经显示成「快速跟进会增加风险…」）。
    """
    out = dict(a)
    if len(b.get("background") or "") > len(out.get("background") or ""):
        out["background"] = b["background"]
    if not out.get("images") and b.get("images"):
        out["images"] = b["images"]
    # 小问按标签对齐；b 里独有的标签补进来
    by_label = {s.get("label"): s for s in out.get("sub_questions") or []}
    for s in b.get("sub_questions") or []:
        label = s.get("label")
        cur = by_label.get(label)
        if cur is None:
            out.setdefault("sub_questions", []).append(dict(s))
            by_label[label] = s
            continue
        if cur.get("score") is None and s.get("score") is not None:
            cur["score"] = s["score"]
        if not (cur.get("text") or "").strip():
            cur["text"] = s.get("text") or ""
        if not (cur.get("answer") or "").strip():
            cur["answer"] = s.get("answer") or ""
    return out


# 「试题一 (25分)」/「试题一」—— 背景正文里的**大题标题**，卷面已单独展示
_CASE_TITLE_LINE_RE = re.compile(
    r"^试题\s*[一二三四五六七八九十\d]{1,3}\s*(?:[（(][^）)]*[）)])?\s*", re.M
)


def _from_block(scan_id: str, term: str, title: str, block: str) -> dict | None:
    background, subs = parse_case_block(block)
    if not subs:
        return None
    # 图片：**只取背景里的**配图（网络图/正态分布图/数据表截图）。
    #
    # 小问正文里的图是**答案解析的示意图**（老师手绘的时标网络图等），
    # 放在题干里等于给答案；答案里的图才该跟着答案走。
    images = scan_assets.image_names(background)
    # 推广二维码（首页那两张）不是题目内容
    promo = scan_assets.promo_image_names(scan_id)
    images = [n for n in images if n not in promo]
    # 存**前端可用的绝对路径**（/paper-assets/mineru/<scan_id>/<hash>.jpg），
    # 入库脚本直接贴进材料，不再自己拼路径（之前拼成 ruankao/*.jpg.png → 必 404）
    images = [scan_assets.public_src(scan_id, n) for n in images]
    # 背景里的**大题标题**（「试题二 (25分)」）由卷面单独展示，去掉免得重复
    background = _CASE_TITLE_LINE_RE.sub("", background).strip()
    # 改写成前端放行的绝对路径
    background = scan_assets.rewrite(background, scan_id)
    out_subs = []
    for s in subs:
        text = scan_assets.rewrite(s.text, scan_id)
        answer = scan_assets.rewrite(clean_reference_answer(s.answer), scan_id)
        out_subs.append({
            "label": s.label,
            "score": s.score,
            "text": text.strip(),
            "answer": answer.strip(),
        })
    return {
        "title": title,
        "background": background.strip(),
        "images": images,
        "sub_questions": out_subs,
        "sources": [f"scan:{scan_id}"],
    }


def _collect_mineru() -> dict[str, list[dict]]:
    """扫描件 → 各大题。

    同一期次既有「整卷 PDF」又有「案例专项 PDF」时**只用专项 PDF** ——
    整卷 PDF 里案例部分是夹在选择题与论文之间的，答案会以「白菜高项解答：」
    的形式**内嵌在题干里**（泄题），而专项 PDF 是干净的。

    注意：**不要在 split_cases 之前 strip_noise** —— 高项区段标题
    （「## 2017年上半年高项案例真题解析」）本身就是水印行，先去广告就
    找不到区段边界，中项的三道大题会混进高项卷。
    """
    out: dict[str, list[dict]] = {}
    # ① 案例专项 PDF（优先）
    for scan_id, term in SCAN_CASE_TERMS.items():
        md = MINERU_DIR / scan_id / "full.md"
        if not md.exists():
            continue
        raw = md.read_text(encoding="utf-8")
        cases: list[dict] = []
        for title, block in split_cases(raw):
            case = _from_block(scan_id, term, title, block)
            if case and len(case["sub_questions"]) >= 2:
                cases.append(case)
        if cases:
            out[term] = cases
            _copy_used_images(scan_id, raw)
    # ② 整卷 PDF（该期次没有专项 PDF 时才用）
    for scan_id, term in SCAN_TERMS.items():
        if term in out:
            continue
        md = MINERU_DIR / scan_id / "full.md"
        if not md.exists():
            continue
        raw = md.read_text(encoding="utf-8")
        cases: list[dict] = []
        for title, block in split_cases(raw):
            case = _from_block(scan_id, term, title, block)
            if case and len(case["sub_questions"]) >= 2:
                cases.append(case)
        if cases:
            out[term] = cases
            _copy_used_images(scan_id, raw)
    return out


def _copy_used_images(scan_id: str, raw: str) -> None:
    """把这份扫描件里用到的图复制到 data/assets/mineru/<scan_id>/。

    推广二维码（第 0 页那两张）不复制 —— 它们跟题目无关。
    """
    names = [n for n in scan_assets.image_names(raw)
             if n not in scan_assets.promo_image_names(scan_id)]
    scan_assets.copy_images(scan_id, names)


def _collect_cnitpm() -> dict[str, list[dict]]:
    """信管网文本层 → 各大题（**官方标准答案**，最权威）。"""
    out: dict[str, list[dict]] = {}
    for fname, term in CNITPM_TERMS.items():
        p = OCR_DIR / f"{fname}.txt"
        if not p.exists():
            continue
        raw = p.read_text(encoding="utf-8")
        cases: list[dict] = []
        for title, block in split_cases(raw):
            case = _from_block(f"cnitpm_{fname}", term, title, block)
            if case and len(case["sub_questions"]) >= 2:
                cases.append(case)
        if cases:
            out.setdefault(term, []).extend(cases)
    return out


def merge_terms(*sources: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """同期次的多来源合并（同号大题取更全的）。"""
    merged: dict[str, dict[int, dict]] = {}
    for src in sources:
        for term, cases in src.items():
            slot = merged.setdefault(term, {})
            for c in cases:
                idx = _title_index(c.get("title") or "")
                if idx is None:
                    continue
                cur = slot.get(idx)
                if cur is None:
                    slot[idx] = c
                    continue
                # 分值完整的那份当主，另一份补空
                if _quality(c) >= _quality(cur):
                    slot[idx] = _merge_case(c, cur)
                else:
                    slot[idx] = _merge_case(cur, c)
    return {
        term: [slot[k] for k in sorted(slot)]
        for term, slot in merged.items()
        if slot
    }


def main(dry: bool) -> None:
    mineru = _collect_mineru()
    cnitpm = _collect_cnitpm()
    terms = merge_terms(mineru, cnitpm)

    for term in sorted(terms):
        cases = terms[term]
        n_sub = sum(len(c["sub_questions"]) for c in cases)
        n_ans = sum(
            1 for c in cases for s in c["sub_questions"] if (s.get("answer") or "").strip()
        )
        n_score = sum(
            1 for c in cases for s in c["sub_questions"] if s.get("score") is not None
        )
        print(f"  {term}: {len(cases)} 道大题 / {n_sub} 个小问"
              f"（有答案 {n_ans} · 有分值 {n_score}）")

    payload = {
        "schema": 1,
        "subject": "信息系统项目管理师",
        "block": "案例分析（扫描件）",
        "terms": terms,
    }
    if dry:
        print("（dry-run，未写入）")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"已写入 {OUT}（{len(terms)} 个期次）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
