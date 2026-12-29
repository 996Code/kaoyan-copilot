"""全站页面上可见文本的噪声清洗（幂等，带 --dry）。

背景（2026-12-22，页面截图评审）
----------------------------------
逐页评审时抓到几类**学生直接看得见**的残渣（详见 `app/core/page_noise.py`
的说明）：粉笔网页的按钮/运营位文案、申论「粉笔页面只提供参考答案」的
占位解析、我们自己的采集门禁日志、答案末尾的「原文网址」行、以及架构师
卷里 21 处「固定 PDF 第 N 页 / 本地整理版 / 底稿」这类**取数过程痕迹**。

本脚本对**所有题目 + 题组背景**跑一遍 `page_noise.clean_visible_text()`，
并把「占位解析」（只是说明上游没有解析）置空 —— 前端本来就有「本题暂无
解析」空态，显示一句抱怨反而更糟。

**只清机械可判定的东西**：判断不了的一律不动（宁可留噪声，也不能把有
价值的解析误删）。

用法（backend 目录）：
    .venv/bin/python -I scripts/clean_page_noise.py --dry
    .venv/bin/python -I scripts -I scripts/clean_page_noise.py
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
    is_placeholder_analysis,
)
from app.models import Question, QuestionGroup  # noqa: E402


def main(dry: bool) -> None:
    changed_q = 0
    changed_g = 0
    cleared = 0
    with SessionLocal() as session:
        # ---- 题目：题面 / 选项 / 解析 / 答案 ----
        for q in session.scalars(select(Question)).all():
            dirty = False

            # 解析：占位 → 置空；否则走「解析/答案」口径的清洗
            analysis = q.analysis or ""
            if analysis and is_placeholder_analysis(analysis):
                q.analysis = None
                dirty = True
                cleared += 1
            elif analysis:
                new = clean_explanation_text(analysis)
                if new != analysis:
                    q.analysis = new or None
                    dirty = True

            # 答案
            if q.answer:
                new = clean_explanation_text(q.answer)
                if new != q.answer:
                    q.answer = new or None
                    dirty = True

            # 题面（保守口径：不做网页 UI 清洗）
            if q.stem:
                new = clean_question_text(q.stem)
                if new != q.stem:
                    q.stem = new
                    dirty = True

            # 选项（同上，保守口径）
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

            if dirty:
                changed_q += 1

        # ---- 题组背景（案例大题的说明）----
        for g in session.scalars(select(QuestionGroup)).all():
            if not g.material:
                continue
            new = clean_question_text(g.material)
            if new != g.material:
                g.material = new or None
                changed_g += 1

        session.flush()
        print(f"题目改动 {changed_q} 道（其中 {cleared} 条占位解析置空）")
        print(f"题组背景改动 {changed_g} 个")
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
