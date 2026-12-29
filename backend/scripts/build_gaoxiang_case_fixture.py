"""构建高项「案例分析」题库 fixture：md 原文（结构权威）+ 结构化题库（补答案/补题）。

为什么不用现成 itpm.json 里的 cases：
  上游 `build_subject_banks.mjs` 给 md 解析出的案例和结构化题库解析出的案例
  **用了同一套 id**（`itpm-case-real-<期次>-<序号>`），`dedupeCases` 按 id 去重时
  按「信息量更大」保留一份 —— 于是 md 里信息量最大的整道大题会被结构化题库里的
  一条碎片顶掉，**整道大题从库里消失**（2023 上半年「试题三」、2021 下半年
  「试题二/三」就是这样没的）。

本脚本的产出（随 git 走，服务器部署无需 data/raw）：
  backend/scripts/fixtures/itpm_cases.json
    {"<期次>": [{"title","background","sub_questions":[{"label","score","text","answer"}]}]}

算法（md 优先）：
  1. md 按「## 试题一（25分）」切大题 → 背景 + 小问（题面分值）+ 参考答案；
  2. 结构化题库的每条记录：
       * 正文里带「试题X（25 分）」标记 → 标记后是背景，前面是小问；
       * 正文以某道 md 大题的背景开头 → 去掉背景前缀，剩下的就是那道大题的
         一个小问（用于补答案 / 补 md 缺的小问）；
       * 都不匹配 → 自己成一道大题（老卷碎片，如 2021 下半年的「试题5」）。
  3. md 没有答案的小问 → 用结构化题库同题目的参考答案补上。

用法（backend 目录）：.venv/bin/python -I scripts/build_gaoxiang_case_fixture.py [--dry]
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.case_answer import clean_reference_answer, is_generic_answer  # noqa: E402
from app.core.case_split import (  # noqa: E402
    CASE_MARK_RE,
    _SCORE_RE,
    CaseGroup,
    SubQuestion,
    _clean,
    _cjk,
    _find_subq_marks,
    _guess_label,
    _guess_score,
    _label_num,
    _parse_answers,
    _parse_subquestions,
    _split_answer_segments,
    _strip_lead,
    _strip_qlabel,
    canonical_question,
    distribute_answers,
    normalize,
    parse_case_section,
    parse_record,
    strip_memoir_prefix,
)

_ROOT = Path(__file__).resolve().parents[2]
_MD_ROOT = _ROOT / "data/raw/ruankao/data/exam-materials/信息系统项目管理师/raw/awesome-ruankao/真题"
_BANK = _ROOT / "data/raw/ruankao/data/banks/itpm.json"
_FIXTURE_BANK = Path(__file__).resolve().parent / "fixtures" / "itpm.json"
OUT = Path(__file__).resolve().parent / "fixtures" / "itpm_cases.json"

# 「## 试题一（25分）：…」这类大题标题
_SECTION_RE = re.compile(r"^(?:#{2,4}\s*)?试题\s*([一二三四五六七八九十\d]+)[^\n]*$", re.M)
# 批次标题（md 里同一期次按批次分节）
_BATCH_HEAD_RE = re.compile(r"^#{1,3}\s*第[一二三四五六七八九十\d]{1,3}批次[^\n]*$", re.M)
# 2026 上半年回忆版的大题标题：「# 案例1」
_CASE_SECTION_RE = re.compile(r"^#{1,3}\s*案例\s*(\d+)\s*$", re.M)
# 目录名里的批次（「第一批次」）→ 期次要往上取一层
_BATCH_DIR_RE = re.compile(r"^第[一二三四五六七八九十\d]{1,3}批次$")
# 图片行（结构化题库把图表放在 prompt 里）
_IMG_LINE_RE = re.compile(r"^\s*图片：\s*\S+\s*$", re.M)
# 行内出现的图片引用（「…如下图所示：图片：/assets/images/x.png」）
_IMG_ANY_RE = re.compile(r"图片：\s*(/assets/images/[^\s]+\.png)")
_CN_NUM = {
    "一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
    "六": "6", "七": "7", "八": "8", "九": "9", "十": "10",
}

# 占位/无实质内容的源数据（不能给学生看）
_PLACEHOLDER_RE = re.compile(
    r"待补充|待完善|待整理|TODO|请在答题卡上作答|作答提示|无法作答|主要考点|"
    r"略，需根据原题图表|题干缺失|完整题干和答案|题目不完整"
)


def _is_placeholder(text: str) -> bool:
    return bool(_PLACEHOLDER_RE.search(text or ""))


def _strip_images(text: str) -> str:
    return _IMG_LINE_RE.sub("", text or "").strip()


def _images_of(text: str) -> list[str]:
    """抽出正文里引用的配图（去重、保序）。

    结构化题库把图表放在 prompt 末尾（「…如下图所示：图片：/assets/images/x.png」），
    解析正文时那几行会被剥掉 → 必须单独收集，否则计算题要的表格就没了。
    """
    out: list[str] = []
    for m in _IMG_ANY_RE.findall(text or ""):
        if m not in out:
            out.append(m)
    return out


def _title_index(title: str) -> int | None:
    """「试题一」/「试题1」→ 序号。"""
    m = re.search(r"试题\s*([一二三四五六七八九十\d]+)", title or "")
    if not m:
        return None
    raw = m.group(1)
    if raw.isdigit():
        return int(raw)
    return int(_CN_NUM[raw]) if raw in _CN_NUM else None


# ---------------------------------------------------------------- md 解析


def read_md_sections(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    matches = list(_SECTION_RE.finditer(text))
    # 一个期次的 md 常按「批次」分节（## 第一批次 / ## 第二批次 …），
    # 大题正文只到下一个「## 批次标题」为止 —— 否则下一批次的内容会混进
    # 本批次的大题正文/答案里（表现为「第二批次（10月29日）」这种尾巴）。
    batch_starts = [m.start() for m in _BATCH_HEAD_RE.finditer(text)]
    out: list[dict] = []
    for i, m in enumerate(matches):
        stop = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        for bs in batch_starts:
            if m.end() <= bs < stop:
                stop = bs
                break
        body = text[m.end():stop].strip()
        out.append({"title": f"试题{m.group(1)}", "body": body})
    return out


def read_case_sections(path: Path) -> list[dict]:
    """2026 上半年回忆版：`# 案例1` / `# 案例2` / `# 案例3` 三道大题。

    每道大题自带一个「## 参考答案」块 → 必须按大题切开再解析，
    否则第 1 道的答案会挂到第 2 道上。
    """
    text = path.read_text(encoding="utf-8")
    marks = list(_CASE_SECTION_RE.finditer(text))
    if not marks:
        return []
    out: list[dict] = []
    for i, m in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():stop].strip()
        out.append({"title": f"试题{m.group(1)}", "body": body})
    return out


def _term_of(md: Path) -> str:
    """期次名：目录是批次（「2026年上半年/第一批次」）→ 「2026年上半年 第一批次」。"""
    parent = md.parent
    if _BATCH_DIR_RE.match(parent.name):
        return f"{parent.parent.name} {parent.name}"
    return parent.name


def md_groups() -> dict[str, list[CaseGroup]]:
    """md 原文 → 每期次的大题（背景 + 小问 + 答案）。"""
    by_term: dict[str, list[CaseGroup]] = defaultdict(list)
    if not _MD_ROOT.exists():
        return by_term
    for md in sorted(_MD_ROOT.rglob("案例分析.md")):
        term = _term_of(md)
        # 两种 md 形态：2026 上半年是「# 案例N」，其余是「## 试题N（25分）」
        case_sections = read_case_sections(md)
        if case_sections:
            sections = case_sections
            parse = parse_case_section
        else:
            sections = read_md_sections(md)
            parse = parse_record
        for sec in sections:
            bg, subs = parse("", sec["body"], "")
            subs = [s for s in subs if len(s.text) >= 8]
            if not subs:
                continue
            grp = CaseGroup(
                key=f"md:{term}:{sec['title']}",
                title=sec["title"],
                background=bg,
                sub_questions=subs,
            )
            by_term[term].append(grp)

    # 同一个期次里 md 可能按批次重复列同一道大题（2023 下半年有 4 个批次）
    # → 同一序号只留信息最全的一份（题目最多、答案最全）
    for term, groups in list(by_term.items()):
        best: dict[int, CaseGroup] = {}
        for g in groups:
            idx = _title_index(g.title)
            if idx is None:
                continue
            cur = best.get(idx)
            score = (len(g.sub_questions), sum(len(s.answer) for s in g.sub_questions))
            if cur is None:
                best[idx] = g
                continue
            cur_score = (
                len(cur.sub_questions),
                sum(len(s.answer) for s in cur.sub_questions),
            )
            if score > cur_score:
                best[idx] = g
        by_term[term] = [best[k] for k in sorted(best)]
    return by_term


# ---------------------------------------------------------------- 结构化题库


def bank_records() -> list[dict]:
    """结构化题库的真实案例记录（一条 = 一道大题或一道大题的一个碎片）。"""
    bank_path = _BANK if _BANK.exists() else _FIXTURE_BANK
    if not bank_path.exists():
        return []
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    out: list[dict] = []
    for c in bank.get("cases", []):
        if c.get("sourceType") != "real":
            continue
        subs = c.get("subQuestions") or []
        if not subs:
            continue
        desc_raw = strip_memoir_prefix(c.get("description") or "")
        # 背景里的「图片：/assets/images/x.png」**行**要留 —— 它是数据表/网络图，
        # 剥掉之后背景就只剩一句话（2022 下半年「试题二」就是这样丢了背景）。
        # 行内出现的图片引用由 `_images_of` 单独收集，不影响正文。
        desc = _clean(desc_raw)
        for i, s in enumerate(subs, 1):
            prompt_raw = strip_memoir_prefix(s.get("prompt") or "")
            prompt = _clean(_strip_images(prompt_raw))
            answer = (s.get("reference_answer") or "").strip()
            out.append(
                {
                    "id": f"{c['id']}-q{i}",
                    "title": c.get("title") or "",
                    "term": c.get("term") or "",
                    "description": desc,
                    "prompt": prompt,
                    "answer": answer,
                    # 配图单独收集：正文里的「图片：…」行会被剥掉，但图本身
                    # 是计算题的表格/网络图 —— 丢了整道题就没法作答。
                    "images": _images_of(prompt_raw) + _images_of(desc_raw),
                }
            )
    return out


def _split_marker(text: str) -> tuple[str, str]:
    """「问题…试题X（25 分）<背景>」→ (小问部分, 背景)。"""
    m = CASE_MARK_RE.search(text or "")
    if not m:
        return "", ""
    return text[: m.start()].strip(), _strip_lead(text[m.end():].strip())


def _subs_from_text(text: str) -> list[SubQuestion]:
    """从一段正文里解析小问列表（不带答案）。"""
    text = _clean(text)
    subs = _parse_subquestions(text)
    if subs:
        return [
            SubQuestion(label=s.label, score=s.score, text=_strip_qlabel(s.text))
            for s in subs
        ]
    if len(_cjk(text)) >= 8:
        return [
            SubQuestion(
                label=_guess_label(text),
                score=_guess_score(text),
                text=_strip_qlabel(text).replace("参考答案", "").strip(),
            )
        ]
    return []


# ---------------------------------------------------------------- 合并


def _bg_prefix_len(text: str, bg: str) -> int:
    """text 以 bg 开头 → 返回 bg 的字符长度（否则 0）。"""
    n_text, n_bg = normalize(text), normalize(bg)
    if not n_bg or not n_text.startswith(n_bg):
        return 0
    # 原文逐字符匹配归一化前缀
    i = j = 0
    while i < len(text) and j < len(n_bg):
        ch = text[i]
        if ch.strip():
            if _norm_char(ch) != n_bg[j]:
                break
            j += 1
        i += 1
    return i if j == len(n_bg) else 0


def _fuzzy_bg_split(text: str, bg: str) -> tuple[str, float]:
    """容错切分：text 里含 bg（允许个别错字）→ 返回 (余下正文, 覆盖率)。

    结构化题库的同一道大题常有错字（「由于人手有限」被写成「于人手有限」），
    精确前缀匹配会失效 → 用 difflib 的公共块算覆盖率。
    """
    if not text or not bg:
        return "", 0.0
    sm = difflib.SequenceMatcher(None, bg, text, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size]
    if not blocks:
        return "", 0.0
    covered = sum(b.size for b in blocks)
    ratio = covered / max(len(bg), 1)
    end_text = max(b.b + b.size for b in blocks)
    return text[end_text:].strip(), ratio


_PUNCT_MAP = {
    "（": "(", "）": ")", "，": ",", "。": ".", "：": ":", "；": ";",
    "？": "?", "！": "!", "、": ",", "“": '"', "”": '"', "【": "[", "】": "]",
    "《": "<", "》": ">", "～": "~", "－": "-", "—": "-",
}


def _norm_char(ch: str) -> str:
    return _PUNCT_MAP.get(ch, ch)


_DEDUPE_STRIP_RE = re.compile(r"[^\w一-鿿]+")


def _dedupe_key(text: str) -> str:
    """去重用的指纹：只保留文字/数字，标点与空白全去掉。

    同一道题的两个来源常常在标点上不一致（「A、」vs「A.」），
    只去标点会让它们看起来是两题。

    另外要去掉**答题卡填写说明**（「请将下面(1)~(4)处的答案填写在对应栏内。」）——
    否则 md 版与题库版描述同一道题时会因这句套话判成两道不同的题：
    2021 下半年「问题4」就因此多出一题，参考答案还是从别处猜配来的。
    """
    return _DEDUPE_STRIP_RE.sub("", canonical_question(text or ""))


def _same_sub(a: SubQuestion, b: SubQuestion) -> bool:
    """两个小问是不是同一道题。

    **标签不同就不是同一道** —— 2018 下半年「问题1：分析该项目范围管理方面存在哪些问题？」
    与「问题2：分析该项目在范围管理之外还存在哪些问题？」措辞相似度 0.87，
    但它们是两道不同的题；合并掉一道 = 卷面少一题、且答案挂错。

    只有两边都没有编号（「问题」「问题1.2」这类）时才退回相似度判定。
    """
    ka, kb = _dedupe_key(a.text), _dedupe_key(b.text)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    if len(ka) >= 20 and len(kb) >= 20 and (ka in kb or kb in ka):
        return True
    na, nb = _label_num(a.label), _label_num(b.label)
    if na is not None and nb is not None and na != nb:
        return False
    return difflib.SequenceMatcher(None, ka, kb).ratio() >= 0.82


def _clean_answer_word(text: str) -> str:
    """源数据里偶尔把「参考答案」塞进正文中间（软考题库的已知脏数据）。

    这些词出现在题干里等于泄题 → 直接去掉。
    """
    t = (text or "").replace("参考答案", "")
    return re.sub(r"[ \t]{2,}", " ", t).strip()


# 答案尾部常跟着 md 的「数据来源」表格（不是答案内容）
_DATA_SOURCE_TAIL_RE = re.compile(r"\n*-{2,}\s*\n*数据来源[\s\S]*$")
# 「查看详细解析：www.cnitpm.com/st/xxx.html」——只有链接，没有答案
_LINK_ONLY_RE = re.compile(
    r"^\s*(?:查看详细解析|详见解析|详见|解析)[：:]\s*https?://\S+\s*$|^\s*https?://\S+\s*$"
)


def _clean_answer(text: str) -> str:
    """清洗参考答案：去掉「数据来源」表格尾巴，丢掉「只有链接」的答案。

    「查看详细解析：www.cnitpm.com/st/6310712987.html」不是答案 ——
    挂上去只会让学生看到一句「详见某网站」。

    注意这里**不能**去小问标签：答案里的「问题1 - 采购管理不足」是
    分发到各小问的锚点（`distribute_answers` 靠它对号入座），
    提前剥掉会把答案挂错小问。标签/分值/JSON 残骸的清洗放在
    **出库那一刻**（`term_out` 里的 `answer`），用
    `app.core.case_answer.clean_reference_answer` —— 真题卷与模拟卷
    共用同一套口径。
    """
    t = _DATA_SOURCE_TAIL_RE.sub("", text or "").strip()
    t = re.sub(r"\n{3,}", "\n\n", t)
    if _LINK_ONLY_RE.match(t or ""):
        return ""
    return t


def _clean_group_answers(group: CaseGroup) -> None:
    """大题里所有小问的答案都清洗一遍（合并前做，合并时才好比较）。"""
    for sq in group.sub_questions:
        sq.answer = _clean_answer(sq.answer)


def _pair_match(a: str, b: str) -> float:
    """两个小问正文的相似度（归一化后比）。"""
    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def _dedupe_groups(groups: list[CaseGroup]) -> list[CaseGroup]:
    """同一道大题的两个来源（md 版 + 题库版）→ 合并成一道。

    2024 上半年：md 的「试题一：关键路径与资源分配」与题库版的「试题17」
    是同一道大题 —— 背景措辞不同、小问措辞也不同（"请写出项目关键路径"
    vs "写出项目的关键路径"），不合并的话卷上会出现两道一样的题，
    考生要答两遍。

    判据：两个来源的小问个数相同、且能一一配对（相似度 ≥ 0.7），
    整体配对相似度 ≥ 0.75。合并时**取题面更长的小问**（信息更全），
    答案取更长的那份。
    """
    out: list[CaseGroup] = []
    for g in groups:
        merged = False
        for host in out:
            if len(host.sub_questions) != len(g.sub_questions):
                continue
            # 贪心配对：小问 ↔ 小问（每个只能用一次）
            pairs: list[tuple[int, int, float]] = []  # (host_idx, g_idx, ratio)
            used_g: set[int] = set()
            for gi, sq in enumerate(g.sub_questions):
                best_i, best_r = -1, 0.0
                for hi, o in enumerate(host.sub_questions):
                    if hi in {p[0] for p in pairs}:
                        continue
                    r = _pair_match(sq.text, o.text)
                    if r > best_r:
                        best_i, best_r = hi, r
                if best_i < 0 or best_r < 0.7:
                    break
                pairs.append((best_i, gi, best_r))
            if len(pairs) != len(g.sub_questions):
                continue
            if sum(r for _, _, r in pairs) / len(pairs) < 0.75:
                continue
            # 合并：题号更靠前（更像正卷题序）的一组留作主组
            if _title_index(g.title) and _title_index(host.title):
                keep, drop = (
                    (host, g) if _title_index(host.title) <= _title_index(g.title) else (g, host)
                )
            else:
                keep, drop = host, g
            for hi, gi, _r in pairs:
                src = drop.sub_questions[gi]
                dst = keep.sub_questions[hi]
                if len(src.answer) > len(dst.answer):
                    dst.answer = src.answer
                if dst.score is None and src.score is not None:
                    dst.score = src.score
                if len(src.text) > len(dst.text):
                    dst.text = src.text
            if len(drop.background) > len(keep.background) and drop.background:
                keep.background = drop.background
            keep.sources.extend(drop.sources)
            if drop in out:
                out.remove(drop)
            merged = True
            break
        if not merged:
            out.append(g)
    return out


def _trim_bg_tail(sq: SubQuestion) -> SubQuestion:
    """去掉小问正文尾部重复的背景（「…计算…试题二（25 分）说明…」）。

    注意：「（25 分）」是**大题**的分值，不是小问的分值 —— 切掉背景时必须
    把误取的分数丢掉（否则整道大题的分值分配全错）。
    """
    text = sq.text or ""
    m = CASE_MARK_RE.search(text)
    if m:
        cut = text[: m.start()].strip()
        # 分数若来自标记之后的背景 → 丢弃，重新按题面推
        tail_score = _SCORE_RE.search(text, m.start())
        head_score = _SCORE_RE.search(cut)
        if tail_score and not head_score:
            sq.score = None
        sq.text = cut or sq.text
    return sq


def _bg_of(text: str) -> str:
    """取「试题X（Y 分）」标记之后的背景。"""
    _q, bg = _split_marker(text)
    return bg


def _classify(rec: dict) -> tuple[str, str]:
    """记录 → (背景, 小问正文)。

    四种形态：
      1. prompt/desc 里带「试题X（25 分）」标记 → 标记后是背景，前面是小问；
      2. desc 是背景、prompt 是问题 → desc 背景 + prompt 问题；
      3. desc 与 prompt 同文（md 回忆版）→ 整段按 parse_record 解析；
      4. 只有 desc → desc 是背景也是问题。
    """
    desc = rec.get("description") or ""
    prompt = rec.get("prompt") or ""

    q_text, bg = _split_marker(prompt) or _split_marker(desc)
    if bg:
        return bg, q_text

    if desc and prompt:
        n_desc, n_prompt = normalize(desc), normalize(prompt)
        if n_prompt and n_prompt not in n_desc and len(_cjk(desc)) >= 20:
            return desc, prompt
    if desc:
        return desc, desc
    return "", prompt


def merge_terms(groups: list[CaseGroup], records: list[dict]) -> list[CaseGroup]:
    """把结构化题库的记录并进 md 大题（补答案 / 补小问 / 补背景）。

    顺序很重要：
      1. **先按案例背景归并** —— 同背景的记录属于同一道大题；
      2. **再按小问正文匹配** —— 同一道题的同一个小问（只补答案）；
      3. 最后按「试题X（25 分）」标记切出背景并入；
      4. 都不匹配 → 残留碎片（老卷），按题号并进同号大题。

    答案归属：记录的 reference_answer 只属于它自己那一条小问；md 记录里
    内嵌的答案按小问标签拆开（parse_record 负责），不能整份塞给每个小问。
    """
    for rec in records:
        desc = rec.get("description") or ""
        prompt = rec.get("prompt") or ""
        answer = rec.get("answer") or ""
        imgs = rec.get("images") or []

        # 1) 记录本身带背景（「问题…试题X（25 分）<背景>」）
        q_text, bg = _split_marker(prompt) or _split_marker(desc)
        if bg:
            target = _match_by_background(groups, bg)
            if target is None:
                target = CaseGroup(
                    key=f"bank:{rec['id']}", title=rec.get("title") or "试题", background=bg
                )
                groups.append(target)
            elif len(bg) > len(target.background):
                target.background = bg
            _bg, subs = parse_record("", q_text, answer)
            for sq in subs:
                _absorb_sub(target, sq)
            _add_images(target, imgs)
            target.sources.append(rec["id"])
            continue

        # 2) 正文以某道大题的背景开头 → 去掉背景前缀后是那道大题的小问
        #    （允许个别错字 → 用 difflib 覆盖率判定）
        host = None
        rest = ""
        best_ratio = 0.0
        for g in groups:
            if not g.background:
                continue
            for cand in (prompt, desc):
                n = _bg_prefix_len(cand, g.background)
                if n and len(cand) - n >= 8:
                    host, rest = g, cand[n:].strip()
                    best_ratio = 1.0
                    break
                tail, ratio = _fuzzy_bg_split(cand, g.background)
                if ratio >= 0.85 and len(tail) >= 8 and ratio > best_ratio:
                    host, rest = g, tail
                    best_ratio = ratio
            if host is not None and best_ratio >= 1.0:
                break
        if host is not None:
            _bg, subs = parse_record("", rest, answer)
            for sq in subs:
                _absorb_sub(host, sq)
            _add_images(host, imgs)
            host.sources.append(rec["id"])
            continue

        # 3) 小问正文匹配（最可靠：同一道题的同一个小问）
        if _absorb_by_sub(groups, prompt, answer) or _absorb_by_sub(groups, desc, answer):
            _add_images_to_match(groups, prompt, desc, imgs)
            continue

        # 4) desc = 背景，prompt = 问题
        if desc and prompt and normalize(prompt) not in normalize(desc) and len(_cjk(desc)) >= 20:
            target = _match_by_background(groups, desc)
            if target is None:
                target = CaseGroup(
                    key=f"bank:{rec['id']}", title=rec.get("title") or "试题", background=desc
                )
                groups.append(target)
            _bg, subs = parse_record("", prompt, answer)
            for sq in subs:
                _absorb_sub(target, sq)
            _add_images(target, imgs)
            target.sources.append(rec["id"])
            continue

        # 5) 兜底：老卷碎片（只有问题、没有背景）→ 按题号并进同号大题
        target = None
        idx = _title_index(rec.get("title") or "")
        if idx:
            for g in groups:
                if _title_index(g.title) == idx and g.sub_questions:
                    target = g
                    break
        if target is None:
            target = CaseGroup(
                key=f"bank:{rec['id']}",
                title=rec.get("title") or "试题",
                background="",
            )
            groups.append(target)
        _bg, subs = parse_record("", prompt or desc, answer)
        # 记录里**带真实背景**、而 md 那边只有占位背景（「（待补充完整题干和答案）」）
        # → 用记录里的真背景替掉占位。
        # 2022 下半年「试题二/三」就是这样：md 只写了「涉及关键路径、赶工分析…」，
        # 题库记录里却有完整的案例背景与配图 —— 不换掉的话学生看到的是一段
        # 占位文字，整道题不可作答。
        if not _bg:
            # 记录本身没有背景 → 用「描述 + 正文」整体解析一次
            # （结构化题库常把背景放在 description、正文放 prompt；
            #  只解析 prompt 会把背景一起当小问切掉 → 背景丢失）
            _bg, subs = parse_record(desc, prompt, answer)
        if _bg and not _is_placeholder(_bg) and (
            not target.background or _is_placeholder(target.background)
        ):
            target.background = _bg
        for sq in subs:
            _absorb_sub(target, sq)
        _add_images(target, imgs)
        target.sources.append(rec["id"])

    return groups


def _add_images(group: CaseGroup, images) -> None:
    """把记录里的配图并到大题上（去重保序）。"""
    for img in images or []:
        if img not in group.images:
            group.images.append(img)


def _add_images_to_match(groups, prompt: str, desc: str, images) -> None:
    """小问正文命中已有大题时，把配图并到**那道大题**上。

    图是「大题级」的（同一道大题的小问共用同一批表格/网络图），
    所以必须落到大题，而不是某一条小问。
    """
    if not images:
        return
    n_t = normalize(prompt or "")
    for g in groups:
        for sq in g.sub_questions:
            n_s = normalize(sq.text)
            if not n_s:
                continue
            if n_s == n_t or n_s in n_t or (len(n_s) >= 25 and n_t in n_s):
                _add_images(g, images)
                return
            if difflib.SequenceMatcher(None, n_t, n_s).ratio() >= 0.85:
                _add_images(g, images)
                return


def _background_of_record(desc: str, prompt: str) -> str:
    """记录级背景：取「问题…试题X（Y 分）」标记之后的部分；没有则空。"""
    _q, bg = _split_marker(prompt) or _split_marker(desc)
    return bg


def _absorb_by_sub(groups: list[CaseGroup], text: str, answer: str) -> bool:
    """记录里的问题是否就是某个已有大题里的一个小问 → 是则把答案补进去。

    命中的是**整个大题**，不是某一条小问：源数据里一份答案常常覆盖一道大题
    的全部小问（「1. … 2. … 3. … 4. …」），整份塞给第一条命中的小问 = 其余
    小问永远没答案。这里按标签/编号/内容相似度把答案分发到各小问。
    """
    n_t = normalize(text)
    if not n_t:
        return False
    best: tuple[CaseGroup, SubQuestion] | None = None
    best_ratio = 0.0
    hit: tuple[CaseGroup, SubQuestion] | None = None
    for g in groups:
        for sq in g.sub_questions:
            n_s = normalize(sq.text)
            if not n_s:
                continue
            if n_s == n_t or n_s in n_t or (len(n_s) >= 25 and n_t in n_s):
                hit = (g, sq)
                break
            ratio = difflib.SequenceMatcher(None, n_t, n_s).ratio()
            if ratio > best_ratio:
                best, best_ratio = (g, sq), ratio
        if hit:
            break
    if hit is None and best is not None and best_ratio >= 0.85:
        hit = best
    if hit is None:
        return False
    g, sq = hit
    distribute_answers(g.sub_questions, answer)
    if sq.score is None:
        sq.score = _guess_score(text)
    return True


def _absorb_sub(target: CaseGroup, sq: SubQuestion, answer: str = "") -> None:
    """小问并入：同小问补答案/分值，新小问追加。"""
    if not sq.text or len(sq.text) < 8:
        return
    for t in target.sub_questions:
        if _same_sub(t, sq) or _same_label_prefix(t, sq):
            if len(answer) > len(t.answer):
                t.answer = answer
            if len(sq.answer) > len(t.answer):
                t.answer = sq.answer
            if t.score is None and sq.score is not None:
                t.score = sq.score
            return
    # 新小问：只保留它自己的内嵌答案（记录级答案是整条记录的，不能整份塞给每个小问）
    target.sub_questions.append(sq)


def _same_label_prefix(a: SubQuestion, b: SubQuestion) -> bool:
    """同标签 + 题干开头 12 字相同 → 同一个小问（两个来源措辞略有差异）。

    例：md 版「结合案例，判断下列说法的正误：…」与题库版「结合案例，判断下列
    说法的正误（填写在对应栏内…）」——同一道判断题，只是标注方式不同。
    """
    if not a.label or a.label != b.label:
        return False
    na, nb = normalize(a.text), normalize(b.text)
    if len(na) < 12 or len(nb) < 12:
        return False
    return na[:12] == nb[:12]


def _match_by_background(groups: list[CaseGroup], bg: str) -> CaseGroup | None:
    """按背景指纹找大题。"""
    n_bg = normalize(bg)
    if not n_bg:
        return None
    for g in groups:
        other = normalize(g.background)
        if other and other[:40] == n_bg[:40]:
            return g
    for g in groups:
        other = normalize(g.background)
        if other and (other[:40] in n_bg or n_bg[:40] in other):
            return g
    best: CaseGroup | None = None
    best_ratio = 0.0
    for g in groups:
        other = normalize(g.background)
        if not other:
            continue
        ratio = difflib.SequenceMatcher(None, n_bg[:60], other[:60]).ratio()
        if ratio > best_ratio:
            best, best_ratio = g, ratio
    if best is not None and best_ratio >= 0.72:
        return best
    return None


def _merge_llm_answers(new_out: dict, old_payload: dict) -> int:
    """把旧 fixture 里 `answer_source == "llm"` 的答案搬回新构建结果。

    背景：上游 md / 结构化题库本来就没有这 7 个小问的参考答案，
    是 `fill_gaoxiang_case_answers.py` 用 LLM 生成后固化进 fixture 的。
    重新构建 fixture（为了带上配图）会把它们冲掉 → 重建时必须保留。

    匹配用「大题标题 + 小问标签 + 题干相似度」，不依赖下标（重建后
    期次/大题的顺序可能变）。
    """
    old_terms = old_payload.get("terms") or {}
    moved = 0
    for term, groups in new_out.items():
        old_groups = old_terms.get(term) or []
        for g in groups:
            # 同号大题（标题里的序号一致）才可能是同一道题
            old_cands = [
                og
                for og in old_groups
                if (og.get("title") or "") == (g.get("title") or "")
            ] or old_groups
            for sq in g.get("sub_questions") or []:
                if (sq.get("answer") or "").strip():
                    continue
                best = None
                best_ratio = 0.0
                for og in old_cands:
                    for osq in og.get("sub_questions") or []:
                        if (osq.get("answer_source") or "") != "llm":
                            continue
                        if not (osq.get("answer") or "").strip():
                            continue
                        if (osq.get("label") or "") != (sq.get("label") or ""):
                            continue
                        ratio = difflib.SequenceMatcher(
                            None, normalize(osq.get("text") or ""),
                            normalize(sq.get("text") or ""),
                        ).ratio()
                        if ratio > best_ratio:
                            best, best_ratio = osq, ratio
                if best is not None and best_ratio >= 0.75:
                    sq["answer"] = best["answer"]
                    sq["answer_source"] = "llm"
                    moved += 1
    return moved


def main(dry: bool, preserve_llm: bool = False) -> None:
    old_payload: dict = {}
    if preserve_llm and OUT.exists():
        try:
            old_payload = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            old_payload = {}
    md = md_groups()
    records = bank_records()
    by_term_recs: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        by_term_recs[rec["term"]].append(rec)

    out: dict[str, list[dict]] = {}
    for term in sorted(set(md) | set(by_term_recs)):
        groups = merge_terms(list(md.get(term, [])), by_term_recs.get(term, []))
        groups = [g for g in groups if g.sub_questions]
        for g in groups:
            _clean_group_answers(g)
        groups = _dedupe_groups(groups)
        groups.sort(key=lambda g: (_title_index(g.title) or 99, g.title))
        if not groups:
            continue
        term_out: list[dict] = []
        for g in groups:
            # 占位内容（「待补充完整题干和答案」「请在答题卡上作答」）不能给学生看
            background = _clean_answer_word(g.background)
            subs = []
            for sq in g.sub_questions:
                if _is_placeholder(sq.text):
                    continue
                ans = clean_reference_answer(_clean_answer(sq.answer))
                # 通用套话（「具体答案需根据原题网络图…此处为解题思路」）不是
                # 这一小问的答案 —— 整道大题的小问都挂着同一份，报告页会给
                # 每小问一样的评语。留空，由 fill_gaoxiang_case_answers.py
                # 按小问逐条补采分点。
                if is_generic_answer(ans):
                    ans = ""
                subs.append(
                    {
                        "label": sq.label,
                        "score": sq.score,
                        "text": _clean_answer_word(sq.text),
                        # 出库这一刻做「参考答案总清洗」（JSON 残骸 / 小问标签 /
                        # 评分说明 / 检索引用）—— 真题卷与模拟卷共用同一套口径。
                        "answer": ans,
                    }
                )
            if not subs:
                continue
            if _is_placeholder(background):
                background = ""
            term_out.append(
                {
                    "title": g.title,
                    "background": background,
                    "images": g.images,
                    "sub_questions": subs,
                    "sources": g.sources,
                }
            )
        if not term_out:
            continue
        out[term] = term_out
        n_sub = sum(len(g["sub_questions"]) for g in out[term])
        n_ans = sum(1 for g in out[term] for sq in g["sub_questions"] if sq["answer"])
        print(f"  {term}: {len(out[term])} 道大题 / {n_sub} 个小问（{n_ans} 个有答案）")

    payload = {
        "schema": 1,
        "subject": "信息系统项目管理师",
        "block": "案例分析",
        "terms": out,
    }
    if preserve_llm and old_payload:
        moved = _merge_llm_answers(out, old_payload)
        print(f"保留 LLM 补写的参考答案 {moved} 条")
    if dry:
        print("（dry-run，未写入）")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"已写入 {OUT}（{len(out)} 个期次）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument(
        "--no-preserve-llm",
        action="store_true",
        help="不保留旧 fixture 里 LLM 生成的参考答案（默认保留）",
    )
    args = ap.parse_args()
    main(args.dry, preserve_llm=not args.no_preserve_llm)
