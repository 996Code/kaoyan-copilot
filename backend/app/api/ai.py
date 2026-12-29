"""AI 能力：错题/题目流式讲解（SSE）+ 主观题按评分档次批改（手动补批入口）。"""

import json
from typing import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.auto_grade import refresh_subjective_totals
from app.core.db import get_session
from app.core.grading import ctx_hash, grade_answer, rubric_for
from app.core.grading_objective import is_objective
from app.core.llm import chat_stream, llm_ready
from app.core.settings_store import get_llm_config
from app.models import AiCache, AnswerRecord, ExamRecord, Question
from app.models.user import User

router = APIRouter(prefix="/api/ai", tags=["ai"])

EXPLAIN_SYSTEM = (
    "你是一位经验丰富的考研辅导老师，正在给做错题的学生做一对一讲解。"
    "请用中文，按以下结构输出：\n"
    "1. 先一句话点出学生错在哪（结合他的错误选项）；\n"
    "2. 讲清正确解法/推理步骤（数学给关键步骤，逻辑给推理链，英语讲考点和语义）；\n"
    "3. 最后给一条举一反三的提示。\n"
    "简洁分点，可用 markdown，数学公式用 $...$ 包裹。不要复述整道题。"
)


def _question_context(session: Session, q: Question, student_answer) -> str:
    parts = []
    if q.group is not None:
        if q.group.title:
            parts.append(f"【题组】{q.group.title}")
        if q.group.material:
            parts.append(f"【共享材料】\n{q.group.material[:1500]}")
        if q.group.options:
            opts = "\n".join(f"{k}. {v}" for k, v in q.group.options.items())
            parts.append(f"【共享选项】\n{opts}")
    if q.stem:
        parts.append(f"【题干】\n{q.stem}")
    if q.options:
        opts = "\n".join(f"{o['key']}. {o['text']}" for o in q.options)
        parts.append(f"【选项】\n{opts}")
    if student_answer is not None and student_answer != "":
        parts.append(f"【学生答案】{student_answer}")
    if q.answer is not None:
        parts.append(
            f"【正确答案】{q.answer if is_objective(q.qtype) else str(q.answer)[:800]}"
        )
    if q.analysis:
        parts.append(f"【参考解析】\n{q.analysis[:1200]}")
    return "\n\n".join(parts)


def _sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


@router.get("/explain/{question_id}")
async def explain(
    question_id: int,
    student_answer: str | None = None,
    session: Session = Depends(get_session),
):
    q = session.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="题目不存在")

    ctx = _question_context(session, q, student_answer)
    key = ctx_hash(q.id, "explain", str(student_answer or ""))

    async def gen() -> AsyncIterator[str]:
        # 命中缓存：一次性吐出
        cache = session.scalar(
            select(AiCache).where(
                AiCache.question_id == q.id,
                AiCache.kind == "explain",
                AiCache.context_hash == key,
            )
        )
        if cache is not None and cache.response_text:
            yield _sse({"type": "delta", "text": cache.response_text})
            yield _sse({"type": "done", "cached": True})
            return

        cfg = get_llm_config(session)
        if not llm_ready(cfg):
            yield _sse({"type": "error", "message": "LLM 未配置：请管理员在「系统管理 → LLM 配置」中填写并保存"})
            return

        messages = [
            {"role": "system", "content": EXPLAIN_SYSTEM},
            {"role": "user", "content": ctx},
        ]
        full: list[str] = []
        try:
            async for chunk in chat_stream(messages, cfg):
                full.append(chunk)
                yield _sse({"type": "delta", "text": chunk})
        except Exception as e:  # noqa: BLE001
            yield _sse({"type": "error", "message": f"LLM 调用失败：{e}"})
            return
        text = "".join(full)
        session.add(
            AiCache(
                question_id=q.id, kind="explain", context_hash=key,
                response_text=text,
            )
        )
        session.commit()
        yield _sse({"type": "done", "cached": False})

    return StreamingResponse(gen(), media_type="text/event-stream")


class GradeIn(BaseModel):
    exam_id: int
    question_id: int


@router.post("/grade")
async def grade(body: GradeIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """手动批改一题：正常情况下交卷后自动批改已写缓存，这里直接命中返回。"""
    rec = session.get(ExamRecord, body.exam_id)
    if rec is None or rec.user_id != user.id or rec.status != "submitted":
        raise HTTPException(status_code=409, detail="考试不存在或未交卷")
    q = session.get(Question, body.question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="题目不存在")

    if rubric_for(q) is None:
        raise HTTPException(status_code=400, detail="该题不是可批改的主观题")

    answer_row = session.scalar(
        select(AnswerRecord).where(
            AnswerRecord.exam_id == body.exam_id, AnswerRecord.question_id == q.id
        )
    )
    if answer_row is None or not answer_row.answer:
        raise HTTPException(status_code=400, detail="该题未作答，无法批改")

    # 先查缓存（自动批改可能已写入）
    key = ctx_hash(q.id, "grade", f"{body.exam_id}|{str(answer_row.answer)}")
    cache = session.scalar(
        select(AiCache).where(
            AiCache.question_id == q.id, AiCache.kind == "grade", AiCache.context_hash == key
        )
    )
    cached = cache is not None and cache.response_json is not None

    cfg = get_llm_config(session)
    if not cached and not llm_ready(cfg):
        raise HTTPException(status_code=503, detail="LLM 未配置：请管理员在「系统管理 → LLM 配置」中填写并保存")

    try:
        result = await grade_answer(session, body.exam_id, q, answer_row, cfg)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"LLM 调用失败：{e}") from e
    # 手动补批后重算本卷主观题得分/满分（否则报告页总分不更新）
    refresh_subjective_totals(session, rec)
    session.commit()
    return {"result": result, "cached": cached}
