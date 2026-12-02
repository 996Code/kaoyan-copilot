"""知识点（考点）种子：按考研大纲原文细目填充 knowledge_points 表。

来源：199 管综大纲（MBA中国网/希赛网两版核对一致，自 2015 年未变）+
英语二大纲（2025 现行版，中公/新东方/中国教育在线三源一致）。
幂等：按 (module, name) 存在即跳过。用法：python -I scripts/seed_knowledge_points.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models.catalog import KnowledgePoint, Module, Subject  # noqa: E402

# 模块码 -> 考点列表（大纲细目，扁平化为可命题粒度）
POINTS = {
    # 199 管综 · 数学（大纲：算术/代数/几何/数据分析）
    "math": [
        # 算术
        "整数与整除", "奇数偶数", "质数合数", "分数小数百分数", "比与比例", "数轴与绝对值",
        # 代数
        "整式与因式分解", "分式运算", "集合", "一元二次函数", "指数对数函数",
        "一元一次方程", "一元二次方程", "二元一次方程组",
        "不等式性质", "均值不等式", "一元二次不等式", "绝对值不等式", "分式不等式",
        "等差数列", "等比数列",
        # 几何
        "三角形", "四边形", "圆与扇形", "长方体", "柱体", "球体",
        "平面直角坐标系", "直线与圆的方程", "距离公式",
        # 数据分析
        "加法乘法原理", "排列", "组合", "平均值", "方差与标准差", "数据图表",
        "事件及其运算", "古典概型", "伯努利概型",
    ],
    # 199 管综 · 逻辑（大纲：概念/判断/推理/论证）
    "logic": [
        "概念间关系", "定义与划分",
        "判断的种类", "判断间关系",
        "演绎推理", "归纳推理", "类比推理", "综合推理",
        "论证方式分析", "加强", "削弱", "解释",
        "混淆概念", "转移论题", "自相矛盾", "模棱两可", "不当类比", "以偏概全",
    ],
    # 199 管综 · 写作（评分维度考点化）
    "gz_writing": [
        "论证有效性分析·缺陷识别", "论证有效性分析·分析说理",
        "论说文·审题立意", "论说文·论据论证", "论说文·结构语言",
    ],
    # 英二 · 完形（考查技能）
    "cloze": [
        "词义辨析", "固定搭配", "逻辑衔接", "语法结构", "语境推断",
    ],
    # 英二 · 阅读（大纲八项技能）
    "reading": [
        "主旨要义", "具体信息", "词义推断", "判断推理引申",
        "作者意图观点态度", "文章结构与逻辑", "论证方法分析", "事实观点比较",
    ],
    # 英二 · 新题型 Part B（判断/概括/比较）
    "matching": [
        "判断概括匹配", "小标题匹配",
    ],
    # 英二 · 翻译（长难句处理技能）
    "translation": [
        "长难句拆分重组", "词义引申", "被动语态转换", "定语从句翻译", "状语从句翻译",
    ],
    # 英二 · 写作
    "en2_writing": [
        "应用文格式语域", "要点覆盖", "图表描述", "观点评论", "衔接连贯",
    ],
}

# 模块码 -> (科目码, 真实模块码) 映射（writing 两科目同名不同码）
MODULE_OF = {
    "math": ("gz199", "math"),
    "logic": ("gz199", "logic"),
    "gz_writing": ("gz199", "writing"),
    "cloze": ("en2", "cloze"),
    "reading": ("en2", "reading"),
    "matching": ("en2", "reading"),
    "translation": ("en2", "translation"),
    "en2_writing": ("en2", "writing"),
}

# 旧 AI 考点名 -> 标准菜单名（对齐早期自拟标注）
NORMALIZE = {
    "主旨题": "主旨要义",
    "细节题": "具体信息",
    "词义题": "词义推断",
    "推断题": "判断推理引申",
    "态度题": "作者意图观点态度",
    "观点归纳": "判断概括匹配",
    "细节匹配": "判断概括匹配",
}


def main() -> None:
    with SessionLocal() as s:
        mods = {
            (sub.code, m.code): m
            for m in s.scalars(select(Module)).all()
            for sub in [m.subject]
        }
        created = 0
        for key, names in POINTS.items():
            subject_code, module_code = MODULE_OF[key]
            mod = mods.get((subject_code, module_code))
            if mod is None:
                print(f"[skip] 模块不存在: {subject_code}/{module_code}")
                continue
            existing = {kp.name for kp in s.scalars(
                select(KnowledgePoint).where(KnowledgePoint.module_id == mod.id)
            ).all()}
            for sort, name in enumerate(names, 1):
                if name in existing:
                    continue
                s.add(KnowledgePoint(module_id=mod.id, code=f"kp_{sort:02d}", name=name, sort=sort))
                created += 1
        # 归一化旧 AI 考点名（同名合并：改挂到已存在的标准考点，删旧壳）
        s.flush()  # autoflush=False：新考点须先落库，下面 SELECT 才可见（老坑）
        merged = 0
        for old, new in NORMALIZE.items():
            for mod in set(mods.values()):
                src = s.scalar(select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mod.id, KnowledgePoint.name == old))
                dst = s.scalar(select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mod.id, KnowledgePoint.name == new))
                if src is None or dst is None:
                    continue
                from app.models.question import question_knowledge_point
                links = s.execute(
                    select(question_knowledge_point.c.question_id).where(
                        question_knowledge_point.c.knowledge_point_id == src.id)
                ).scalars().all()
                for qid in links:
                    has = s.execute(
                        select(question_knowledge_point).where(
                            question_knowledge_point.c.question_id == qid,
                            question_knowledge_point.c.knowledge_point_id == dst.id)
                    ).first()
                    if not has:
                        s.execute(question_knowledge_point.insert().values(
                            question_id=qid, knowledge_point_id=dst.id))
                s.execute(question_knowledge_point.delete().where(
                    question_knowledge_point.c.knowledge_point_id == src.id))
                s.delete(src)
                merged += 1
        s.commit()
        total = s.scalar(select(KnowledgePoint.id).limit(1)) and s.execute(
            select(KnowledgePoint.id).order_by(KnowledgePoint.id)).scalars().all() or []
        print(f"[seed] 新增考点 {created} 个，归一化旧标注 {merged} 处，当前共 {len(total)} 个考点")


if __name__ == "__main__":
    main()
