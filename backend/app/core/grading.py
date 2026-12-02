"""主观题批改核心：评分档次、LLM 判分、结果缓存——手动批改接口与交卷自动批改共用。

分数写回 answer_records.score；结果存 ai_cache（question_id+kind+context_hash 唯一），
同一题同一份作答不重复调用（自动批改跑过的，报告页手动点「AI 批改」直接命中缓存）。
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import chat_complete, llm_ready
from app.core.settings_store import get_llm_config
from app.models import AiCache, AnswerRecord, ExamRecord, Question

GRADE_SYSTEM = (
    "你是一位严格按照考研阅卷标准打分的阅卷组长。根据给定的评分档次和维度，"
    "对学生的作答给出客观评分。输出必须是纯 JSON（不要 markdown 代码块），结构为：\n"
    '{"score": 数字, "max_score": 数字, "dimensions": [{"name": 维度名, "score": 数字, '
    '"max": 数字, "comment": "一句话评语"}], "strengths": ["..."], "weaknesses": ["..."], '
    '"suggestions": ["改进建议", "..."]}\n'
    "评分要贴合真实阅卷的严格度，分数从紧不给安慰分。"
)

# 主观题评分档次（按模块与题号；AI 卷主观题用 q.raw.rubric 直接指定）
RUBRICS = {
    ("translation", None): "考研英语二翻译（15分）：通读全文约150词的段落并翻译成汉语。档次：13-15分（忠实通顺，仅个别错漏）；10-12分（基本忠实，少量误解或不通顺）；7-9分（大意基本传达，有较多错译）；4-6分（仅译出部分内容）；1-3分（零散词语拼凑）。采分点为关键句的准确翻译。",
    ("writing", "en2_small"): "考研英语二小作文（10分）：应用文（邮件/通知/建议信等）。维度：格式与语域(2分)、要点覆盖(4分)、语言准确与多样(3分)、衔接连贯(1分)。",
    ("writing", "en2_big"): "考研英语二大作文（15分）：图表作文。维度：图表描述准确(5分)、观点评论合理(4分)、语言准确与多样(4分)、结构与衔接(2分)。",
    ("writing", "gz_small"): "199管综论证有效性分析（30分）：分析给定论证的缺陷。维度：缺陷识别（找出4个左右逻辑漏洞，12分）、分析说理（为何构成缺陷，12分）、结构与语言（6分）。学生未指出的缺陷不计分。",
    ("writing", "gz_big"): "199管综论说文（35分）：根据材料写论说文。维度：立意准确（10分）、论据与论证（15分）、结构与语言（10分）。跑题或立意偏差严重应大幅扣分。",
}


def ctx_hash(question_id: int, kind: str, extra: str = "") -> str:
    return hashlib.md5(f"{question_id}|{kind}|{extra}".encode()).hexdigest()


def parse_json(text: str) -> dict | None:
    text = text.strip()
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def rubric_for(q: Question) -> Optional[str]:
    """主观题评分档次：AI 卷优先 q.raw.rubric，真题按模块+题号推。"""
    raw = q.raw or {}
    key = raw.get("rubric")
    if key:
        if key == "translation":
            return RUBRICS[("translation", None)]
        if key in ("en2_small", "en2_big", "gz_small", "gz_big"):
            return RUBRICS[("writing", key)]
    if q.module.code == "translation":
        return RUBRICS[("translation", None)]
    if q.module.code == "writing":
        # 管综 56=论证有效性分析 57=论说文；英二 47=小作文 48=大作文
        if q.module.subject.code == "gz199":
            return RUBRICS[("writing", "gz_small" if q.number == 56 else "gz_big")]
        return RUBRICS[("writing", "en2_small" if q.number == 47 else "en2_big")]
    return None


async def grade_answer(
    session: Session, exam_id: int, q: Question, answer_row: AnswerRecord, cfg: dict
) -> dict:
    """批改一题：查缓存→调 LLM→解析→写回分数与缓存。失败抛异常。

    注意：不 commit，由调用方决定提交粒度（接口一次提交、自动批改逐题提交）。
    """
    student_text = str(answer_row.answer or "")
    key = ctx_hash(q.id, "grade", f"{exam_id}|{student_text}")
    cache = session.scalar(
        select(AiCache).where(
            AiCache.question_id == q.id, AiCache.kind == "grade", AiCache.context_hash == key
        )
    )
    if cache is not None and cache.response_json:
        _apply_score(answer_row, q, cache.response_json)
        return cache.response_json

    rubric = rubric_for(q)
    if rubric is None:
        raise ValueError("该题不是可批改的主观题")

    user_prompt = (
        f"【评分标准】\n{rubric}\n\n"
        f"【满分】{q.score or 0} 分\n\n"
        f"【题目】\n{(q.stem or '')[:800]}\n\n"
        f"【学生作答】\n{student_text[:4000]}"
    )
    text = await chat_complete(
        [
            {"role": "system", "content": GRADE_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        cfg,
        temperature=0.2,
    )
    parsed = parse_json(text)
    if parsed is None:
        raise ValueError("LLM 返回无法解析为 JSON")

    _apply_score(answer_row, q, parsed)
    session.add(
        AiCache(
            question_id=q.id, kind="grade", context_hash=key,
            response_json=parsed, response_text=text,
        )
    )
    return parsed


def _apply_score(answer_row: AnswerRecord, q: Question, result: dict) -> None:
    """分数写入答题记录（主观题得分覆盖，0~满分 封顶）。"""
    try:
        answer_row.score = max(0.0, min(float(result.get("score", 0)), float(q.score or 0)))
    except (TypeError, ValueError):
        pass
