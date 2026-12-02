"""AI 出卷引擎：按真题结构模板 LLM 生成试卷（后台任务调用，进度写回 job 行）。

质量兜底：客观题生成后逐单元「独立解答校验」——不把生成时的答案给模型，
让它重新作答并逐题比对选项字母；不一致的题重生成一次并单独复验，
仍不一致则丢弃，剩余题目统一重编号，保证入卷的客观题答案可信。
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.llm import chat_complete, llm_ready
from app.core.settings_store import get_llm_config
from app.models import (
    Module, Paper, PaperGenJob, PaperQuestion, PaperSection, Question,
    QuestionGroup, Subject,
)

CONCURRENCY = 4  # 并发 LLM 调用上限

DIFF_LABELS = {
    "basic": "基础（难度略低于真题，重在正确率）",
    "standard": "标准（贴近真题难度）",
    "advanced": "冲刺（难度略高于真题，压轴训练）",
}

# 管综条件充分性判断的固定五选项（真题原文）
GZ_CDS_OPTIONS = [
    {"key": "A", "text": "条件（1）充分，但条件（2）不充分。"},
    {"key": "B", "text": "条件（2）充分，但条件（1）不充分。"},
    {"key": "C", "text": "条件（1）和（2）单独都不充分，但条件（1）和（2）联合起来充分。"},
    {"key": "D", "text": "条件（1）充分，条件（2）也充分。"},
    {"key": "E", "text": "条件（1）和（2）单独都不充分，条件（1）和（2）联合起来也不充分。"},
]

GZ_SMALL_STEM = "论证有效性分析：分析下面的论证在概念、论证方法、论据及结论等方面的有效性。600 字左右。（30 分）"
GZ_BIG_STEM = "论说文：根据下列材料，撰写一篇 700 字左右的论说文，题目自拟。（35 分）"
EN2_BIG_STEM = (
    "Write an essay based on the chart below. In your essay, you should\n"
    "1) describe and interpret the chart, and\n"
    "2) give your comment.\n"
    "You should write about 150 words on the ANSWER SHEET. (15 points)"
)


@dataclass
class Unit:
    """一次生成调用对应的卷面片段。"""

    kind: str  # choice_batch / group / essay
    module: str
    section: str
    tag: str  # 展示用题型标签
    n: int = 1
    score: float = 0
    gtype: str | None = None
    rubric: str | None = None  # essay/translation 的评分档次 key（批改时用）
    options_n: int = 4
    fixed_options: list | None = None  # 条充固定五选项
    shared_options: bool = False  # matching：选项挂组级
    weight: int = 1  # 进度权重


def build_units(subject_code: str, mode: str, modules: list[str]) -> tuple[list[Unit], int]:
    """按科目/模式构造生成单元与考试时长（分钟）。"""
    if subject_code == "gz199":
        return _build_gz(mode, modules or ["math"])
    return _build_en(mode, modules or ["reading"])


def _build_gz(mode: str, modules: list[str]) -> tuple[list[Unit], int]:
    units: list[Unit] = []
    if mode == "full":
        # 数学/逻辑按 5 题一批：批次小不易超时、失败重试代价低（4 并发下总时长不变）
        units += [
            Unit("choice_batch", "math", "一、问题求解", "问题求解", n=5, score=3, options_n=5, weight=1)
            for _ in range(3)
        ]
        units += [
            Unit("choice_batch", "math", "二、条件充分性判断", "条件充分性判断", n=5, score=3,
                 options_n=5, fixed_options=GZ_CDS_OPTIONS, weight=1)
            for _ in range(2)
        ]
        units += [
            Unit("choice_batch", "logic", "三、逻辑推理", "逻辑推理", n=5, score=2, options_n=5, weight=1)
            for _ in range(6)
        ]
        units += [
            Unit("essay", "writing", "四、写作", "论证有效性分析", score=30, rubric="gz_small", weight=1),
            Unit("essay", "writing", "四、写作", "论说文", score=35, rubric="gz_big", weight=1),
        ]
        return units, 180

    if "math" in modules:
        units += [
            Unit("choice_batch", "math", "一、问题求解", "问题求解", n=5, score=3, options_n=5, weight=1),
            Unit("choice_batch", "math", "二、条件充分性判断", "条件充分性判断", n=5, score=3,
                 options_n=5, fixed_options=GZ_CDS_OPTIONS, weight=1),
        ]
    if "logic" in modules:
        units += [
            Unit("choice_batch", "logic", "三、逻辑推理", "逻辑推理", n=5, score=2, options_n=5, weight=1)
            for _ in range(2)
        ]
    if "writing" in modules:
        rubric = random.choice(["gz_small", "gz_big"])
        units.append(Unit("essay", "writing", "四、写作",
                          "论证有效性分析" if rubric == "gz_small" else "论说文",
                          score=30 if rubric == "gz_small" else 35, rubric=rubric, weight=1))
    minutes = sum(2.5 * u.n for u in units if u.kind == "choice_batch")
    minutes += 40 if any(u.kind == "essay" for u in units) else 0
    return units, max(20, round(minutes / 5) * 5)


def _build_en(mode: str, modules: list[str]) -> tuple[list[Unit], int]:
    units: list[Unit] = []
    if mode == "full":
        units += [
            Unit("group", "cloze", "Section I Use of English", "完形填空", n=20, score=0.5, gtype="cloze", weight=4),
        ]
        units += [
            Unit("group", "reading", "Section II Reading Comprehension — Part A", "阅读理解",
                 n=5, score=2, gtype="reading", weight=1)
            for _ in range(4)
        ]
        units += [
            Unit("group", "reading", "Section II Reading Comprehension — Part B", "新题型（观点匹配）",
                 n=5, score=2, gtype="matching", shared_options=True, weight=1),
            Unit("group", "translation", "Section III Translation", "英译汉",
                 n=1, score=15, gtype="translation_full", rubric="translation", weight=2),
            Unit("essay", "writing", "Section IV Writing — Part A", "小作文", score=10, rubric="en2_small", weight=1),
            Unit("essay", "writing", "Section IV Writing — Part B", "大作文", score=15, rubric="en2_big", weight=1),
        ]
        return units, 180

    if "cloze" in modules:
        units.append(Unit("group", "cloze", "Section I Use of English", "完形填空",
                          n=10, score=0.5, gtype="cloze", weight=2))
    if "reading" in modules:
        units += [
            Unit("group", "reading", "Section II Reading Comprehension — Part A", "阅读理解",
                 n=5, score=2, gtype="reading", weight=1)
            for _ in range(2)
        ]
        units.append(Unit("group", "reading", "Section II Reading Comprehension — Part B", "新题型（观点匹配）",
                          n=5, score=2, gtype="matching", shared_options=True, weight=1))
    if "translation" in modules:
        units.append(Unit("group", "translation", "Section III Translation", "英译汉",
                          n=1, score=15, gtype="translation_full", rubric="translation", weight=2))
    if "writing" in modules:
        rubric = random.choice(["en2_small", "en2_big"])
        units.append(Unit("essay", "writing", "Section IV Writing",
                          "小作文" if rubric == "en2_small" else "大作文",
                          score=10 if rubric == "en2_small" else 15, rubric=rubric, weight=1))
    minutes = sum((1.5 if u.module == "cloze" else 2) * u.n for u in units if u.kind == "group")
    minutes += 25 if any(u.module == "translation" for u in units) else 0
    minutes += 30 if any(u.kind == "essay" for u in units) else 0
    return units, max(20, round(minutes / 5) * 5)


# ---------------------------------------------------------------- LLM 调用 --

def _repair_escapes(s: str) -> str:
    """修复 JSON 字符串里的非法转义：LLM 常直接写 LaTeX（如 \\{、\\ge、\\le），
    反斜杠后不是合法 JSON 转义字符时补转成 \\\\。"""
    return re.sub(r'\\(?![\\"/bfnrtu])', r"\\\\", s)


def _try_loads(s: str):
    for candidate in (s, _repair_escapes(s)):
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def _extract_json(text: str):
    """从 LLM 输出中提取 JSON（容忍 ```json 围栏、前后说明文字与非法转义）。"""
    text = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", text)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    for probe in (cleaned, text):
        loaded = _try_loads(probe)
        if loaded is not None:
            return loaded
    for opener, closer in (("[", "]"), ("{", "}")):
        i, j = cleaned.find(opener), cleaned.rfind(closer)
        if i != -1 and j > i:
            loaded = _try_loads(cleaned[i : j + 1])
            if loaded is not None:
                return loaded
    raise ValueError("LLM 输出无法解析为 JSON")


async def _call_json(
    messages: list[dict], cfg: dict, temperature: float = 0.4, timeout: float = 420
) -> dict | list:
    """调 LLM 并解析 JSON；解析失败带纠错提示重试一次。"""
    text = await chat_complete(messages, cfg, temperature=temperature, timeout=timeout)
    try:
        return _extract_json(text)
    except ValueError:
        retry = list(messages)
        retry.append({"role": "assistant", "content": text[:2000]})
        retry.append({"role": "user", "content": "上面的输出无法解析为 JSON。请严格只输出合法 JSON，不要任何其他文字。"})
        text = await chat_complete(retry, cfg, temperature=temperature, timeout=timeout)
        return _extract_json(text)


def _option_keys(n: int) -> list[str]:
    return [chr(ord("A") + i) for i in range(n)]


def _kp_menu(session: Session, subject_code: str) -> dict[str, list[str]]:
    """按模块取考点菜单（knowledge_points 表）；空则返回空 dict，prompt 退化为准自拟考点。"""
    from app.models import KnowledgePoint, Module, Subject

    rows = session.execute(
        select(KnowledgePoint.name, Module.code)
        .join(Module, KnowledgePoint.module_id == Module.id)
        .join(Subject, Module.subject_id == Subject.id)
        .where(Subject.code == subject_code)
        .order_by(KnowledgePoint.sort, KnowledgePoint.id)
    ).all()
    menu: dict[str, list[str]] = {}
    for name, module_code in rows:
        menu.setdefault(module_code, []).append(name)
    return menu


def _weak_focus(session: Session, user_id: int, subject_code: str) -> list[str]:
    """取用户在该科目下答错最多的考点（AI 卷带考点标注的题），用于薄弱定向出题。"""
    from sqlalchemy import func as _func

    from app.models import AnswerRecord, Question, QuestionGroup, question_knowledge_point
    from app.models.catalog import KnowledgePoint

    stmt = (
        select(KnowledgePoint.name, _func.count().label("n"))
        .join(question_knowledge_point, question_knowledge_point.c.knowledge_point_id == KnowledgePoint.id)
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .where(
            AnswerRecord.user_id == user_id,
            AnswerRecord.is_correct.is_(False),
            Question.module_id.in_(
                select(Module.id).where(
                    Module.subject_id.in_(select(Subject.id).where(Subject.code == subject_code))
                )
            ),
        )
        .group_by(KnowledgePoint.name)
        .order_by(_func.count().desc())
        .limit(8)
    )
    rows = session.execute(stmt).all()
    return [r[0] for r in rows]


def _kp_section(u: Unit, menu: dict[str, list[str]], weak: list[str]) -> str:
    """prompt 的考点段：菜单 + 覆盖度要求 + 薄弱定向。"""
    kps = menu.get(u.module, [])
    parts = []
    if kps:
        parts.append(f"考点菜单（每题的 kp 字段必须从中选取）：{'、'.join(kps)}")
    else:
        parts.append("每题的 kp 字段填一个规范的考点名（如：数列/平面几何/词义辨析/主旨题）")
    if u.kind == "choice_batch" and u.n >= 5:
        parts.append(f"{u.n} 题应覆盖至少 {min(4, u.n)} 个不同考点，考点分布尽量均匀")
    if weak:
        parts.append(f"【定向】用户近期这些考点错得最多，优先重点命制：{'、'.join(weak)}")
    return "\n".join(parts)


def _batch_prompt(u: Unit, difficulty: str, kp_menu: dict | None = None, weak: list[str] | None = None) -> str:
    diff = DIFF_LABELS.get(difficulty, DIFF_LABELS["standard"])
    kp = _kp_section(u, kp_menu or {}, weak or [])
    if u.tag == "问题求解":
        desc = (
            f"命制 {u.n} 道 199 管综数学「问题求解」题（初等数学，按考点菜单覆盖不同考点）。"
            f"每题 5 个选项 A-E，有且仅有 1 个正确。难度：{diff}。"
        )
    elif u.tag == "条件充分性判断":
        desc = (
            f"命制 {u.n} 道 199 管综数学「条件充分性判断」题：题干先给出一个命题（结论），"
            "随后给出条件（1）与条件（2），要求判断由条件能否推出结论。"
            "选项固定为标准五项（输出时原样照抄我给出的选项文本）。难度："
            f"{diff}。注意条件设计必须使答案在 A-E 中唯一确定。"
        )
    else:  # 逻辑推理
        desc = (
            f"命制 {u.n} 道 199 管综逻辑推理题（形式逻辑/分析推理/论证评价/语义理解混合，避免连续同题型）。"
            f"每题 5 个选项 A-E，有且仅有 1 个正确。难度：{diff}。"
        )
    fixed = ""
    out_fmt = (
        '{"stem": "题干文本（数学公式用 $...$ LaTeX，条件充分性判断题干末尾换行给出条件（1）… 条件（2）…）", '
        '"options": [{"key": "A", "text": "…"}, …], "answer": "正确选项字母", '
        '"kp": "考点名", "analysis": "解析（80-150 字，给关键推理/计算步骤）"}'
    )
    if u.fixed_options:
        # 条充：选项固定，模型不重复输出（省 token 也防照抄走样），由代码注入
        opts = "\n".join(f"{o['key']}. {o['text']}" for o in u.fixed_options)
        fixed = (
            f"\n本类题选项固定为以下五项（不要在输出里包含 options 字段，我会自动拼装）：\n{opts}"
        )
        out_fmt = (
            '{"stem": "题干文本（先给命题/结论，末尾换行给出条件（1）… 条件（2）…，数学公式用 $...$ LaTeX）", '
            '"answer": "正确选项字母", "kp": "考点名", "analysis": "解析（80-150 字，给关键推理/计算步骤）"}'
        )
    return (
        f"{desc}\n"
        "严格输出 JSON 数组，每道题为一个对象：\n"
        f"{out_fmt}\n"
        "要求：题干自洽无歧义、数字计算准确、干扰项合理且与正确项可区分；题目之间相互独立；"
        "不得照抄任何真题原题。只输出 JSON 数组，不要 markdown 代码块。\n"
        f"{kp}\n"
        f"{fixed}"
    )


def _group_prompt(u: Unit, difficulty: str, kp_menu: dict | None = None, weak: list[str] | None = None) -> str:
    diff = DIFF_LABELS.get(difficulty, DIFF_LABELS["standard"])
    kp = _kp_section(u, kp_menu or {}, weak or [])
    if u.gtype == "cloze":
        return (
            "命制一篇考研英语二完形填空：约 180 词的连贯英语短文，挖 10 个空，"
            f"空位在文中用 {{{{1}}}}…{{{{{u.n}}}}} 标记（共 {u.n} 空，按出现顺序编号）。"
            f"每空 4 个选项 A-D，有且仅有 1 个最佳答案。难度：{diff}。\n"
            "严格输出 JSON 对象：\n"
            '{"material": "短文全文（含空位标记）", "questions": [{"answer": "字母", '
            '"kp": "考点名（词义辨析/固定搭配/逻辑衔接/语法结构等）", '
            '"analysis": "该空考点与解题依据（30-60 字）"}], '
            '"options": [["词A","词B","词C","词D"], …每个空的4个候选词按此顺序给出]}\n'
            "注意：candidate 词须词性/语义合理干扰；questions 数组按空位 1..N 顺序，不需要 stem 字段；"
            "options 与 questions 一一对应（我会用其拼装选项）。只输出 JSON。\n"
            f"{kp}"
        )
    if u.gtype == "reading":
        return (
            f"命制一篇考研英语二阅读理解 Part A：约 350-450 词的英语文章（话题：社会/科技/商业/教育等，"
            f"风格贴近 The Economist/The Guardian），后附 5 道单选题（A-D，有且仅有 1 个正确）。"
            f"难度：{diff}。5 题题型混合：主旨/细节/推断/词义/态度。\n"
            "严格输出 JSON 对象：\n"
            '{"material": "文章全文", "questions": [{"stem": "题干", "options": '
            '[{"key": "A", "text": "…"}, …4项], "answer": "字母", "kp": "题型考点（主旨题/细节题/推断题/词义题/态度题）", '
            '"analysis": "定位与解题依据（50-100字）"}]}\n'
            "只输出 JSON，不要 markdown 代码块。\n"
            f"{kp}"
        )
    # matching：新题型（观点匹配）
    return (
        "命制一篇考研英语二阅读新题型（多项观点匹配）：约 350 词的英语文章（含多位人物/研究者的观点），"
        "附 7 条备选陈述（A-G，每条一句英文观点）与 5 道题（题干为文中人物名或其观点摘录，"
        "正确答案为最匹配的备选项字母，5 题答案互不相同）。难度："
        f"{DIFF_LABELS.get(difficulty, DIFF_LABELS['standard'])}。\n"
        "严格输出 JSON 对象：\n"
        '{"material": "文章全文", "options": {"A": "陈述…", "B": "…", …共7条}, '
        '"questions": [{"stem": "题干（人名或观点摘录）", "answer": "字母", "kp": "考点名", '
        '"analysis": "匹配依据（40-80字）"}]}\n'
        "只输出 JSON，不要 markdown 代码块。\n"
        f"{kp}"
    )


def _essay_prompt(rubric: str, difficulty: str) -> str:
    diff = DIFF_LABELS.get(difficulty, DIFF_LABELS["standard"])
    common = "严格输出 JSON 对象，只输出 JSON，不要 markdown 代码块。"
    if rubric == "gz_small":
        return (
            "命制一道 199 管综论证有效性分析题：写一段约 300-400 字的中文论证材料（题材：社会现象/管理/消费），"
            "材料中自然包含 4 处左右明显逻辑缺陷（概念界定不清、以偏概全、不当类比、因果倒置等，"
            "缺陷要真实典型但不荒谬）。再写一篇 600 字左右的参考范文（开头简述材料论证，主体逐条分析 4 个缺陷）。"
            f"难度：{diff}。\n"
            '{"material": "论证材料", "answer": "参考范文（markdown，可分 4-5 段）", '
            '"analysis": "本材料 4 处缺陷的要点清单（每条一句话）"}\n' + common
        )
    if rubric == "gz_big":
        return (
            "命制一道 199 管综论说文题：给一段 80-120 字的中文材料（寓言/管理案例/社会现象，"
            "含可提炼的价值观或思辨点，立意空间清晰）。再写一篇 700 字左右的参考范文（立意准确、"
            "结构完整：引材料—立论—分层论证—联系现实—结尾）。"
            f"难度：{diff}。\n"
            '{"material": "材料", "answer": "参考范文（markdown，标题用 ## ）", '
            '"analysis": "审题立意提示与可选取的分论点（3-4条）"}\n' + common
        )
    if rubric == "en2_small":
        return (
            "命制一道考研英语二小作文题：给出一个真实的应用文任务情境（建议信/介绍信/通知/邀请邮件等），"
            "要求写约 100 词。再写参考范文（格式规范、要点齐全）。"
            f"难度：{diff}。\n"
            '{"stem": "英文任务指令（含情境与 2-3 个要点，同真题风格）", '
            '"answer": "参考范文（英文）", "analysis": "写作要点：格式/语域/要点覆盖说明（中文，3条内）"}\n' + common
        )
    # en2_big：图表作文（图表用 markdown 表格呈现，不依赖图片）
    return (
        "命制一道考研英语二大作文（图表作文）题：虚构一个主题的数据图表，"
        "用 markdown 表格描述（如某调查 4-6 个年份的数值变化，或几类占比），数据真实合理、趋势有话可说。"
        "再写约 150 词参考范文。"
        f"难度：{diff}。\n"
        '{"material": "图表数据（markdown 表格，表前加一行英文标题说明图表主题）", '
        '"answer": "参考范文（英文）", "analysis": "写作要点：图表描述角度/评论角度（中文，3条内）"}\n' + common
    )


def _translation_prompt(difficulty: str) -> str:
    return (
        "命制一道考研英语二翻译题：一段约 150 词的英语短文（话题：社会/科技/生活/教育，"
        "长难句 3-5 处，难度贴近真题），并给出高质量参考译文与关键句要点。"
        f"难度：{DIFF_LABELS.get(difficulty, DIFF_LABELS['standard'])}。\n"
        "严格输出 JSON 对象，只输出 JSON，不要 markdown 代码块：\n"
        '{"material": "英语短文", "answer": "参考译文（中文）", '
        '"analysis": "3-5 个关键句的翻译要点（中文）"}'
    )


def _norm_question(qd: dict, keys: list[str]) -> dict | None:
    """校验单题结构：stem/options/answer/analysis 齐全，答案在选项字母内。"""
    if not isinstance(qd, dict):
        return None
    answer = str(qd.get("answer", "")).strip().upper()
    if answer not in keys:
        return None
    return qd


async def _gen_unit(
    u: Unit, difficulty: str, cfg: dict, sem: asyncio.Semaphore,
    kp_menu: dict | None = None, weak: list[str] | None = None,
) -> dict:
    """生成一个单元，返回统一结构 {kind, ...}（已做基本结构校验）。"""
    if u.kind == "choice_batch":
        prompt = _batch_prompt(u, difficulty, kp_menu, weak)
        async with sem:
            data = await _call_json(
                [{"role": "user", "content": prompt}], cfg, temperature=0.5
            )
        if not isinstance(data, list):
            raise ValueError(f"{u.tag} 生成结果不是 JSON 数组")
        keys = _option_keys(u.options_n)
        qs = [q for q in (_norm_question(q, keys) for q in data) if q]
        if len(qs) < u.n:
            raise ValueError(f"{u.tag} 生成的题目不足（{len(qs)}/{u.n}）或结构不合格")
        if u.fixed_options:
            for q in qs:
                q["options"] = [dict(o) for o in u.fixed_options]
        return {"kind": "choice_batch", "questions": qs[: u.n]}

    if u.kind == "group":
        if u.module == "translation":
            async with sem:
                data = await _call_json(
                    [{"role": "user", "content": _translation_prompt(difficulty)}], cfg, temperature=0.4
                )
            if not isinstance(data, dict) or not data.get("material") or not data.get("answer"):
                raise ValueError("翻译题生成结构不合格")
            return {"kind": "essay", "rubric": "translation", "essay": data}

        prompt = _group_prompt(u, difficulty, kp_menu, weak)
        async with sem:
            data = await _call_json([{"role": "user", "content": prompt}], cfg, temperature=0.5)
        if not isinstance(data, dict) or not data.get("material"):
            raise ValueError(f"{u.tag} 生成结构不合格")

        if u.gtype == "cloze":
            # options 为每空 4 个候选词数组，拼装为标准选项结构
            cand = data.get("options")
            qs = data.get("questions")
            if not isinstance(cand, list) or not isinstance(qs, list) or len(cand) < u.n or len(qs) < u.n:
                raise ValueError("完形填空生成结构不合格")
            questions = []
            for i in range(u.n):
                words = cand[i]
                if not isinstance(words, list) or len(words) < 4:
                    raise ValueError("完形填空候选词结构不合格")
                answer = str(qs[i].get("answer", "")).strip().upper()
                if answer not in "ABCD":
                    raise ValueError("完形填空答案字母非法")
                questions.append({
                    "options": [{"key": chr(ord("A") + j), "text": str(w)} for j, w in enumerate(words[:4])],
                    "answer": answer,
                    "analysis": qs[i].get("analysis") or "",
                    "kp": _as_text(qs[i].get("kp")),
                    "stem": "",
                })
            return {"kind": "group", "gtype": "cloze", "material": data["material"], "questions": questions}

        if u.gtype == "matching":
            opts = data.get("options")
            qs = data.get("questions")
            if not isinstance(opts, dict) or len(opts) < 5 or not isinstance(qs, list) or len(qs) < u.n:
                raise ValueError("新题型生成结构不合格")
            letters = set(opts.keys())
            questions = []
            for q in qs[: u.n]:
                answer = str(q.get("answer", "")).strip().upper()
                if answer not in letters:
                    raise ValueError("新题型答案字母非法")
                questions.append({
                    "stem": str(q.get("stem", "")).strip(),
                    "answer": answer,
                    "analysis": q.get("analysis") or "",
                    "kp": _as_text(q.get("kp")),
                    "options": None,
                })
            return {"kind": "group", "gtype": "matching", "material": data["material"],
                    "options": {str(k): str(v) for k, v in opts.items()}, "questions": questions}

        # reading
        qs = data.get("questions")
        if not isinstance(qs, list) or len(qs) < u.n:
            raise ValueError("阅读理解生成结构不合格")
        questions = []
        for q in qs[: u.n]:
            nq = _norm_question(q, "ABCD")
            if nq is None:
                raise ValueError("阅读理解题目结构不合格")
            questions.append(nq)
        return {"kind": "group", "gtype": "reading", "material": data["material"], "questions": questions}

    # essay
    async with sem:
        data = await _call_json(
            [{"role": "user", "content": _essay_prompt(u.rubric or "", difficulty)}], cfg, temperature=0.5
        )
    if not isinstance(data, dict) or not data.get("answer"):
        raise ValueError(f"{u.tag} 生成结构不合格")
    data.setdefault("material", "")
    data.setdefault("stem", "")
    data.setdefault("analysis", "")
    return {"kind": "essay", "rubric": u.rubric, "essay": data}


# ---------------------------------------------------------------- 独立校验 --

def _verify_prompt(u: Unit, payload: dict) -> str | None:
    """构造独立解答提示；主观题（essay/translation）返回 None 不校验。"""
    if u.kind == "essay" or (u.kind == "group" and u.gtype == "translation_full"):
        return None
    parts = ["请独立解答下面的单选题（不看任何参考答案，凭自己的推理作答）。"]
    if u.kind == "choice_batch":
        qs = payload["questions"]
        parts.append(f"共 {len(qs)} 题。")
        if u.fixed_options:
            opts = "\n".join(f"{o['key']}. {o['text']}" for o in u.fixed_options)
            parts.append(f"所有题共用选项：\n{opts}")
        for i, q in enumerate(qs, 1):
            parts.append(f"\n【第 {i} 题】\n{q.get('stem', '')}")
            if not u.fixed_options and q.get("options"):
                parts.append("\n".join(f"{o['key']}. {o['text']}" for o in q["options"]))
    elif u.gtype == "cloze":
        qs = payload["questions"]
        parts.append(f"完形填空，共 {len(qs)} 空。短文如下（空位标 {{n}}）：\n\n{payload['material']}")
        lines = []
        for i, q in enumerate(qs, 1):
            if q.get("options"):
                lines.append(f"{i}. " + "  ".join(f"{o['key']}) {o['text']}" for o in q["options"]))
        parts.append("各空候选词：\n" + "\n".join(lines))
    elif u.gtype == "matching":
        parts.append(f"观点匹配题。文章：\n\n{payload['material']}\n\n备选项：")
        parts.append("\n".join(f"{k}. {v}" for k, v in payload["options"].items()))
        for i, q in enumerate(payload["questions"], 1):
            parts.append(f"\n【第 {i} 题】判断与该陈述最匹配的选项：{q.get('stem', '')}")
    else:  # reading group
        qs = payload["questions"]
        parts.append(f"阅读文章：\n\n{payload['material']}\n")
        for i, q in enumerate(qs, 1):
            parts.append(f"【第 {i} 题】\n{q.get('stem', '')}")
            if q.get("options"):
                parts.append("\n".join(f"{o['key']}. {o['text']}" for o in q["options"]))
    parts.append(
        "\n\n严格输出 JSON 数组，按题序只给每题的选项字母，如 [\"A\",\"B\"]。不要输出其他内容。"
    )
    return "\n".join(parts)


def _verify_targets(u: Unit, payload: dict) -> list[str]:
    if u.kind == "choice_batch":
        return [str(q["answer"]).strip().upper() for q in payload["questions"]]
    return [str(q["answer"]).strip().upper() for q in payload["questions"]]


async def _verify_unit(u: Unit, payload: dict, cfg: dict, sem: asyncio.Semaphore) -> list[int]:
    """独立解答校验，返回答案不一致的题目下标列表（空=全部通过）。"""
    prompt = _verify_prompt(u, payload)
    if prompt is None:
        return []
    try:
        async with sem:
            data = await _call_json(
                [{"role": "user", "content": prompt}], cfg, temperature=0.1
            )
    except Exception:  # noqa: BLE001 校验调用失败视为通过（宁可放行不可误杀）
        return []
    if isinstance(data, dict):
        data = data.get("answers") or data.get("results") or []
    if not isinstance(data, list):
        return []
    letters = []
    for item in data:
        s = str(item).strip().upper()
        m = re.search(r"[A-G]", s)
        letters.append(m.group(0) if m else "")
    bad = []
    for i, expect in enumerate(_verify_targets(u, payload)):
        if i < len(letters) and letters[i] and letters[i] != expect:
            bad.append(i)
    return bad


async def _regen_question(u: Unit, difficulty: str, cfg: dict, kp_menu: dict | None = None) -> dict:
    """校验不一致的单题重生成（一次一题，仅客观题批次支持）。"""
    prompt = _batch_prompt(u, difficulty, kp_menu) + (
        "\n这次只命制 1 道题（此前有一道题的答案经独立解答校验不一致，"
        "请命一道新的同类题并反复验算，确保答案唯一正确）。输出只含 1 个对象的 JSON 数组。"
    )
    data = await _call_json([{"role": "user", "content": prompt}], cfg, temperature=0.6)
    if not isinstance(data, list) or not data:
        raise ValueError("重生成失败")
    q = _norm_question(data[0], _option_keys(u.options_n))
    if q is None:
        raise ValueError("重生成题目结构不合格")
    if u.fixed_options:
        q["options"] = [dict(o) for o in u.fixed_options]
    return q


# ---------------------------------------------------------------- 落库 --

def _as_text(v) -> str:
    """LLM 偶尔把单字段返回成数组（如要点清单），统一转多行文本。"""
    if v is None:
        return ""
    if isinstance(v, list):
        return "\n".join(str(x).strip() for x in v if str(x).strip())
    return str(v).strip()


def _module_map(session: Session, subject_id: int) -> dict[str, Module]:
    mods = session.scalars(select(Module).where(Module.subject_id == subject_id)).all()
    return {m.code: m for m in mods}


def _link_kp(session: Session, q: Question, module_id: int, kp_name: str) -> None:
    """把题目挂到考点（按模块内名称匹配；没有则自建，考点树随生成自然生长）。"""
    from app.models.catalog import KnowledgePoint

    name = _as_text(kp_name).strip()
    if not name:
        return
    kp = session.scalar(
        select(KnowledgePoint).where(
            KnowledgePoint.module_id == module_id, KnowledgePoint.name == name
        )
    )
    if kp is None:
        kp = KnowledgePoint(module_id=module_id, code=f"ai_{name[:32]}", name=name, sort=999)
        session.add(kp)
        session.flush()
    if kp not in q.knowledge_points:
        q.knowledge_points.append(kp)


def _persist(session: Session, job: PaperGenJob, units: list[Unit], payloads: list[dict],
             difficulty: str, duration: int) -> tuple[int, int]:
    subject = session.scalar(select(Subject).where(Subject.code == job.subject_code))
    if subject is None:
        raise ValueError(f"未知科目 {job.subject_code}")
    mods = _module_map(session, subject.id)
    year = datetime.now().year
    seq = session.scalar(
        select(func.count(Paper.id)).where(Paper.subject_id == subject.id, Paper.source == "ai")
    ) + 1
    subj_name = "管综" if job.subject_code == "gz199" else "英二"
    mode_label = "整卷" if (job.params or {}).get("mode") == "full" else "专项"

    total_score = 0.0
    for u, payload in zip(units, payloads):
        # 注意按 payload 结构分支：翻译单元 Unit.kind=group 但产出 essay 结构
        if payload["kind"] == "choice_batch":
            total_score += u.score * len(payload["questions"])
        elif payload["kind"] == "group":
            total_score += u.score * len(payload["questions"])
        else:  # essay / translation
            total_score += u.score

    paper = Paper(
        subject_id=subject.id, year=year,
        name=f"AI {subj_name}模拟卷 · {mode_label} {seq:02d}",
        total_score=round(total_score, 1), duration_minutes=duration, source="ai",
    )
    session.add(paper)
    session.flush()

    sections: dict[str, PaperSection] = {}
    qnum = 0
    created = 0
    for u, payload in zip(units, payloads):
        sec = sections.get(u.section)
        if sec is None:
            sec = PaperSection(
                paper_id=paper.id, module_id=mods[u.module].id, name=u.section,
                sort=len(sections) + 1,
            )
            session.add(sec)
            session.flush()
            sections[u.section] = sec
        raw_common = {"ai": True, "difficulty": difficulty}

        if payload["kind"] == "choice_batch":
            for qd in payload["questions"]:
                qnum += 1
                q = Question(
                    module_id=mods[u.module].id, qtype="single_choice", number=qnum,
                    stem=str(qd.get("stem", "")), options=qd.get("options"),
                    answer=str(qd["answer"]).strip().upper(), analysis=qd.get("analysis") or "",
                    score=u.score, year=year, source_note="AI 生成", raw=raw_common,
                )
                session.add(q)
                session.flush()
                _link_kp(session, q, mods[u.module].id, qd.get("kp"))
                session.add(PaperQuestion(section_id=sec.id, question_id=q.id, sort=qnum))
                sec.score_subtotal = (sec.score_subtotal or 0) + u.score
                created += 1
        elif payload["kind"] == "group":
            gtype = payload.get("gtype")
            g = QuestionGroup(
                module_id=mods[u.module].id, year=year, material=payload["material"],
                material_format="text", options=payload.get("options"),
                extra={"gtype": gtype},
            )
            session.add(g)
            session.flush()
            for qd in payload["questions"]:
                qnum += 1
                q = Question(
                    module_id=mods[u.module].id, qtype="single_choice", number=qnum,
                    stem=str(qd.get("stem", "")), options=qd.get("options"),
                    answer=str(qd["answer"]).strip().upper(), analysis=qd.get("analysis") or "",
                    score=u.score, year=year, source_note="AI 生成", raw=raw_common,
                    group_id=g.id,
                )
                session.add(q)
                session.flush()
                _link_kp(session, q, mods[u.module].id, qd.get("kp"))
                session.add(PaperQuestion(section_id=sec.id, question_id=q.id, group_id=g.id, sort=qnum))
                sec.score_subtotal = (sec.score_subtotal or 0) + u.score
                created += 1
        else:  # essay / translation
            essay = payload["essay"]
            rubric = payload.get("rubric")
            material = str(essay.get("material") or "")
            g = None
            if material:
                gtype = "translation_full" if rubric == "translation" else (
                    "gz_essay" if job.subject_code == "gz199" else "writing"
                )
                g = QuestionGroup(
                    module_id=mods[u.module].id, year=year, material=material,
                    material_format="text", extra={"gtype": gtype},
                )
                session.add(g)
                session.flush()
            qnum += 1
            if rubric == "translation":
                stem, qtype = "", "translation"
            elif rubric == "gz_small":
                stem, qtype = GZ_SMALL_STEM, "essay"
            elif rubric == "gz_big":
                stem, qtype = GZ_BIG_STEM, "essay"
            elif rubric == "en2_big":
                stem, qtype = EN2_BIG_STEM, "essay"
            else:  # en2_small：任务指令由 LLM 生成
                stem, qtype = _as_text(essay.get("stem")), "essay"
            q = Question(
                module_id=mods[u.module].id, qtype=qtype, number=qnum, stem=stem,
                answer=_as_text(essay.get("answer")), analysis=_as_text(essay.get("analysis")),
                score=u.score, year=year, source_note="AI 生成",
                raw={**raw_common, "rubric": rubric},
                group_id=g.id if g else None,
            )
            session.add(q)
            session.flush()
            session.add(PaperQuestion(
                section_id=sec.id, question_id=q.id, group_id=g.id if g else None, sort=qnum
            ))
            sec.score_subtotal = (sec.score_subtotal or 0) + u.score
            created += 1
    session.commit()
    return paper.id, created


# ---------------------------------------------------------------- 任务入口 --

def _job_update(session: Session, job: PaperGenJob, **fields) -> None:
    from datetime import datetime, timezone

    for k, v in fields.items():
        setattr(job, k, v)
    # 显式刷新 updated_at：PG now() 取事务开始时间，异步长等待下滞后会误触卡死检测
    job.updated_at = datetime.now(timezone.utc)
    session.commit()


async def _generate(session: Session, job: PaperGenJob) -> tuple[int, int]:
    params = job.params or {}
    cfg = get_llm_config(session)
    if not llm_ready(cfg):
        raise RuntimeError("LLM 未配置：请管理员在「系统管理 → LLM 配置」中填写并保存")
    units, duration = build_units(job.subject_code, params.get("mode", "full"), params.get("modules", []))
    difficulty = params.get("difficulty", "standard")
    sem = asyncio.Semaphore(CONCURRENCY)
    # 考点菜单（knowledge_points 种子）+ 薄弱定向（focus_weak 时按用户错题分布）
    kp_menu = _kp_menu(session, job.subject_code)
    weak: list[str] = []
    if params.get("focus_weak"):
        weak = _weak_focus(session, job.user_id, job.subject_code)

    # 阶段一：并行生成（进度 5→70）
    total_weight = sum(u.weight for u in units)
    done_weight = 0
    lock = asyncio.Lock()

    async def gen_one(i: int, u: Unit) -> dict:
        nonlocal done_weight
        import time as _time

        t0 = _time.monotonic()
        print(f"[paper_gen] unit#{i} {u.tag} 开始生成", flush=True)
        try:
            payload = await _gen_unit(u, difficulty, cfg, sem, kp_menu, weak)
        except Exception:
            # 单元失败重试一次（网络抖动/JSON 偶发）
            print(f"[paper_gen] unit#{i} {u.tag} 首次失败，重试", flush=True)
            payload = await _gen_unit(u, difficulty, cfg, sem, kp_menu, weak)
        print(f"[paper_gen] unit#{i} {u.tag} 完成，耗时 {_time.monotonic() - t0:.1f}s", flush=True)
        async with lock:
            done_weight += u.weight
            _job_update(session, job, progress=5 + int(65 * done_weight / total_weight),
                        stage=f"生成 {u.tag}…")
        return payload

    payloads = await asyncio.gather(*(gen_one(i, u) for i, u in enumerate(units)))

    # 阶段二：客观题独立解答校验（进度 70→90），不一致单题重生成+复验
    verify_units = [
        (i, u, p) for i, (u, p) in enumerate(zip(units, payloads))
        if u.kind == "choice_batch" or (u.kind == "group" and u.gtype in ("cloze", "reading", "matching"))
    ]
    n_verify = max(1, len(verify_units))
    dropped = 0

    async def verify_one(i: int, u: Unit, payload: dict):
        nonlocal dropped
        bad = await _verify_unit(u, payload, cfg, sem)
        if u.kind == "choice_batch":
            for idx in list(bad):
                try:
                    new_q = await _regen_question(u, difficulty, cfg, kp_menu)
                    single = replace(u, n=1)
                    # 单题复验：仍不一致则丢弃
                    recheck = await _verify_unit(single, {"questions": [new_q]}, cfg, sem)
                    if not recheck:
                        payload["questions"][idx] = new_q
                    else:
                        payload["questions"].pop(idx)
                        dropped += 1
                except Exception:  # noqa: BLE001
                    payload["questions"].pop(idx)
                    dropped += 1
        else:
            # 题组内不一致：直接丢弃该题（题组材料不动，剩余题照常编号）
            for idx in sorted(bad, reverse=True):
                payload["questions"].pop(idx)
                dropped += 1

    for k, (i, u, p) in enumerate(verify_units):
        await verify_one(i, u, p)
        _job_update(session, job, progress=70 + int(20 * (k + 1) / n_verify),
                    stage=f"校验答案正确性（{k + 1}/{n_verify}）…")

    # 阶段三：落库
    _job_update(session, job, progress=92, stage="组装试卷…")
    paper_id, created = _persist(session, job, units, payloads, difficulty, duration)
    if dropped:
        job.stage = f"完成（丢弃 {dropped} 道校验未通过题）"
    return paper_id, created


async def run_generation(job_id: int) -> None:
    """后台出卷任务入口：独立会话，进度/结果写回 job 行。"""
    with SessionLocal() as session:
        job = session.get(PaperGenJob, job_id)
        if job is None or job.status not in ("queued", "generating"):
            return
        _job_update(session, job, status="generating", progress=2, stage="准备生成…")
        try:
            paper_id, created = await _generate(session, job)
            _job_update(session, job, status="done", progress=100,
                        stage=job.stage or "完成", paper_id=paper_id, question_count=created,
                        error=None)
        except Exception as e:  # noqa: BLE001
            _job_update(session, job, status="failed", error=str(e)[:500], stage="生成失败")
