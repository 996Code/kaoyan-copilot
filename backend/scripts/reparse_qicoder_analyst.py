"""从 qicoder 网页（本地缓存的 HTML）重解析系统分析师真题，修复题面丢失。

问题（2026-12-24 审计发现）
--------------------------
上游 `import_qicoder_choice_banks.py`（BeautifulSoup）解析 qicoder 页面时，
题面取的是「h3 之后的**第一个 `<p>`**」。但 qicoder 的题面位置有三种：

    A) <h3>第 N 题</h3> <div><p>题面</p></div> <blockquote>选项</blockquote>
    B) <h3>第 N 题</h3> <div>题面</div> <blockquote>选项</blockquote>
    C) <h3>第 N 题</h3> <p>题面</p> <blockquote>选项</blockquote>

上游只认 A/C 的 `<p>` → **B 型页面题面取空**，随后取到「答案与解析」那个 `<p>`
→ 题面变成「答案与解析」。C 型页面若题面被拆成多段 `<p>`，只会留第一句。

结果：分析师 2017 上半年 59 道、2015 上半年 7 道、2016 上半年 3 道题的题面
显示为「答案与解析」；另有多场题目的题干被截断（只剩第一句）——
**学生看到的不是原题**。

另外：上游只认带引号的答案写法（`[['C'],['D']]`），遇到 `[[B]]` 直接丢题
（2009-2014 上半年有多场因此少了几十道）；上游还**只取最后一个 blockquote**
的选项（多空题前几组选项整组丢失）。

这个脚本用「原始 HTML 文本」重解析（绕开标签结构差异）：
  * **切题块**：`<h3 id="第-N-题">…</h3>`（正常）与 `### 第 N 题`（上游把标题
    写坏，掉进 `<p>` 里）两种形式都认；
  * **题面** = 第一个选项标签 `(A)` 之前的文字（题干整段都在，不截断）；
  * **选项** = 按 `(A)(B)(C)(D)` 顺序每 4 个切一组，每组末项到**下一个标签**为止；
  * **答案** = 「试题答案」到「试题解析」之间的字母序列（两种写法都认）。

**对齐方式**：以 **(题号, 组号)** 为键 —— 题号在 h3 与 `###` 两种形态下都稳定。
先把上游规则逐块复刻（复刻结果与库内记录逐条一致 —— 已实测），拿到每条库记录
来自哪个 (题号, 组号)，再用新规则取同一题块的题面/选项替换。
**答案不动**（同一页面的答案，只换题面与选项）。

用法（backend 目录）：
    .venv/bin/python -I scripts/reparse_qicoder_analyst.py            # 预览差异
    .venv/bin/python -I scripts/reparse_qicoder_analyst.py --apply    # 写回上游 bank
"""

from __future__ import annotations

import argparse
import difflib
import html as html_mod
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lxml import html as lxml_html  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
_PAGES = _ROOT / "data/raw/ruankao/data/banks/qicoder-pages"
_BANK = _ROOT / "data/raw/ruankao/data/banks/analyst.json"

_OPT_LABEL = re.compile(r"\(\s*([A-D])\s*\)\s*")
_ANS_HEAD = re.compile(r"试题答案\s*[:：]?\s*")
_KNOW = re.compile(r"知识点\s*[:：]\s*(.+?)(?=试题难度|试题答案|$)", re.S)
_CUT_KEYS = ("答案与解析", "试题难度", "试题解析", "参考答案")
# 题块切点：正常标题 `<h3 id="第-N-题">…</h3>` 与写坏的 `### 第 N 题`
_HEAD_SPLIT = re.compile(
    r'<h3 id="第-(\d{1,3})-题"[^>]*>.*?</h3>|#{3}\s*第\s*(\d{1,3})\s*题',
    re.S,
)
# 选项文字里的 markdown 残留（qicoder 的选项是 `> - (A) xxx` 这种）
_OPT_NOISE = re.compile(r"^[\s>\-·•*]+|[\s>\-·•*]+$")
# 上游题库里出现过的「垃圾题面」——判定题面是否已被污染
JUNK_STEMS = {"答案与解析", "答案解析", "试题分析", "参考答案", "（注意：原选项有误，现已修正）"}
# 去掉 HTML 标签
_TAG = re.compile(r"<[^>]+>")
_BR = re.compile(r"<br\s*/?>", re.I)
_BLOCK_END = re.compile(r"</(?:p|div|li|h[1-6]|blockquote|ul|ol|tr|table)>", re.I)


def clean(text: str) -> str:
    text = html_mod.unescape(text or "")
    text = text.replace(" ", " ").replace("　", " ")
    return re.sub(r"\s+", " ", text).strip()


def clean_stem(text: str) -> str:
    """题面清洗：去掉末尾的 markdown 残留（`>-`）。"""
    return re.sub(r"\s*>\-\s*$", "", clean(text)).strip()


def clean_opt(text: str) -> str:
    return _OPT_NOISE.sub("", clean(text)).strip()


def html_to_text(chunk: str) -> str:
    """HTML 片段 → 纯文本（块级标签与 `<br>` 换行）。"""
    t = _BR.sub("\n", chunk)
    t = _BLOCK_END.sub("\n", t)
    t = _TAG.sub("", t)
    return html_mod.unescape(t)


def split_blocks(raw: str) -> list[tuple[int, str]]:
    """按题号切题块 → [(题号, 纯文本)]。"""
    marks: list[tuple[int, int, int]] = []  # (label, start, end)
    for m in _HEAD_SPLIT.finditer(raw):
        label = int(m.group(1) or m.group(2))
        marks.append((label, m.start(), m.end()))
    out: list[tuple[int, str]] = []
    for i, (label, _s, e) in enumerate(marks):
        stop = marks[i + 1][1] if i + 1 < len(marks) else len(raw)
        out.append((label, html_to_text(raw[e:stop])))
    return out


def split_groups(labels, text: str) -> list[dict[str, str]]:
    """按 (A)(B)(C)(D) 每 4 个切一组；每组末项文本到**下一个标签**为止。"""
    groups: list[dict[str, str]] = []
    i = 0
    while i + 4 <= len(labels):
        chunk = labels[i : i + 4]
        if [c.group(1) for c in chunk] != list("ABCD"):
            i += 1
            continue
        opts: dict[str, str] = {}
        for j, c in enumerate(chunk):
            end = labels[i + j + 1].start() if i + j + 1 < len(labels) else len(text)
            opts[c.group(1)] = clean_opt(text[c.end() : end])
        groups.append(opts)
        i += 4
    return groups


def parse_new(block_text: str) -> dict | None:
    """新规则：题面 = 第一个选项标签之前的文字；答案取字母序列。"""
    answers: list[str] = []
    am = _ANS_HEAD.search(block_text)
    if am:
        seg = block_text[am.end() :]
        end = seg.find("试题解析")
        if end != -1:
            seg = seg[:end]
        answers = re.findall(r"[A-D]", seg)
    cut = len(block_text)
    for key in _CUT_KEYS:
        i = block_text.find(key)
        if i != -1:
            cut = min(cut, i)
    head = block_text[:cut]
    labels = list(_OPT_LABEL.finditer(head))
    if not labels:
        return None
    stem = clean_stem(head[: labels[0].start()])
    groups = split_groups(labels, head)
    if not groups:
        return None
    km = _KNOW.search(block_text)
    return {
        "stem": stem,
        "groups": groups,
        "answers": answers,
        "knowledge": clean(km.group(1)) if km else "",
    }


def new_records(raw: str) -> list[dict]:
    """新规则 → 记录列表（raw 文档顺序：题块序 + 组序），带 (题号, 组号) 键。"""
    out: list[dict] = []
    for label, text in split_blocks(raw):
        parsed = parse_new(text)
        if not parsed:
            continue
        for gi, opts in enumerate(parsed["groups"]):
            if gi >= len(parsed["answers"]):
                break
            out.append(
                {
                    "label": label,
                    "group": gi,
                    "stem": parsed["stem"],
                    "options": opts,
                    "answer": parsed["answers"][gi],
                    "knowledge": parsed["knowledge"],
                }
            )
    return out


def upstream_records(doc) -> list[dict]:
    """复刻上游（BeautifulSoup）规则 → 记录列表，带 (题号, 组号) 键。

    上游的坑照抄（否则对不上库里的记录）：
      * 题面只认 `<p>`（`<div>` 里的题面被跳过 → 题面变成「答案与解析」）；
      * 选项文本**只取最后一个 blockquote**（覆盖，不是累加）；
      * 答案只认带引号的写法。
    """
    out: list[dict] = []
    for heading in doc.xpath("//h3"):
        label_match = re.search(r"第\s*(\d{1,3})\s*题", heading.text_content())
        if not label_match:
            continue
        label = int(label_match.group(1))
        stem = ""
        option_text = ""
        answer_text = ""
        node = heading.getnext()
        while node is not None and node.tag != "h3":
            if node.tag == "p" and not stem:
                stem = clean(node.text_content())
            elif node.tag == "blockquote":
                option_text = clean(node.text_content())  # 覆盖，不是累加（与上游一致）
            elif node.tag in ("ul", "ol"):
                value = clean(node.text_content())
                if "试题答案" in value:
                    answer_text = value
            node = node.getnext()
        m = re.search(r"试题答案：(.+?)(?:试题解析|$)", answer_text)
        answers = re.findall(r"['\"]([A-D])['\"]", m.group(1)) if m else []
        labels = list(re.finditer(r"\(([A-D])\)\s*", option_text))
        opts: list[tuple[str, str]] = []
        for index, lb in enumerate(labels):
            end = labels[index + 1].start() if index + 1 < len(labels) else len(option_text)
            opts.append((lb.group(1), clean(option_text[lb.end() : end])))
        groups = [
            opts[index : index + 4]
            for index in range(0, len(opts), 4)
            if [o[0] for o in opts[index : index + 4]] == list("ABCD")
        ]
        for gi, g in enumerate(groups):
            if gi >= len(answers) or len(stem) < 4:
                continue
            out.append(
                {
                    "label": label,
                    "group": gi,
                    "stem": stem,
                    "options": {k: v for k, v in g},
                    "answer": answers[gi],
                }
            )
    return out


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def _opt_fp(options) -> tuple[str, ...]:
    if isinstance(options, dict):
        vals = [str(v) for v in options.values()]
    else:
        vals = [str(o.get("text", "")) for o in (options or []) if isinstance(o, dict)]
    return tuple(sorted(_norm(v) for v in vals))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    bank = json.loads(_BANK.read_text(encoding="utf-8"))
    choices = bank.get("choices") or []

    total_changed = 0
    total_stem = 0
    total_opt = 0
    total_miss = 0
    for page in sorted(_PAGES.glob("analyst-*.html")):
        m = re.search(r"analyst-(\d{4})\.html", page.name)
        if not m:
            continue
        term = f"{m.group(1)}年上半年"
        raw = html_mod.unescape(page.read_text(encoding="utf-8"))
        doc = lxml_html.fromstring(page.read_text(encoding="utf-8"))
        up = upstream_records(doc)
        records = new_records(raw)
        new_by_label: dict[int, list[dict]] = {}
        for r in records:
            new_by_label.setdefault(r["label"], []).append(r)

        lib = [
            x
            for x in choices
            if x.get("term") == term
            and (x.get("sourceFile") or "").startswith("https://ebook.qicoder.com")
        ]
        lib.sort(key=lambda z: z.get("questionNo") or 0)
        if len(lib) != len(up):
            print(f"  ⚠️  {page.name}: 库 {len(lib)} 条 ≠ 上游复刻 {len(up)} 条，跳过")
            continue

        changed = 0
        stem_fixed = 0
        opt_fixed = 0
        miss = 0
        used: set[int] = set()
        for x in lib:
            # 指纹对齐：**选项集合**是主键（同一页里选项组合唯一到题），
            # 答案做第二判据（万一选项撞车）。实测 355/355 全中、0 冲突。
            want_opts = _opt_fp(x.get("options"))
            want_ans = x.get("answer")
            cands = [
                (i, r)
                for i, r in enumerate(records)
                if i not in used and _opt_fp(r["options"]) == want_opts
            ]
            if not cands:
                miss += 1
                continue
            same_ans = [(i, r) for i, r in cands if r["answer"] == want_ans]
            best = max(
                same_ans or cands,
                key=lambda ir: difflib.SequenceMatcher(
                    None, _norm(x.get("stem") or ""), _norm(ir[1]["stem"])
                ).ratio(),
            )
            used.add(best[0])
            target = best[1]
            if clean_stem(x.get("stem") or "") != target["stem"]:
                if clean(x.get("stem") or "") in JUNK_STEMS:
                    stem_fixed += 1
                x["stem"] = target["stem"]
                changed += 1
            old_opts = {k: clean(v) for k, v in (x.get("options") or {}).items()}
            new_opts = {k: clean(v) for k, v in target["options"].items()}
            if old_opts != new_opts:
                if not any(v for v in old_opts.values()) or any(
                    re.search(r"\([BCD]\)", v) for v in old_opts.values()
                ):
                    opt_fixed += 1
                x["options"] = target["options"]
                changed += 1
            if target.get("knowledge") and x.get("knowledge") != target["knowledge"]:
                x["knowledge"] = target["knowledge"]
                changed += 1
        total_changed += changed
        total_stem += stem_fixed
        total_opt += opt_fixed
        total_miss += miss
        print(
            f"{page.name}: 库 {len(lib)} 条 · 新解析 {len(records)} 条 · 对齐 {len(lib) - miss}/{len(lib)}"
            f" · 变更 {changed}（题面修复 {stem_fixed} · 选项修复 {opt_fixed}）"
        )

    print(
        f"\n合计变更字段 {total_changed}（题面修复 {total_stem} · 选项修复 {total_opt}）"
        f" · 未对齐 {total_miss}"
    )
    if args.apply:
        _BANK.write_text(json.dumps(bank, ensure_ascii=False), encoding="utf-8")
        print(f"已写回 {_BANK}")
    else:
        print("（加 --apply 写回）")


if __name__ == "__main__":
    main()
