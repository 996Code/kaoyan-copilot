"""系统配置存取（system_settings 表）：LLM 网关、考试日期等运行时可变配置。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.setting import SystemSetting

LLM_KEYS = ("llm_base_url", "llm_api_key", "llm_model")

# 各考试域的考试日期：key = `exam_date_<域 key>`，value = YYYY-MM-DD
EXAM_DATE_PREFIX = "exam_date_"


def get_all(session: Session) -> dict[str, str]:
    rows = session.scalars(select(SystemSetting)).all()
    return {r.key: (r.value or "") for r in rows}


def get_llm_config(session: Session) -> dict[str, str]:
    d = get_all(session)
    return {k: d.get(k, "") for k in LLM_KEYS}


def get_exam_dates(session: Session) -> dict[str, str]:
    """后台配置过的「域 → 考试日期」。没配的域不在字典里。"""
    return {
        r.key[len(EXAM_DATE_PREFIX):]: (r.value or "")
        for r in session.scalars(select(SystemSetting)).all()
        if r.key.startswith(EXAM_DATE_PREFIX) and (r.value or "").strip()
    }


def set_many(session: Session, values: dict[str, str]) -> None:
    for k, v in values.items():
        row = session.get(SystemSetting, k)
        if row is None:
            session.add(SystemSetting(key=k, value=v or ""))
        else:
            row.value = v or ""
    session.commit()


def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 10:
        return "*" * len(key)
    return f"{key[:6]}***{key[-4:]}"
