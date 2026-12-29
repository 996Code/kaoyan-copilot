"""分数口径：全站**唯一**的取整规则。

背景（2026-12-18 浏览器自审时发现）
------------------------------------
报告页同一道主观题会显示**三个不同的分数**：

    AI 评分：2.55 / 8.4      ← LLM 原始返回值
    得分 2.6/8.4             ← answer_records.score（NUMERIC(5,1) 落库时四舍五入）
    主观题 AI 评分 2.5 / 75  ← exam_records.subjective_score（Python round() 银行家舍入）

根因是**两套舍入规则**并存：

  * Python 内置 ``round()`` 是「银行家舍入」：``round(2.55, 1) == 2.5``
    （二进制浮点下 2.55 略小于 2.55，取偶）；
  * PostgreSQL 的 ``NUMERIC`` 是「四舍五入」：``2.55 → 2.6``。

同一个数在内存里和在库里差 0.1 分，学生看到的就是「AI 说 2.55，卷面算 2.5，
题目上又写 2.6」—— 三个数互相对不上，直接摧毁成绩可信度。

口径
----
所有**对外展示的分数**统一保留 **1 位小数**，四舍五入（ROUND_HALF_UP，
即「四舍五入到 0.1」，与阅卷习惯一致），并且**在写库之前**就取好整：

  * LLM 批改结果 → ``_apply_score`` 里取整后写 answer_records，
    同时把取整后的值回填到返回体（缓存里的原始值 2.55 也会被改成 2.6）；
  * 客观题得分 → ``round_score(full * ratio)``；
  * 卷面总分 = 逐题**已取整**分数之和，再取整一次（消除浮点噪声）。

为什么是 1 位小数：阅卷只到 0.5 分，题目分值本身也是 1 位小数
（8.4 / 6.4 / 12.5）；留 2 位小数只是把「取整规则不一致」的问题放大，
并无实际意义。
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Iterable

# 分数精度：1 位小数
SCORE_EXP = Decimal("0.1")


def round_score(value) -> float:
    """分数取整到 1 位小数（四舍五入 / ROUND_HALF_UP）。

    用 ``Decimal`` 而不是内置 ``round()``：后者的银行家舍入与
    PostgreSQL ``NUMERIC`` 的四舍五入不一致，会造成「内存里 2.5、
    库里 2.6」这种差 0.1 的漂移。

    >>> round_score(2.55)
    2.6
    >>> round_score(2.5)
    2.5
    >>> round_score(None)
    0.0
    """
    if value is None:
        return 0.0
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return 0.0
    try:
        return float(d.quantize(SCORE_EXP, rounding=ROUND_HALF_UP))
    except InvalidOperation:
        return 0.0


def sum_scores(values: Iterable) -> float:
    """逐题分数求和（先各自取整，再取整一次）。

    分母/分子都用它，保证「卷面总分 = 各题得分之和」在显示上一致。
    """
    total = 0.0
    for v in values:
        total += round_score(v)
    return round_score(total)
