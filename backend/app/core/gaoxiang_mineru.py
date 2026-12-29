"""MinerU 解析的真题 markdown → 结构化选择题。

背景（2026-12-21）
------------------
`data/raw/mineru/<卷名>/full.md` 是 MinerU 云端 OCR 对扫描版真题 PDF 的还原，
**比 `xmb_itpm/*.json`（OCR 复原）完整得多**：

  * 选项不粘连（OCR 会把 `C.` 读成 `¢.`，把整段选项读成一行）；
  * 答案标记完整（`【答案】D`）；
  * 表格保留成 HTML `<table>`，题干里的表格不会丢。

2016 上/下半年、2017 上/下半年、2023 下半年第 1 批次这批扫描件里，
有若干题在 OCR 源里因为「选项粘连 / A 选项为空 / 答案字母被读错」被整题丢弃
（2016a #46 #48 #51、2016b #11 #27 #49 #66 #67 #70、2023d1 #11 …），
而 MinerU 的 md 里这些题是完整的 → 用它把缺号补回来。

**本模块只做「md → 结构化题」的解析**，不碰题号对齐、不碰落库 ——
题号对齐由 `scripts/rebuild_gaoxiang_objective_papers.py` 的指纹聚类负责。

用法：
    from app.core.gaoxiang_mineru import parse_mineru_md, MINERU_TERM2PAPER
    qs = parse_mineru_md(Path("data/raw/mineru/2016a/full.md").read_text("utf-8"))
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

# mineru 目录名 → 期次（与 `TERM2PAPER` 的口径一致）
MINERU_TERM2PAPER = {
    "2016a": "2016年上半年",
    "2016b": "2016年下半年",
    "2017a": "2017年上半年",
    "2017b": "2017年下半年",
    "2018a": "2018年上半年",
    "2018b": "2018年下半年",
    "2019a": "2019年上半年",
    "2019b": "2019年下半年",
    "2021b": "2021年下半年",
    "2022a": "2022年上半年",
    "2022b_am": "2022年下半年",
    "2023a": "2023年上半年",
    "2023d1": "2023年下半年 第1批次",
    "2023d2": "2023年下半年 第2批次",
    "2023d3": "2023年下半年 第3批次",
    "2023d4": "2023年下半年 第4批次",
}

# ---------------------------------------------------------------- 边界

# 客观题段结束锚点（案例分析 / 论文）
#
# **注意**：`第一场考试科目` 是客观题段的**开头**标题（2016/2017 那批），
# 不能当结束锚点 —— 否则整段客观题被切掉。
_END_MARK = re.compile(
    r"^#{1,6}\s*案例分析"
    r"|^#{1,6}\s*试题一\s*[（(]\s*\d{1,3}\s*分"
    r"|^#{1,6}\s*试题一论"
    r"|^#{1,6}\s*试题一、论"
    r"|^#{1,6}\s*论文写作"
    r"|^#{1,6}\s*案例分析感受"
    r"|^#{1,6}\s*\d{4}\s*年.*下午"
    r"|^#{1,6}\s*\d{4}\s*年.*案例分析",
    re.M,
)

# ---------------------------------------------------------------- 题号行

# `## 试题11-【2023年下半年-第11题】`（2023 下半年各批次）—— 强特征
_Q_HEADER_CN = re.compile(r"^#{1,6}\s*试题\s*(\d{1,3})\s*[-－—]\s*【.*?第\s*(\d{1,3})\s*题】")
# `## 第 71 题` / `第3题`（2022 下半年、2023 上半年）—— 强特征
_Q_HEADER_N = re.compile(r"^#{0,6}\s*第\s*(\d{1,3})\s*题\s*[、.．]?\s*(.*)$")
# `13- 14. 过程质量…` / `66~67、…`（合题）—— 强特征
_Q_RANGE = re.compile(r"^(\d{1,3})\s*[-~～]\s*(\d{1,3})\s*[.．、]\s*(.*)$")
# `46、题干` / `8、以下关于…` —— **弱特征**（解析正文里也有「1. 需求分析：…」）
_Q_PLAIN = re.compile(r"^(\d{1,3})\s*[、.．]\s*(.*)$")

# ---------------------------------------------------------------- 选项

# 行首单选项：`A. 互联网+` / `A、感知层` / `A ) xxx` / `A 科技中国`
_OPT_HEAD = re.compile(r"^\s*([A-Da-d])\s*(?:[.．、,，\-－)）]|\s)\s*(\S.*)$")
# 行首带小问号前缀：`（46） A. ①②③⑦`
_OPT_HEAD_SUB = re.compile(r"^\s*[（(]\s*\d{1,3}\s*[)）]\s*([A-Da-d])\s*[.．、]?\s*(\S.*)$")
# 行内多个选项：`A.xxx B.yyy C.zzz`
_OPT_INLINE = re.compile(r"(?<![A-Za-z])([A-D])\s*[.．、]\s*")
# 行内多个选项、点号被吞：`A 科技中国 B 数字中国`
_OPT_INLINE_SP = re.compile(r"(?<![A-Za-z])([A-D])\s+(?=\S)")
# 选项标记是乱码的形近字（OCR 把 C 读成 ¢）
_GARBLED_C = re.compile(r"(?:^|(?<=\s))¢\s*[.．、]?\s*(?=\S)")
# 「往后看几行有没有成组的 A/B/C/D」—— 用来区分「真题号行」与「解析条目行」
_OPT_ANY = re.compile(r"(?<![A-Za-z])([A-D])\s*[.．、]")

# ---------------------------------------------------------------- 答案 / 解析

_ANS_BRACKET = re.compile(r"【[^】]{0,10}[答谷案][^】]{0,8}】\s*([A-D]{1,4})")
_ANS_INLINE = re.compile(r"(?:^|\s)(?:参考)?[答谷案][^：:\s]{0,2}\s*[:：]\s*([A-D]{1,4})(?![A-Za-z])")
_ANS_HEAD = re.compile(r"^\s*(?:参考)?[答谷案][^：:\s]{0,2}\s*[:：]\s*([A-D]{1,4})\s*$")

# 明显的噪声行（广告 / 页眉）
_NOISE = re.compile(
    r"^(软考达人|ruankaodaren|ruankaokao|PC版|手机端题库|微信扫一扫|CSDN|获取免费资料|"
    r"6W\+免费题库|免费备考资料|软考资料免费获取|【软考达人】)",
    re.I,
)

# 解析正文里的「点评」块 —— 老师的口播，不是解析
_TEACHER = re.compile(r"^#{0,6}\s*【\s*(?:江山\s*老师)?\s*点评[^】]*】")


def _clean_line(text: str) -> str:
    """去 markdown 噪声：粗体标记、图片引用、转义符。"""
    t = text or ""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = t.replace("**", "").replace("__", "")
    t = t.replace("\\_", "_")
    # mineru 会把 `2~3、` 写成 `2\~3、`
    t = t.replace("\\~", "~").replace("\\-", "-")
    return t.strip()


def _norm(text: str) -> str:
    """选项归一化（NFKC + 去空白）。"""
    t = unicodedata.normalize("NFKC", text or "")
    t = re.sub(r"[\s　]+", "", t)
    return t.strip("。．.、,，;；:：")


def _split_inline_options(text: str) -> tuple[str, list[tuple[str, str]]]:
    """把一行里的多个选项切出来。返回 (行首残留, [(key, text)])。"""
    marks = list(_OPT_INLINE.finditer(text))
    if len(marks) >= 2:
        keys = [m.group(1) for m in marks]
        if keys == sorted(keys) and len(set(keys)) == len(keys):
            head = text[: marks[0].start()].strip()
            out = []
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                out.append((m.group(1), text[m.end(): end].strip()))
            return head, out
    # 点号被吞掉的形态：`A 科技中国 B 数字中国 C. 制造强国`
    sp = list(_OPT_INLINE_SP.finditer(text))
    if len(sp) >= 2:
        keys = [m.group(1) for m in sp]
        if keys == sorted(keys) and len(set(keys)) == len(keys):
            head = text[: sp[0].start()].strip()
            out = []
            for i, m in enumerate(sp):
                end = sp[i + 1].start() if i + 1 < len(sp) else len(text)
                out.append((m.group(1), text[m.end(): end].strip()))
            return head, out
    return text.strip(), []


def _merge_options(opts: dict[str, str], key: str, text: str) -> None:
    """同一个选项被拆成多行 → 拼起来。"""
    text = (text or "").strip()
    if not text:
        return
    if key in opts and opts[key]:
        opts[key] = (opts[key] + " " + text).strip()
    else:
        opts[key] = text


def _looks_like_question(lines: list[str], idx: int, window: int = 60) -> bool:
    """往后看几行有没有成组的 A/B/C/D 选项 —— 有才是真题号（不是解析条目）。"""
    keys: set[str] = set()
    for j in range(idx, min(idx + window, len(lines))):
        for m in _OPT_ANY.finditer(lines[j]):
            keys.add(m.group(1))
        if len(keys) >= 3:
            return True
    return False


def _new_block(nos: list[int], stem: str) -> dict:
    return {
        "nos": nos,
        "stem": stem,
        "opts": [{} for _ in nos],
        "answers": [],
        "analysis": "",
        "stage": "stem",
        "sub": 0,          # 当前小问下标（合题用）
    }


def parse_mineru_md(text: str) -> list[dict]:
    """mineru full.md → [{no, stem, options, answer, analysis}]。

    只保留「四选项齐全 + 答案合法」的题；合题（`13- 14.`）会拆成多道，
    每道带自己的四个选项与一个答案字母。
    """
    md = text or ""
    m = _END_MARK.search(md)
    if m:
        md = md[: m.start()]

    lines = [_clean_line(l) for l in md.split("\n")]
    lines = [_GARBLED_C.sub("C. ", l) for l in lines]

    blocks: list[dict] = []
    cur: dict | None = None

    def flush() -> None:
        nonlocal cur
        if cur is not None:
            blocks.append(cur)
        cur = None

    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        if _NOISE.match(line):
            continue

        # ---- 题号行 ----
        # 强特征（合题头 / 「第N题」头 / 「试题N-【…】」头）无条件认。
        hm = _Q_HEADER_CN.match(line)
        if hm:
            flush()
            cur = _new_block([int(hm.group(2)) or int(hm.group(1))], "")
            continue
        hm = _Q_HEADER_N.match(line)
        if hm and int(hm.group(1)) <= 100:
            flush()
            cur = _new_block([int(hm.group(1))], hm.group(2).strip())
            continue
        hm = _Q_RANGE.match(line)
        if hm:
            a, b = int(hm.group(1)), int(hm.group(2))
            if a <= b <= a + 4 and b <= 100:
                flush()
                cur = _new_block(list(range(a, b + 1)), hm.group(3).strip())
                continue
        # 弱特征（`46、…`）—— 只有在「后面几行有成组选项」时才认，
        # 否则解析正文里的「1. 需求分析：…」会被当成新题。
        hm = _Q_PLAIN.match(line)
        if hm and 1 <= int(hm.group(1)) <= 100:
            if cur is None or cur["stage"] != "analysis" or _looks_like_question(lines, i):
                flush()
                cur = _new_block([int(hm.group(1))], hm.group(2).strip())
                continue

        if cur is None:
            continue

        # ---- 答案 ----
        am = _ANS_BRACKET.search(line)
        if am is None:
            am = _ANS_INLINE.search(line)
        if am is None:
            am = _ANS_HEAD.match(line)
        if am and cur["stage"] != "analysis":
            cur["answers"].append(am.group(1).strip().upper())
            rest = line[am.end():].strip("：:。.；; ")
            if rest and not cur["analysis"]:
                cur["analysis"] = rest
            cur["stage"] = "analysis"
            continue

        # ---- 解析 ----
        if cur["stage"] == "analysis":
            if _TEACHER.match(line):
                continue
            cur["analysis"] = (cur["analysis"] + "\n" + line).strip()
            continue

        # ---- 选项 ----
        # **合题**（`13- 14.` / `61~62、`）：每个小问各有一组 A/B/C/D。
        # 小问的选择有两种标记方式：
        #   ① 行首带小问号：`（61） A. 因果图 …` → 按小问号选槽；
        #   ② 没有标记（2017a 的 13-14：两组选项连着写）→ **上一槽满了就换下一槽**。
        om = _OPT_HEAD_SUB.match(line)
        sub_idx = None
        if om:
            sub_no = int(re.match(r"[（(]\s*(\d{1,3})", line).group(1))
            if sub_no in cur["nos"]:
                sub_idx = cur["nos"].index(sub_no)
        if om is None:
            om = _OPT_HEAD.match(line)
        if om:
            key = om.group(1).upper()
            body = om.group(2).strip()
            head, opts = _split_inline_options(body)
            idx = cur["sub"] if sub_idx is None else sub_idx
            idx = min(idx, len(cur["opts"]) - 1)
            # 当前槽已经集齐 A/B/C/D，且本题还有下一个槽 → 切到下一槽
            if (sub_idx is None and len(cur["opts"]) > 1
                    and len(cur["opts"][idx]) >= 4):
                idx = min(idx + 1, len(cur["opts"]) - 1)
            target = cur["opts"][idx]
            cur["sub"] = idx
            if head:
                # 行首残留：A 选项的内容（`（2）A. 概要设计 B. …`）
                _merge_options(target, key, head)
            if opts:
                for k, v in opts:
                    _merge_options(target, k, v)
            else:
                _merge_options(target, key, body)
            cur["stage"] = "opts"
            continue

        # ---- 普通文本 → 题干 ----
        if cur["stage"] == "stem":
            cur["stem"] = (cur["stem"] + "\n" + line).strip() if cur["stem"] else line

    flush()

    out: list[dict] = []
    for b in blocks:
        stem = re.sub(r"\s*\n\s*", " ", b["stem"]).strip()
        answers = b["answers"]
        for i, no in enumerate(b["nos"]):
            opts = {k: _norm(v) for k, v in (b["opts"][i] if i < len(b["opts"]) else {}).items()}
            opts = {k: v for k, v in opts.items() if v}
            if len(opts) != 4:
                continue
            if not answers:
                continue
            if len(b["nos"]) > 1:
                # 合题：答案串按小问顺序分配
                if len(answers) == len(b["nos"]):
                    ans = answers[i]
                elif len(answers) == 1 and len(answers[0]) >= len(b["nos"]):
                    ans = answers[0][i]
                else:
                    ans = ""
            else:
                ans = answers[0][:1]
            if ans not in ("A", "B", "C", "D"):
                continue
            out.append({
                "no": no,
                "stem": stem,
                "options": opts,
                "answer": ans,
                "analysis": (b["analysis"] or "").strip(),
            })
    return out


def load_mineru_dir(md_path) -> list[dict]:
    """读一个 mineru 目录的 full.md → 结构化题。"""
    p = Path(md_path)
    if not p.exists():
        return []
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return []
    return parse_mineru_md(text)
