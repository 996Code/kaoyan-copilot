"""修软考「一题多空」题：按**上游的「第N空」标记**把题干里的兄弟空标成「（不作答）」。

背景（2026-12-22）
------------------
软考（高项/分析师/架构师/网规师/规管师）有一类题：**一道原题含 2~N 个空**，
上游题库把它拆成多条 Question，每条只考其中一个空，并在题干里标着
「请作答第N空。」/「（第N空）」/「选项（第一空）」。

上游的标记**三种写法都有**，且**不统一**：

  ① 前缀「请作答第1个空。」/「请作答第2空。」 —— 分析师（xiaolidan 库）大量使用
  ② 行尾「……（第66空）:」/「……（第1空）」 —— 架构师（awesome-ruankao 库）
  ③ 行内「……（ ）（第1空）……（ ）（第2空）」 —— 架构师少数题

`app/core/gaoxiang_multiblank.py` 的 `blank_number_from_markers()` 已经能读懂
这三种标记；但**上游库里还留着没被清洗掉的「翻译：」「题目:」前缀**，标记本身
也被 `clean_page_noise` 洗掉了，所以本脚本**先按标记把归属定下来**，
再改写题干。

**幂等**：改写后本题的空是「（ ）」、兄弟空是「（不作答）」，
再跑一次不会二次改写。

用法（backend 目录）：
  .venv/bin/python -I scripts/fix_gaoxiang_multiblank_markers.py --dry
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.gaoxiang_multiblank import (  # noqa: E402
    _is_composite,
    _rewrite,
    blank_number_from_markers,
    parse_blanks,
)
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

SUBJECT_CODES = ("gaoxiang", "analyst", "architect", "network", "planner")

# 上游题干里的**题库标签前缀**（不是题干的一部分）——
# 必须先剥掉，否则标记读不到（「解析：翻译：……（第1空）」里的「第1空」还在，
# 但前缀会让「行内标记」的判定错位）。
_LABEL_PREFIX = re.compile(r"^\s*(?:解析\s*[:：]\s*)?翻译\s*[:：]\s*")
_QUESTION_LABEL = re.compile(r"^\s*题目\s*:\s*")
_LEAD_BLANK = re.compile(
    r"^\s*请作答第\s*(?:[0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*(?:个)?\s*空[。．.]?\s*"
)


def _strip_labels(stem: str) -> str:
    t = stem or ""
    t = _LEAD_BLANK.sub("", t)
    t = _LABEL_PREFIX.sub("", t)
    t = _QUESTION_LABEL.sub("", t)
    return t.strip()


def main(dry: bool) -> None:
    total = 0
    with SessionLocal() as session:
        for code in SUBJECT_CODES:
            subject = session.scalar(select(Subject).where(Subject.code == code))
            if subject is None:
                print(f"[{code}] 科目不存在，跳过")
                continue
            mod_ids = [
                m.id for m in session.scalars(
                    select(Module).where(Module.subject_id == subject.id)
                ).all()
            ]
            rows = session.scalars(
                select(Question).where(
                    Question.module_id.in_(mod_ids),
                    Question.qtype == "single_choice",
                )
            ).all()

            changed: list[tuple[Question, str]] = []
            for q in rows:
                stem = q.stem or ""
                text, blanks = parse_blanks(stem)
                if len(blanks) < 2:
                    continue
                opts = {o.get("key"): (o.get("text") or "") for o in (q.options or [])}
                # 选项本身是**组合值** → 一道题同时填多个空，不能压扁
                if _is_composite(Item_stub(opts, q.answer)):
                    continue
                slot = blank_number_from_markers(text, blanks)
                if slot < 0:
                    continue
                # 已经改写过（唯一的「（ ）」+ 其余「（不作答）」）→ 跳过
                empties = [i for i, b in enumerate(blanks) if b.kind == "empty"]
                noasks = [i for i, b in enumerate(blanks) if b.kind == "noask"]
                if len(empties) == 1 and len(noasks) == len(blanks) - 1:
                    continue
                new_stem = _rewrite(text, blanks, slot)
                if not new_stem or new_stem == stem:
                    continue
                changed.append((q, new_stem))

            print(f"[{code}] {subject.name}：需要按标记改写 {len(changed)} 道")
            for q, new_stem in changed[:10]:
                print(f"  id={q.id} no={q.number}")
                print(f"    旧: {q.stem[:120]}")
                print(f"    新: {new_stem[:120]}")
            if len(changed) > 10:
                print(f"  …（其余 {len(changed) - 10} 道略）")
            total += len(changed)

            if not dry:
                for q, new_stem in changed:
                    q.stem = new_stem
                session.commit()
                ids = [q.id for q, _ in changed]
                if ids:
                    n = purge_exam_records_for_questions(session, ids)
                    session.commit()
                    print(f"  已写库 {len(changed)} 道，清理模考记录 {n} 条")

        print(f"\n合计改写 {total} 道")
        if dry:
            session.rollback()
            print("（dry-run，未写库）")


class Item_stub:
    """`_is_composite` 只需要 options + answer。"""

    def __init__(self, options: dict, answer):
        self.options = options
        self.answer = (answer or "").strip()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
