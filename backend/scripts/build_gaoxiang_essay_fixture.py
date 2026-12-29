"""构建高项「论文」题库 fixture：md 原文（题面权威）+ 结构化题库（补写作要点）。

为什么要有这个脚本（2026-12-17）：
  上游 `build_subject_banks.mjs` 解析 md 论文时，把**同一节里的「写作要点/写作思路」
  也塞进了 prompt**（题面和答案在同一个 `## 试题X` 节里）→ 13 道论文的题干里
  直接印着采分点（等于泄题）；同时 2026 上半年两个批次的论文根本没进库。

产出（随 git 走，服务器部署无需 data/raw）：
  backend/scripts/fixtures/itpm_essays.json
    {"<期次>": [{"title","prompt","writing_points"}]}

算法：
  1. md 按「标题里有『论…』的节」切题面（`## 试题一：论X` / `## 第一批次（…）：论X`
     / `### 试题：论X`）；
  2. 节内再按「写作要点 / 写作思路 / 评分标准 / 试题解析」切开：前面=题面，
     后面=写作要点（采分点框架）；
  3. 2026 上半年是散文形态（无标题节）：按「【考生回忆版】论X」「《论文》真题如下：」
     定位题面，按「试题解析：」切答案；
  4. 结构化题库（itpm.json essays）补：md 没有的期次（2008-2020）、
     md 没给写作要点的题。

用法（backend 目录）：.venv/bin/python -I scripts/build_gaoxiang_essay_fixture.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_ROOT = Path(__file__).resolve().parents[2]
_MD_ROOT = _ROOT / "data/raw/ruankao/data/exam-materials/信息系统项目管理师/raw/awesome-ruankao/真题"
_BANK = _ROOT / "data/raw/ruankao/data/banks/itpm.json"
_FIXTURE_BANK = Path(__file__).resolve().parent / "fixtures" / "itpm.json"
OUT = Path(__file__).resolve().parent / "fixtures" / "itpm_essays.json"

# 目录名里的批次（「第一批次」）→ 期次要往上取一层
_BATCH_DIR_RE = re.compile(r"^第[一二三四五六七八九十\d]{1,3}批次$")

# 论文标题节：标题里有「论…」
_ESSAY_HEAD_RE = re.compile(
    r"^(?:#{2,3}\s*)?(?:试题|论文|第[一二三四五六七八九十\d]+批次)[^\n]*论[^\n]*$", re.M
)
# 题面 / 写作要点的分界标记（取最先出现的那个）
_ANS_MARK_RE = re.compile(
    r"^(?:#{1,4}\s*)?(?:\*\*)?(?:写作要点|写作思路|评分标准|参考答案)(?:\*\*)?\s*[:：]?\s*$"
    r"|^试题解析\s*[:：]\s*$",
    re.M,
)
# 2026 散文形态：题面起点
_P2026_START_RE = re.compile(
    r"(?m)^(?:【考生回忆版】\s*论[^\n]*|.*《论文》真题如下\s*[:：]\s*)$"
)
# 营销/导航行（不能给学生看）
_NOISE_RE = re.compile(
    r"扫描下图|点击下图|进入考情分析公开课|真题PDF版本|资料下载栏目|"
    r"将在考后整理|届时将在本文更新|考后整理，以便考生"
)
# 「数据来源」表格尾巴
_DATA_SOURCE_TAIL_RE = re.compile(r"\n*-{2,}\s*\n*数据来源[\s\S]*$")
# 题面里混进来的答案标记
_ANSWER_WORD_RE = re.compile(r"(?:\*\*)?(?:写作要点|写作思路|参考答案要点|参考答案)(?:\*\*)?\s*[:：]?\s*")

# 论题（「论信息系统项目的范围管理」）
_TOPIC_RE = re.compile(r"论[^\n，。；：、]{2,40}")
# 无「论」字时的论题写法：「请…论述你对X的认识」「请以X为题进行论述」
_TOPIC_ALT_RES = (
    re.compile(r"论述你对(.+?)的认识"),
    re.compile(r"请以[“\"「『]?(.+?)[”\"」』]?为题"),
    re.compile(r"围绕以下要点论述(.+?)$", re.M),
)
# 任何 markdown 标题（用来给正文划边界）
_HEADING_RE = re.compile(r"(?m)^(?:#{1,6})\s*\S.*$")


def _term_of(md: Path) -> str:
    """期次名：目录是批次（「2026年上半年/第一批次」）→ 「2026年上半年 第一批次」。"""
    parent = md.parent
    if _BATCH_DIR_RE.match(parent.name):
        return f"{parent.parent.name} {parent.name}"
    return parent.name


def _topic_of(text: str, fallback: str = "") -> str:
    """从一段文本里取论文论题。

    顺序：
      1. 「请以"论X"为题进行论述」→ 论X
      2. 「围绕以下要点论述你对X的认识」→ X
      3. 「论X」（排除「论文」这种词里的「论」）
      4. 兜底用传入的 fallback
    """
    t = text or ""
    m = re.search(r"请以[“\"「『]?(.+?)[”\"」』]?\s*为题", t)
    if m:
        return m.group(1).strip(" ：:、,，")
    m = re.search(r"论述你对(.+?)的认识", t)
    if m:
        return m.group(1).strip(" ：:、,，")
    for m in _TOPIC_RE.finditer(t):
        word = m.group(0).strip(" ：:、,，")
        # 「论文」「理论」「评论」里的「论」不是论题
        if word.startswith("论文") or word.startswith("理论") or word.startswith("评论"):
            continue
        return word
    return fallback.strip()


def _clean(text: str) -> str:
    """清洗正文：去噪声行、去数据来源表格、去多余空行。"""
    t = _DATA_SOURCE_TAIL_RE.sub("", text or "")
    lines = []
    for line in t.splitlines():
        if _NOISE_RE.search(line):
            continue
        lines.append(line)
    t = "\n".join(lines)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _strip_answer_words(text: str) -> str:
    """题面里若混进「写作要点：」这类标记，去掉标记本身（后面内容另作答案）。"""
    return _ANSWER_WORD_RE.sub("", text or "").strip()


def _split_prompt_answer(body: str) -> tuple[str, str]:
    """节内切题面 / 写作要点。"""
    m = _ANS_MARK_RE.search(body or "")
    if not m:
        return _strip_answer_words(body), ""
    return _strip_answer_words(body[: m.start()]), body[m.end():].strip()


def _read_sections(text: str) -> list[dict]:
    """按「标题里有论题」切节。"""
    matches = list(_ESSAY_HEAD_RE.finditer(text))
    out: list[dict] = []
    for i, m in enumerate(matches):
        stop = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        head = m.group(0).strip()
        body = text[m.end(): stop].strip()
        out.append({"head": head, "body": body, "title": _topic_of(head)})
    return out


def _read_2026(text: str) -> list[dict]:
    """2026 上半年：散文形态（无标题节）。"""
    starts = list(_P2026_START_RE.finditer(text))
    if not starts:
        return []
    out: list[dict] = []
    for i, m in enumerate(starts):
        stop = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        body = text[m.end(): stop].strip()
        # 题面里没有「论X」时（第二批次），从正文里找论题
        title = _topic_of(m.group(0)) or _topic_of(body)
        out.append({"head": m.group(0).strip(), "body": body, "title": title})
    return out


def md_essays() -> dict[str, list[dict]]:
    """md 原文 → 每期次的论文候选（题面 + 写作要点）。"""
    by_term: dict[str, list[dict]] = defaultdict(list)
    if not _MD_ROOT.exists():
        return by_term
    for md in sorted(_MD_ROOT.rglob("论文.md")):
        term = _term_of(md)
        text = md.read_text(encoding="utf-8")
        sections = _read_sections(text)
        if not sections:
            sections = _read_2026(text)
        for sec in sections:
            prompt, points = _split_prompt_answer(sec["body"])
            prompt = _clean(prompt)
            points = _clean(points)
            title = sec["title"] or _topic_of(prompt)
            if not title or len(prompt) < 20:
                continue
            by_term[term].append(
                {"title": title, "prompt": prompt, "writing_points": points, "source": "md"}
            )
    return by_term


def _norm_title(title: str) -> str:
    """论题去重键：抹掉「论」「信息系统」「项目」「的」等修饰词。

    同一个论题在不同来源里写法不同（「论项目质量管理」vs
    「论信息系统项目的质量管理」）→ 抹掉修饰词后才能识别为同一道题。
    """
    t = re.sub(r"[\s\r\n]+", "", title or "")
    for tok in ("论", "信息系统", "项目", "的"):
        t = t.replace(tok, "")
    return t


def bank_essays() -> dict[str, list[dict]]:
    """结构化题库里的论文候选（补 md 没有的期次 / 写作要点）。"""
    bank_path = _BANK if _BANK.exists() else _FIXTURE_BANK
    if not bank_path.exists():
        return {}
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    by_term: dict[str, list[dict]] = defaultdict(list)
    for e in bank.get("essays", []):
        if e.get("sourceType") != "real":
            continue
        term = e.get("term") or ""
        if not term:
            continue
        # 题库里的 prompt 同样把「写作思路」整段塞进来了 → 也要切
        prompt, inline_points = _split_prompt_answer(e.get("prompt") or "")
        prompt = _clean(prompt)
        points = _clean(e.get("writingPoints") or "") or _clean(inline_points)
        if not prompt:
            continue
        by_term[term].append(
            {
                "title": _topic_of(prompt, e.get("title") or ""),
                "prompt": prompt,
                "writing_points": points,
                "source": "bank",
            }
        )
    return by_term


def merge(md: dict[str, list[dict]], bank: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """md 优先，题库补缺（按论题去重）。"""
    out: dict[str, list[dict]] = {}
    for term in sorted(set(md) | set(bank)):
        items: list[dict] = []
        seen: set[str] = set()
        for src in (md.get(term, []), bank.get(term, [])):
            for it in src:
                key = _norm_title(it["title"])
                if not key:
                    continue
                if key in seen:
                    # 同论题再出现：题干取更长的那份，写作要点取更全的那份
                    host = next(x for x in items if _norm_title(x["title"]) == key)
                    if len(it["prompt"]) > len(host["prompt"]):
                        host["prompt"] = it["prompt"]
                    if len(it["writing_points"]) > len(host["writing_points"]):
                        host["writing_points"] = it["writing_points"]
                    continue
                seen.add(key)
                items.append(dict(it))
        if items:
            out[term] = items
    return out


def main(dry: bool) -> None:
    data = merge(md_essays(), bank_essays())
    out: dict[str, list[dict]] = {}
    for term in sorted(data):
        rows = []
        for it in data[term]:
            prompt = it["prompt"]
            points = it["writing_points"]
            rows.append(
                {
                    "title": it["title"],
                    "prompt": prompt,
                    "writing_points": points,
                    "has_points": bool(points),
                }
            )
        out[term] = rows
        n_p = sum(1 for r in rows if r["has_points"])
        print(f"  {term}: {len(rows)} 道论文（{n_p} 道有写作要点）")

    payload = {
        "schema": 1,
        "subject": "信息系统项目管理师",
        "block": "论文",
        "terms": out,
    }
    if dry:
        print("（dry-run，未写入）")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"已写入 {OUT}（{len(out)} 个期次）")


def fill_missing(dry: bool) -> None:
    """给缺写作要点的论文补一份（LLM 生成，结果固化进 fixture）。

    论文没有官方答案，写作要点只是「覆盖采分点的框架」——生成一次、随 git 走，
    服务器重建时不必再调模型。
    """
    if not OUT.exists():
        print(f"缺少 fixture：{OUT}")
        return
    payload = json.loads(OUT.read_text(encoding="utf-8"))
    terms = payload.get("terms") or {}
    todo = [
        (term, row)
        for term in sorted(terms)
        for row in terms[term]
        if not (row.get("writing_points") or "").strip()
    ]
    if not todo:
        print("没有缺写作要点的论文")
        return
    print(f"待补 {len(todo)} 道论文的写作要点")

    import asyncio

    from app.core.db import SessionLocal
    from app.core.llm import chat_complete
    from app.core.settings_store import get_llm_config

    with SessionLocal() as session:
        cfg = get_llm_config(session)

    system = (
        "你是软考信息系统项目管理师论文阅卷老师。下面给出一道论文题（考生回忆版），"
        "请写出这份论文的「写作要点/采分点框架」：分条列出阅卷会看的要点，"
        "每条一句话，条目里要带上对应的主题词（管理过程、工具、指标等），"
        "便于 AI 批改时对照。只输出要点本身，不要输出与题目无关的内容，"
        "控制在 400-900 字。"
    )

    async def run() -> None:
        for term, row in todo:
            user = f"论文题目：\n{row.get('prompt','')}\n\n请写出这份论文的写作要点（采分点框架）。"
            try:
                text = await chat_complete(
                    [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
                    cfg,
                    temperature=0.4,
                )
            except Exception as exc:  # 网络/模型异常 → 跳过，不阻断其余
                print(f"  {term} 《{row.get('title')}》生成失败：{exc}")
                continue
            row["writing_points"] = text.strip()
            row["has_points"] = True
            print(f"  {term} 《{row.get('title')}》：已生成 {len(text.strip())} 字")

    asyncio.run(run())

    if dry:
        print("（dry-run，未写入）")
        return
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"已更新 {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument(
        "--fill",
        action="store_true",
        help="只补缺写作要点的论文（LLM 生成，写回 fixture）",
    )
    args = ap.parse_args()
    if args.fill:
        fill_missing(args.dry)
    else:
        main(args.dry)
