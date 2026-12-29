"""awesome-ruankao Markdown 真题合并导入（高项）：补齐现有综合知识卷的缺题。

数据源：data/raw/awesome-ruankao/真题/信息系统项目管理师/{期次}/综合知识.md

格式（同一仓库里三种写法并存，必须都认）：
  ① `**题目**: 题干` + `A. 选项` … + `**答案**: A` + `**解析**: 解析`
  ② `**题目**: 题干` + `**答案：A**`（冒号在粗体内）
  ③ `## 第N题` + `- A. 选项` … + `**验证答案：C**` + `**验证依据：** …`

坑（都踩过）：
  * 旧正则 `\*\*(?:验证)?答案[:：]` 只认「冒号在粗体内」→ 2024/2025 这批（冒号在粗体外）
    一题都解析不出来；反过来 2026 那种 `**验证答案：C**` 又解析不出。
    现在统一用「粗体可有可无 + 冒号可有可无」的宽松匹配。
  * 题干里的 `**题目**:` 标记必须剥掉，否则报告页会显示「**题目**: …」。
  * 「待补充」是 OCR/整理者留的占位（答案写「待补充（原型法/迭代模型）」）→ 不能当答案。
  * 2021 上半年那批 md 大量缺选项（只有题干 + 「答案：待补充」），本来就不该入库。

用法（backend 目录）：
  .venv/bin/python -I scripts/import_awesome_md.py --md "../data/raw/awesome-ruankao/真题/信息系统项目管理师/2021年下半年/综合知识.md" --term "2021年下半年"
  .venv/bin/python -I scripts/import_awesome_md.py --scan          # 扫全部期次
  .venv/bin/python -I scripts/import_awesome_md.py --scan --repair  # 顺带回填已有题的解析/去标记
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_lookup import find_paper  # noqa: E402
from app.models import (  # noqa: E402
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

YEAR = re.compile(r'(\d{4})年')

# 答案：【答案**: A / 【答案：A】 / 【验证答案：C】/ 裸行「答案：C」
ANS = re.compile(r"(?:\*\*(?:验证)?答案(?:\*\*)?[:：]\s*([A-D])|\*\*(?:验证)?答案[:：]\s*([A-D])\*\*|\*\*(?:验证)?答案\*\*\s*[:：]\s*([A-D]))")
# 解析：【解析**: x / 【解析：x】/ 【验证依据：** x
ANA = re.compile(r"(?:\*\*(?:验证)?(?:解析|依据)(?:\*\*)?[:：]\s*(.+)|\*\*(?:验证)?(?:解析|依据)[:：]\s*(.+)\*\*)")
# 题面标记：**题目**: x
STEM_MARK = re.compile(r"^\*\*[^*]{0,6}题目[^*]{0,6}\*\*\s*[:：]\s*")
# 选项：A. / A、 / A
OPT = re.compile(r"^\s*(?:[-*]\s*)?([A-D])\s*[、.．]\s*(.+)$")
OPT_INLINE = re.compile(r"(?<![A-Za-z])([A-D])\s*[、.．]\s*")


def _answer_of(body: str) -> str | None:
    for m in ANS.finditer(body):
        val = m.group(1) or m.group(2) or m.group(3)
        if val:
            return val
    return None


def _analysis_of(body: str) -> str | None:
    for m in ANA.finditer(body):
        val = (m.group(1) or m.group(2) or "").strip()
        if val:
            return val
    return None


def parse_md(path: Path) -> list[dict]:
    """Markdown → [{no, stem, options, answer, analysis}]（四选项齐全 + 答案合法才留）。"""
    txt = path.read_text(encoding='utf-8')
    blocks = re.split(r'#{2,3}\s*第(\d{1,3})题', txt)
    out: list[dict] = []
    for i in range(1, len(blocks) - 1, 2):
        no = int(blocks[i])
        body = blocks[i + 1]
        answer = _answer_of(body)
        if not answer:
            continue
        analysis = _analysis_of(body)
        stem_lines: list[str] = []
        options: dict[str, str] = {}
        cur_opt = None
        for raw in body.split('\n'):
            line = raw.strip()
            if not line:
                continue
            # 答案/解析行 → 之后都是解析内容，停止收集
            if re.match(r'^\*\*[^*]{0,10}(答案|解析|依据|验证)', line):
                break
            line = STEM_MARK.sub('', line)
            om = OPT.match(line)
            if om:
                cur_opt = om.group(1)
                options[cur_opt] = om.group(2).strip()
                continue
            # 同一行里塞了多个选项（`A. 互联网+ B.工业信息化 C.大数据`）
            marks = list(OPT_INLINE.finditer(line))
            if len(marks) >= 2:
                head = line[: marks[0].start()].strip()
                if head:
                    stem_lines.append(head)
                for j, m in enumerate(marks):
                    end = marks[j + 1].start() if j + 1 < len(marks) else len(line)
                    options[m.group(1)] = line[m.end(): end].strip()
                cur_opt = marks[-1].group(1)
                continue
            if cur_opt and line:
                options[cur_opt] += line  # 选项折行拼接
                continue
            if line.startswith('#') or line.startswith('>') or line.startswith('|'):
                continue
            stem_lines.append(line)
        stem = '\n'.join(stem_lines).strip()
        if len(options) != 4 or not stem:
            continue
        # 「待补充」不是合法答案
        if not re.fullmatch(r'[A-D]', answer):
            continue
        out.append({
            'no': no,
            'stem': stem,
            'options': options,
            'answer': answer,
            'analysis': analysis,
        })
    return out


def _term_of(path: Path, fallback: str) -> str:
    """期次标签：md 头里写了「第N批次」就带上批次，否则用目录名。

    2024/2025 的 md 是「第1批次」「第2批次」的单场卷 → 必须落到同名批次卷上，
    否则会跟 ruankao 的批次卷形成两套重复卷（用户会看到两场一样的考试）。
    """
    try:
        head = path.read_text(encoding="utf-8")[:2000]
    except OSError:
        return fallback
    m = re.search(r"第\s*(\d)\s*批次", head)
    if m:
        return f"{fallback} 第{m.group(1)}批次"
    return fallback


def _ensure_paper(session, subject, real_mod, term: str, year: int):
    # 按「科目 + 卷名」查卷：软考五个资格的期次名完全重合（2020年下半年 五科都有），
    # 只按卷名查会命中别的科目的同名卷。详见 app/core/paper_lookup.py。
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
            instructions='单项选择题，每题 1 分。（回忆版合集，部分批次题目）',
        )
        session.add(section)
        session.flush()
        return paper, section, True
    section = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
    return paper, section, False


def _repair_existing(session, section, questions: list[dict], term: str) -> int:
    """回填：已有同号题补解析、剥题干里的 **题目**: 标记。"""
    rows = session.execute(
        select(Question, PaperQuestion)
        .join(PaperQuestion, PaperQuestion.question_id == Question.id)
        .where(PaperQuestion.section_id == section.id)
    ).all()
    by_no = {q.number: q for q, _ in rows}
    fixed = 0
    for item in questions:
        q = by_no.get(item['no'])
        if q is None:
            continue
        changed = False
        if item.get('analysis') and not (q.analysis or '').strip():
            q.analysis = item['analysis']
            changed = True
        clean = STEM_MARK.sub('', q.stem or '')
        if clean != (q.stem or ''):
            q.stem = clean
            changed = True
        if changed:
            fixed += 1
    return fixed


def import_term(session, subject, real_mod, md_path: Path, term: str, repair: bool = False) -> tuple[int, int, int]:
    year_m = YEAR.search(term)
    year = int(year_m.group(1)) if year_m else 0
    questions = parse_md(md_path)
    if not questions:
        return 0, 0, 0
    paper, section, created = _ensure_paper(session, subject, real_mod, term, year)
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
            analysis=q.get('analysis'),
            year=year,
            score=1.0,
            source_note=src,
            raw={'term': term, 'source_file': md_path.name, 'source_type': 'real'},
        )
        session.add(row)
        session.flush()
        max_sort = session.scalar(
            select(PaperQuestion.sort).where(PaperQuestion.section_id == section.id)
            .order_by(PaperQuestion.sort.desc()).limit(1)
        )
        session.add(PaperQuestion(question_id=row.id, section_id=section.id, sort=(max_sort or 0) + 1))
        inserted += 1
    repaired = _repair_existing(session, section, questions, term) if repair else 0
    session.commit()
    total = len(session.scalars(
        select(PaperQuestion.id).where(PaperQuestion.section_id == section.id)
    ).all())
    tag = "新建卷" if created else "已有卷"
    print(f"  {term}: 解析 {len(questions)} 道 → 补入 {inserted} 道"
          + (f"，回填 {repaired} 道" if repair else "")
          + f"；卷「{paper.name}」现共 {total} 题（{tag}）")
    return inserted, repaired, total


def main(md_path: str | None, term: str | None, scan: bool, repair: bool) -> None:
    base = Path(__file__).resolve().parents[2] / 'data' / 'raw' / 'awesome-ruankao' / '真题' / '信息系统项目管理师'
    jobs: list[tuple[Path, str]] = []
    if md_path and term:
        jobs.append((Path(md_path), term))
    elif scan:
        for d in sorted(base.iterdir()):
            if not d.is_dir():
                continue
            for sub in ('', '第一批次', '第二批次'):
                f = (d / sub / '综合知识.md') if sub else (d / '综合知识.md')
                if not f.exists():
                    continue
                label = f"{d.name}{(' ' + sub) if sub else ''}"
                jobs.append((f, label))
    if not jobs:
        print('没指定 --md/--term，也不扫描到任何 md')
        return

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == 'gaoxiang'))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == 'gx_real')
        )
        for path, label in jobs:
            try:
                term = _term_of(path, label)
                import_term(session, subject, real_mod, path, term, repair=repair)
            except Exception as e:  # noqa: BLE001 单个期次失败不拖垮整批
                session.rollback()
                print(f'  {label}: 失败 {e}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--md')
    ap.add_argument('--term')
    ap.add_argument('--scan', action='store_true', help='扫全部期次的综合知识.md')
    ap.add_argument('--repair', action='store_true', help='顺带回填已有题的解析并剥题干标记')
    a = ap.parse_args()
    main(a.md, a.term, a.scan, a.repair)
