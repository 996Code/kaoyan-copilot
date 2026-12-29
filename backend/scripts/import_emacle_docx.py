"""希赛网（emacle）DOCX 真题导入：解析 2020 年信息系统项目管理师上午真题。

数据源：data/raw/cnitpm_emacle/*.docx（希赛网公开整理，仅个人学习用途）。

两种文档：
  * `2020quiz.docx`：题干 + 选项 + 「参考答案: B」+ 解析（一份）
  * `2020quiz-附答案.docx`：只有题干与选项，答案在**文末答案表**（另一份）

排版特点（和信管网不一样）：
  * 题号行：`1、（）使系统的描述…` / `2、TCP/IP 模型中，（）协议属于网络层的协议。 A.ARP`
    （题干与第一个选项同行）
  * 选项：`A.原型化方法 B.面向对象方法C.结构化方法`（点号/黏连）
  * 答案：`D.面向服务的方法参考答案: B`（粘在最后一个选项行尾）
  * 答案表：`1、   B 2、   A 3、   D 4、   A 5、   C …`（一行 10 题，顿号分隔）

用法（backend 目录）：
  .venv/bin/python -I scripts/import_emacle_docx.py --term "2020年下半年"
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_lookup import find_paper  # noqa: E402
from app.models import (  # noqa: E402
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

OPT_INLINE = re.compile(r"(?<![A-Za-z])([A-D])\s*[.．、,，]\s*")
ANS_INLINE = re.compile(r"参考答案\s*[：:]\s*([A-D])")
QNO = re.compile(r"^(\d{1,2})、\s*(.+)$", re.S)
YEAR = re.compile(r"(\d{4})年")
ANSKEY = re.compile(r"(\d{1,3})\s*[、,，]\s*([A-D])")
LINK = re.compile(r"https?://\S+")


def _split_inline_opts(text: str) -> tuple[str, dict[str, str]]:
    """把一行切成 (题干残留, {A:…,B:…,C:…,D:…})。"""
    marks = list(OPT_INLINE.finditer(text))
    if not marks:
        return text.strip(), {}
    head = text[: marks[0].start()].strip()
    opts: dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        key = m.group(1)
        if key in opts:
            continue
        opts[key] = text[m.end(): end].strip()
    return head, opts


def parse_docx(path: Path) -> tuple[list[dict], dict[int, str]]:
    """→ (题目列表, 文末答案表)。"""
    d = Document(str(path))
    paras = [p.text.strip() for p in d.paragraphs if p.text.strip()]
    questions: list[dict] = []
    cur: dict | None = None
    stage = "stem"

    def close():
        nonlocal cur
        if cur is not None:
            questions.append(cur)
            cur = None

    for t in paras:
        m_ans = ANS_INLINE.search(t)
        if m_ans:
            head = t[: m_ans.start()].strip()
            if head and cur is not None:
                h2, o2 = _split_inline_opts(head)
                if o2:
                    if h2:
                        cur["stem"] = (cur["stem"] + "\n" + h2).strip() if cur["stem"] else h2
                    for k, v in o2.items():
                        cur["options"].setdefault(k, v)
                elif cur["options"]:
                    last = sorted(cur["options"])[-1]
                    cur["options"][last] = (cur["options"][last] + head).strip()
                else:
                    cur["stem"] = (cur["stem"] + "\n" + head).strip() if cur["stem"] else head
            if cur is not None:
                cur["answer"] = m_ans.group(1)
                close()
            stage = "stem"
            continue
        m_q = QNO.match(t)
        if m_q and 1 <= int(m_q.group(1)) <= 75:
            close()
            no = int(m_q.group(1))
            head, opts = _split_inline_opts(m_q.group(2))
            cur = {"no": no, "stem": head, "options": dict(opts), "analysis": "", "answer": None}
            stage = "opts" if opts else "stem"
            continue
        if cur is None:
            continue
        if t.startswith("解析"):
            stage = "analysis"
            continue
        if stage == "opts":
            head, opts = _split_inline_opts(t)
            if opts:
                if head:
                    cur["stem"] = (cur["stem"] + "\n" + head).strip() if cur["stem"] else head
                for k, v in opts.items():
                    cur["options"].setdefault(k, v)
            elif cur["options"]:
                last = sorted(cur["options"])[-1]
                cur["options"][last] = (cur["options"][last] + t).strip()
            else:
                cur["stem"] = (cur["stem"] + "\n" + t).strip() if cur["stem"] else t
            continue
        if stage == "analysis":
            cur["analysis"] += t + "\n"
            continue
        head, opts = _split_inline_opts(t)
        if opts:
            cur["stem"] = (cur["stem"] + "\n" + head).strip() if cur["stem"] else head
            for k, v in opts.items():
                cur["options"].setdefault(k, v)
            stage = "opts"
        else:
            cur["stem"] = (cur["stem"] + "\n" + t).strip() if cur["stem"] else t
    close()

    # 文末答案表：最后一行的 `1、 B 2、 A …`（成对 ≥3 次）
    key: dict[int, str] = {}
    for t in paras[-12:]:
        pairs = ANSKEY.findall(t)
        if len(pairs) >= 3:
            for no, letter in pairs:
                n = int(no)
                if 1 <= n <= 75:
                    key[n] = letter
    for q in questions:
        q["options"] = {k: v for k, v in q["options"].items() if v}
        q["analysis"] = LINK.sub("", q["analysis"]).strip()
    return questions, key


def main(docx: str, term: str) -> None:
    path = Path(docx)
    year_m = YEAR.search(term)
    year = int(year_m.group(1)) if year_m else 0
    questions, key = parse_docx(path)
    ok = []
    for q in questions:
        if len(q["options"]) == 4:
            ans = q.get("answer") or key.get(q["no"])
            if ans:
                ok.append(dict(q, answer=ans))
    print(f"{path.name}: 解析 {len(questions)} 道，完整 {len(ok)} 道（答案表 {len(key)} 条）")

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == 'gaoxiang'))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == 'gx_real')
        )
        paper = find_paper(session, subject.id, f'{term} 综合知识')
        if paper is None:
            paper = Paper(
                name=f'{term} 综合知识', year=year, subject_id=subject.id,
                duration_minutes=150, total_score=75, source='ruankao',
            )
            session.add(paper)
            session.flush()
            section = PaperSection(
                paper_id=paper.id, module_id=real_mod.id, name='综合知识', sort=1,
                instructions='单项选择题，每题 1 分。（公开真题整理）',
            )
            session.add(section)
            session.flush()
            created = True
        else:
            section = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
            created = False
        existing = {
            q.number
            for q in session.scalars(
                select(Question).join(PaperQuestion, PaperQuestion.question_id == Question.id)
                .where(PaperQuestion.section_id == section.id)
            ).all()
        }
        inserted = 0
        for q in ok:
            if q["no"] in existing:
                continue
            src = f'emacle:{term}:{q["no"]}'
            if session.scalar(select(Question.id).where(Question.source_note == src)):
                continue
            row = Question(
                module_id=real_mod.id, qtype='single_choice', number=q["no"],
                stem=q["stem"].strip(),
                options=[{'key': k, 'text': q['options'][k]} for k in 'ABCD'],
                answer=q["answer"], analysis=(q["analysis"] or '').strip()[:1500] or None,
                year=year, score=1.0, source_note=src,
                raw={'term': term, 'source_file': path.name, 'source_type': 'real'},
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
        tag = '新建卷' if created else '已有卷'
        print(f'  补入 {inserted} 道；卷「{paper.name}」现共 {total} 题（{tag}）')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--docx', required=True)
    ap.add_argument('--term', required=True)
    a = ap.parse_args()
    main(a.docx, a.term)
