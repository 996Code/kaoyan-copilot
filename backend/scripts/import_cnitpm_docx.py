"""信管网 DOCX 真题合并导入：解析真题文档，补齐现有高项真题卷的缺题。

数据源：data/raw/cnitpm/*.docx（emacle/ruankao_itpm 公开整理，仅个人学习用途）。

文档结构（信管网排版）：
  * 题号行：`1、RFID 射频技术多应用于物联网的（）。A、网络层`（**题干与第一个选项同行**）
  * 选项行：`B、感知层C、应用层D、传输层`（一行里塞多个选项，标点黏连）
  * 解析行：`信管网解析：` + 若干段解析正文 + `…：https://www.cnitpm.com/pm1/xxx.html`
  * 答案行：`信管网参考答案：B`

旧版只认「题号独占一行 + 选项各占一行」的排版 → 2019 上半年 75 题只解析出 23 道。
本版：题号行里的尾部选项也要切出来；一行多个选项按「A、」「B、」标记切；
标点黏连（`感知层C、应用层`）也按字母+顿号切。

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
from app.core.paper_lookup import find_paper  # noqa: E402
from app.models import (  # noqa: E402
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

# 一行里的多个选项：`A、xxx` `B、xxx`（字母必须紧跟标点）
OPT_INLINE = re.compile(r"(?<![A-Za-z])([A-D])\s*[、,，.．]\s*")
ANS = re.compile(r"信管网参考答案[：:]\s*([A-D])")
QNO = re.compile(r"^(\d{1,2})、\s*(.+)$", re.S)
YEAR = re.compile(r"(\d{4})年")
# 解析正文里的「…：https://www.cnitpm.com/pm1/xxx.html」链接行
LINK = re.compile(r"https?://www\.cnitpm\.com/\S+")
# 文末答案表（两种排版）：
#  ① `1、 B 2、 D 3、 A …`（一行 5 题，顿号分隔）
#  ② `1-5   CCCDB     6-10  DADBC`（区间 + 连续字母）
ANSKEY = re.compile(r"(\d{1,3})\s*[、,，]\s*([A-D])")
ANSKEY_RANGE = re.compile(r"(\d{1,3})\s*-\s*(\d{1,3})\s+([A-D]{2,10})")
# 答案表只出现在文档末尾 → 前面正文的「13、A、使用质量」不能被当成答案表
ANSKEY_TAIL_LINES = 20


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
        if key in opts:      # 同一个字母出现两次（解析里重复）→ 忽略后一个
            continue
        opts[key] = text[m.end(): end].strip()
    return head, opts


def parse_docx(path):
    d = Document(path)
    paras = [p.text.strip() for p in d.paragraphs if p.text.strip()]
    questions: list[dict] = []
    cur = None
    stage = "stem"

    def close():
        nonlocal cur
        if cur is not None:
            questions.append(cur)
            cur = None

    for t in paras:
        m_ans = ANS.search(t)
        if m_ans:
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
            cur = {"no": no, "stem": head, "options": dict(opts), "analysis": ""}
            stage = "opts" if opts else "stem"
            continue
        if cur is None:
            continue
        # 「信管网解析」可能出现在**选项行末尾**（`A、xx B、xx … D、xx信管网解析：`），
        # 所以先在标记处切开：前半仍按选项/题干处理，后半才是解析。
        if "信管网解析" in t:
            head, _, tail = t.partition("信管网解析")
            head = head.strip()
            if head:
                h2, o2 = _split_inline_opts(head)
                if o2:
                    if h2:
                        cur["stem"] = (cur["stem"] + "\n" + h2).strip() if cur["stem"] else h2
                    for k, v in o2.items():
                        cur["options"].setdefault(k, v)
                    stage = "opts"
                elif cur["options"]:
                    last = sorted(cur["options"])[-1]
                    cur["options"][last] = (cur["options"][last] + head).strip()
                else:
                    cur["stem"] = (cur["stem"] + "\n" + head).strip() if cur["stem"] else head
            stage = "analysis"
            rest = tail.lstrip("：: ")
            if rest:
                cur["analysis"] += rest + "\n"
            continue
        if stage == "opts":
            head, opts = _split_inline_opts(t)
            if opts:
                if head:
                    cur["stem"] = (cur["stem"] + "\n" + head).strip() if cur["stem"] else head
                for k, v in opts.items():
                    cur["options"].setdefault(k, v)
            elif cur["options"]:
                # 选项折行续写：接到最后一个选项上
                last = sorted(cur["options"])[-1]
                cur["options"][last] = (cur["options"][last] + t).strip()
            else:
                cur["stem"] += "\n" + t
            continue
        if stage == "analysis":
            cur["analysis"] += t + "\n"
            continue
        # 题干续行
        head, opts = _split_inline_opts(t)
        if opts:
            cur["stem"] = (cur["stem"] + "\n" + head).strip() if cur["stem"] else head
            for k, v in opts.items():
                cur["options"].setdefault(k, v)
            stage = "opts"
        else:
            cur["stem"] = (cur["stem"] + "\n" + t).strip() if cur["stem"] else t
    close()
    for q in questions:
        q["options"] = {k: v for k, v in q["options"].items() if v}
        q["analysis"] = LINK.sub("", q["analysis"]).strip()
    return questions


def _tail_answer_key(paras: list[str]) -> dict[int, str]:
    """从文末答案表取答案。

    两种排版：
      ① `1、 B 2、 D 3、 A …`（每行 5 题，顿号分隔）
      ② `1-5   CCCDB     6-10  DADBC`（区间 + 连续字母）

    只有**末尾若干行**里成对出现 3 次以上，才认定是答案表
    （正文里也有 `13、A、使用质量` 这种行，不能误判）。
    """
    out: dict[int, str] = {}
    tail = paras[-ANSKEY_TAIL_LINES:] if len(paras) > ANSKEY_TAIL_LINES else paras
    for t in tail:
        pairs = ANSKEY.findall(t)
        if len(pairs) >= 3:
            for no, letter in pairs:
                n = int(no)
                if 1 <= n <= 75:
                    out[n] = letter
            continue
        ranges = ANSKEY_RANGE.findall(t)
        if ranges:
            for a, b, letters in ranges:
                a, b = int(a), int(b)
                if b < a or b - a + 1 > len(letters):
                    continue
                for i in range(b - a + 1):
                    if 1 <= a + i <= 75:
                        out[a + i] = letters[i]
    return out


def main(docx_path, term):
    year_m = YEAR.search(term)
    year = int(year_m.group(1)) if year_m else 0
    all_q = parse_docx(docx_path)
    key = _tail_answer_key([p.text.strip() for p in Document(docx_path).paragraphs if p.text.strip()])
    questions = []
    for q in all_q:
        if len(q["options"]) == 4:
            ans = q.get("answer") or key.get(q["no"])
            if ans:
                q = dict(q, answer=ans)
                questions.append(q)
    print(f"解析出完整题 {len(questions)} 道（答案表补齐 {len(key)} 条）："
          f"题号 {sorted(q['no'] for q in questions)}")

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == 'gaoxiang'))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == 'gx_real')
        )
        paper = find_paper(session, subject.id, f'{term} 综合知识')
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
                stem=q['stem'].strip(),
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
