"""厂商水印 / 广告残渣的**落库清洗**（幂等，带 --dry）。

背景（2026-12-22，页面截图评审）
----------------------------------
软考题库的上游（51CTO / 软考达人 / 信管网 / 希赛点拨 / 无忧考培）把自己的
推广信息塞进了题目内容 —— 学生点开一道题先看到的是广告，答案里还带着
「51CTO 软考：rk.51cto.com8」这种水印（甚至**整道题的答案只有这一行**），
更糟的是水印还进了**采分点**（AI 阅卷把它当成一个 0.6 分的采分点）。

口径在 `app/core/vendor_noise.py`（唯一事实源），本脚本只负责**落库**：

  * 题面 / 选项 / 答案 / 解析 / 题组背景 —— 走 `page_noise`（含厂商清洗）
  * 采分点（`raw.rubric_points`）与 `raw.rubric_text` —— 单独清
  * **付费墙答案**（剥完只剩水印）→ 答案置空（前端有空态）

**误删比留噪声更糟** —— 所以只动**带精确签名**的文本，正文里的「中公」
「粉笔：黑板」「微信公众号」一律不动。

用法（backend 目录）：
    .venv/bin/python -I scripts/clean_vendor_noise.py --dry
    .venv/bin/python -I scripts/clean_vendor_noise.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.page_noise import (  # noqa: E402
    clean_explanation_text,
    clean_question_text,
)
from app.core.vendor_noise import (  # noqa: E402
    has_vendor_noise,
    is_paywalled,
    strip_vendor_noise,
)
from app.models import Question, QuestionGroup  # noqa: E402


def _clean_point(point: str) -> str:
    """清一条采分点。

    采分点是给 AI 阅卷看的 —— **整条都是水印 → 整条删**（它本来就不是
    采分点）；水印在中间 → 只摘水印。
    """
    t = point or ""
    if not t:
        return t
    if not has_vendor_noise(t):
        return t
    out = strip_vendor_noise(t)
    return out


def main(dry: bool) -> None:
    changed_q = 0
    changed_g = 0
    emptied_answers = 0
    dropped_points = 0
    changed_points = 0

    with SessionLocal() as session:
        for q in session.scalars(select(Question)).all():
            dirty = False

            # ---- 题面 / 选项（保守口径）----
            if q.stem:
                new = clean_question_text(q.stem)
                if new != q.stem:
                    q.stem = new
                    dirty = True
            if q.options:
                opts = []
                opt_dirty = False
                for o in q.options:
                    txt = o.get("text") or ""
                    new = clean_question_text(txt)
                    if new != txt:
                        o = {**o, "text": new}
                        opt_dirty = True
                    opts.append(o)
                if opt_dirty:
                    q.options = opts
                    dirty = True

            # ---- 答案 ----
            if q.answer:
                if is_paywalled(q.answer):
                    # 整条答案只剩付费墙水印 → 置空（前端有「本题暂无参考答案」空态）
                    q.answer = None
                    emptied_answers += 1
                    dirty = True
                else:
                    new = clean_explanation_text(q.answer)
                    if new != q.answer:
                        q.answer = new or None
                        dirty = True

            # ---- 解析 ----
            if q.analysis:
                new = clean_explanation_text(q.analysis)
                if new != q.analysis:
                    q.analysis = new or None
                    dirty = True

            # ---- 采分点 + rubric 文本 ----
            raw = dict(q.raw or {})
            pts = raw.get("rubric_points")
            if isinstance(pts, list) and pts:
                new_pts = []
                pt_dirty = False
                for it in pts:
                    if not isinstance(it, dict):
                        new_pts.append(it)
                        continue
                    p = str(it.get("point") or "")
                    np_ = _clean_point(p)
                    if np_ != p:
                        changed_points += 1
                        pt_dirty = True
                        if not np_.strip():
                            # 整条都是水印 → 这不是采分点，删掉
                            dropped_points += 1
                            continue
                        it = {**it, "point": np_}
                    new_pts.append(it)
                if pt_dirty:
                    raw["rubric_points"] = new_pts
                    dirty = True
                    rt = raw.get("rubric_text")
                    if isinstance(rt, str):
                        raw["rubric_text"] = _rebuild_text(rt, new_pts)

            if dirty:
                q.raw = raw
                changed_q += 1

        # ---- 题组背景 ----
        for g in session.scalars(select(QuestionGroup)).all():
            if not g.material:
                continue
            new = clean_question_text(g.material)
            if new != g.material:
                g.material = new or None
                changed_g += 1

        session.flush()
        print(f"题目改动 {changed_q} 道（付费墙答案置空 {emptied_answers} 条）")
        print(f"题组背景改动 {changed_g} 个")
        print(f"采分点改动 {changed_points} 条（整条水印删除 {dropped_points} 条）")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
