"""启动自检（幂等，每次启动执行）：建缺失表、补列、灌考点种子。

替代手动迁移/种子脚本——考点数据本体在本文件（随代码走），
启动时自动写入数据库；重复执行无副作用。
"""

import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import engine  # noqa: E402
from app.models import Base  # noqa: E402
from app.models.catalog import KnowledgePoint, Module  # noqa: E402

# 模块码 -> 考点列表（考研大纲原文细目；管综自 2015 未变，英二 2025 现行版）
POINTS = {
    "math": [
        "整数与整除", "奇数偶数", "质数合数", "分数小数百分数", "比与比例", "数轴与绝对值",
        "整式与因式分解", "分式运算", "集合", "一元二次函数", "指数对数函数",
        "一元一次方程", "一元二次方程", "二元一次方程组",
        "不等式性质", "均值不等式", "一元二次不等式", "绝对值不等式", "分式不等式",
        "等差数列", "等比数列",
        "三角形", "四边形", "圆与扇形", "长方体", "柱体", "球体",
        "平面直角坐标系", "直线与圆的方程", "距离公式",
        "加法乘法原理", "排列", "组合", "平均值", "方差与标准差", "数据图表",
        "事件及其运算", "古典概型", "伯努利概型",
    ],
    "logic": [
        "概念间关系", "定义与划分",
        "判断的种类", "判断间关系",
        "演绎推理", "归纳推理", "类比推理", "综合推理",
        "论证方式分析", "加强", "削弱", "解释",
        "混淆概念", "转移论题", "自相矛盾", "模棱两可", "不当类比", "以偏概全",
    ],
    "gz_writing": [
        "论证有效性分析·缺陷识别", "论证有效性分析·分析说理",
        "论说文·审题立意", "论说文·论据论证", "论说文·结构语言",
    ],
    "cloze": [
        "词义辨析", "固定搭配", "逻辑衔接", "语法结构", "语境推断",
    ],
    "reading": [
        "主旨要义", "具体信息", "词义推断", "判断推理引申",
        "作者意图观点态度", "文章结构与逻辑", "论证方法分析", "事实观点比较",
    ],
    "matching": [
        "判断概括匹配", "小标题匹配",
    ],
    "translation": [
        "长难句拆分重组", "词义引申", "被动语态转换", "定语从句翻译", "状语从句翻译",
    ],
    "en2_writing": [
        "应用文格式语域", "要点覆盖", "图表描述", "观点评论", "衔接连贯",
    ],
}

# 种子键 -> (科目码, 真实模块码)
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

# 旧 AI 自拟考点名 -> 标准考点名（启动归一）
NORMALIZE = {
    "主旨题": "主旨要义",
    "细节题": "具体信息",
    "词义题": "词义推断",
    "推断题": "判断推理引申",
    "态度题": "作者意图观点态度",
    "观点归纳": "判断概括匹配",
    "细节匹配": "判断概括匹配",
}


def ensure_schema() -> None:
    """建缺失表 + 补列（全部幂等；create_all 只建缺的，不动已有表/数据）。"""
    from app.models import FavoriteQuestion, PaperGenJob, StudyGoal  # noqa: F401 确保新表注册

    Base.metadata.create_all(engine)
    from sqlalchemy import text

    with engine.begin() as conn:
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS grading_status VARCHAR(16) NOT NULL DEFAULT 'none'"
        ))
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS subjective_score NUMERIC(6,1)"
        ))
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS subjective_total NUMERIC(6,1)"
        ))
        conn.execute(text(
            "ALTER TABLE questions ADD COLUMN IF NOT EXISTS structured_analysis JSONB"
        ))
        conn.execute(text(
            "ALTER TABLE subjects ADD COLUMN IF NOT EXISTS track VARCHAR(16) NOT NULL DEFAULT 'kaoyan'"
        ))
        # 选做题（候选池）语义：高项案例 3 选 2 / 论文 N 选 1
        conn.execute(text(
            "ALTER TABLE paper_sections ADD COLUMN IF NOT EXISTS choose_count INTEGER"
        ))
        conn.execute(text(
            "ALTER TABLE paper_sections ADD COLUMN IF NOT EXISTS choice_note TEXT"
        ))
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS chosen_units JSONB"
        ))


def seed_kp_content() -> None:
    """考点讲解内容固化填充：随代码走（LLM 预生成后经 export_kp_content.py 导出为常量）。

    只填充 description 为 NULL 的考点（幂等；人工/后续生成的内容不被覆盖）。
    """
    try:
        from app.core.kp_content_data import KP_CONTENT
    except ImportError:
        return  # 常量文件尚未导出
    from app.core.db import SessionLocal
    from app.models import Subject

    with SessionLocal() as s:
        filled = 0
        for kp in s.scalars(select(KnowledgePoint)).all():
            if kp.description is not None:
                continue
            m = s.get(Module, kp.module_id)
            sub = s.get(Subject, m.subject_id) if m else None
            if sub is None:
                continue
            content = KP_CONTENT.get((sub.code, kp.name))
            if content:
                kp.description = content
                filled += 1
        s.commit()
        if filled:
            print(f"[bootstrap] 考点内容填充 {filled} 条")


def seed_knowledge_points() -> None:
    """考点种子 upsert + 旧标注归一（幂等）。"""
    from app.core.db import SessionLocal
    from app.models.question import question_knowledge_point

    with SessionLocal() as s:
        mods = {
            (m.subject.code, m.code): m
            for m in s.scalars(select(Module)).all()
        }
        created = 0
        for key, names in POINTS.items():
            subject_code, module_code = MODULE_OF[key]
            mod = mods.get((subject_code, module_code))
            if mod is None:
                continue
            existing = {
                kp.name for kp in s.scalars(
                    select(KnowledgePoint).where(KnowledgePoint.module_id == mod.id)
                ).all()
            }
            for sort, name in enumerate(names, 1):
                if name in existing:
                    continue
                s.add(KnowledgePoint(module_id=mod.id, code=f"kp_{sort:02d}", name=name, sort=sort))
                created += 1
        s.flush()  # autoflush=False：新建行要可见须先 flush（老坑）

        merged = 0
        for old, new in NORMALIZE.items():
            for mod in set(mods.values()):
                src = s.scalar(select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mod.id, KnowledgePoint.name == old))
                dst = s.scalar(select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mod.id, KnowledgePoint.name == new))
                if src is None or dst is None:
                    continue
                links = s.execute(
                    select(question_knowledge_point.c.question_id).where(
                        question_knowledge_point.c.knowledge_point_id == src.id)
                ).scalars().all()
                for qid in links:
                    has = s.execute(
                        select(question_knowledge_point.c.question_id).where(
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
        if created or merged:
            print(f"[bootstrap] 考点种子：新增 {created}，归一 {merged}")


def run_bootstrap() -> None:
    ensure_schema()
    seed_knowledge_points()
    seed_kp_content()
