"""申论题库导入器：gwy-zhenti 的 934 份申论整卷 → 本平台数据模型。

数据源：data/raw/gwy/gwy-zhenti/**/*申论*.md（国考 + 31 省区，2008-2026）

md 结构（934 份全部一致，机器核验过）：
  frontmatter: 考试/地区/年份/科目/卷型/真题性质/来源/源试卷ID…
  ## 给定材料 → ### 材料 N（正文）
  ## 题目     → ### 第 N 题（题干 + 关联材料 + 作答要求 + <details>参考答案/解析/考点）

落地：
  - subjects: shenlun（track='gongkao'）
  - modules:  gw_shenlun（申论）
  - question_groups: 一个题组 = 一份材料（materials 里的「材料 N」各自成组，
                组内题目按「关联材料：材料 N」挂载；多材料题在每份材料组里各挂一次，
                避免同一题重复出现 → 前端材料区与题目一一对应）
  - questions: qtype='essay'（主观题），answer=参考答案，analysis=解析
  - papers:   每份申论卷一套模考卷（1 个分区），总分为卷内分值合计

用法（backend 目录）：.venv/bin/python -I scripts/import_shenlun.py [--reset] [--limit N]
幂等：source_note='gwy_sl:<试卷ID>#<题号>' 查重；--reset 只清申论域数据。
"""

import argparse
import hashlib
import html
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    KnowledgePoint, Module, Paper, PaperQuestion, PaperSection, Question,
    QuestionGroup, Subject, question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[2]
PZ = _ROOT / "data/raw/gwy/gwy-zhenti"

TRACK = "gongkao"
SUBJECT_CODE = "shenlun"
SUBJECT_NAME = "申论"
MODULE_CODE = "gw_shenlun"
MODULE_NAME = "申论"

FRONT_RE = re.compile(r"^---\n(.*?)\n---", re.S)
MAT_RE = re.compile(r"^###\s+材料\s*(\d+)\s*$", re.M)
Q_RE = re.compile(r"^###\s+第\s*(\d+)\s*题\s*$", re.M)
TAG_RE = re.compile(r"<[^>]+>")
# 题面：加粗的题干 + 「关联材料」+「作答要求」
ANS_BLOCK_RE = re.compile(
    r"\*\*参考答案[^*]*\*\*\s*\n(.*?)(?=\n\*\*解析\*\*|\n\*\*文章分析\*\*|\n\*\*考点\*\*|\n\*\*来源\*\*|\n</details>|\Z)",
    re.S,
)
SOL_BLOCK_RE = re.compile(r"\*\*解析\*\*\s*\n(.*?)(?=\n\*\*考点\*\*|\n\*\*来源\*\*|\n</details>|\Z)", re.S)
# 分值：申论题面的分值写法很杂 —— 「（20分）」「（本题20分，250字以内）」「（本题 20 分）」
# 「（不超过350字，分值20分）」「（30分**）」「（每小题5分，共20分）」都要认。
# 原来的正则只吃「(数字分)」，漏掉带文字的写法 → 69 道题分值为 NULL，
# 卷面满分算不出「实到分值」，模考总分与卷面分数对不上。
SCORE_RE = re.compile(r"[（(](\d+)\s*分[）)]")
SCORE_ANY_RE = re.compile(r"[（(]([^）)]{0,40}?(\d+)\s*分[^）)]{0,40}?)[）)]")
SCORE_LOOSE_RE = re.compile(r"(\d+)\s*分")
# 「每小题5分，共20分」：每小题的分值（首个数）≠ 本题分值（末个数）→ 排除
SCORE_PER_ITEM_RE = re.compile(r"[（(]每\s*小题\s*(\d+)\s*分\s*[,，]\s*共\s*\d+\s*分[）)]")
IMG_HTML = re.compile(r'<img[^>]*src="([^"]+)"[^>]*>')
IMG_MD = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


def rewrite_images(text: str, base_dir: Path) -> str:
    """把卷内相对图片路径复制到 data/assets/gwy/ 并改写成 /paper-assets/gwy/...。"""
    if not text:
        return text

    def repl(m):
        src = m.group(1)
        if src.startswith(("http", "data:")):
            return m.group(0)
        src_path = (base_dir / src).resolve()
        try:
            rel = src_path.relative_to(PZ.parent.resolve())
        except ValueError:
            return m.group(0)
        dest = _ROOT / "data/assets/gwy" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() and src_path.exists():
            shutil.copy2(src_path, dest)
        return m.group(0).replace(src, f"/paper-assets/gwy/{rel.as_posix()}")

    out = IMG_HTML.sub(repl, text)
    return IMG_MD.sub(repl, out)


def strip_tags(s: str) -> str:
    s = TAG_RE.sub("", s or "")
    s = html.unescape(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", s).strip()


def parse_frontmatter(text: str) -> dict:
    m = FRONT_RE.match(text)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip().strip('"')
    return out


def split_sections(text: str) -> tuple[dict, str, list[tuple[int, str]], list[tuple[int, str]]]:
    """返回 (frontmatter, 题目区原文, [(材料号, 正文)], [(题号, 题块原文)])。"""
    fm = parse_frontmatter(text)
    mi = text.find("## 给定材料")
    qi = text.find("## 题目")
    if mi < 0 or qi < 0 or qi < mi:
        return fm, "", [], []
    mat_zone = text[mi:qi]
    q_zone = text[qi:]

    mats: list[tuple[int, str]] = []
    parts = MAT_RE.split(mat_zone)
    for i in range(1, len(parts) - 1, 2):
        num = int(parts[i])
        body = re.split(r"(?m)^###\s", parts[i + 1])[0]
        mats.append((num, body.strip()))

    qs: list[tuple[int, str]] = []
    qparts = Q_RE.split(q_zone)
    for i in range(1, len(qparts) - 1, 2):
        qs.append((int(qparts[i]), qparts[i + 1]))
    return fm, q_zone, mats, qs


def parse_question(body: str) -> dict | None:
    """从题块原文里抠出：题干 / 关联材料 / 作答要求 / 分值 / 参考答案 / 解析 / 考点。"""
    head = body.split("<details>")[0]
    lines = [ln for ln in head.splitlines()]
    # 题干：第一个非空行（通常是 **…**）
    stem = ""
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        stem = s
        break
    stem = re.sub(r"^\*\*|\*\*$", "", stem).strip()

    m_rel = re.search(r"关联材料[：:]\s*(.+)", head)
    rel_nums = [int(x) for x in re.findall(r"材料\s*(\d+)", m_rel.group(1))] if m_rel else []

    # 作答要求：从「作答要求」到 <details> 之前的整段
    m_req = re.search(r"作答要求[：:]\s*(.*?)(?=\n\s*<details>|\Z)", head, re.S)
    requirement = strip_tags(m_req.group(1)) if m_req else ""

    m_score = SCORE_RE.search(stem)
    score = int(m_score.group(1)) if m_score else None
    if score is None:
        # 题干没写分值时，从「作答要求」里找（如「每小题5分，共20分」）
        m_req_score = SCORE_RE.search(requirement)
        if m_req_score:
            score = int(m_req_score.group(1))
    if score is None:
        # 宽松匹配：括号里带文字的分值写法（「本题20分，250字以内」/「不超过350字，分值20分」）
        for text in (stem, requirement):
            m = SCORE_ANY_RE.search(text)
            if not m:
                continue
            inner = m.group(1)
            # 「每小题5分，共20分」→ 取「共」后面的总分
            m_per = SCORE_PER_ITEM_RE.search(m.group(0))
            if m_per:
                m2 = re.search(r"共\s*(\d+)\s*分", inner)
                if m2:
                    score = int(m2.group(1))
                    break
                continue
            nums = SCORE_LOOSE_RE.findall(inner)
            if nums:
                score = int(nums[-1])
                break
    if score is None and requirement:
        m2 = SCORE_ANY_RE.search(requirement)
        if m2:
            nums = SCORE_LOOSE_RE.findall(m2.group(1))
            if nums:
                score = int(nums[-1])

    detail = body.split("<details>")[1] if "<details>" in body else ""
    m_ans = ANS_BLOCK_RE.search(detail)
    answer = m_ans.group(1).strip() if m_ans else ""
    # 去掉「**参考答案一**」这类小标题（保留内容）
    answer = re.sub(r"^\*\*参考答案[一二三四五六七八九十\d]*\*\*\s*$", "", answer, flags=re.M).strip()
    m_sol = SOL_BLOCK_RE.search(detail)
    analysis = strip_tags(m_sol.group(1)) if m_sol else ""
    m_kp = re.search(r"\*\*考点\*\*\s*[:：]\s*(.+)", detail)
    kp = m_kp.group(1).strip() if m_kp else ""
    return {
        "stem": stem,
        "requirement": requirement,
        "rel_nums": rel_nums,
        "score": score,
        "answer": answer or None,
        "analysis": analysis or None,
        "kp": kp or None,
    }


def ensure_subject(session) -> Subject:
    sub = session.scalar(select(Subject).where(Subject.code == SUBJECT_CODE))
    if sub is None:
        sub = Subject(code=SUBJECT_CODE, name=SUBJECT_NAME, track=TRACK)
        session.add(sub)
        session.flush()
    else:
        sub.track = TRACK
        sub.name = SUBJECT_NAME
    return sub


def ensure_module(session, subject, code, name, sort):
    mod = session.scalar(
        select(Module).where(Module.subject_id == subject.id, Module.code == code)
    )
    if mod is None:
        mod = Module(subject_id=subject.id, code=code, name=name, sort=sort)
        session.add(mod)
        session.flush()
    return mod


def main(reset: bool, limit: int | None) -> None:
    files = sorted(PZ.glob("**/*申论*.md"))
    if limit:
        files = files[:limit]
    print(f"源文件: {len(files)} 份申论卷")

    with SessionLocal() as session:
        subject = ensure_subject(session)
        mod = ensure_module(session, subject, MODULE_CODE, MODULE_NAME, 90)
        session.flush()

        if reset:
            old_ids = list(session.scalars(
                select(Question.id).where(Question.source_note.like("gwy_sl:%"))
            ).all())
            if old_ids:
                session.execute(
                    question_knowledge_point.delete().where(
                        question_knowledge_point.c.question_id.in_(old_ids)
                    )
                )
                session.execute(PaperQuestion.__table__.delete().where(
                    PaperQuestion.question_id.in_(old_ids)
                ))
                session.query(Question).filter(Question.id.in_(old_ids)).delete(
                    synchronize_session=False
                )
            groups = session.scalars(
                select(QuestionGroup).join(
                    Module, QuestionGroup.module_id == Module.id
                ).where(Module.code == MODULE_CODE)
            ).all()
            if groups:
                gids = [g.id for g in groups]
                session.query(Question).filter(Question.group_id.in_(gids)).delete(
                    synchronize_session=False
                )
                session.query(QuestionGroup).filter(QuestionGroup.id.in_(gids)).delete(
                    synchronize_session=False
                )
            for p in session.scalars(select(Paper).where(Paper.source == "gwy_sl")).all():
                session.execute(PaperSection.__table__.delete().where(
                    PaperSection.paper_id == p.id
                ))
                session.query(Paper).filter(Paper.id == p.id).delete(synchronize_session=False)
            session.flush()
            print(f"已清申论旧题 {len(old_ids)} 道")

        # ---------- 考点池 ----------
        kp_names = set()
        parsed_papers = []
        for f in files:
            text = f.read_text(encoding="utf-8", errors="ignore")
            fm, q_zone, mats, qs = split_sections(text)
            if not qs:
                continue
            items = []
            for num, body in qs:
                info = parse_question(body)
                if not info or not info["stem"]:
                    continue
                if info["kp"]:
                    kp_names.add(info["kp"])
                items.append((num, info))
            if not items:
                continue
            parsed_papers.append({
                "path": f, "fm": fm, "mats": mats, "items": items,
                "paper_id": fm.get("源试卷ID") or hashlib.md5(
                    str(f).encode()).hexdigest()[:10],
            })
        print(f"可解析卷 {len(parsed_papers)} 份 · 题 {sum(len(p['items']) for p in parsed_papers)} 道")

        kp_rows = {}
        for i, name in enumerate(sorted(kp_names), 1):
            kp = session.scalar(
                select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mod.id, KnowledgePoint.name == name
                )
            )
            if kp is None:
                kp = KnowledgePoint(
                    module_id=mod.id, code=f"gw_sl_kp_{i:04d}", name=name[:128], sort=i
                )
                session.add(kp)
                session.flush()
            kp_rows[name] = kp
        session.commit()
        print(f"考点入库 {len(kp_rows)} 个")

        # ---------- 题目 + 题组 ----------
        created = skipped = 0
        npaper = 0
        for p in parsed_papers:
            fm = p["fm"]
            year = int(fm["年份"]) if fm.get("年份", "").isdigit() else None
            region = fm.get("地区") or ""
            paper_name = p["path"].stem
            full_name = f"{year or ''}{region}{paper_name}".strip()

            # 题组：一题一组，组内材料 = 该题关联的全部材料（多材料题合并）
            # （PaperQuestion 对 (section_id, question_id) 唯一 → 一题只能挂一个组）
            mat_by_num = dict(p["mats"])
            q_by_id: dict[int, int] = {}
            paper_items: list[tuple[int, int, int | None]] = []  # (group_id, qid, sort)
            sort_i = 0
            for qnum, info in p["items"]:
                src = f"gwy_sl:{p['paper_id']}#{qnum}"
                existing = session.scalar(
                    select(Question).where(Question.source_note == src)
                )
                if existing is not None:
                    qid = existing.id
                    skipped += 1
                else:
                    stem_full = info["stem"]
                    if info["requirement"]:
                        stem_full = f"{stem_full}\n\n**作答要求：** {info['requirement']}"
                    row = Question(
                        module_id=mod.id,
                        qtype="essay",
                        number=qnum,
                        stem=stem_full,
                        answer=info["answer"],
                        analysis=info["analysis"],
                        score=float(info["score"]) if info["score"] else None,
                        year=year,
                        source_note=src,
                        raw={
                            "kp": [info["kp"]] if info["kp"] else [],
                            "region": region,
                            "paper": full_name,
                            "paper_id": p["paper_id"],
                            "requirement": info["requirement"] or None,
                        },
                    )
                    session.add(row)
                    session.flush()
                    qid = row.id
                    created += 1
                    if info["kp"] and info["kp"] in kp_rows:
                        session.execute(question_knowledge_point.insert().values(
                            question_id=qid, knowledge_point_id=kp_rows[info["kp"]].id
                        ))
                q_by_id[qnum] = qid

                # 组（幂等键：paper_id + 题号）
                gsrc = "gwy_sl:g" + hashlib.md5(
                    f"{p['paper_id']}#{qnum}".encode()
                ).hexdigest()[:10]
                g = session.scalar(
                    select(QuestionGroup).where(
                        QuestionGroup.module_id == mod.id,
                        QuestionGroup.extra["source"].astext == gsrc,
                    )
                )
                if g is None:
                    rel = info["rel_nums"] or sorted(mat_by_num.keys())
                    chunks = []
                    for gnum in rel:
                        body = mat_by_num.get(gnum)
                        if body:
                            chunks.append(f"### 材料 {gnum}\n\n{body}")
                    material = rewrite_images("\n\n".join(chunks), p["path"].parent) or None
                    g = QuestionGroup(
                        module_id=mod.id, year=year,
                        title=f"{region}{year} 申论 · 第 {qnum} 题"[:128],
                        material=material,
                        material_format="md",
                        extra={"gtype": "shenlun_material", "source": gsrc,
                               "region": region, "paper": full_name,
                               "question_no": qnum,
                               "materials": info["rel_nums"] or sorted(mat_by_num.keys())},
                    )
                    session.add(g)
                    session.flush()
                paper_items.append((g.id, qid, sort_i))
                sort_i += 1

            # ---------- 建卷 ----------
            if session.scalar(
                select(Paper).where(Paper.source == "gwy_sl", Paper.name == full_name)
            ):
                session.commit()
                continue
            if not paper_items:
                continue
            total = sum(
                float(q.score or 0)
                for q in session.scalars(
                    select(Question).where(Question.id.in_([x[1] for x in paper_items]))
                ).all()
            )
            paper = Paper(
                name=full_name[:128],
                year=year or 2020,
                subject_id=subject.id,
                duration_minutes=150,
                total_score=total or 100.0,
                source="gwy_sl",
            )
            session.add(paper)
            session.flush()
            section = PaperSection(
                paper_id=paper.id, module_id=mod.id, name="申论", sort=1,
                instructions="主观题：按题面「作答要求」作答；交卷后由 AI 按评分档次批改。",
            )
            session.add(section)
            session.flush()
            for g_id, qid, srt in paper_items:
                session.add(PaperQuestion(
                    question_id=qid, section_id=section.id, sort=srt,
                    group_id=g_id,
                ))
            npaper += 1
            if npaper % 50 == 0:
                session.commit()
                print(f"  已建卷 {npaper} 套…")
        session.commit()
        print(f"题目：新建 {created} · 跳过 {skipped}")
        print(f"试卷：新建 {npaper} 套")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    main(args.reset, args.limit)
