"""信管网 DOCX 真题合并导入：解析已解密真题文档，补齐现有高项真题卷的缺题。

数据源：data/raw/cnitpm/*.docx（emacle/ruankao_itpm 公开整理，仅个人学习用途）。
解析规则：`N、` 题号 → 题干；`A、`-`D、` 选项（支持同行多选项）；`信管网参考答案：X`。
只插入「该卷当前缺失题号」且四选项+答案齐全的题；已有题不动。

用法（backend 目录）：
  .venv/bin/python scripts/import_cnitpm_docx.py --docx ../data/raw/cnitpm/2018a.docx --term "2018年上半年"
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

OPT = re.compile(r'^([A-D])、\s*(.+)$')
MULTI = re.compile(r'([A-D])、')
ANS = re.compile(r'信管网参考答案[：:]\s*([A-D])')
QNO = re.compile(r'^(\d{1,2})、\s*(.+)$', re.S)
YEAR = re.compile(r'(\d{4})年')


def parse_docx(path):
    d = Document(path)
    paras = [p.text.strip() for p in d.paragraphs if p.text.strip()]
    questions, cur, stage = [], None, 'stem'
    for t in paras:
        m_ans = ANS.search(t)
        m_q = QNO.match(t)
        if m_ans and cur:
            cur['answer'] = m_ans.group(1)
            questions.append(cur)
            cur, stage = None, 'stem'
            continue
        if m_q and 1 <= int(m_q.group(1)) <= 75:
            no = int(m_q.group(1))
            if cur is None or no >= cur['no']:
                if cur:
                    questions.append(cur)
                cur = {'no': no, 'stem': m_q.group(2), 'options': {}, 'analysis': ''}
                stage = 'opts'
            continue
        if cur is None:
            continue
        if '信管网解析' in t:
            stage = 'analysis'
            rest = t.split('信管网解析', 1)[1].lstrip('：: ')
            if rest:
                cur['analysis'] += rest + '\n'
            continue
        if stage == 'opts':
            idxs = [(m.start(), m.group(1)) for m in MULTI.finditer(t)]
            if idxs:
                for j, (pos, key) in enumerate(idxs):
                    end = idxs[j + 1][0] if j + 1 < len(idxs) else len(t)
                    raw = t[pos + len(key) + 1: end]
                    cur['options'][key] = re.sub(r'信管网解析.*$', '', raw).strip()
            elif not cur['options']:
                cur['stem'] += '\n' + t
            continue
        if stage == 'analysis':
            cur['analysis'] += t + '\n'
    if cur:
        questions.append(cur)
    return questions


def main(docx_path, term):
    year_m = YEAR.search(term)
    year = int(year_m.group(1)) if year_m else 0
    questions = [q for q in parse_docx(docx_path) if len(q['options']) == 4 and q.get('answer')]
    print(f"解析出完整题 {len(questions)} 道：题号 {sorted(q['no'] for q in questions)}")

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == 'gaoxiang'))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == 'gx_real')
        )
        paper = session.scalar(
            select(Paper).where(Paper.source == 'ruankao', Paper.name == f'{term} 综合知识')
        )
        if paper is None:
            print(f'找不到试卷「{term} 综合知识」，先跑 import_gaoxiang.py')
            return
        section = session.scalar(
            select(PaperSection).where(PaperSection.paper_id == paper.id)
        )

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
            src = f'cnitpm:{term}:{q["no"]}'
            if session.scalar(select(Question.id).where(Question.source_note == src)):
                continue
            row = Question(
                module_id=real_mod.id,
                qtype='single_choice',
                number=q['no'],
                stem=q['stem'],
                options=[{'key': k, 'text': q['options'][k]} for k in 'ABCD'],
                answer=q['answer'],
                analysis=(q['analysis'] or '').strip()[:1500] or None,
                year=year,
                score=1.0,
                source_note=src,
                raw={'term': term, 'source_file': Path(docx_path).name, 'source_type': 'real'},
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
    ap.add_argument('--docx', required=True)
    ap.add_argument('--term', required=True)
    a = ap.parse_args()
    main(a.docx, a.term)
