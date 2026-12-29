"""备考目标：设目标分 / 目标院校，按错题 + AI 分析给出「能不能达到、怎么提分」。

设计要点：
  - 目标按 (用户, 考试域, 科目) 存一行；没设目标时用域配置里的默认目标分兜底，
    所以首页/趋势页在用户设目标前也能正常显示。
  - 分析 = 确定性账（提分地图：考点失分、模块正确率、模考趋势）+ AI 解读
    （可行性判断、提分优先级、行动建议）。AI 只负责解释，不负责算分。
  - 分析结果缓存在目标行上，用户点「重新分析」才刷新（避免每次进首页都烧 LLM）。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.core.forecast import forecast
from app.core.goal_stats import (
    exam_scores, knowledge_point_stats, lost_points_total, module_stats, overall_stats,
)
from app.core.llm import chat_complete, llm_ready
from app.core.settings_store import get_llm_config
from app.core.tracks import exam_date_for, get_track, subject_goal
from app.models import StudyGoal
from app.models.user import User

router = APIRouter(prefix="/api/goals", tags=["goals"])

ANALYSIS_SYSTEM = (
    "你是一位资深备考规划老师，正在为一个考生做「目标分数可达性分析」。"
    "你会拿到该科目的目标分、当前水平（模考估分与趋势）、各模块正确率、"
    "按考点的失分地图（错题未消灭造成的分数损失）。"
    "请输出纯 JSON（不要 markdown 代码块），结构为：\n"
    '{"verdict": "可达/基本可达/有风险/暂不可达", '
    '"summary": "两三句话的总判断（说清差多少分、靠什么补）", '
    '"gap_breakdown": [{"item": "失分来源", "points": 数字, "detail": "一句话"}], '
    '"priorities": [{"title": "优先补的考点/模块", "gain": 数字, "why": "为什么值得先补", '
    '"actions": ["具体动作1", "具体动作2"]}], '
    '"risks": ["风险点"], "suggestions": ["整体建议"]}\n'
    "要求：只依据给定数据说话，不要编造数据；失分金额必须与给定的失分地图一致；"
    "行动建议要具体到可执行（刷哪个模块、错题怎么重刷、模考怎么安排）。"
)


class GoalIn(BaseModel):
    subject_code: str = Field(min_length=1, max_length=32)
    target_score: float = Field(ge=0, le=1000)
    target_label: Optional[str] = Field(default=None, max_length=256)
    track: Optional[str] = None


def _track_of(body_track: str | None) -> str:
    return body_track or "kaoyan"


def _subject_full(track: str, subject_code: str) -> float:
    cfg = get_track(track)
    s = cfg.subject(subject_code)
    return s.full if s else 100.0


def _default_goal(track: str, subject_code: str) -> float:
    cfg = get_track(track)
    s = cfg.subject(subject_code)
    return s.goal if s else 0.0


def _goal_row(session: Session, user_id: int, track: str, subject_code: str) -> Optional[StudyGoal]:
    return session.scalar(
        select(StudyGoal).where(
            StudyGoal.user_id == user_id,
            StudyGoal.track == track,
            StudyGoal.subject_code == subject_code,
        )
    )


def _goal_dict(row: Optional[StudyGoal], track: str, subject_code: str) -> dict:
    """目标行 → 前端结构；没设目标时用域配置的默认目标分兜底。

    customized 的口径是「与域默认目标不同（含自定义院校/岗位）」，
    而不是「库里有没有这一行」——「开始分析」会给未设目标的科目落一行缓存，
    若按行存在判断，界面会误标成「自定义」，还会吞掉首次登录的设目标引导。
    """
    cfg = get_track(track)
    s = cfg.subject(subject_code)
    default = s.goal if s else 0.0
    score = float(row.target_score) if row else default
    label = row.target_label if row else None
    return {
        "subject_code": subject_code,
        "subject_name": s.name if s else subject_code,
        "subject_short": s.short if s else subject_code,
        "full": s.full if s else 100.0,
        "default_goal": default,
        "target_score": score,
        "target_label": label,
        "customized": row is not None and (score != default or bool(label)),
        "analysis": row.analysis if row else None,
        "analysis_at": row.analysis_at if row else None,
    }


@router.get("")
def list_goals(track: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """当前考试域各科的目标（没设过的也列出来，标记 customized=false）。"""
    tk = track or "kaoyan"
    cfg = get_track(tk)
    rows = session.scalars(
        select(StudyGoal).where(StudyGoal.user_id == user.id, StudyGoal.track == tk)
    ).all()
    by_code = {r.subject_code: r for r in rows}
    out = []
    for s in cfg.subjects:
        out.append(_goal_dict(by_code.get(s.code), tk, s.code))
    return {"track": tk, "goals": out}


@router.post("")
def set_goal(body: GoalIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """设置某科目标分与目标院校/岗位。"""
    tk = _track_of(body.track)
    cfg = get_track(tk)
    if cfg.subject(body.subject_code) is None:
        raise HTTPException(status_code=400, detail="科目不属于当前考试域")
    full = _subject_full(tk, body.subject_code)
    if body.target_score > full:
        raise HTTPException(status_code=400, detail=f"目标分不能超过满分 {full}")
    row = _goal_row(session, user.id, tk, body.subject_code)
    if row is None:
        row = StudyGoal(user_id=user.id, track=tk, subject_code=body.subject_code)
        session.add(row)
    row.target_score = round(body.target_score, 1)
    row.target_label = (body.target_label or "").strip() or None
    # 目标变了 → 旧分析作废（分数与结论都会变）
    row.analysis = None
    row.analysis_at = None
    session.commit()
    return _goal_dict(row, tk, body.subject_code)


@router.delete("/{subject_code}")
def clear_goal(subject_code: str, track: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """清除自定义目标（回到域配置的默认目标分）。"""
    tk = track or "kaoyan"
    row = _goal_row(session, user.id, tk, subject_code)
    if row is None:
        return {"cleared": False}
    session.delete(row)
    session.commit()
    return {"cleared": True}


def _build_context(session: Session, user_id: int, track: str, subject_code: str, target: float) -> dict:
    """确定性账：提分地图 + 水平基线。"""
    cfg = get_track(track)
    full = _subject_full(track, subject_code)
    mods = module_stats(session, user_id, subject_code)
    kps = knowledge_point_stats(session, user_id, subject_code)
    exams = exam_scores(session, user_id, subject_code)
    overall = overall_stats(session, user_id, subject_code)
    days_left = None
    if cfg.has("exam_countdown"):
        from datetime import date

        # 按域取考试日（不是全局的考研日期）——新域没配就显示「未配置」而不是错日期
        iso = exam_date_for(track)
        if iso:
            try:
                days_left = (date.fromisoformat(iso) - datetime.now().astimezone().date()).days
            except ValueError:
                days_left = None
    fc = forecast([e["estimate"] for e in exams], days_left or 0, target, full) if exams else None
    if cfg.ranking_based:
        fc = None  # 排名制：分数线浮动，过线概率无意义
    return {
        "subject_code": subject_code,
        "target": target,
        "full": full,
        "days_left": days_left,
        "modules": mods[:12],
        "knowledge_points": kps[:20],
        # 科目级「可回收失分」总量（**按题目去重**）：逐考点 lost_points 相加会
        # 重复计入（一题挂多个考点）→ 行测实测 223 vs 真实 113（满分只有 100）。
        # 对外展示与喂给 AI 的总失分必须用这个真值。
        "lost_points_total": round(lost_points_total(session, user_id, subject_code), 1),
        "exams": exams[-8:],
        "overall": overall,
        "forecast": fc,
        "ranking_based": cfg.ranking_based,
    }


def _gap_breakdown(ctx: dict) -> list[dict]:
    """失分来源：确定性算出来（AI 只解释，不负责算分）。

    口径：考点级「可回收分数」= 该考点未消灭错题的满分之和；再补一条整卷趋势缺口。
    没有错题、没有模考时返回空列表——前端会显示「还没可回收的失分」，
    不会拿 0 分条目糊弄用户（AI 编出来的 0 分失分来源没有任何信息量）。

    **考点条目之间会重复计入**（一题挂多个考点 → 同一分值在多个考点各出现一次），
    所以最后补一条「合计」条目用**按题目去重**的总数（`ctx['lost_points_total']`），
    让用户看到的总失分是真值（行测实测 223 → 113）。
    """
    items = []
    for k in ctx["knowledge_points"]:
        if k["lost_points"] <= 0:
            continue
        items.append({
            "item": k["name"],
            "points": round(k["lost_points"], 1),
            "detail": f"正确率 {k['accuracy'] if k['accuracy'] is not None else '—'}%，未消灭错题 {k['wrong_open']} 道",
        })
    total = ctx.get("lost_points_total")
    if total is not None and total > 0:
        items.append({
            "item": "错题合计（按题目去重）",
            "points": round(total, 1),
            "detail": f"可回收失分上限 {round(total, 1)} 分（该科满分 {ctx['full']}）",
        })
    fc = ctx.get("forecast")
    if fc and fc["gap"] > 0:
        items.append({
            "item": "整卷模考趋势",
            "points": round(fc["gap"], 1),
            "detail": f"预测分 {fc['predicted']}，距目标 {round(fc['gap'], 1)} 分",
        })
    return items


def _ground_priorities(ctx: dict, priorities: list) -> list[dict]:
    """把 AI 给的「约 +N 分」落回确定性账。

    AI 负责排序和给行动建议，但提分金额必须来自提分地图：
    建议标题能对上某个考点 → 用该考点的可回收分数；对不上 → gain=0（前端不显示数字）。
    这样界面上不会出现「约 +15 分」这种凭空数字。
    """
    kps = {k["name"]: k for k in ctx["knowledge_points"]}
    out = []
    for p in priorities or []:
        if not isinstance(p, dict):
            continue
        title = str(p.get("title") or "")
        gain = None
        for name, k in kps.items():
            if k["lost_points"] <= 0:
                continue
            if name in title or title in name:
                gain = k["lost_points"]
                break
        if gain is None:
            # 兜底：标题里含考点关键词时取失分最大且>0 的那个
            for k in ctx["knowledge_points"]:
                if k["lost_points"] > 0 and any(word and word in title for word in k["name"].replace(" ", "")):
                    gain = k["lost_points"]
                    break
        out.append({
            "title": title,
            "gain": round(gain, 1) if gain else 0,
            "why": p.get("why") or "",
            "actions": [a for a in (p.get("actions") or []) if isinstance(a, str)],
        })
    return out


def _has_any_data(ctx: dict) -> bool:
    """用户在这个科目上有没有可分析的痕迹（做过题 or 考过整卷）。"""
    return bool(ctx["overall"]["attempted"] or ctx["exams"])


def _ctx_to_prompt(ctx: dict, label: str | None) -> str:
    lines = [
        f"【考试科目】{ctx['subject_code']}",
        f"【目标分】{ctx['target']}（满分 {ctx['full']}）",
    ]
    if label:
        lines.append(f"【目标院校/岗位】{label}")
    if ctx.get("days_left") is not None:
        lines.append(f"【距考试】{ctx['days_left']} 天")
    ov = ctx["overall"]
    lines.append(
        f"【总体水平】已答 {ov['attempted']} 题，正确率 {ov['accuracy'] if ov['accuracy'] is not None else '—'}%，"
        f"未消灭错题 {ov['wrong_open']} 道"
    )
    if ctx["exams"]:
        lines.append("【历次模考】" + "；".join(
            f"{e['year']} 年 {e['date']} 估分 {e['estimate']}（客观 {e['objective']} / 主观 {e['subjective']}）"
            for e in ctx["exams"]
        ))
    else:
        lines.append("【历次模考】暂无整卷模考记录")
    if ctx.get("forecast"):
        f = ctx["forecast"]
        lines.append(
            f"【趋势预测】预测分 {f['predicted']}（均分 {f['mean']}），距目标 {f['gap']}，达标概率 {f['probability']}%"
        )
    if ctx["modules"]:
        lines.append("【模块正确率】" + "；".join(
            f"{m['name']} {m['accuracy'] if m['accuracy'] is not None else '—'}%（{m['attempts']} 题）"
            for m in ctx["modules"]
        ))
    if ctx["knowledge_points"]:
        lines.append("【考点失分地图（按失分额降序）】")
        for k in ctx["knowledge_points"]:
            lines.append(
                f"- {k['name']}：正确率 {k['accuracy'] if k['accuracy'] is not None else '—'}%，"
                f"未消灭错题 {k['wrong_open']} 道，失分约 {k['lost_points']} 分"
            )
        # 科目级总量（去重）：一题挂多个考点 → 逐考点相加会重复计入
        lines.append(
            f"【可回收失分合计】约 {ctx.get('lost_points_total', 0)} 分（按题目去重；"
            f"上限为该科满分 {ctx['full']}）"
        )
    else:
        lines.append("【考点失分地图】暂无数据（还没怎么练）")
    return "\n".join(lines)


def _parse_json(text: str) -> dict | None:
    import re

    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


@router.get("/{subject_code}/analysis")
def get_analysis(subject_code: str, track: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """取已缓存的目标分析（不触发 LLM）。"""
    tk = track or "kaoyan"
    row = _goal_row(session, user.id, tk, subject_code)
    if row is None:
        return {"subject_code": subject_code, "analysis": None, "cached": False}
    ctx = _build_context(session, user.id, tk, subject_code, float(row.target_score))
    return {
        "subject_code": subject_code,
        "analysis": row.analysis,
        "analysis_at": row.analysis_at,
        "cached": True,
        "context": ctx,
    }


@router.post("/{subject_code}/analyze")
async def analyze(subject_code: str, track: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """生成/刷新目标分析：确定性账 + AI 解读，结果缓存。"""
    tk = track or "kaoyan"
    cfg = get_track(tk)
    if cfg.subject(subject_code) is None:
        raise HTTPException(status_code=400, detail="科目不属于当前考试域")
    row = _goal_row(session, user.id, tk, subject_code)
    target = float(row.target_score) if row else _default_goal(tk, subject_code)
    label = row.target_label if row else None
    ctx = _build_context(session, user.id, tk, subject_code, target)

    cfg_llm = get_llm_config(session)
    if not llm_ready(cfg_llm):
        # 没配 LLM 也要给出可用的确定性结论（不能让用户看到空白）
        return {
            "subject_code": subject_code,
            "analysis": _fallback_analysis(ctx),
            "analysis_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "cached": False,
            "context": ctx,
            "note": "未配置 LLM，仅给出统计结论",
        }

    prompt = (
        f"【评分标准】\n{ANALYSIS_SYSTEM}\n\n"
        f"{_ctx_to_prompt(ctx, label)}\n\n"
        "请给出目标分数可达性分析（纯 JSON）。"
    )
    text = await chat_complete(
        [
            {"role": "system", "content": ANALYSIS_SYSTEM},
            {"role": "user", "content": prompt},
        ],
        cfg_llm,
        temperature=0.3,
    )
    parsed = _parse_json(text)
    if parsed is None:
        return {
            "subject_code": subject_code,
            "analysis": _fallback_analysis(ctx),
            "analysis_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "cached": False,
            "context": ctx,
            "note": "LLM 返回无法解析，已给出统计结论",
        }

    # 把确定性数据一并落库：AI 只解释，数字以库里的账为准
    parsed.setdefault("stats", {
        "modules": ctx["modules"],
        "knowledge_points": ctx["knowledge_points"],
        "exams": ctx["exams"],
        "overall": ctx["overall"],
        "forecast": ctx["forecast"],
    })
    # 失分来源与提分金额用确定性口径覆盖 AI 的输出（AI 编的 0 分条目没有信息量）
    parsed["gap_breakdown"] = _gap_breakdown(ctx)
    parsed["priorities"] = _ground_priorities(ctx, parsed.get("priorities"))
    # 没有任何数据时，结论不能是「可达」——把判定按数据量收口
    if not _has_any_data(ctx):
        parsed["verdict"] = "暂无足够数据"
        parsed["summary"] = (
            "还没有作答与模考记录，暂时算不出失分地图——先做几道题或一次整卷模考，"
            "再来看目标能不能达到。"
        )
    parsed["target"] = target
    parsed["full"] = ctx["full"]
    parsed["has_data"] = _has_any_data(ctx)

    if row is None:
        row = StudyGoal(
            user_id=user.id, track=tk, subject_code=subject_code, target_score=target
        )
        session.add(row)
    row.analysis = parsed
    row.analysis_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    session.commit()
    return {
        "subject_code": subject_code,
        "analysis": parsed,
        "analysis_at": row.analysis_at,
        "cached": False,
        "context": ctx,
    }


def _fallback_analysis(ctx: dict) -> dict:
    """没有 LLM 时的确定性结论（结构与 AI 版一致，前端不用分支）。"""
    target = ctx["target"]
    full = ctx["full"]
    lost = ctx.get("lost_points_total")
    if lost is None:
        lost = sum(k["lost_points"] for k in ctx["knowledge_points"])
    fc = ctx.get("forecast")
    has_data = _has_any_data(ctx)
    if fc:
        verdict = "可达" if fc["gap"] >= 0 else ("基本可达" if fc["gap"] > -10 else "有风险")
    elif ctx["overall"]["accuracy"] is not None:
        ratio = ctx["overall"]["accuracy"] / 100 * full
        verdict = "基本可达" if ratio >= target * 0.85 else "有风险"
    elif has_data:
        verdict = "有风险"
    else:
        verdict = "暂无足够数据"
    priorities = [
        {
            "title": k["name"],
            "gain": k["lost_points"],
            "why": f"正确率 {k['accuracy'] if k['accuracy'] is not None else '—'}%，未消灭错题 {k['wrong_open']} 道",
            "actions": ["先重刷该考点的错题", "再刷同考点专项练习"],
        }
        for k in ctx["knowledge_points"][:5]
        if k["lost_points"] > 0
    ]
    if has_data:
        summary = (
            f"当前可回收的失分约 {round(lost, 1)} 分"
            + (f"；趋势预测分 {fc['predicted']}，距目标 {fc['gap']} 分" if fc else "")
            + "。先把错题消灭，再补薄弱模块。"
        )
        suggestions = ["先做一次整卷模考拿到基线，再按提分地图逐项清掉"]
    else:
        summary = "还没有作答与模考记录，暂时算不出失分地图——先做几道题或一次整卷模考，再来看分析。"
        suggestions = ["先做一组专项练习或一次整卷模考，平台才有数据可分析"]
    return {
        "verdict": verdict,
        "summary": summary,
        "gap_breakdown": _gap_breakdown(ctx),
        "priorities": priorities,
        "risks": [] if ctx["exams"] else ["还没有整卷模考记录，无法评估真实考场水平"],
        "suggestions": suggestions,
        "stats": {
            "modules": ctx["modules"],
            "knowledge_points": ctx["knowledge_points"],
            "exams": ctx["exams"],
            "overall": ctx["overall"],
            "forecast": fc,
        },
        "target": target,
        "full": full,
        "has_data": has_data,
    }
