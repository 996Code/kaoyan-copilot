"""主观题批改核心：评分档次、LLM 判分、结果缓存——手动批改接口与交卷自动批改共用。

分数写回 answer_records.score；结果存 ai_cache（question_id+kind+context_hash 唯一），
同一题同一份作答不重复调用（自动批改跑过的，报告页手动点「AI 批改」直接命中缓存）。
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import chat_complete, llm_ready
from app.core.scores import round_score
from app.core.settings_store import get_llm_config
from app.models import AiCache, AnswerRecord, ExamRecord, Question

GRADE_SYSTEM = (
    "你是一位严格按照考研阅卷标准打分的阅卷组长。根据给定的评分档次和维度，"
    "对学生的作答给出客观评分。输出必须是纯 JSON（不要 markdown 代码块），结构为：\n"
    '{"score": 数字, "max_score": 数字, "dimensions": [{"name": 维度名, "score": 数字, '
    '"max": 数字, "comment": "一句话评语"}], "strengths": ["..."], "weaknesses": ["..."], '
    '"suggestions": ["改进建议", "..."]}\n'
    "评分要贴合真实阅卷的严格度，分数从紧不给安慰分。"
)

# 主观题评分档次（按模块与题号；AI 卷主观题用 q.raw.rubric 直接指定）
RUBRICS = {
    ("translation", None): "考研英语二翻译（15分）：通读全文约150词的段落并翻译成汉语。档次：13-15分（忠实通顺，仅个别错漏）；10-12分（基本忠实，少量误解或不通顺）；7-9分（大意基本传达，有较多错译）；4-6分（仅译出部分内容）；1-3分（零散词语拼凑）。采分点为关键句的准确翻译。",
    ("writing", "en2_small"): "考研英语二小作文（10分）：应用文（邮件/通知/建议信等）。维度：格式与语域(2分)、要点覆盖(4分)、语言准确与多样(3分)、衔接连贯(1分)。",
    ("writing", "en2_big"): "考研英语二大作文（15分）：图表作文。维度：图表描述准确(5分)、观点评论合理(4分)、语言准确与多样(4分)、结构与衔接(2分)。",
    ("writing", "gz_small"): "199管综论证有效性分析（30分）：分析给定论证的缺陷。维度：缺陷识别（找出4个左右逻辑漏洞，12分）、分析说理（为何构成缺陷，12分）、结构与语言（6分）。学生未指出的缺陷不计分。",
    ("writing", "gz_big"): "199管综论说文（35分）：根据材料写论说文。维度：立意准确（10分）、论据与论证（15分）、结构与语言（10分）。跑题或立意偏差严重应大幅扣分。",
    ("essay", "shenlun"): (
        "公务员考试申论主观题：按给定的分值档次评分，采分点为「要点齐全 + 表述准确 + 结构清晰」。"
        "维度：要点覆盖（按参考答案的采分点逐条对照，漏一条扣一条）、"
        "表达准确（用词贴题、不跑题、不超出材料范围）、"
        "结构条理（分条分点、层次分明）、"
        "语言规范（书面语、无错别字与病句）。"
        "档次：分值85%以上=要点齐全且表述精准；70%-85%=要点基本齐全、个别点表述不准或条理略乱；"
        "50%-70%=要点缺失明显或只复述材料未归纳；50%以下=跑题、离题或几乎无有效作答。"
        "文章写作题还需额外评估标题、结构与论证，但不得因文采不足而大幅扣分。"
    ),
    # ---- 会计职称（初级/中级）主观题：计算题与简答题两套档次 ----
    ("essay", "chuji_calc"): (
        "会计职称考试主观计算题（综合题/实务题）：按参考答案给出的分步采分点逐条对照给分。"
        "维度："
        "公式与核算方法正确（是否选对会计政策、计量属性与计算公式，40%）、"
        "计算过程完整（关键中间步骤是否写出来，有无跳步导致无法复核，30%）、"
        "结果准确（金额、比例、税率等数值与参考答案一致，单位正确，20%）、"
        "结论与账务处理表述完整（分录借贷方向、科目名称、结论句，10%）。"
        "评分档次：85%以上=方法与结果均正确、过程清晰；"
        "60%-85%=主要方法正确但过程有跳步或个别数值误差；"
        "40%-60%=思路部分正确但关键步骤缺失或结果明显偏离；"
        "40%以下=方法错误、只抄结论、或与题目无关。"
        "若学生答案与参考答案数值不同但推理链条自洽且结果正确，按正确给分。"
    ),
    ("essay", "chuji_reason"): (
        "会计职称考试简答题（判断是否合法/是否符合规定/简要说明理由/计算并说明）："
        "按参考答案的采分点逐条对照给分。"
        "维度："
        "结论明确（先给出「符合规定/不符合规定/应当/可以」等明确判断，30%）、"
        "依据准确（引用正确的法律法规或会计准则条款名称与要点，30%）、"
        "结合题干事实（把资料中的具体条件代入推理，不是空谈法条，25%）、"
        "表述规范（书面语、结论与依据连成完整句子，15%）。"
        "评分档次：85%以上=结论、依据、结合事实三者齐备；"
        "60%-85%=结论正确但依据或结合事实有一处欠缺；"
        "40%-60%=只答了结论或只抄了法条未结合题干；"
        "40%以下=结论错误或答非所问。"
        "带分值标记（如「（0.5分）」「（1.5分）」）的参考答案，按其标注的采分点数量与顺序逐条给分。"
    ),
    # ---- 软考高项（信息系统项目管理师）主观题 ----
    ("essay", "gaoxiang_case"): (
        "软考信息系统项目管理师案例分析题：按参考答案的采分点逐条对照给分。"
        "维度："
        "问题识别准确（指出案例中存在的问题/需要回答的关键点，不少答不多答，30%）、"
        "依据与规则正确（引用项目管理知识体系或标准的正确条目，30%）、"
        "结合案例事实推理（把案例中的具体条件代入，不是背条目，25%）、"
        "表达与条理（分点作答、术语规范、结论明确，15%）。"
        "评分档次：85%以上=采分点基本全覆盖且推理正确；"
        "60%-85%=多数采分点答到，个别遗漏或表述不准；"
        "40%-60%=只答出部分要点、脱离案例事实；"
        "40%以下=答非所问或要点全错。"
    ),
    ("essay", "gaoxiang_paper"): (
        "软考信息系统项目管理师论文（75分）：按论文评分标准给分。"
        "维度："
        "项目背景与本人角色（10分）、"
        "主题相关的理论论述（项目管理的知识与工具，25分）、"
        "结合项目实际展开（用具体做法、数据、问题与解决过程贯穿全文，25分）、"
        "结构与行文（提纲清晰、分段合理、图文并茂、表达流畅，15分）。"
        "评分档次：85%以上=背景真实、理论贴题、结合项目充分、结构清晰；"
        "70%-85%=基本切题但项目结合不够深入或结构一般；"
        "55%-70%=论述空泛、缺少项目实际细节；55%以下=跑题或内容单薄。"
    ),
    # ---- 软考高级资格其余四科（系统分析师 / 系统架构设计师 / 网络规划设计师 /
    #      系统规划与管理师）的主观题档次 ----
    ("essay", "ruankao_case"): (
        "软考高级资格案例分析题（每道大题 25 分）：按参考答案的采分点逐条对照给分。"
        "维度："
        "问题识别准确（指出案例中存在的问题/需要回答的关键点，不少答不多答，30%）、"
        "依据与规则正确（引用该科目的教材/标准/技术规范的正确条目，30%）、"
        "结合案例事实推理（把案例中的具体条件代入，不是背条目，25%）、"
        "表达与条理（分点作答、术语规范、结论明确，15%）。"
        "评分档次：85%以上=采分点基本全覆盖且推理正确；"
        "60%-85%=多数采分点答到，个别遗漏或表述不准；"
        "40%-60%=只答出部分要点、脱离案例事实；"
        "40%以下=答非所问或要点全错。"
        "题面若给出小问分值（如「（8分）」），按该分值为该小问满分比例折算。"
    ),
    ("essay", "ruankao_essay"): (
        "软考高级资格论文（75分）：按论文评分标准给分。"
        "维度："
        "项目背景与本人角色（10分）、"
        "主题相关的理论论述（该科目的核心知识与工具，25分）、"
        "结合项目实际展开（用具体做法、数据、问题与解决过程贯穿全文，25分）、"
        "结构与行文（提纲清晰、分段合理、图文并茂、表达流畅，15分）。"
        "评分档次：85%以上=背景真实、理论贴题、结合项目充分、结构清晰；"
        "70%-85%=基本切题但项目结合不够深入或结构一般；"
        "55%-70%=论述空泛、缺少项目实际细节；55%以下=跑题或内容单薄。"
        "论文必须体现「本人参与的项目 + 理论工具 + 实施过程」三要素，"
        "缺少项目结合的论述不得给高分。"
    ),
}


def ctx_hash(question_id: int, kind: str, extra: str = "") -> str:
    return hashlib.md5(f"{question_id}|{kind}|{extra}".encode()).hexdigest()


def parse_json(text: str) -> dict | None:
    text = text.strip()
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def rubric_for(q: Question) -> Optional[str]:
    """主观题评分档次：AI 卷优先 q.raw.rubric，真题按模块+题号推。

    逐题细则优先：q.raw.rubric_text（高项论文逐条采分点，2026-12-17 起）
    → 比通用档次更贴题，LLM 判分才能落到该题的实际要求上。
    """
    raw = q.raw or {}
    text = raw.get("rubric_text")
    if text:
        return str(text)
    key = raw.get("rubric")
    if key:
        if key == "translation":
            return RUBRICS[("translation", None)]
        if key in ("en2_small", "en2_big", "gz_small", "gz_big"):
            return RUBRICS[("writing", key)]
        if key in ("shenlun", "chuji_calc", "chuji_reason", "gaoxiang_case", "gaoxiang_paper"):
            return RUBRICS[("essay", key)]
        if key in ("ruankao_case", "ruankao_essay"):
            return RUBRICS[("essay", key)]
    if q.module.code == "translation":
        return RUBRICS[("translation", None)]
    if q.module.code == "gw_shenlun":
        return RUBRICS[("essay", "shenlun")]
    if q.module.code == "writing":
        # 管综 56=论证有效性分析 57=论说文；英二 47=小作文 48=大作文
        if q.module.subject.code == "gz199":
            return RUBRICS[("writing", "gz_small" if q.number == 56 else "gz_big")]
        return RUBRICS[("writing", "en2_small" if q.number == 47 else "en2_big")]
    # 会计职称：计算题（带公式/分录/数值）与简答题（判断是否合法 + 说明理由）两套档次。
    # 判定依据优先看参考答案形态（分录/公式 → 计算题；「根据规定…符合规定」→ 简答题），
    # 再看题干措辞，最后落到科目默认（经济法基础类偏简答，实务/财管类偏计算）。
    if q.module.code.startswith("cj_"):
        return RUBRICS[("essay", _chuji_rubric_key(q))]
    # 软考高项：案例分析 vs 论文
    if q.module.code == "gx_case":
        return RUBRICS[("essay", "gaoxiang_case")]
    if q.module.code == "gx_essay":
        return RUBRICS[("essay", "gaoxiang_paper")]
    # 软考高级资格其余四科（分析师/架构师/网规师/规管师）：
    # 模块 code 带科目前缀（an_/ar_/net_/pl_）→ 按后缀判案例/论文。
    # **不加这段的后果**：这些科目的主观题 `rubric_for()` 返回 None →
    # `grade_answer()` 抛「该题不是可批改的主观题」→ 交卷后主观题**永远不批**，
    # 报告页只有客观分。
    if q.module.code.endswith("_case"):
        return RUBRICS[("essay", "ruankao_case")]
    if q.module.code.endswith("_essay"):
        return RUBRICS[("essay", "ruankao_essay")]
    return None


# 会计主观题的两类措辞特征
_CJ_CALC_STEM = re.compile(r"(计算|编制|核算|分录|金额为|金额是|多少|试算|列示|填列)")
_CJ_REASON_STEM = re.compile(
    r"(简要说明理由|说明理由|理由|是否符合|是否合法|是否正确|能否|是否应当|应如何|如何处理|"
    r"如何认定|是否构成|是否成立|如何确定|有何影响|应选择|哪种方案|是否需要)"
)
_CJ_CALC_ANS = re.compile(r"(借：|贷：|（P/|（F/|＝\s*\d|= *[A-Za-z]|\(\s*[A-Z]/|折现|年金|现值)")
_CJ_REASON_ANS = re.compile(r"(根据规定|符合规定|不符合|法律规定|相关规定|依据)")


def _chuji_rubric_key(q: Question) -> str:
    """会计主观题 → 计算题 / 简答题 档次的判定。"""
    stem = str(q.stem or "")
    ans = str(q.answer or "")
    if _CJ_CALC_ANS.search(ans):
        return "chuji_calc"
    if _CJ_REASON_ANS.search(ans) and not _CJ_CALC_STEM.search(stem):
        return "chuji_reason"
    if _CJ_REASON_STEM.search(stem):
        return "chuji_reason"
    if _CJ_CALC_STEM.search(stem):
        return "chuji_calc"
    # 都没有：经济法类默认简答，实务/财管类默认计算
    return "chuji_reason" if "fagui" in (q.module.subject.code or "") else "chuji_calc"


async def grade_answer(
    session: Session, exam_id: int, q: Question, answer_row: AnswerRecord, cfg: dict
) -> dict:
    """批改一题：查缓存→调 LLM→解析→写回分数与缓存。失败抛异常。

    注意：不 commit，由调用方决定提交粒度（接口一次提交、自动批改逐题提交）。
    """
    student_text = str(answer_row.answer or "")
    key = ctx_hash(q.id, "grade", f"{exam_id}|{student_text}")
    cache = session.scalar(
        select(AiCache).where(
            AiCache.question_id == q.id, AiCache.kind == "grade", AiCache.context_hash == key
        )
    )
    if cache is not None and cache.response_json:
        _apply_score(answer_row, q, cache.response_json)
        return cache.response_json

    rubric = rubric_for(q)
    if rubric is None:
        raise ValueError("该题不是可批改的主观题")

    user_prompt = (
        f"【评分标准】\n{rubric}\n\n"
        f"【满分】{q.score or 0} 分\n\n"
        f"【题目】\n{(q.stem or '')[:800]}\n\n"
        + (f"【参考答案（采分点依据）】\n{str(q.answer)[:2000]}\n\n" if q.answer else "")
        + f"【学生作答】\n{student_text[:4000]}"
    )
    text = await chat_complete(
        [
            {"role": "system", "content": GRADE_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        cfg,
        temperature=0.2,
    )
    parsed = parse_json(text)
    if parsed is None:
        raise ValueError("LLM 返回无法解析为 JSON")

    _apply_score(answer_row, q, parsed)
    session.add(
        AiCache(
            question_id=q.id, kind="grade", context_hash=key,
            response_json=parsed, response_text=text,
        )
    )
    return parsed


def _apply_score(answer_row: AnswerRecord, q: Question, result: dict) -> None:
    """分数写入答题记录（主观题得分覆盖，0~满分 封顶）。

    **统一取整到 1 位小数**（ROUND_HALF_UP）：LLM 常常给 2.55 这种两位小数，
    而落库列是 NUMERIC(5,1)（四舍五入），Python 内置 round() 又是银行家舍入
    —— 三处规则不一致会让报告页同一题显示三个分数（2.55 / 2.6 / 2.5）。
    这里先取整再写，并把取整后的值**回填到结果体**（缓存里的原始值也一并改掉），
    保证「AI 评分」「题目得分」「卷面总分」三者一致。
    """
    try:
        raw = float(result.get("score", 0))
    except (TypeError, ValueError):
        raw = 0.0
    score = round_score(max(0.0, min(raw, float(q.score or 0))))
    answer_row.score = score
    result["score"] = score
    # 维度分同理（前端「要点覆盖度 5.1/8.4」直接读这里的值）
    dims = result.get("dimensions")
    if isinstance(dims, list):
        for d in dims:
            if isinstance(d, dict) and d.get("score") is not None:
                try:
                    d["score"] = round_score(d["score"])
                except (TypeError, ValueError):
                    pass
    if result.get("max_score") is not None:
        try:
            result["max_score"] = round_score(result["max_score"])
        except (TypeError, ValueError):
            pass
