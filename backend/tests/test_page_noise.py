"""页面上可见文本的噪声清洗（`app/core/page_noise.py`）单测。

**误删比留噪声更糟** —— 所以这些用例重点钉住「不该删的别删」：
  * 题面里的「72%」「粉笔：黑板」是真选项内容，不能被当成网页残渣；
  * 「审计工作底稿」「答案与解析来自底稿」这类正常术语要留；
  * 「不是原图」「结构化重绘示意」这类**有教学价值**的提示必须保留。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.page_noise import (  # noqa: E402
    clean_explanation_text,
    clean_question_text,
    is_placeholder_analysis,
    looks_like_web_scrape,
    strip_pipeline_log,
    strip_provenance_blocks,
    strip_web_ui,
)


def test_web_ui_removed_from_analysis():
    raw = (
        "B正确答案\n\n未作答你的答案\n\n34 %全站正确率\n\nD易错项\n\n"
        "解析视频\n\n粉笔 行测 会员\n\n21667984人已开通\n\n"
        "解析\n\n原式可转化为 (3/4 × 2015) = 1511.25，故正确答案为A。\n\n"
        "来源\n\n2014年浙江省公务员录用考试《行测》题（B类）第41题\n\n笔记"
    )
    out = clean_explanation_text(raw)
    assert "全站正确率" not in out
    assert "人已开通" not in out
    assert "解析视频" not in out
    assert "粉笔 行测 会员" not in out
    assert "故正确答案为A" in out
    # 真正的解析正文必须留着
    assert "2014年浙江省公务员录用考试" in out


def test_option_percent_not_deleted():
    """选项「72%」是真题内容 —— 不能被当成「全站正确率」那类残渣删掉。"""
    out = clean_question_text("72%")
    assert out == "72%"
    out2 = clean_question_text("粉笔：黑板")
    assert out2 == "粉笔：黑板"


def test_audit_worksheet_term_kept():
    """「审计工作底稿」是会计/审计题的正常术语。"""
    out = clean_question_text("以下关于审计工作底稿，说法错误的是（ ）。")
    assert "审计工作底稿" in out


def test_placeholder_analysis_detected():
    assert is_placeholder_analysis(
        "> 粉笔页面在本题只提供参考答案与「考点 / 来源」，没有单独的文字解析。"
    )
    assert is_placeholder_analysis(
        "**考点**：原因类\n> 粉笔申论页面对本题只提供「解析视频」入口，页面无视频地址与文字解析。"
    )
    assert not is_placeholder_analysis("本题考查关系代数表达式查询问题，故正确答案为B。")
    assert not is_placeholder_analysis("")


def test_pipeline_log_removed():
    raw = (
        "1.提升种植水平。投入技术、资金。\n\n"
        "**证明**：题干 3-gram 覆盖 1（≥0.90 门禁）；来自本地采集缓存 粉笔 paperId 199293，非生成内容。"
    )
    out = strip_pipeline_log(raw)
    assert "3-gram" not in out
    assert "门禁" not in out
    assert "提升种植水平" in out


def test_proof_word_kept_when_not_pipeline():
    """数学题里的「证明：…」不是我们的采集日志 —— 要留。"""
    raw = "证明：因为 a > b 且 b > c，所以 a > c。"
    assert strip_pipeline_log(raw) == raw


def test_provenance_block_dropped():
    raw = "> 来源说明：题干、表格、选项及答案转录自[公开回忆清单](https://x.com/a)，访问日期 2026-07-11。"
    assert strip_provenance_blocks(raw) == ""


def test_teaching_hint_preserved_and_neutralized():
    """「不是原图」这类提示有教学价值 —— 保留，但内部来源名要中性化。"""
    raw = (
        "> **公式转录（不是原始图片；来源非官方）：** "
        "以下四式逐项转录自固定 PDF 第 3 页。"
    )
    out = strip_provenance_blocks(raw)
    assert out, "教学提示不能被整行删掉"
    assert "不是原始图片" in out
    assert "固定 PDF" not in out
    assert "原卷" in out


def test_conflict_note_preserved():
    raw = (
        "> **版本冲突：** 该 PDF 第 3 页解析把 (1)～(5) 依次写作 `JSP`，"
        "本地底稿答案则依次写作 …两者均非官方；此处不据此裁决构件名称。"
    )
    out = strip_provenance_blocks(raw)
    assert "版本冲突" in out
    assert "不据此裁决" in out


def test_answer_disclaimer_preserved():
    raw = "> 以下内容沿用底稿中的解析，仅供备考梳理，不是官方答案或范文。"
    out = strip_provenance_blocks(raw)
    assert "不是官方答案" in out
    assert "底稿" not in out


def test_url_tail_removed():
    raw = "故正确答案为B。\n原文网址：https://www.sohu.com/a/311522939_186472?sec=wd"
    out = clean_explanation_text(raw)
    assert "sohu.com" not in out
    assert "故正确答案为B" in out


def test_looks_like_web_scrape():
    assert looks_like_web_scrape("34 %全站正确率")
    assert not looks_like_web_scrape("本题考查关系代数，故正确答案为B。")


def test_strip_web_ui_noop_for_normal_text():
    raw = "解析\n\n本题考查上下文语义。\n\n来源\n\n2014年浙江省公务员录用考试"
    assert strip_web_ui(raw) == raw


def test_clean_is_idempotent():
    raw = (
        "> **结构化重绘示意（不是原图；来源非官方）：** 根据固定 PDF 第 13 页转录层次嵌套。\n\n"
        "正文内容。\n\n**证明**：题干 3-gram 覆盖 1（≥0.90 门禁）；来自本地采集缓存，非生成内容。"
    )
    once = clean_explanation_text(raw)
    twice = clean_explanation_text(once)
    assert once == twice
