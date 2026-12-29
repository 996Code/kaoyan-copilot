"""采分点按句切分（`app/core/rubric_split.py`）单测。

**旧实现从来没切过** —— 切句正则贪婪，句末标点被下一段吞掉，最后落到
`buf[:limit]` 的硬截断（全库审计：45 条 ≥215 字的采分点里 35 条句中被砍断）。

所以这里钉死三件事：
  1. **真的按句切**（标点跟着前一句）；
  2. **不丢内容**（切前后拼起来等于原文）；
  3. **不超长**（每块 ≤ limit）。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.rubric_split import (  # noqa: E402
    ends_mid_sentence,
    split_points_by_length,
)


def test_splits_at_sentence_boundary():
    t = "第一句内容在这里。第二句内容在这里。第三句内容在这里。第四句内容在这里。"
    parts = split_points_by_length(t, 12)
    assert parts == [
        "第一句内容在这里。",
        "第二句内容在这里。",
        "第三句内容在这里。",
        "第四句内容在这里。",
    ]


def test_short_text_untouched():
    t = "很短的采分点。"
    assert split_points_by_length(t, 220) == [t]


def test_empty():
    assert split_points_by_length("") == []
    assert split_points_by_length("   ") == []


def test_no_content_loss():
    t = "题干：" + "这是一个测试句子。" * 40
    parts = split_points_by_length(t, 60)
    assert all(len(p) <= 60 for p in parts)
    assert "".join(parts).replace("\n", "") == t.replace("\n", "")


def test_single_long_sentence_falls_back_to_subpunctuation():
    """没有句末标点 → 按次级标点切，而不是硬砍。"""
    t = "甲" * 100 + "，" + "乙" * 100 + "，" + "丙" * 100
    parts = split_points_by_length(t, 120)
    assert len(parts) >= 2
    assert all(len(p) <= 120 for p in parts)


def test_no_punctuation_at_all_is_hard_split():
    t = "A" * 500
    parts = split_points_by_length(t, 220)
    assert len(parts) >= 3
    assert all(len(p) <= 220 for p in parts)


def test_newline_is_separator():
    t = "第一行内容。\n第二行内容。\n第三行内容。"
    parts = split_points_by_length(t, 8)
    assert len(parts) >= 2
    assert all(len(p) <= 8 for p in parts)


def test_ends_mid_sentence_detector():
    assert not ends_mid_sentence("这是一句完整的话。")
    assert ends_mid_sentence("这是一句被硬砍的半截话")
    assert ends_mid_sentence("")
