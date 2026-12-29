"""上游**元数据块**的落库清洗（幂等，带 --dry）。

背景（2026-12-24，页面截图评审 · 遗留 A 收尾）
------------------------------------------------
软考上游（信管网 / 科科过 / 希赛 / CSDN）在**参考答案**尾部常附一段
「考情 / 批次 / 数据来源」：

    **范文框架**：
    1. 项目介绍（400字）
    …
    ---
    ## 第四批次（11月5日）
    > ⚠️ 第四批次论文题目待补充，根据信管网信息推测与前三批次考点范围相近。
    参考链接：https://www.cnitpm.com/pm1/1528823xu626em3d.html
    ---
    ## 2023下半年论文考情总结
    | 批次 | 考试日期 | 论文题目 | 知识领域 |
    |------|---------|---------|---------|
    | 第一批 | 10月28日 | 论信息系统项目的干系人管理 | 干系人管理 |
    …
    ## 数据来源
    | 来源 | URL | 说明 |
    |------|-----|------|
    | 信管网 | https://www.cnitpm.com/pm1/1512604tus2tmzku.html | 论文汇总 |

这些**不是答案**，是上游的检索笔记 —— 但学生点开答案页就会看到它们，
而且它们还进了**采分点**（AI 阅卷把它们当成一个 4.7 分的采分点）。

**为什么不能靠关键词删**
  * 「批次」「来源」在**真答案**里也常见（「交付批次」「来源系统」）；
  * 真答案里也**有表格**（数据湖/数据仓库对比表、试题一览表）—— 删表格会
    把真内容删掉。

所以判据是**结构 + 位置**：
  1. 命中的是一个 **markdown 二级标题**（`## …`），
  2. 标题里含「考情 / 批次 / 数据来源 / 参考链接 / 来源说明」，
  3. 它**之后**的 600 字里出现 URL，或出现「考情 / 批次 / 题号」这类元数据词，
  4. 且这个标题**不是第一行**（第一行是标题 → 那是答案本身的开头）。

只有四条同时成立才切 —— 切在**第一个**这样的标题之前，保留前面全部真答案。

**分值不被破坏**
删掉整条噪声采分点后，原分值合计会小于题目满分（AI 阅卷按采分点累加
→ 学生永远拿不到满分）→ 所以按**剩余条数**重新均摊。

用法（backend 目录）：
    .venv/bin/python -I scripts/clean_upstream_meta.py --dry
    .venv/bin/python -I scripts/clean_upstream_meta.py
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

# 软考五科（上游会附考情/来源的只有这几科）
SUBJECT_CODES = ("gaoxiang", "analyst", "architect", "network", "planner")

# 元数据标题：markdown 二级标题 + 含这些词
_META_HEAD = re.compile(
    r"(?m)^#{2}[ \t]*(?:"
    r"第[一二三四五六七八九十0-9]+批次[^\n]*"
    r"|[^\n]{0,24}考情[^\n]*"
    r"|数据来源[^\n]*"
    r"|参考链接[^\n]*"
    r"|来源说明[^\n]*"
    r"|批次信息[^\n]*"
    r")$"
)
# 元数据块内的特征词
_META_BODY = re.compile(r"https?://|考情|批次|题号|考试日期|难度|来源\s*\|")
# 溯源表格行（整条都是链接）—— 单独出现在采分点里
# 注意：URL 后面还可能有第二列（「| 信管网 | https://… | 第二批次论文 |」），
# 所以不能只匹配到第一个 `|` 就结束 —— 用「整行含 URL 且以 | 开头并以 | 结尾」判定。
_LINK_ROW = re.compile(r"(?m)^[ \t]*\|.*https?://.*\|[ \t]*$")
# 「参考链接：…」行
_LINK_LINE = re.compile(r"(?m)^\s*(?:参考链接|原文网址|来源网址)\s*[:：].*$")


def cut_meta(text: str) -> str:
    """切掉尾部（首个命中处之后）的上游元数据块。"""
    t = text or ""
    if not t.strip():
        return t
    for m in _META_HEAD.finditer(t):
        # 标题不能在第一行（否则是答案本身的开头）
        if t[: m.start()].strip() == "":
            continue
        body = t[m.end(): m.end() + 600]
        if _META_BODY.search(body):
            head = t[: m.start()].rstrip()
            head = re.sub(r"(?:\n[ \t]*(?:---+|\*\*\*+|___+)[ \t]*)+$", "", head).rstrip()
            return re.sub(r"\n{3,}", "\n\n", head).strip()
    return t


def clean_point(point: str) -> str | None:
    """清洗一条采分点；整条都是噪声 → 返回 None（删掉）。"""
    t = cut_meta(point or "")
    # 整条都是溯源表格行 → 删
    t = _LINK_ROW.sub("", t)
    t = _LINK_LINE.sub("", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if not t:
        return None
    return t


def _rebuild_text(rubric_text: str, points: list[dict]) -> str:
    """按新采分点重拼 rubric_text（保留头部说明与评分档次）。"""
    lines = (rubric_text or "").split("\n")
    head: list[str] = []
    tail: list[str] = []
    in_points = False
    for ln in lines:
        if ln.startswith("【采分点】"):
            in_points = True
            head.append(ln)
            continue
        if in_points:
            if ln.startswith("【总体评分档次】") or ln.startswith("【通用扣分项】"):
                tail.append(ln)
                in_points = False
                continue
            continue
        if not tail:
            head.append(ln)
        else:
            tail.append(ln)
    out = list(head)
    out.append("")
    for i, it in enumerate(points, start=1):
        out.append(f"{i}. （{it.get('score')} 分）{it.get('point')}")
    out += tail
    return "\n".join(out)


def _reallocate(points: list[dict], total: float) -> list[dict]:
    """按剩余条数重新均摊分值（最后一条补齐误差）。"""
    total = round(float(total or 0), 1)
    n = len(points)
    if n == 0 or total <= 0:
        return points
    per = round(total / n, 1)
    vals = [per] * n
    vals[-1] = round(total - per * (n - 1), 1)
    return [{**it, "score": v} if isinstance(it, dict) else it for it, v in zip(points, vals)]


def main(dry: bool) -> None:
    changed_answers = 0
    changed_rubrics = 0
    dropped_points = 0

    with SessionLocal() as session:
        for code in SUBJECT_CODES:
            subject = session.scalar(select(Subject).where(Subject.code == code))
            if subject is None:
                continue
            mods = session.scalars(select(Module).where(Module.subject_id == subject.id)).all()
            mids = [m.id for m in mods]
            if not mids:
                continue
            for q in session.scalars(select(Question).where(Question.module_id.in_(mids))).all():
                dirty = False

                # ---- 答案 / 解析 ----
                for field in ("answer", "analysis"):
                    v = getattr(q, field) or ""
                    if not v.strip():
                        continue
                    nv = cut_meta(v)
                    if nv != v:
                        setattr(q, field, nv or None)
                        changed_answers += 1
                        dirty = True

                # ---- 采分点 ----
                raw = dict(q.raw or {})
                pts = raw.get("rubric_points")
                if not isinstance(pts, list) or not pts:
                    if dirty:
                        q.raw = raw
                    continue
                new_pts: list[dict] = []
                pdirty = False
                for it in pts:
                    if not isinstance(it, dict):
                        new_pts.append(it)
                        continue
                    p = str(it.get("point") or "")
                    np_ = clean_point(p)
                    if np_ is None:
                        dropped_points += 1
                        pdirty = True
                        continue
                    if np_ != p:
                        pdirty = True
                        it = {**it, "point": np_}
                    new_pts.append(it)
                if not new_pts:
                    raw.pop("rubric_text", None)
                    raw.pop("rubric_points", None)
                    dirty = True
                elif pdirty:
                    raw["rubric_points"] = _reallocate(new_pts, float(q.score or 0))
                    raw["rubric_text"] = _rebuild_text(raw.get("rubric_text") or "", new_pts)
                    dirty = True
                    changed_rubrics += 1
                if dirty:
                    q.raw = raw

        session.flush()
        print(f"答案/解析改动 {changed_answers} 处")
        print(f"rubric 改动 {changed_rubrics} 道（删掉整条噪声采分点 {dropped_points} 条）")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
