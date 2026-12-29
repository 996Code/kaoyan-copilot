"""分数口径一致性：AI 评分 / 题目得分 / 卷面总分必须是同一个数。

背景（2026-12-18 浏览器自审时抓到）
------------------------------------
高项案例卷交卷后，报告页同一道主观题显示三个分数：

    AI 评分：2.55 / 8.4      ← LLM 原始值
    得分 2.6/8.4             ← answer_records.score（NUMERIC(5,1) 四舍五入）
    主观题 AI 评分 2.5 / 75  ← exam_records.subjective_score（Python round 银行家舍入）

根因是两套舍入规则并存（Python 银行家舍入 vs PostgreSQL 四舍五入）。
修复后三者必须完全一致 —— 本测试把这条口径钉死。
"""

import pytest

from app.core.scores import round_score, sum_scores


def test_round_score_is_half_up_not_bankers():
    """2.55 必须进位到 2.6（Python 内置 round(2.55, 1) 会给 2.5）。"""
    assert round_score(2.55) == 2.6
    assert round_score(2.5) == 2.5
    assert round_score(2.45) == 2.5
    assert round_score(0.15) == 0.2  # 浮点陷阱：0.15*10 = 1.4999...
    assert round_score(8.35) == 8.4


def test_round_score_handles_none_and_garbage():
    assert round_score(None) == 0.0
    assert round_score("abc") == 0.0
    assert round_score("3.456") == 3.5


def test_sum_scores_equals_sum_of_rounded_parts():
    """卷面总分 = 逐题取整分之和（消除浮点噪声）。"""
    assert sum_scores([2.55, 2.55]) == 5.2  # 每题 2.6 → 合计 5.2
    assert sum_scores([1.0, 2.0, 3.0]) == 6.0
    assert sum_scores([]) == 0.0


def test_grade_writes_rounded_score_back_to_result():
    """LLM 批改：写库分与返回体的分必须是同一个（前端两处都读它）。"""
    from app.core.grading import _apply_score
    from app.models import AnswerRecord

    class _Q:
        score = 8.4

    row = AnswerRecord(score=None)
    result = {"score": 2.55, "max_score": 8.4,
              "dimensions": [{"name": "要点覆盖度", "score": 5.05, "max": 8.4}]}
    _apply_score(row, _Q(), result)
    assert float(row.score) == 2.6
    assert result["score"] == 2.6
    assert result["dimensions"][0]["score"] == 5.1  # 5.05 → 5.1（十进制看是 5.05 → 5.1）
    assert result["max_score"] == 8.4


def test_grade_score_never_exceeds_full_score():
    from app.core.grading import _apply_score
    from app.models import AnswerRecord

    class _Q:
        score = 8.4

    row = AnswerRecord(score=None)
    _apply_score(row, _Q(), {"score": 99})
    assert float(row.score) == 8.4
    _apply_score(row, _Q(), {"score": -5})
    assert float(row.score) == 0.0


@pytest.mark.parametrize(
    "value,expected",
    [(0, 0.0), (1, 1.0), (0.05, 0.1), (7.94, 7.9), (7.95, 8.0)],
)
def test_round_score_cases(value, expected):
    assert round_score(value) == expected
