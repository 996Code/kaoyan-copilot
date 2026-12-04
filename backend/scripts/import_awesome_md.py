"""awesome-ruankao Markdown 真题合并导入（高项）：补齐现有综合知识卷的缺题。

数据源：data/raw/awesome-ruankao/真题/信息系统项目管理师/{期次}/综合知识.md
格式：### 第N题 → 题干 → A、B、C、D、 → **答案**: X（「待补充」视为无答案，跳过）
只插入「该卷缺失题号」且四选项+答案齐全的题。

用法（backend 目录）：
  .venv/bin/python scripts/import_awesome_md.py --md "../data/raw/awesome-ruankao/真题/信息系统项目管理师/2021年下半年/综合知识.md" --term "2021年下半年"
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

YEAR = re.compile(r'(\d{4})年')


def parse_md(path):
    txt = Path(path).read_text(encoding='utf-8')
    # 兼容两种标题层级（### 第N题 / ## 第N题）
    blocks = re.split(r'#{2,3}\s*第(\d{1,2})题', txt)
    out = []
    for i in range(1, len(blocks) - 1, 2):
        no = int(blocks[i])
        body = blocks[i + 1]
        # 兼容「**答案**: A」与「**验证答案：A**」
        ans = re.search(r'\*\*(?:验证)?答案[:\uff1a]\s*([A-D])', body)
        if not ans:
            continue
        # 题干：答案行之前的非空行（去掉选项行）
        stem_lines = []
        options = {}
        cur_opt = None
        for line in body.split('\n'):
            line = line.strip()
            if line.startswith('**答案**'):
                break
            m = re.match(r'^-?\s*([A-D])[、.．]\s*(.+)$', line)
            if m:
                cur_opt = m.group(1)
                options[cur_opt] = m.group(2).strip()
                continue
            if cur_opt and line and not line.startswith('#') and not line.startswith('>'):
                options[cur_opt] += line  # 选项折行拼接
                continue
            if line and not line.startswith('#') and not line.startswith('>'):
                stem_lines.append(line)
        stem = '\n'.join(stem_lines).strip()
        if len(options) == 4 and stem:
            out.append({'no': no, 'stem': stem, 'options': options, 'answer': ans.group(1)})
    return out


def main(md_path, term):
    year_m = YEAR.search(term)
    year = int(year_m.group(1)) if year_m else 0
    questions = parse_md(md_path)
    print(f"解析出带答案题 {len(questions)} 道：题号 {sorted(q['no'] for q in questions)}")

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == 'gaoxiang'))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == 'gx_real')
        )
        paper = session.scalar(
            select(Paper).where(Paper.source == 'ruankao', Paper.name == f'{term} 综合知识')
        )
        if paper is None:
            # 机考批次卷之外的回忆合集（如 2024 合集 75 题）：自动建卷收录
            paper = Paper(
                name=f'{term} 综合知识', year=year, subject_id=subject.id,
                duration_minutes=150, total_score=75, source='ruankao',
            )
            session.add(paper)
            session.flush()
            section = PaperSection(
                paper_id=paper.id, module_id=real_mod.id, name='综合知识', sort=1,
                instructions='单项选择题，每题 1 分。（回忆版合集，部分批次题目）',
            )
            session.add(section)
            session.flush()
        section = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
        existing_nos = {
            q.number
            for q in session.scalars(
                select(Question).join(PaperQuestion, PaperQuestion.question_id == Question.id)
                .where(PaperQuestion.section_id == section.id)
            ).all()
        }
        inserted = 0
        for q in questions:
            if q['no'] in existing_nos:
                continue
            src = f'awesome:{term}:{q["no"]}'
            if session.scalar(select(Question.id).where(Question.source_note == src)):
                continue
            row = Question(
                module_id=real_mod.id,
                qtype='single_choice',
                number=q['no'],
                stem=q['stem'],
                options=[{'key': k, 'text': q['options'][k]} for k in 'ABCD'],
                answer=q['answer'],
                year=year,
                score=1.0,
                source_note=src,
                raw={'term': term, 'source_file': Path(md_path).name, 'source_type': 'real'},
            )
            session.add(row)
            session.flush()
            max_sort = session.scalar(
                select(PaperQuestion.sort).where(PaperQuestion.section_id == section.id)
                .order_by(PaperQuestion.sort.desc()).limit(1)
            )
            session.add(PaperQuestion(question_id=row.id, section_id=section.id, sort=(max_sort or 0) + 1))
            inserted += 1
        session.commit()
        total = len(session.scalars(
            select(PaperQuestion.id).where(PaperQuestion.section_id == section.id)
        ).all())
        print(f'补入 {inserted} 道；卷「{paper.name}」现共 {total} 题')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--md', required=True)
    ap.add_argument('--term', required=True)
    a = ap.parse_args()
    main(a.md, a.term)
