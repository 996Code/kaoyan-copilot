"""厂商水印 / 广告残渣清洗（`app/core/vendor_noise.py`）单测。

**误删比留噪声更糟** —— 所以这些用例重点钉住「不该删的别删」：
  * 「中公」出现在「ISSE-CMM中公共特性」「材料中公文的标题」里是**正文**；
  * 「粉笔：黑板」是**真题选项**；「微信公众号」是**申论材料**（政务微信）；
  * 「希赛点拨：」后面是**真的知识点讲解** —— 只摘标签，正文必须留。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.vendor_noise import (  # noqa: E402
    is_paywalled,
    strip_vendor_noise,
    truncate_after_next_paper,
)


def test_51cto_paywall_prefix_removed():
    raw = (
        "非学员版本，学员专属版本请进入 51CTO 软考网站\n"
        "51CTO 软考教研团队出品 51CTO 软考：rk.51cto.com8"
    )
    assert strip_vendor_noise(raw) == ""


def test_51cto_orphan_watermark_removed():
    """上游截断后的孤儿形态：「， 软考网站 / 51CTO 软考：rk.51cto.com8」。"""
    raw = "， 软考网站\n 51CTO 软考：rk.51cto.com8"
    assert strip_vendor_noise(raw) == ""


def test_watermark_inside_answer_removed_but_content_kept():
    raw = (
        "1. Redis 优势\n"
        "① 数据类型丰富\n"
        "， 软考网站\n"
        " 51CTO 软考：rk.51cto.com9\n"
        "Redis 提供 RDB、AOF 持久化。"
    )
    out = strip_vendor_noise(raw)
    assert "51CTO" not in out
    assert "软考网站" not in out
    assert "Redis 提供 RDB、AOF 持久化。" in out


def test_ruankaodaren_block_removed():
    raw = (
        "（ ）是连接甲方的流程，通过识别、定义、定约、监控、报告和 软考达人：软考专业备考平台，"
        "免费提供6w+软考题库，1TB免费专业备考资料 手机端题库：微信搜索「软考达人」 / "
        "PC端题库：www.ruankaodaren.com 信管网(www.cnitpm.com)：专业高级系统规划与管理师考试网站、"
        "培训机构、服务商 信管网资料库(www.cnitpm.com/down/)：全面、丰富的系统规划与管理师考试备考"
        "精品资料库，所有资料免费下载。 评审等活动。"
    )
    out = strip_vendor_noise(raw)
    assert "软考达人" not in out
    assert "ruankaodaren" not in out
    assert "cnitpm" not in out
    assert "评审等活动" in out


def test_garbled_option_cleaned():
    raw = (
        "Requirements analysis无忧考T劣23/ PC端题库：www.ruankaodaren.com"
        "2016年下半年信息系统项目管理师下午试题1及分析"
    )
    out = strip_vendor_noise(raw)
    assert out == "Requirements analysis"


def test_cnitpm_answer_tail_removed():
    raw = "（1-(1-R)2）+（1-(1-R)3）信管网参考答案：C"
    assert strip_vendor_noise(raw) == "（1-(1-R)2）+（1-(1-R)3）"


def test_xisaidiabo_label_removed_content_kept():
    raw = (
        "PING命令使用ICMP回送请求与回送回答报文来测试两主机间的连通性。 "
        "希赛点拨： 当发现IP报头出错时，将发送参数问题的报文。"
    )
    out = strip_vendor_noise(raw)
    assert "希赛点拨" not in out
    assert "当发现IP报头出错时" in out
    assert "PING命令使用ICMP" in out


def test_wuyoukao_header_removed():
    raw = "项目组合组件旨在生成共同的结果或达成共同的利益心 无忧考培网络辅导"
    out = strip_vendor_noise(raw)
    assert "无忧考" not in out
    assert "项目组合组件" in out


def test_legit_content_kept():
    """这些一个字符都不能动。"""
    for raw in (
        "依据ISSE-CMM中公共特性的成熟度等级定义，（）不属于ISSE-CMM的Level2:规划和跟踪级。",
        "材料中公文的标题为《关于调整在本市销售的免疫……》",
        "72%",
        "粉笔：黑板",
        "老王通过手机关注医院微信公众号，完成了挂号、诊间结算。",
    ):
        assert strip_vendor_noise(raw) == raw, raw


def test_is_paywalled():
    assert is_paywalled("， 软考网站\n 51CTO 软考：rk.51cto.com8")
    assert is_paywalled(
        "非学员版本，学员专属版本请进入 51CTO 软考网站\n"
        "51CTO 软考教研团队出品 51CTO 软考：rk.51cto.com8"
    )
    assert not is_paywalled("Redis 支持字符串、列表、集合。")
    assert not is_paywalled("")


def test_truncate_after_next_paper():
    raw = (
        "(2) 项目总结讨论的内容: ①项目绩效; ②技术绩效\n"
        "(答案包括但不限于以上内容)\n"
        "2016 年下半年信息系统项目管理师 下午试卷 II\n"
        "试题一、论信息系统项目的绩效管理\n"
        "绩效管理是任何组织都必须要面对的问题"
    )
    out = truncate_after_next_paper(raw)
    assert "下午试卷" not in out
    assert "项目总结讨论的内容" in out
    assert "绩效管理是任何组织" not in out


def test_idempotent():
    raw = (
        "1. Redis 优势\n， 软考网站\n 51CTO 软考：rk.51cto.com9\n"
        "Redis 提供 RDB、AOF 持久化。\n希赛点拨： 补充说明。"
    )
    once = strip_vendor_noise(raw)
    twice = strip_vendor_noise(once)
    assert once == twice
