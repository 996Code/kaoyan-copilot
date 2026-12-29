"""rubric（采分点细则）里的**噪声清洗**（幂等，带 --dry）。

背景（2026-12-22，页面截图评审）
----------------------------------
rubric 是**给 AI 阅卷看的**文本，但学生也能在报告页看到「采分点评分细则」。
它是从参考答案切出来的，所以把参考答案里的噪声也带进来了：

  * 申论 2 条：`**证明**：题干 3-gram 覆盖 1（≥0.90 门禁）；来自本地采集缓存 …`
    —— 采集管线的去重日志，**必须删**（它是我们的内部痕迹，还占了 13 分的采分点）；
  * 软考论文 1 条：整个第 1 条采分点就是
    `> 以下内容沿用底稿中的解析，仅供备考梳理，不是官方答案或范文。`
    —— 这不是采分点，是免责说明占了 25 分；
  * 架构师 1 条：采分点里塞着「# 批次二（CSDN/博客园回忆版本）」
    「> 数据来源: CSDN博主…」「> 验证状态: ⚠️ 回忆版…」；
  * 软考 1 条：「合并工作底稿」被当成了内部痕迹 —— **误删风险**，
    「工作底稿」是会计考试的正规术语（合并工作底稿 = 会计概念）。

**误删比留噪声更糟** —— 所以本脚本：
  * 只删**整条**纯噪声的采分点（整条都是日志/免责/来源行）；
  * 噪声出现在采分点**内部**时，只做中性化替换（不整条删）；
  * 「工作底稿」「审计底稿」这类**考试术语**一律不碰。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.page_noise import (  # noqa: E402
    clean_explanation_text,
    is_placeholder_analysis,
)
from app.models import Question  # noqa: E402

# 采分点里的噪声行（整行都是噪声 → 删掉这行）
_NOISE_LINE_RES = (
    re.compile(r"(?m)^.*(?:gram\s*覆盖|≥\s*0\.9\d\s*门禁|采集缓存|非生成内容|paperId).*$"),
    re.compile(r"(?m)^>\s*(?:数据来源|验证状态|来源说明)\s*[：:].*$"),
    re.compile(r"(?m)^#+\s*批次[一二三四五六七八九十\d].*$"),
    re.compile(r"(?m)^>\s*粉笔页面.*$"),
    re.compile(r"(?m)^>\s*以下内容沿用[^\n]*不是官方答案[^\n]*$"),
    re.compile(r"(?m)^>\s*以下答案与解析来自[^\n]*$"),
    re.compile(r"(?m)^\s*\*\*证明\*\*[：:].*$"),
)


def _clean_point(point: str) -> str | None:
    """清洗一条采分点。

    返回 **None** 表示这条整条都是噪声（删掉）；否则返回清洗后的文本。

    原则：**只删噪声行**，绝不动正文 —— 「合并工作底稿」「审计底稿」这类
    考试术语里的「底稿」不能被替换掉（用负向后顾排除「工作底稿」）。
    """
    t = point or ""
    for rx in _NOISE_LINE_RES:
        t = rx.sub("", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if not t:
        return None
    # 中性化：内部来源名 → 中性说法（不动「工作底稿」）
    t = re.sub(r"(?<!工作)(?<!用效果。)底稿", "原解析", t)
    t = t.replace("CSDN/博客园", "网络回忆")
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = t.strip(" ，,、；;")
    return t or None


def main(dry: bool) -> None:
    changed = 0
    dropped_points = 0
    fixed_points = 0
    with SessionLocal() as session:
        for q in session.scalars(select(Question)).all():
            raw = dict(q.raw or {})
            rt = raw.get("rubric_text")
            pts = raw.get("rubric_points")
            if not rt or not isinstance(pts, list):
                continue
            dirty = False

            new_pts = []
            for it in pts:
                if not isinstance(it, dict):
                    new_pts.append(it)
                    continue
                p = str(it.get("point") or "")
                np_ = _clean_point(p)
                if np_ is None:
                    dropped_points += 1
                    dirty = True
                    continue
                if np_ != p:
                    fixed_points += 1
                    dirty = True
                    it = {**it, "point": np_}
                new_pts.append(it)

            if not new_pts:
                # 采分点全被清掉 → 这条 rubric 整体作废（别留空壳）
                raw.pop("rubric_text", None)
                raw.pop("rubric_points", None)
                dirty = True
            elif dirty:
                # **分值重新分摊** —— 删掉噪声采分点后，原来的分值合计会
                # 小于题目满分（实测 708559：删 2 条 → 7.1 分 / 满分 8.3），
                # AI 阅卷按采分点累加给分 → 学生永远拿不到满分。
                # 所以按**剩余条数**重新均摊（最后一条补齐误差）。
                total = round(float(q.score or 0), 1)
                n = len(new_pts)
                per = round(total / n, 1)
                vals = [per] * n
                vals[-1] = round(total - per * (n - 1), 1)
                new_pts = [
                    {**it, "score": v} if isinstance(it, dict) else it
                    for it, v in zip(new_pts, vals)
                ]
                raw["rubric_points"] = new_pts
                # rubric_text 里的正文与采分点一一对应 → 重新拼
                raw["rubric_text"] = _rebuild_text(rt, new_pts)

            if dirty:
                q.raw = raw
                changed += 1

        session.flush()
        print(f"rubric 改动 {changed} 条（删掉整条噪声采分点 {dropped_points} 条，"
              f"中性化 {fixed_points} 条）")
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
            if ln.startswith("【总体评分档次】"):
                tail.append(ln)
                in_points = False
                continue
            continue
        if not in_points and (not tail or tail):
            if tail:
                tail.append(ln)
            else:
                head.append(ln)
    # 评分档次之后还有「论文专项要求」等附加段 —— 归到 tail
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
