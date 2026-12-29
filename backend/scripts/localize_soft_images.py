"""软考四科**配图本地化**的一次性修复脚本（幂等）。

背景（2026-12-22）
------------------
页面截图评审时发现：软考案例/单选的题面里，图要么是一行外链明文
（「图片：https://www.rkpass.cn/...png」，前端只放行 `/paper-assets/`，
外链图**根本不渲染**），要么指向一个磁盘上**不存在**的文件
（`/paper-assets/soft/xxxx.jpg` → 404）。

根因有三条，都已在上游修掉：
  1. `soft_assets` 与 `soft_case_parse` 各有一套图片 URL 正则/命名口径 ——
     一套保留 chaiding 的 `-ruankao` 后缀、一套去掉 → **同一张图两个 hash**
     → 素材下载了一份、库里引用另一份（63 张图 404）；
  2. 单选题（题干/选项/解析）与论文（写作要点）里的图**从来没被处理过** ——
     `soft_assets.embed()` 只在案例重建脚本里调用；
  3. 案例重建脚本把 `![](图)` 追加到背景尾部，而背景正文里原有的
     「图片：<url>」那一行**没被删** → 同一张图在页面上出现两次
     （一次明文 URL、一次图片）。

本脚本把**全库**软考四科的正文（图在题面、选项、解析、答案、题组背景里）
统一走 `soft_assets.rewrite_images()`，并把历史上已经写死的旧站内路径
（`/paper-assets/soft/<旧hash>.<ext>`）按新口径重算。

用法（backend 目录）：
    .venv/bin/python -I scripts/localize_soft_images.py --dry
    .venv/bin/python -I scripts/localize_soft_images.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core import soft_assets  # noqa: E402
from app.core.soft_exam import SUBJECTS  # noqa: E402
from app.models import Module, Question, QuestionGroup, Subject  # noqa: E402

# 旧的站内图片路径（历史写死的 hash）
OLD_REF_RE = re.compile(r"/paper-assets/soft/([0-9a-f]{16}\.[a-zA-Z]+)")


def _hash_to_url() -> dict[str, str]:
    """旧/新两种命名口径的 hash → 原始 URL。

    历史上有两套口径：
      * 保留 `-ruankao` 后缀的 hash（`soft_assets` 旧版）；
      * 去掉后缀的 hash（`soft_case_parse` 旧版）。

    返回的键是**旧站内路径**（`/paper-assets/soft/<name>`），
    值是原始外链 —— `rewrite_images(resolve=…)` 用它把旧路径还原成外链。
    """
    out: dict[str, str] = {}
    urls: list[str] = []

    def walk(o) -> None:
        if isinstance(o, str):
            for u in soft_assets.urls_in(o):
                if u not in urls:
                    urls.append(u)
        elif isinstance(o, list):
            for x in o:
                walk(x)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)

    fixtures = Path(__file__).resolve().parent / "fixtures"
    for f in sorted(fixtures.glob("ruankao_*.json")):
        walk(json.loads(f.read_text(encoding="utf-8")))

    for u in urls:
        for v in (u, soft_assets.canonical_url(u)):
            name = f"{hashlib.sha1(v.encode('utf-8')).hexdigest()[:16]}{soft_assets.ext_of(v)}"
            out[f"{soft_assets.PUBLIC_PREFIX}/{soft_assets.ASSET_SUBDIR}/{name}"] = u
    return out


def main(dry: bool) -> None:
    h2u = _hash_to_url()
    print(f"可反查的图 hash {len(h2u)} 条")

    def resolve(path: str) -> str | None:
        return h2u.get(path)

    with SessionLocal() as session:
        total = 0
        for sub in SUBJECTS:
            subject = session.scalar(select(Subject).where(Subject.code == sub.code))
            if subject is None:
                continue
            mods = session.scalars(
                select(Module).where(Module.subject_id == subject.id)
            ).all()
            mids = [m.id for m in mods]
            if not mids:
                continue
            n_sub = 0

            # ---- 题组背景（案例大题）----
            for g in session.scalars(
                select(QuestionGroup).where(QuestionGroup.module_id.in_(mids))
            ).all():
                new, k = soft_assets.rewrite_images(g.material or "", resolve=resolve)
                if k:
                    g.material = new
                    n_sub += k

            # ---- 题目：题面 / 选项 / 解析 / 答案 ----
            for q in session.scalars(
                select(Question).where(Question.module_id.in_(mids))
            ).all():
                changed = False
                new, k = soft_assets.rewrite_images(q.stem or "", resolve=resolve)
                if k:
                    q.stem = new
                    changed = True
                    n_sub += k
                if q.options:
                    opts = []
                    for o in q.options:
                        ntxt, k = soft_assets.rewrite_images(
                            o.get("text") or "", resolve=resolve
                        )
                        if k:
                            n_sub += k
                            changed = True
                            o = {**o, "text": ntxt}
                        opts.append(o)
                    q.options = opts
                for attr in ("analysis", "answer"):
                    val = getattr(q, attr) or ""
                    new, k = soft_assets.rewrite_images(val, resolve=resolve)
                    if k:
                        setattr(q, attr, new)
                        changed = True
                        n_sub += k
                if changed:
                    total += 1

            print(f"  [{sub.code}] 改写 {n_sub} 处")
        session.flush()
        print(f"合计改写题目 {total} 道")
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
