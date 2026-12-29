"""客观题判分核心 —— 全站唯一的判分规则来源。

题型（qtype）语义：
  single_choice  单选：答案一个字母
  multi_choice   多选：答案多个字母（会计/注会/税务师等必考）
  judge          判断：答案为 "对"/"错"（或 True/False/√/×）
  uncertain      不定项：多选的一种，计分规则见下
  translation/writing/essay  主观题 → 走 LLM 批改，不在本模块

多选/不定项的计分规则**按考试域与题目口径**（2026-12-29 定）：
  - 全对 → 满分；错选（选了错误项）→ 不得分；少选（选了但不全）→ 看口径：
      · 不得分       —— `raw.partial_credit = false`
                        （公考不定项：上海/北京/湖南等卷明文「多选、少选或错选均不得分」）
      · 按比例       —— `raw.partial_credit = "proportional"`
                        （公考天津选调「少选按比例得分」：得分 = 选中的正确项数 ÷ 正确项总数）
      · 一半分       —— 缺省/true（历史默认；会计域当前口径，官方细则尚未取到原文）
  - **不要按题面猜口径**：口径由源卷卷面说明决定，落库时写进 `raw.partial_credit`，
    判分只读这个字段（`grading_objective.py` 是唯一判分入口）。

所有 API 的判分（练习 check / 模考交卷 / 报告页回显）都走这里，
保证三处口径一致。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

from app.core.scores import round_score

# 题型常量
SINGLE = "single_choice"
MULTI = "multi_choice"
JUDGE = "judge"
UNCERTAIN = "uncertain"
SUBJECTIVE = {"translation", "writing", "essay"}

_JUDGE_TRUE = {"对", "正确", "√", "T", "true", "True", "TRUE", "Y", "yes"}
_JUDGE_FALSE = {"错", "错误", "×", "x", "F", "false", "False", "FALSE", "N", "no"}

# 选项字母表：A–H（英语二新题型 Part B 的选项是 A–G）
_LETTERS = "ABCDEFGH"
# 全角字母 → 半角（含 G/H）
_FULLWIDTH = str.maketrans("ＡＢＣＤＥＦＧＨ", "ABCDEFGH")


@dataclass
class GradeResult:
    """一次客观题判分的结果。"""

    is_correct: bool  # 是否算「答对」（部分给分的多选题：少选不算对）
    score_ratio: float  # 得分比例 0~1
    correct_answer: Optional[str]  # 归一化后的标准答案（供前端高亮）
    your_answer: Optional[str]  # 归一化后的作答
    detail: str = ""  # 判分说明（少选/错选等）
    partial: bool = False  # 是否是部分给分


def normalize_letters(ans: Any) -> str:
    """任意写法的答案 → 归一化的大写字母串（去重、按字母序）。

    支持 "A" / "A,C" / "ABC" / ["A","C"] / "a c" / "Ａ"（全角）。
    """
    if ans is None:
        return ""
    if isinstance(ans, (list, tuple, set)):
        items = [str(x) for x in ans]
    else:
        s = str(ans).strip()
        # 全角字母 → 半角
        s = s.translate(_FULLWIDTH)
        s = s.replace("，", ",").replace("、", ",").replace(" ", "")
        items = re.split(r"[,，、/;；|]+", s) if ("," in s) else [s]
    letters = set()
    for it in items:
        it = it.strip().upper()
        # "ABC" 这种连写要拆成 A B C
        for ch in it:
            # 字母表放宽到 A–H：英语二新题型（Part B）选项是 A–G，
            # 写死 A–E 会让 F/G 答案被归一化成空串 → 学生选对也判错。
            if ch in _LETTERS and (len(it) == 1 or it.isalpha()):
                letters.add(ch)
    return "".join(sorted(letters))


def normalize_judge(ans: Any) -> str:
    """判断题答案归一化 → 'T' / 'F'。"""
    if ans is None:
        return ""
    s = str(ans).strip()
    if s in _JUDGE_TRUE:
        return "T"
    if s in _JUDGE_FALSE:
        return "F"
    # 多字母答案取第一个（A=对 B=错）
    up = s.upper()
    if up in ("A", "B"):
        return "T" if up == "A" else "F"
    return ""


def is_objective(qtype: str) -> bool:
    return qtype in (SINGLE, MULTI, JUDGE, UNCERTAIN)


def partial_credit_mode(q) -> str:
    """少选给分口径：**"none" | "proportional" | "half"**。

    口径写在题目 `raw.partial_credit` 里（落库时按源卷卷面说明判定）：
      · false / "none"      → 少选不得分
      · "proportional"      → 少选按比例得分（选中的正确项数 ÷ 正确项总数）
      · true / "half" / 缺省 → 少选给一半分（历史默认）

    **缺省值不能拍脑袋**：会计职称域（初级/中级）官方口径是「每小题 2 分，
    全部选对得 2 分，部分选对每个选对的正确选项得 0.5 分」——那是**按选项数
    比例**，不是固定一半分。公考不定项则多为「少选不得分」。
    所以缺省按 "half"（保持历史行为，不静默改动已有成绩），
    但**每道题都应显式写口径**，写入脚本负责判定。
    """
    raw = getattr(q, "raw", None) or {}
    v = raw.get("partial_credit", True)
    if v is False:
        return "none"
    if v is True:
        return "half"
    s = str(v).strip().lower()
    if s in ("false", "none", "no", "0"):
        return "none"
    if s in ("proportional", "proportion", "ratio", "by_option"):
        return "proportional"
    return "half"


def partial_credit_allowed(q) -> bool:
    """少选是否给部分分（历史接口：只区分「给/不给」）。"""
    return partial_credit_mode(q) != "none"


def judge_option_key(q, value: str) -> str | None:
    """判断题的标准答案 → **选项键**（前端要按选项高亮，回传 'T'/'F' 高亮不出来）。

    判断题的选项固定是两项：key=A/B，text 是「对/错」或「正确/错误」。
    这里按选项文本反查：text 归一化成 T/F 与 value 一致的那个 key。
    没有可用选项时按 A=对 / B=错 兜底。
    """
    if not value:
        return None
    for o in getattr(q, "options", None) or []:
        key = (o.get("key") or "").strip().upper()
        if not key:
            continue
        if normalize_judge(o.get("text") or "") == value:
            return key
    return "A" if value == "T" else ("B" if value == "F" else None)


def grade(q, your: Any) -> GradeResult:
    """判一道客观题。q 需具备 qtype / answer 属性。"""
    qtype = q.qtype
    correct_raw = getattr(q, "answer", None)

    if qtype == JUDGE:
        ca = normalize_judge(correct_raw)
        ya = normalize_judge(your)
        ok = bool(ca) and ca == ya
        return GradeResult(
            is_correct=ok,
            score_ratio=1.0 if ok else 0.0,
            # 回传**选项键**（A/B），不是 'T'/'F' —— 前端按选项高亮
            correct_answer=judge_option_key(q, ca),
            your_answer=ya,
            detail="" if ok else ("判断错误" if ya else "未作答"),
        )

    if qtype in (MULTI, UNCERTAIN):
        ca = normalize_letters(correct_raw)
        ya = normalize_letters(your)
        if not ca:
            return GradeResult(False, 0.0, ca, ya, "题目无标准答案")
        if not ya:
            return GradeResult(False, 0.0, ca, ya, "未作答")
        ca_set, ya_set = set(ca), set(ya)
        if ca_set == ya_set:
            return GradeResult(True, 1.0, ca, ya, "完全正确")
        wrong_pick = ya_set - ca_set
        if wrong_pick:
            return GradeResult(
                False, 0.0, ca, ya,
                f"错选 {'/'.join(sorted(wrong_pick))}，不得分",
            )
        # 只少选：按口径给部分分
        mode = partial_credit_mode(q)
        missed = "/".join(sorted(ca_set - ya_set))
        if mode == "none":
            return GradeResult(
                False, 0.0, ca, ya,
                f"少选（漏选 {missed}），不得分",
            )
        if mode == "proportional":
            # 按比例得分：得分 = 选中的正确项数 ÷ 正确项总数
            # （不四舍五入比例 —— 最终分数由 scores.round_score 取整）
            ratio = len(ya_set) / len(ca_set)
            return GradeResult(
                False, ratio, ca, ya,
                f"少选（漏选 {missed}），按比例得分",
                partial=True,
            )
        return GradeResult(
            False, 0.5, ca, ya,
            f"少选（漏选 {missed}），得一半分",
            partial=True,
        )

    # single_choice（及未知客观题型）：按单选处理
    ca = normalize_letters(correct_raw)
    ya = normalize_letters(your)
    ok = bool(ca) and ca == ya
    return GradeResult(
        is_correct=ok,
        score_ratio=1.0 if ok else 0.0,
        correct_answer=ca or None,
        your_answer=ya or None,
        detail="" if ok else ("未作答" if not ya else "选择错误"),
    )


def score_for(q, your: Any) -> tuple[bool, float]:
    """返回 (is_correct, earned_score)；q.score 为该题满分。

    得分统一取整到 1 位小数（四舍五入）—— 与模考判分、主观题 AI 批改同一口径。
    """
    res = grade(q, your)
    full = float(getattr(q, "score", 0) or 0)
    return res.is_correct, round_score(full * res.score_ratio)
