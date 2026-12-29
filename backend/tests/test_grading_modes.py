"""判分口径：多选少选三档 + 判断题选项键 + 空选算未作答。"""

from types import SimpleNamespace

from app.core.grading_objective import (
    grade, judge_option_key, normalize_letters, partial_credit_mode,
)


def _mc(answer="ABC", score=1.0, mode=None):
    raw = {} if mode is None else {"partial_credit": mode}
    return SimpleNamespace(qtype="multi_choice", answer=answer, score=score, raw=raw, options=None)


def test_partial_credit_modes():
    assert partial_credit_mode(_mc(mode=False)) == "none"
    assert partial_credit_mode(_mc(mode="none")) == "none"
    assert partial_credit_mode(_mc(mode="proportional")) == "proportional"
    assert partial_credit_mode(_mc(mode=True)) == "half"
    assert partial_credit_mode(_mc()) == "half"  # 缺省 = 历史默认


def test_少选按口径给分():
    # 不得分（公考上海/北京/湖南卷）
    res = grade(_mc(mode="none"), "AB")
    assert res.score_ratio == 0.0
    assert "不得分" in res.detail
    # 按比例（公考天津选调卷）：选中 2 / 正确 3
    res = grade(_mc(mode="proportional"), "AB")
    assert abs(res.score_ratio - 2 / 3) < 1e-6
    assert "按比例" in res.detail
    # 一半分（会计域当前口径）
    res = grade(_mc(mode="half"), "AB")
    assert res.score_ratio == 0.5


def test_全对与错选不受口径影响():
    res = grade(_mc(mode="none"), "ABC")
    assert res.is_correct and res.score_ratio == 1.0
    res = grade(_mc(mode="none"), "ABD")  # D 是错的
    assert not res.is_correct and res.score_ratio == 0.0
    assert "错选" in res.detail


def test_判断题回传选项键():
    q = SimpleNamespace(
        qtype="judge", answer="对", score=1.0, raw={},
        options=[{"key": "A", "text": "正确"}, {"key": "B", "text": "错误"}],
    )
    assert judge_option_key(q, "T") == "A"
    assert judge_option_key(q, "F") == "B"
    res = grade(q, "A")
    assert res.is_correct
    assert res.correct_answer == "A"  # 供前端按选项高亮


def test_字母表支持到H():
    assert normalize_letters("G") == "G"
    assert normalize_letters("H") == "H"
    assert normalize_letters("A,C") == "AC"
