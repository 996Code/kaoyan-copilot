"""软考四科「一题多空」的**归属裁决表**（人工核定，随 git 走）。

背景（2026-12-25）
------------------
软考管线（`app/core/soft_pipeline.py`）里，「一题多空」的归属有三条自动规则：

  1. **上游标记规则** —— 题干里明写「选项（第一空）」「（第66空）」（最硬的证据）
  2. **fixtures 规则** —— 同一卷同一题干骨架的一组 entry，按原卷题号升序 ↔ 空位顺序
  3. **DB 归组兜底** —— 题干骨架相同的多空题在库内归组

三条规则都判不出、或判出的结果**互相冲突**时，需要人工裁决 —— 就是这张表。

**为什么需要它（实测案例）**
--------------------------
「下列测试指标中，属于光纤指标的是（ ），设备（ ）可在光纤的一端测得光纤传输上的
损耗。」这一道题，上游在**四个期次**存了**五份**记录，答案互相冲突：

  | entry                        | 期次        | 题号 | 答案(选项)   | 答案值      |
  |------------------------------|-------------|------|--------------|-------------|
  | network-real-2024年下半年-056 | 2024下半年 | 56   | A 回波损耗    | 回波损耗     |
  | network-real-2025年下半年-006 | 2025下半年 | 6    | B 回波损耗    | 回波损耗     |
  | network-real-2025年下半年-028 | 2025下半年 | 28   | C 波长窗囗参数 | 波长窗囗参数 |
  | network-real-2019年下半年-063 | 2019下半年 | 63   | A 波长窗口参数 | 波长窗口参数 |
  | network-real-2019年下半年-064 | 2019下半年 | 64   | D 光时域反射仪 | 光时域反射仪 |

规则 2 判不出（组内题号 6 与 28 不连续 → 弃用）；规则 3 因为 063/064 已各占一个空位
而把剩下的题晾着（→ 题面里留着原卷题号「（63）（64）」，学生不知道该填哪个）。

**裁决口径**
------------
沿用现库已核对过的归属（**不追求「理论上更优」，只追求「稳定且可解释」**）：

  * 第一空（属于光纤指标的是）：2024-056、2025-006、2019-063
  * 第二空（设备）：2025-028、2019-064

其中 063 与 028 的答案值其实是同一个（波长窗口参数 / 波长窗囗参数），上游把它们
分别摆在了第一空与第二空 —— 这是**上游的答案冲突**，不是我们的判断错误；
不擅自选边，按现库已核对状态固化。

**表结构（schema 2）**
--------------------
值有两种形态：

  * **整数** —— 只定空位序号（0 起）：本题答第几个空，其余空标「（不作答）」。
  * **对象** —— 除空位归属外，还修正**题面 / 选项组 / 答案**。

对象形态是为「**选项与答案对不上**」那类题准备的（2026-12-26 审计发现）：

    架构师 2024 下半年第 1 题原卷是两个空、给两组选项（答案 B、D）；
    上游题库只存了**第二空**那组选项，却配了**第一空**的答案字母 B
    → 库里 B = 「不可否认性」，但正确答案是「机密性」
    → 学生按题目理解选「机密性」（C）被判错，选 B 也不对。

这类题自动规则全都判不出来（题面被上游洗掉了「选项（第N空）」尾标），
只能按**原卷**（`data/raw/awesome-ruankao/真题/.../综合知识.md`）人工核定，
并把选项组 + 答案 + 题面一起修正。

**用法**
----
`app/core/soft_pipeline.py` 的第 6 步之后调用 `apply_verdicts()`：
按 `source_note`（`ruankao:<科目>:<上游 entry id>`）改写题面（必要时同时改选项与答案）。
本表只列**自动规则判不出或判出冲突**的题；其余由规则自动处理。

新增裁决时：键写 `ruankao:<科目>:<entry id>`；值写空位序号，或写对象
`{blank, stem, options, answer, other_blank, reason}`。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_FIXTURES = Path(__file__).resolve().parents[2] / "scripts" / "fixtures"
VERDICT_FILE = _FIXTURES / "soft_multiblank_verdicts.json"

# 空位：全角/半角括号 + 可选编号 + 空白
_SLOT = re.compile(r"[（(]\s*(\d{1,3}|不作答)?\s*[)）]")
_NOASK = "（不作答）"
_BLANK = "（ ）"


def load_verdicts() -> dict:
    """读裁决表（文件不存在 → 空 dict）。

    schema 1：值是整数（空位序号）。
    schema 2：值是对象（还带题面/选项/答案的修正）。
    """
    if not VERDICT_FILE.exists():
        return {}
    try:
        data = json.loads(VERDICT_FILE.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    raw = data.get("verdicts") or {}
    out: dict = {}
    for key, val in raw.items():
        if isinstance(val, int):
            out[key] = val
        elif isinstance(val, dict) and _has_action(val):
            out[key] = val
    return out


def _has_action(val: dict) -> bool:
    """对象形态的裁决至少得能做**一件事**，否则视为无效条目。

    可做的动作：
      * `blank`（int）—— 改写题面的空位归属；
      * `stem`（str）—— 直接换题面；
      * `options`（dict）—— 换选项组；
      * `answer`（str）—— 改答案字母。
    """
    if isinstance(val.get("blank"), int):
        return True
    for key, typ in (("stem", str), ("options", dict), ("answer", str)):
        v = val.get(key)
        if isinstance(v, typ) and v:
            return True
    return False


def rewrite_by_verdict(stem: str, claimed: int) -> str:
    """本题要答的空 → 「（ ）」；其余空 → 「（不作答）」。

    **同一编号的空只处理一次**（上游的「（33）（34）」里编号各不相同，
    但「（ ）」这种**无编号**的空全部 key 为空串 —— 不能按 key 去重，
    否则第二个空会被当成「同一个空」跳过（实测：架构师 2024 下半年第 1 题
    的两个「（ ）」只改了第一个，第二个原样留着 → 学生看到两个空）。
    """
    out: list[str] = []
    last = 0
    idx = 0
    for m in _SLOT.finditer(stem or ""):
        out.append(stem[last : m.start()])
        out.append(_BLANK if idx == claimed else _NOASK)
        last = m.end()
        idx += 1
    out.append(stem[last:])
    return "".join(out)


def _apply_one(q, verdict) -> bool:
    """把一条裁决落到题目上。返回是否改了东西。"""
    if isinstance(verdict, int):
        new_stem = rewrite_by_verdict(q.stem or "", verdict)
        if new_stem and new_stem != q.stem:
            q.stem = new_stem
            return True
        return False

    changed = False
    # **空位归属**（`blank`）：本题答第几个空 → 其余空标「（不作答）」。
    # 必须**先**改题面，再改答案 —— 顺序反了的话，`rewrite_by_verdict` 会把
    # 已经改好的「（不作答）」再当成空位改一次。
    blank = verdict.get("blank")
    if isinstance(blank, int) and not isinstance(blank, bool):
        new_stem = rewrite_by_verdict(q.stem or "", blank)
        if new_stem and new_stem != q.stem:
            q.stem = new_stem
            changed = True
    stem = verdict.get("stem")
    if isinstance(stem, str) and stem and stem != q.stem:
        q.stem = stem
        changed = True
    options = verdict.get("options")
    if isinstance(options, dict) and options:
        new_opts = [
            {"key": k, "text": str(options[k])} for k in sorted(options)
        ]
        old_opts = [
            {"key": o.get("key"), "text": o.get("text")} for o in (q.options or [])
        ]
        if new_opts != old_opts:
            q.options = new_opts
            changed = True
    answer = verdict.get("answer")
    if isinstance(answer, str) and answer and answer != q.answer:
        q.answer = answer
        changed = True
    return changed


def apply_verdicts(session, verdicts: dict | None = None) -> int:
    """按裁决表改写软考四科多空题的题面（必要时同时改选项与答案）。

    返回改动的题目数。

    **幂等**：改写后题面是「唯一的（ ）+ 其余（不作答）」，再跑会得到同样的结果。
    """
    from sqlalchemy import select

    from app.models import Question, Subject

    table = verdicts if verdicts is not None else load_verdicts()
    if not table:
        return 0
    subjects = {
        s.id
        for s in session.scalars(
            select(Subject).where(
                Subject.code.in_(("analyst", "architect", "network", "planner"))
            )
        ).all()
    }
    if not subjects:
        return 0
    changed = 0
    for note, verdict in table.items():
        q = session.scalar(select(Question).where(Question.source_note == note))
        if q is None:
            continue
        if _apply_one(q, verdict):
            changed += 1
    if changed:
        session.commit()
    return changed
