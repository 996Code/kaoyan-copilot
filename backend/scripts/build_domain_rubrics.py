"""为**跨域**主观题批量生成逐条采分点评分细则（rubric）。

背景（2026-12-21）
------------------
Q3 的目标是「每个域的主观题都有逐题细则」，让 AI 批改能落到该题的实际
采分点上，而不是套用 `grading.RUBRICS` 里的通用档次。

高项域已经做过（`build_gaoxiang_case_rubric.py` / `build_gaoxiang_essay_rubric.py`，
2026-12-17），本脚本补齐其余三个域：

  * **申论**（3562 道）：每题一个独立小问，参考答案本身是**分条要点**
    （「1.xxx 2.yyy 3.zzz」）→ 规则直接拆条即可，分值按 `q.score` 均分。
  * **会计中级**（1056 道 essay）：两类形态 ——
    - 计算题（`raw.calc` 有值）：参考答案是**分录 / 算式**（`借：… 贷：…`），
      采分点 = 每一个分录/算式步骤；
    - 简答题：参考答案是**一段话**（结论 + 依据）→ 拆成「结论」「依据」
      两类要点（依据可再按分号切）。
  * **考研**（管综写作 37 + 英二写作 34）：管综写作的 `answer` 是**空的**
    （论证有效性分析 / 论说文只有题目）→ 只能按**该题的通用评分标准**生成
    细则；英二写作的 `answer` 是范文 → 拆成「内容要点 / 结构 / 语言」三块。

设计要点
--------
1. **规则优先，LLM 兜底**：先用正则拆条；拆不出 ≥2 条才调 LLM
   （LLM 调用慢且贵 —— 会计中级 1056 道 + 申论 3562 道必须靠规则）。
2. **分值从题目来**：用 `q.score`（不是写死的 75）—— 申论每题 10~45 分不等，
   会计题多为 2 分。
3. **幂等**：已有 `raw.rubric_text` 的题跳过（`--rebuild` 可重算）。
4. **分批提交**：每 200 题 commit 一次，避免长事务把连接占死。

用法（backend 目录）：
  .venv/bin/python -I scripts/build_domain_rubrics.py --dry
  .venv/bin/python -I scripts/build_domain_rubrics.py --domain shenlun
  .venv/bin/python -I scripts/build_domain_rubrics.py --rebuild
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.rubric_split import split_points_by_length  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.llm import chat_complete, llm_ready  # noqa: E402
from app.core.settings_store import get_llm_config  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

# ---------------------------------------------------------------- 域定义
# domain → (subject codes, 需要处理的模块 code 前缀/集合)
DOMAINS: dict[str, dict] = {
    "shenlun": {
        "title": "申论",
        "subjects": ("shenlun",),
        "modules": ("gw_shenlun",),
        "kind": "shenlun",
    },
    "chuji": {
        "title": "会计职称（初中级）",
        "subjects": ("chuji_sw", "chuji_fagui", "zhongji_sw", "zhongji_fagui", "zhongji_caiwu"),
        "modules": ("cj_",),
        "kind": "chuji",
    },
    "kaoyan": {
        "title": "考研（管综写作 + 英二写作）",
        "subjects": ("gz199", "en2"),
        "modules": ("writing",),
        "kind": "kaoyan",
    },
}

CONCURRENCY = 4
BATCH = 200

# ---------------------------------------------------------------- 通用拆条

# 行内分值标注 `（0.5分）` `（2 分）` —— 不是分条标记，拆点时要去掉
INLINE_SCORE = re.compile(r"[（(]\s*\d{1,2}(?:\.\d)?\s*分\s*[)）]")
# 答案末尾的说明性尾巴：「【参考答案说明】…」「![](图片…)」
TRAILER = re.compile(r"(?:【\s*参考答案说明\s*】.*|\!\[\]\([^)]*\)|\*\*\s*作答要求[：:].*)$", re.S)

# 数字编号段：`1.` `2、` `3．`（后接内容）
SEG_ARABIC = re.compile(r"(?:^|(?<=[\s。；;！!？?）)])|(?<=\n))\s*(\d{1,2})\s*[.．、，,]\s*(?=\S)")
# 中文数字编号段：`一、` `二．`
SEG_CN = re.compile(r"(?:^|(?<=[。；;！!？?）)])|(?<=\n))\s*([一二三四五六七八九十]{1,3})\s*[、.．]\s*(?=\S)")
# 段首词分界
LEAD_WORDS = (
    "首先", "其次", "接着", "然后", "最后", "再者", "另外", "此外",
    "第一", "第二", "第三", "第四", "第五", "第六", "第七", "第八",
)
LEAD_RE = re.compile(r"(?:(?<=[。；;])|(?<=^))\s*(" + "|".join(LEAD_WORDS) + r")")

# 会计分录 / 算式步骤：`借：…` `贷：…` `2021年12月31日，相关会计分录如下：`
JOURNAL_LINE = re.compile(r"^\s*(?:借|贷)\s*[：:]\s*\S")
# 粘在同一行的分录：`借：银行存款5100 贷：其他业务收入5100借：其他业务成本5000 …`
JOURNAL_INLINE = re.compile(r"(?<!^)(?=[贷借]\s*[：:])")
# 「（1）F=100000*…」这类带编号的算式
CALC_STEP = re.compile(r"^\s*[（(]?\s*\d{1,2}\s*[）)、.．]?\s*")


def _split_journal(text: str) -> str:
    """把粘在一行的会计分录拆成多行。

    上游把整份分录压成一行：
        `借：银行存款5100 贷：其他业务收入5100借：其他业务成本5000 贷：投资性房地产一一成本4742.25 …`
    每条分录是一个独立采分点（分录写错要扣分），所以必须拆开。
    """
    out: list[str] = []
    for line in text.split("\n"):
        # 同一行里有多条分录（「借…贷…借…贷…」）
        if len(re.findall(r"[借贷]\s*[：:]", line)) >= 2:
            parts = [p.strip() for p in JOURNAL_INLINE.split(line) if p.strip()]
            out.extend(parts)
        else:
            out.append(line)
    return "\n".join(out)


def _split_entries(text: str) -> list[str]:
    """把一串分录按「借…贷…」拆成一笔一笔。

    `借：银行存款5100；贷：其他业务收入5100；借：其他业务成本5000；贷：投资性房地产…`
    → 2 笔分录（每笔 = 1 个采分点）。
    """
    parts = [p.strip(" ；;") for p in re.split(r"[；;]", text) if p.strip(" ；;")]
    entries: list[str] = []
    cur: list[str] = []
    for p in parts:
        cur.append(p)
        # 一笔分录 = 一个「借」+ 一个（或多个）「贷」
        if re.match(r"^[借贷]\s*[：:]", p) and p.startswith("贷"):
            entries.append("；".join(cur))
            cur = []
    if cur:
        entries.append("；".join(cur))
    return [e for e in entries if len(e) >= 6]


def _clean(text: str) -> str:
    t = (text or "").replace("\\n", "\n")
    t = TRAILER.sub("", t)
    t = INLINE_SCORE.sub("", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def _split_numbered(text: str) -> list[str]:
    """按数字/中文数字编号段切成条目（≥2 段才认）。"""
    for seg_re in (SEG_ARABIC, SEG_CN):
        marks = list(seg_re.finditer(text))
        if len(marks) >= 2:
            out: list[str] = []
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                seg = text[m.end(): end].strip(" \n、。;；：:")
                if len(seg) >= 6:
                    out.append(seg)
            if len(out) >= 2:
                return out
    return []


def _split_by_lead(text: str) -> list[str]:
    hits = list(LEAD_RE.finditer(text))
    if len(hits) < 2:
        return []
    out: list[str] = []
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        seg = text[m.start(): end].strip(" \n、。;；")
        if len(seg) >= 8:
            out.append(seg)
    return out


def _split_lines(text: str) -> list[str]:
    parts = [p.strip(" \n、。;；：:") for p in re.split(r"[\n；;]+", text)]
    return [p for p in parts if len(p) >= 6]


# ---------------------------------------------------------------- 申论

def shenlun_points(q: Question) -> list[str]:
    """申论：参考答案本身就是分条要点 → 直接拆。"""
    text = _clean(q.answer or "")
    if not text:
        return []
    pts = _split_numbered(text)
    if len(pts) >= 2:
        return pts
    pts = _split_by_lead(text)
    if len(pts) >= 2:
        return pts
    # 段落式（每段一个要点，段内用分号隔开）
    paras = [p.strip() for p in text.split("\n") if len(p.strip()) >= 10]
    if len(paras) >= 2:
        return paras
    # 单段但分号多 → 按分号切
    semi = [p.strip(" 。；;") for p in re.split(r"[；;]", text) if len(p.strip()) >= 10]
    if len(semi) >= 3:
        return semi
    # 连续句式（无编号、无分号、只有句号）→ 按句号切
    sents = [s.strip(" 。；;") for s in re.split(r"(?<=。)", text) if len(s.strip()) >= 12]
    if len(sents) >= 2:
        return sents
    # 单段长答案 → 按「；」和句号混合切
    if len(text) >= 40:
        mixed = [s.strip(" 。；;") for s in re.split(r"[；;。]", text) if len(s.strip()) >= 12]
        if len(mixed) >= 2:
            return mixed
    # 「一、xxx；二、yyy；」——**顿号分隔**（上游排版常见）。
    # 注意「一、」里的顿号本身是编号的一部分 → 先把编号去掉再切。
    stripped = re.sub(r"(?:^|(?<=[；;。]))\s*[一二三四五六七八九十]{1,3}\s*[、.．]\s*", "", text)
    dun = [s.strip(" 。；;、") for s in re.split(r"[；;。、]", stripped) if len(s.strip()) >= 4]
    if len(dun) >= 3:
        return dun
    # 单句答案（只有一个要点）→ 拆成「核心判断」「展开说明」两段
    if len(text) >= 30:
        comma = [s.strip(" 。；;、") for s in re.split(r"[，,]", text) if len(s.strip()) >= 10]
        if len(comma) >= 2:
            return comma
    return []


def shenlun_rubric_text(q: Question, items: list[dict]) -> str:
    lines = [
        f"公务员申论「{_clean_title(q)}」（满分 {float(q.score or 0):g} 分）逐条采分点评分细则。",
        "按下列采分点逐条对照给分（写到的点给分，没写到的点不给分；同一点写得多不额外加分，只按该点分值封顶）。",
        "",
        "【采分点】",
    ]
    for i, it in enumerate(items, start=1):
        lines.append(f"{i}. （{it['score']} 分）{it['point']}")
    lines += [
        "",
        "【总体评分档次】",
        "85%以上 = 绝大多数采分点都写到，且归纳准确、条理清晰；",
        "70%-85% = 主要采分点写到，个别遗漏或表述不准；",
        "55%-70% = 只写到部分要点，或要点空泛、脱离材料；",
        "55%以下 = 跑题、要点全错或严重超出字数限制。",
        "",
        "【通用扣分项】（与采分点并行检查，命中即扣）",
        "要点脱离给定材料、凭空发挥 → 该点不给分；",
        "抄材料原文未归纳成要点 → 该点只给一半分；",
        "超出题目字数限制 → 总分不超过 60%；",
        "字迹潦草、错别字多、语句不通 → 每个采分点酌情扣 10%~20%。",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- 会计中级

def chuji_points(q: Question) -> list[str]:
    """会计中级：计算题拆分录/算式步骤；简答题拆「结论 + 依据」。

    **不能只看 `raw.calc`** —— 经济法里大量「判断是否符合规定并说明理由」的
    题也带 `calc=True`，但它们的参考答案是**结论 + 依据**的一段话。
    判据用**答案形态**：含「借：/贷：」分录或含算式（`=` 号）→ 计算题；
    否则按简答题处理。
    """
    text = _clean(q.answer or "")
    if not text:
        return []
    has_journal = bool(re.search(r"[借贷]\s*[：:]", text))
    has_formula = "=" in text or "＝" in text
    is_calc = has_journal or has_formula

    if is_calc:
        # **先把粘连的借/贷拆开**（上游把整份分录压成一行：
        # `借：银行存款5100 贷：其他业务收入5100借：其他业务成本5000 …`）
        text = _split_journal(text)
        # **按「日期/环节」把分录归组** —— 一份分录有十几行，
        # 每行都当一个采分点的话，2 分的题会摊成 0.1 分/点，不可用。
        # 正确形态：一个「时点 + 该时点的全套分录」= 一个采分点。
        groups: list[list[str]] = []
        cur: list[str] = []
        for raw_line in text.split("\n"):
            line = raw_line.strip()
            if not line:
                continue
            is_entry = bool(JOURNAL_LINE.match(line))
            is_formula = ("=" in line or "＝" in line) and not is_entry
            if is_entry:
                cur.append(line)
            elif is_formula:
                if cur:
                    groups.append(cur)
                    cur = []
                groups.append([line])
            else:
                # 说明行（日期 / 「相关会计分录如下」/ 「账务处理如下」…）
                if cur:
                    groups.append(cur)
                    cur = []
                groups.append([line])
        if cur:
            groups.append(cur)
        # 合并「说明行 + 其后分录」
        merged: list[str] = []
        pending_head = ""
        for g in groups:
            head = g[0]
            if len(g) == 1 and not JOURNAL_LINE.match(head) and "=" not in head and "＝" not in head:
                pending_head = head
                continue
            body = "；".join(g)
            merged.append(f"{pending_head} {body}".strip() if pending_head else body)
            pending_head = ""
        if pending_head:
            merged.append(pending_head)
        steps = [s for s in merged if len(s) >= 6]
        if len(steps) >= 2:
            return steps
        # **整份分录没有时点标题**（如「借：银行存款5100 贷：… 借：…」）
        # → 按「一条 借 + 其后的 贷」拆成一笔分录 = 一个采分点
        if steps and steps[0].count("借") >= 2:
            pairs = _split_entries(steps[0])
            if len(pairs) >= 2:
                return pairs
        # 退化：按分号切
        semi = [p.strip() for p in re.split(r"[；;]", text) if len(p.strip()) >= 8]
        if len(semi) >= 2:
            return semi
        # 再退化：整段算式只有一个公式 → 保留一条（公式 + 结果已含在句子里）
        if has_formula:
            m = re.search(r"^(.*?[=＝].*)$", text, re.S)
            if m:
                one = m.group(1).strip()
                if len(one) >= 6:
                    return [one]
        return []

    # 简答题：一段话 → 拆成句
    sents = [s.strip(" 。；;") for s in re.split(r"[。；;]", text) if len(s.strip()) >= 8]
    if len(sents) >= 2:
        return sents
    # 退化：「结论。依据。」只有一段 → 按「，」切
    if len(text) >= 16:
        half = len(text) // 2
        return [text[:half].strip(" 。，,"), text[half:].strip(" 。，,")]
    return []


def chuji_rubric_text(q: Question, items: list[dict]) -> str:
    text = _clean(q.answer or "")
    is_calc = bool(re.search(r"[借贷]\s*[：:]", text)) or "=" in text or "＝" in text
    kind = "计算题" if is_calc else "简答题"
    lines = [
        f"会计职称{kind}「{_clean_title(q)}」（满分 {float(q.score or 0):g} 分）逐条采分点评分细则。",
        "按下列采分点逐条对照给分（写到的点给分，没写到的点不给分；同一点写得多不额外加分，只按该点分值封顶）。",
        "",
        "【采分点】",
    ]
    for i, it in enumerate(items, start=1):
        lines.append(f"{i}. （{it['score']} 分）{it['point']}")
    if is_calc:
        lines += [
            "",
            "【计算题判分口径】",
            "数值结果与参考答案一致得该点分；方法/公式正确但计算过程有笔误，结果正确可给该点满分；",
            "方法错误但后续步骤自洽 → 该点不给分，并指出方法错误；",
            "金额单位（元/万元）、正负号、借贷方向写错 → 该点不给分或减半；",
            "分录科目名称用错 → 该点不给分并在评语里指出正确科目。",
        ]
    else:
        lines += [
            "",
            "【简答题判分口径】",
            "结论与参考答案一致 → 结论分给满；结论正确但依据不完整 → 依据分减半；",
            "结论错误 → 总分不超过 40%；",
            "依据引用了正确法条/准则但表述不准 → 依据分给一半；",
            "空泛而谈、没有结合题干条件 → 每个采分点酌情扣 20%~30%。",
        ]
    lines += [
        "",
        "【总体评分档次】",
        "85%以上 = 采分点基本全覆盖且表述规范；",
        "70%-85% = 主要采分点写到，个别遗漏或表述不准；",
        "55%-70% = 只答出部分要点；55%以下 = 结论错误或答非所问。",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- 考研写作

# 管综写作（56=论证有效性分析 / 57=论说文）、英二（47=小作文 / 48=大作文）
GZ_ARGUMENT = [
    ("准确界定核心概念，并指出概念前后不一致或偷换概念之处", 20),
    ("指出论证中的逻辑错误（如以偏概全、因果倒置、滑坡推理、自相矛盾、诉诸权威/情感等）", 25),
    ("指出论据不成立或不充分（数据不可靠、证据无关、以假设为结论）", 20),
    ("指出结论不成立或条件不充分（即使前提为真也无法推出结论）", 20),
    ("表述清晰、结构完整、字数与字数限制符合要求", 15),
]
GZ_ARTICLE = [
    ("立意准确，紧扣题目给定的材料与命题方向", 15),
    ("论证结构完整（论点明确、论据支撑、分段清晰）", 20),
    ("论据充分且与分析论证结合（结合材料中的事实、数据、案例展开）", 30),
    ("分析深入，能提出有针对性的解决思路或结论", 20),
    ("语言表达规范、字数与字数限制符合要求", 15),
]
EN2_SMALL = [
    ("写作目的与格式正确（邮件/便条/建议信等的称呼、开头、结尾齐全）", 25),
    ("内容要点完整（题目要求的两项任务都写到）", 35),
    ("语言基本正确、句式通顺、少语法错误", 25),
    ("语气得体、符合与对方的身份关系", 15),
]
EN2_BIG = [
    ("图表/图画描述准确（数据、趋势、对比关系无遗漏无错误）", 35),
    ("解读与评论有依据（由描述推出结论，不主观臆断）", 25),
    ("评论有自己的分析或建议，不是简单复述", 25),
    ("语言基本正确、句式通现、衔接自然", 15),
]


def kaoyan_points(q: Question) -> list[str]:
    """考研写作：答案固定是按题号取的那套标准 → 直接展开成条目。

    英二作文的 `answer` 是范文 → 按「内容 / 结构 / 语言」三块给要点。
    """
    subject = q.module.subject.code if q.module and q.module.subject else ""
    if subject == "gz199":
        table = GZ_ARGUMENT if q.number == 56 else GZ_ARTICLE
        return [f"{p}" for p, _ in table]
    if subject == "en2":
        table = EN2_SMALL if q.number == 47 else EN2_BIG
        return [f"{p}" for p, _ in table]
    return []


def kaoyan_rubric_text(q: Question, items: list[dict]) -> str:
    subject = q.module.subject.code if q.module and q.module.subject else ""
    name = {"gz199": "管理类联考写作", "en2": "考研英语（二）写作"}.get(subject, "写作")
    lines = [
        f"考研{name}「{_clean_title(q)}」（满分 {float(q.score or 0):g} 分）评分细则。",
        "按下列要点逐条对照给分（写到的点给分，没写到的点不给分；同一点写得多不额外加分，只按该点分值封顶）。",
        "",
        "【要点】",
    ]
    for i, it in enumerate(items, start=1):
        lines.append(f"{i}. （{it['score']} 分）{it['point']}")
    lines += [
        "",
        "【通用扣分项】（与要点并行检查，命中即扣）",
        "跑题或偏题 → 总分不超过 50%；",
        "字数不足要求 → 每个要点酌情扣 10%~20%；",
        "抄材料/范文原文没有自己的分析 → 对应要点只给一半分；",
        "存在明显语法错误或用词错误导致理解困难 → 语言类要点减半；",
        "卷面不整洁、涂改过多 → 酌情扣 5 分。",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- 分配与工具

def _title(q: Question) -> str:
    raw = q.raw or {}
    for k in ("title", "paper"):
        v = raw.get(k)
        if v:
            return str(v)[:40]
    # `raw.kp` / `raw.module` 在会计域是**列表**（知识点目录）→ 拼成可读标题
    for k in ("kp", "module"):
        v = raw.get(k)
        if isinstance(v, (list, tuple)):
            if v:
                return " / ".join(str(x) for x in list(v)[:3])[:40]
        elif v:
            return str(v)[:40]
    stem = (q.stem or "").replace("\n", " ")
    return stem[:40]


def split_point(text: str, limit: int = 220) -> list[str]:
    """采分点过长 → **按句末切成子采分点**（不切半句，也不丢内容）。

    实现收敛到 `app/core/rubric_split.py`（**唯一事实源**）。

    旧实现自己写的切句正则 `[^。！？；\n]*[。！？；]?[^。！？；\n]*` 是
    **贪婪**的 —— 句末标点会被下一段正文吞掉，于是「按句切」从来没切过，
    最后落到 `buf[:limit]` 的硬截断兜底（全库审计：45 条 ≥215 字的采分点
    里 35 条句中被砍断）。
    """
    return split_points_by_length(text, limit)


def allocate(points: list[str], total: float) -> list[dict]:
    """按「条数」把满分均分到各采分点（保留一位小数，最后一条补齐）。

    **过长的采分点先按句切小**（`split_point`）—— 宁可多点少分，
    也不要给 AI 阅卷一句被硬切的残句。
    """
    if not points:
        return []
    total = round(float(total or 0), 1)
    flat: list[str] = []
    for p in points:
        flat.extend(split_point(p))
    if not flat:
        return []
    per = round(total / len(flat), 1)
    vals = [per] * len(flat)
    vals[-1] = round(total - per * (len(flat) - 1), 1)
    return [{"point": p, "score": v} for p, v in zip(flat, vals)]


def _clean_title(q: Question) -> str:
    """rubric 标题：去掉 markdown 记号与截断。"""
    raw = q.raw or {}
    for k in ("title", "paper"):
        v = raw.get(k)
        if v:
            return re.sub(r"[*#`]", "", str(v))[:36]
    for k in ("kp", "module"):
        v = raw.get(k)
        if isinstance(v, (list, tuple)):
            if v:
                return " / ".join(re.sub(r"[*#`]", "", str(x)) for x in list(v)[:3])[:36]
        elif v:
            return re.sub(r"[*#`]", "", str(v))[:36]
    stem = re.sub(r"[*#`]", "", (q.stem or "").replace("\n", " "))
    return stem[:36]


SPLITTERS = {
    "shenlun": shenlun_points,
    "chuji": chuji_points,
    "kaoyan": kaoyan_points,
}
TEXT_BUILDERS = {
    "shenlun": shenlun_rubric_text,
    "chuji": chuji_rubric_text,
    "kaoyan": kaoyan_rubric_text,
}
# 采分点数量下限：**计算题只要求 1 个点**（一道 1 分的算式题，
# 参考答案就一个式子 —— 拆成 2 个点反而是编造）。
MIN_POINTS = {"shenlun": 2, "chuji": 1, "kaoyan": 2}


async def llm_points(q: Question, kind: str, cfg: dict) -> list[str]:
    """LLM 兜底：把参考答案重写成可逐条判分的要点。

    **参考答案为空时**（申论里 31 道 2026 江苏/湖北等新卷的题还没答案），
    改成「按题面 + 答题要求推断该写什么」——这正是出题人想要的采分点。
    """
    text = (q.answer or "")[:2500]
    stem = (q.stem or "")[:1200]
    if text.strip():
        prompt = (
            "下面是考试主观题的「参考答案」。请把它拆成 3~7 条**可逐条判分**的采分点，"
            "每条以「应该写到什么程度」的形式表述，不要照抄原文长句。\n"
            "只输出 JSON 数组，形如 [\"要点1\", \"要点2\"]，每条 15~60 字，不要 markdown 代码块。\n\n"
            f"参考答案：\n{text}"
        )
    else:
        prompt = (
            "下面是考试主观题的「题目」，它还没有参考答案。"
            "请根据题目和作答要求，推断这道题**应该答到哪些方面**才能拿分，"
            "拆成 3~6 条可逐条判分的采分点，每条以「应该写到什么程度」的形式表述。\n"
            "只输出 JSON 数组，形如 [\"要点1\", \"要点2\"]，每条 15~60 字，不要 markdown 代码块。\n\n"
            f"题目：\n{stem}"
        )
    try:
        out = await chat_complete(
            [{"role": "system", "content": "你是阅卷专家助手。"},
             {"role": "user", "content": prompt}],
            cfg, temperature=0.2, timeout=120,
        )
    except Exception:  # noqa: BLE001
        return []
    m = re.search(r"\[.*\]", out, re.S)
    if not m:
        return []
    try:
        arr = json.loads(m.group(0))
    except ValueError:
        return []
    return [str(x).strip() for x in arr if str(x).strip()]


async def build_for(domain: str, session, cfg: dict, use_llm: bool, rebuild: bool,
                   dry: bool = False) -> tuple[int, int, int]:
    spec = DOMAINS[domain]
    kind = spec["kind"]
    subjects = session.scalars(
        select(Subject).where(Subject.code.in_(spec["subjects"]))
    ).all()
    subject_ids = [s.id for s in subjects]
    mods = session.scalars(select(Module).where(Module.subject_id.in_(subject_ids))).all()
    mod_ids = [m.id for m in mods]
    qs = session.scalars(
        select(Question).where(Question.module_id.in_(mod_ids), Question.qtype == "essay")
    ).all()
    # 模块过滤
    if kind == "chuji":
        qs = [q for q in qs if q.module.code.startswith("cj_")]
    else:
        keep = set(spec["modules"])
        qs = [q for q in qs if q.module.code in keep]

    todo = [q for q in qs if rebuild or not (q.raw or {}).get("rubric_text")]
    print(f"[{domain}] {spec['title']}：主观题 {len(qs)} 道，待生成 {len(todo)} 道")
    splitter = SPLITTERS[kind]
    builder = TEXT_BUILDERS[kind]
    min_pts = MIN_POINTS[kind]
    sem = asyncio.Semaphore(CONCURRENCY)

    async def one(q: Question) -> list[str]:
        pts = splitter(q)
        if len(pts) < min_pts and use_llm and llm_ready(cfg):
            got = await llm_points(q, kind, cfg)
            if len(got) >= min_pts:
                pts = got
        return pts

    ok = 0
    done = 0
    for i in range(0, len(todo), BATCH):
        chunk = todo[i: i + BATCH]
        results = await asyncio.gather(*(one(q) for q in chunk))
        for q, pts in zip(chunk, results):
            if len(pts) < min_pts:
                continue
            items = allocate(pts, q.score)
            if not items:
                continue
            raw = dict(q.raw or {})
            raw["rubric_points"] = items
            raw["rubric_text"] = builder(q, items)
            q.raw = raw
            ok += 1
        if not dry:
            session.commit()
        else:
            session.flush()
        done += len(chunk)
        print(f"  进度 {done}/{len(todo)}，已生成 {ok} 道")
    return len(qs), ok, len(todo)


async def main(dry: bool, domain: str | None, use_llm: bool, rebuild: bool) -> None:
    domains = [domain] if domain else list(DOMAINS)
    with SessionLocal() as session:
        cfg = get_llm_config(session)
        total_ok = 0
        for d in domains:
            _, ok, _ = await build_for(d, session, cfg, use_llm, rebuild, dry=dry)
            total_ok += ok
        if dry:
            session.rollback()
            print(f"（dry-run，未提交）共生成 {total_ok} 道")
        else:
            session.commit()
            print(f"已提交，共生成 {total_ok} 道 rubric")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--domain", choices=sorted(DOMAINS))
    ap.add_argument("--no-llm", action="store_true", help="只用规则，不调 LLM")
    ap.add_argument("--rebuild", action="store_true", help="重算已有 rubric")
    args = ap.parse_args()
    asyncio.run(main(args.dry, args.domain, not args.no_llm, args.rebuild))
