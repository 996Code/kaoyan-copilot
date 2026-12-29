"""软考四科案例/论文解析器的判据单测。

覆盖 2026-12-22 修掉的几类真问题：
  * 「涉及…／考点：- xxx」形状的**考点提纲**被当成真题；
  * 答案里**重复一遍案例背景**（上游 PDF 抽取）→ 小问拿到的答案是背景；
  * 案例小问的参考答案里混进**论文范文**（网规师 2012/2013/2015 下）；
  * **编号串 JSON**（`1. {…}` `2. {…}`）的答案没有按段序配到小问；
  * 题面里混进「说明: 以上为信管网公布的…持续更新中」这类**来源说明**；
  * 答案开头**抄了一遍题面**（报告页白占版面）。

用例都是真实数据里的片段（可回溯到具体期次）。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.soft_case_parse import (  # noqa: E402
    _drop_restated_question,
    _is_background_copy,
    looks_like_essay_answer,
    parse_case_record,
)
from app.core.soft_exam import is_outline_text, is_placeholder_record  # noqa: E402


# ---------------------------------------------------------------- 占位判据


def test_outline_with_lead_line_is_placeholder():
    """分析师 2024 下「试题四」：首行「涉及…」，第二行才是「考点：- xxx」。

    这不是真题，只是上游整理的考点清单 —— 之前没被识别为占位，
    平台上会出现一道「涉及Netty框架、中间件特点、时序数据库特性。」的假题。
    """
    desc = (
        "涉及Netty框架、中间件特点、时序数据库特性。\n\n考点：\n"
        "- 中间件的定义和作用\n"
        "- Netty框架的特点和应用场景\n"
        "- 时序数据库的概念和适用场景"
    )
    assert is_outline_text(desc)
    assert is_placeholder_record(desc)


def test_plain_outline_is_placeholder():
    """分析师 2023 上「试题二~五」：整段就是「考点」提纲。"""
    desc = (
        "考点\n"
        "- 用例图、类图、顺序图的绘制与分析\n"
        "- 面向对象设计原则（SOLID原则）\n"
        "- 设计模式的识别与应用（如观察者模式、策略模式等）"
    )
    assert is_outline_text(desc)
    assert is_placeholder_record(desc)


def test_real_case_background_is_not_outline():
    """真题背景不能被误判成提纲。"""
    desc = "某高校拟开发毕业设计管理系统，涉及面向对象设计方法。"
    assert not is_outline_text(desc)
    assert not is_placeholder_record(desc)


def test_answer_with_subq_marks_is_not_outline():
    """带「【问题1】」的**答案**不是提纲（上游答案里也带「考点」字样）。"""
    ans = (
        "【问题 1】（4 分）\n"
        "数据机房设计标准分为（1）类，该项目将数据机房设计标准确定为 B 类。\n"
        "考点：电子信息系统机房设计规范 GB50174"
    )
    assert not is_outline_text(ans)
    assert not is_placeholder_record(ans)


def test_paper_essay_answer_is_not_placeholder():
    """论文范文是正常内容（论文区），不能被当成占位。"""
    text = (
        "随着网络技术的发展和企业规模的壮大，员工及\n"
        "各分支机构要求能随时随地安全可靠地访问企业内部资源。\n"
        "请围绕“网络规划与设计中的 VPN 技术”论题，依次对以下三个方面进行论述。"
    )
    assert not is_placeholder_record(text)


# ---------------------------------------------------------------- 答案污染


def test_background_copy_detected():
    bg = "阅读以下说明，回答问题 1 至问题 5。某企业实施数据机房建设项目，机房位于二层。"
    assert _is_background_copy(bg, bg)
    assert not _is_background_copy("完全不同的答案内容，用来答题。", bg)


def test_essay_answer_detected():
    """网规师 2012 下「试题1」：案例小问的答案是论文范文。"""
    essay = (
        "随着网络技术的发展和企业规模的壮大，员工及\n"
        "各分支机构要求能随时随地安全可靠地访问企业内部资源。\n"
        "请围绕“网络规划与设计中的 VPN 技术”论题，依次对以下三个方面进行论述。"
    )
    assert looks_like_essay_answer(essay)
    assert not looks_like_essay_answer("可用性指标 = 运营时间 / 全天时间 × 100%。")


def test_case_answer_not_treated_as_essay():
    ans = "数据机房设计标准为 B 类，依据是《电子信息系统机房设计规范》GB50174。"
    assert not looks_like_essay_answer(ans)


# ---------------------------------------------------------------- 题面抄答案


def test_drop_restated_question_when_answer_starts_midway():
    """答案从题面中间开始抄（PDF 抽取把「（4 分）」切掉了）。"""
    text = "（4 分）\n随着 DDoS 攻击的技术门槛越来越低，请列举常用的防护措施。"
    answer = (
        "分）\n随着 DDoS 攻击的技术门槛越来越低，请列举常用的防护措施。\n"
        "对于蠕虫病毒的攻击，在爆发之初一般可以采用：1、开启系统防火墙"
    )
    out = _drop_restated_question(text, answer)
    assert out.startswith("对于蠕虫病毒的攻击")
    assert "随着 DDoS" not in out


def test_drop_restated_question_keeps_real_answer():
    """答案不是题面的复制 → 原样保留。"""
    text = "请说明企业网络的可用性指标如何计算。"
    answer = "可用性 = 无故障运行时间 / 总运行时间 × 100%。"
    assert _drop_restated_question(text, answer) == answer


# ---------------------------------------------------------------- 端到端


def test_parse_case_record_drops_outline():
    """占位记录 → parse_case_record 返回 None。"""
    rec = {
        "id": "analyst-case-real-2024年下半年-4",
        "title": "试题四",
        "description": (
            "涉及Netty框架、中间件特点、时序数据库特性。\n\n考点：\n"
            "- 中间件的定义和作用\n"
            "- Netty框架的特点和应用场景\n"
            "- 时序数据库的概念和适用场景"
        ),
        "subQuestions": [
            {
                "question_label": "问题",
                "prompt": "涉及Netty框架、中间件特点、时序数据库特性。",
                "reference_answer": "1. 中间件定义与作用：……",
            }
        ],
    }
    assert parse_case_record(rec) is None


def test_parse_case_record_splits_background_and_subs():
    """分析师 2024 下「试题二」：desc = 背景 + 【问题N】内嵌 → 拆成背景 + 3 小问。"""
    rec = {
        "id": "analyst-case-real-2024年下半年-2",
        "title": "试题二",
        "description": (
            "某高校拟开发毕业设计管理系统，涉及面向对象设计方法。\n\n"
            "【问题1】\n根据系统需求，补充完善类图中缺失的类和关系。\n\n"
            "【问题2】\n绘制特定场景的时序图（顺序图）。\n\n"
            "【问题3】\n开闭原则在该系统设计中如何体现？\n\n"
            "参考答案：\n\n问题3：开闭原则(OCP)——对扩展开放，对修改关闭。"
        ),
        "subQuestions": [
            {
                "question_label": "问题",
                "prompt": (
                    "某高校拟开发毕业设计管理系统，涉及面向对象设计方法。\n\n"
                    "【问题1】\n根据系统需求，补充完善类图中缺失的类和关系。\n\n"
                    "【问题2】\n绘制特定场景的时序图（顺序图）。\n\n"
                    "【问题3】\n开闭原则在该系统设计中如何体现？\n\n"
                    "参考答案：\n\n问题3：开闭原则(OCP)——对扩展开放，对修改关闭。"
                ),
                "reference_answer": (
                    "【问题3】\n评分点：\n1. 开闭原则定义（关键词：对扩展开放、对修改关闭）。\n"
                    "2. 设计机制（关键词：抽象、多态、接口、抽象类）。\n"
                    "3. 应用方式（关键词：不修改已有代码、扩展新功能、继承、实现）。"
                ),
            }
        ],
    }
    case = parse_case_record(rec)
    assert case is not None
    assert "毕业设计管理系统" in case.background
    assert len(case.sub_questions) == 3
    # 小问3 的答案里不该带「参考答案：」后面的正文（泄题）
    assert "参考答案" not in " ".join(s.text for s in case.sub_questions)


def test_parse_case_record_strips_source_note():
    """规管师 2025 下「试题三」：题面里的「说明: 以上为信管网公布的…」要去掉。"""
    rec = {
        "id": "planner-case-real-2025年下半年-3",
        "title": "试题三",
        "description": "A公司和医院签了3年服务合同……",
        "subQuestions": [
            {
                "question_label": "问题",
                "prompt": (
                    "问题4（5分）\n\n判断题。\n\n"
                    "说明: 以上为信管网公布的2025年下半年系统规划与管理师案例分析真题"
                    "（学员回忆版），背景材料及详细答案持续更新中。"
                ),
                "reference_answer": "判断：无法作答\n依据：题干中未提供具体判断题内容",
            }
        ],
    }
    case = parse_case_record(rec)
    assert case is not None
    assert all("信管网" not in s.text for s in case.sub_questions)


def test_parse_case_record_numbered_json_answers():
    """规管师 2023 上「试题1」：编号串 JSON 的答案要按段序配到小问。"""
    rec = {
        "id": "planner-case-real-2023年上半年-1",
        "title": "试题1",
        "description": "小李是跨国公司新任命的IT服务经理……",
        "subQuestions": [
            {
                "question_label": "问题",
                "prompt": (
                    "问题：1.1\n（11分）\n\n(1)请补充服务级别跟踪表。\n\n"
                    "问题：1.2\n（8分）\n\n请完成下列问题正确答案的选择。\n\n"
                    "问题：1.3\n\n请简述服务级别管理应执行的事项。"
                ),
                "reference_answer": (
                    '1. {"补充服务级别跟踪表": "第一列：服务目录和SLA"}'
                    '\n2. {"问题1.1": "B", "问题1.2": "D"}'
                    '\n3. {"服务级别管理执行事项": "1. 更新服务目录；2. 监控SLA执行情况"}'
                ),
            }
        ],
    }
    case = parse_case_record(rec)
    assert case is not None
    assert len(case.sub_questions) == 3
    answers = [s.answer for s in case.sub_questions]
    assert "服务目录" in answers[0]
    assert "B" in answers[1]
    assert "更新服务目录" in answers[2]
