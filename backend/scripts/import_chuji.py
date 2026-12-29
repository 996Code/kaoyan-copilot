"""会计职称（初级 + 中级）题库导入器：之了课堂 JSON + 真题回忆版 PDF → 本平台数据模型。

数据源（均在项目内 data/raw/，gitignore）：
  1. chuji_tiku/*.json      —— 之了课堂题库接口导出（2183 卷 / 45,679 题）
  2. chuji_pdf_zhile/*.pdf —— 真题考生回忆版（20 份 / 330 题，与 JSON 互补）

只导入**正考 5 科**（其余 25 个科目是 CPA/税务师/经济师/CMA 等，属别的考试体系，
混进来会让「会计职称」域变成大杂烩）：
  22 初级会计实务 / 23 初级经济法基础 / 49 中级会计实务 / 50 中级经济法 / 48 中级财务管理

站点题型语义（type 字段，已逐类核对）：
  type=1 单选；若只有 2 个选项且文本是「对/错」或「正确/错误」→ 实为判断题
  type=2 多选（答案逗号分隔 "A,B,C"）
  type=3 材料型：options 是子题数组，父级 answer/solution 是**JSON 编码的数组字符串**
  type=4 实操主观（计算题，选项/答案为空，参考答案在 solution）

三个必须处理的历史坑（否则数据看着「导入了」其实不能用）：
  A. 父级 answer 是 JSON 字符串 '["C","A,B",...]'，直接当字符串用 → 全部子题答案丢失；
  B. type=4 计算题被当成 single_choice（选项/答案皆空）→ 学生无法作答、AI 无从批改；
  C. 材料子题不挂卷 → 真题卷里看不到材料题（卷面只剩独立题）。

用法（backend 目录）：.venv/bin/python -I scripts/import_chuji.py [--reset] [--limit N] [--pdf]
幂等：source_note='zhile:<指纹>' / 'zhile_pdf:<指纹>' 查重；--reset 只清会计域数据。
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import or_, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AiCache, AnswerRecord, ExamRecord, FavoriteQuestion, KnowledgePoint, Module,
    Paper, PaperQuestion, PaperSection, Question, QuestionGroup, ReviewCard,
    ReviewLog, Subject, WrongItem, question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[2]
RAW = _ROOT / "data/raw/chuji_tiku"
PDF_DIR = _ROOT / "data/raw/chuji_pdf_zhile"
ASSETS = _ROOT / "data/assets/chuji"
TRACK = "chuji"

# 之了 subject_id → 我们的科目 code/name/满分
SUBJECTS = {
    22: ("chuji_sw", "初级会计实务", 100),
    23: ("chuji_fagui", "初级经济法基础", 100),
    49: ("zhongji_sw", "中级会计实务", 100),
    50: ("zhongji_fagui", "中级经济法", 100),
    48: ("zhongji_caiwu", "中级财务管理", 100),
}

# 站点 exam_type → 卷型模块 code/name
EXAM_TYPES = {
    "chapter": ("cj_chapter", "章节练习"),
    "mock": ("cj_mock", "模拟试卷"),
    "real": ("cj_real", "历年真题"),
    "qibing": ("cj_qibing", "奇兵制胜"),
    "sijiao": ("cj_sijiao", "私教好题"),
}

# 判断题选项文本（type=1 且只有两个选项时判定）
JUDGE_PAIRS = ({"对", "错"}, {"正确", "错误"})

TAG_RE = re.compile(r"<[^>]+>")
YEAR_RE = re.compile(r"(20\d{2})")
IMG_RE = re.compile(r'<img[^>]*?src=["\']([^"\']+)["\']', re.I)
# 判断题答案：√/× 也算
JUDGE_TRUE = {"√", "对", "正确", "T", "V"}
JUDGE_FALSE = {"×", "错", "错误", "F", "X"}
# 计算题分值标记：一、先进先出法（2分）
SCORE_MARK_RE = re.compile(r"[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[）)]")
# 之了图片主机（题干里的配图需要下载到站内）
IMG_HOST = "https://image.zlketang.com"

# 之了 subject_id → PDF 文件名里的科目关键词（PDF 通道只有初级两科）
PDF_SUBJECT_HINTS = [
    ("初级会计实务", "chuji_sw"),
    ("经济法基础", "chuji_fagui"),
]


# ------------------------------------------------------------------ 文本清洗
def strip_html(s: str) -> str:
    s = TAG_RE.sub("", s or "")
    s = html.unescape(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def clean_rich_text(s: str) -> str:
    """保留 HTML 表格与图片，其余标签转纯文本（会计解析里大量 <table> 表格要留）。"""
    if not s:
        return ""
    # 表格整体保留（含内部标签），先摘出来占位
    tables: list[str] = []

    def keep_table(m):
        tables.append(m.group(0))
        return f"\n@@TABLE{len(tables) - 1}@@\n"

    s = re.sub(r"<table[\s\S]*?</table>", keep_table, s, flags=re.I)
    # 段级容器换行
    s = re.sub(r"</?p[^>]*>", "\n", s)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</?div[^>]*>", "\n", s)
    s = re.sub(r"</?li[^>]*>", "\n", s)
    # 其余标签（含 img）保留 img，其余摘掉
    s = re.sub(r"<(?!\/?img\b)[^>]+>", "", s)
    s = html.unescape(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    for i, t in enumerate(tables):
        s = s.replace(f"@@TABLE{i}@@", t)
    return s


def normalize_answer(ans) -> str:
    """多选答案 "A,B,C" → "ABC"（判分用字母集合）。"""
    if ans is None:
        return ""
    if isinstance(ans, (list, tuple)):
        items = [str(x) for x in ans]
    else:
        items = re.split(r"[,，、\s/]+", str(ans).strip())
    letters = set()
    for it in items:
        it = it.strip().upper()
        if it and all(ch in "ABCDE" for ch in it):
            letters.update(it)
    return "".join(sorted(letters))


def is_judge(options: dict) -> bool:
    if not options or len(options) != 2:
        return False
    texts = {strip_html(v) for v in options.values()}
    return texts in JUDGE_PAIRS


def paper_year(name: str, fallback: int = 2026) -> int:
    m = YEAR_RE.search(name or "")
    return int(m.group(1)) if m else fallback


def fingerprint(stem: str, options: list | None = None) -> str:
    """题干指纹：去标签、去空白标点；带选项一起算（同题干不同选项是不同题）。"""
    s = re.sub(r"<[^>]+>", "", stem or "")
    s = html.unescape(s)
    s = re.sub(r"[\s　\xa0]+", "", s)
    s = re.sub(r"[，。、；：？！“”‘’（）()《》【】…—\-·,.;:?!\"']+", "", s)
    for o in options or []:
        t = re.sub(r"<[^>]+>", "", o.get("text") or "")
        t = html.unescape(t)
        t = re.sub(r"[\s　\xa0]+", "", t)
        t = re.sub(r"[，。、；：？！“”‘’（）()《》【】…—\-·,.;:?!\"']+", "", t)
        s += t
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:12]


# ------------------------------------------------------------------ 图片下载
# URL → 站内相对路径（如 '/paper-assets/chuji/ab12….png'）；预下载阶段填充
_img_map: dict[str, str] = {}


def _iter_strings(node):
    """递归遍历 JSON 结构里的所有字符串（题干/解析/选项/材料都在里面）。"""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _iter_strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _iter_strings(v)


def collect_image_urls(files: list[Path]) -> set[str]:
    """扫出所有在用图片的站点 URL（题干/解析/选项/材料里都有）。

    注意：不能直接对 json.dumps 的结果跑正则——dump 会把引号转义成 \\"，
    IMG_RE 匹配不到（这正是「图片没被下载、题干里留下远程 src」的原因）。
    """
    urls: set[str] = set()
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        sid = int(d.get("subject_id") or 0)
        if sid not in SUBJECTS:
            continue
        for q in d.get("questions") or []:
            for text in _iter_strings(q):
                if "<img" not in text:
                    continue
                for m in IMG_RE.finditer(text):
                    src = m.group(1)
                    if src.startswith(("http://", "https://", "data:")):
                        continue
                    if src.startswith("/paper-assets/"):
                        continue
                    urls.add(IMG_HOST + src if src.startswith("/") else f"{IMG_HOST}/{src}")
    return urls


def download_images(urls: set[str]) -> tuple[int, int]:
    """批量下载图片到 data/assets/chuji/，返回 (成功数, 失败数)。

    放在导入事务之外先跑完：网络请求慢，别把数据库事务拖长。
    """
    ok = fail = 0
    ASSETS.mkdir(parents=True, exist_ok=True)
    for i, url in enumerate(sorted(urls), 1):
        key = hashlib.md5(url.encode()).hexdigest()[:16]
        existing = list(ASSETS.glob(f"{key}.*"))
        if existing:
            _img_map[url] = f"/paper-assets/chuji/{existing[0].name}"
            ok += 1
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = resp.read()
                ctype = (resp.headers.get("Content-Type") or "").lower()
            if len(data) < 1024:
                fail += 1
                continue
            ext = ".png" if "png" in ctype else (".jpg" if ("jpeg" in ctype or "jpg" in ctype) else ".gif" if "gif" in ctype else ".png")
            dest = ASSETS / f"{key}{ext}"
            dest.write_bytes(data)
            _img_map[url] = f"/paper-assets/chuji/{dest.name}"
            ok += 1
        except Exception:  # noqa: BLE001 单图失败不应中断整库导入
            fail += 1
        if i % 50 == 0:
            print(f"  图片 {i}/{len(urls)}（成功 {ok} · 失败 {fail}）…")
    return ok, fail


def localize_images(text: str) -> str:
    """把之了远程图片路径改写为站内路径（图片由预下载阶段落到 data/assets/chuji/）。"""

    def repl(m):
        src = m.group(1)
        if src.startswith(("http://", "https://", "data:")):
            return m.group(0)
        if src.startswith("/paper-assets/"):
            return m.group(0)
        url = IMG_HOST + src if src.startswith("/") else f"{IMG_HOST}/{src}"
        local = _img_map.get(url)
        if not local:
            return m.group(0)
        return m.group(0).replace(src, local)

    return IMG_RE.sub(repl, text or "")


# ------------------------------------------------------------------ 题目记录
def opt_list(options) -> list[dict]:
    if isinstance(options, dict):
        items = [{"key": k, "text": clean_rich_text(str(v))} for k, v in sorted(options.items())]
    elif isinstance(options, list):
        items = []
        for o in options:
            if not isinstance(o, dict):
                continue
            items.append({"key": str(o.get("key") or ""), "text": clean_rich_text(str(o.get("text") or ""))})
    else:
        items = []
    return items


def parse_json_array(value) -> list:
    """父级 answer/solution 是 JSON 编码的数组字符串（'["A","B"]'）。"""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    s = str(value).strip()
    if not s:
        return []
    try:
        out = json.loads(s)
        return out if isinstance(out, list) else [out]
    except (ValueError, TypeError):
        return []


def sub_score_marks(solution: str, default: float = 2.0) -> float:
    """从参考答案的「（X分）」标记里取该子题分值，取不到给默认分。"""
    marks = [float(m) for m in SCORE_MARK_RE.findall(solution or "")]
    if marks:
        return round(sum(marks), 1)
    return default


# ------------------------------------------------------------------ DB 辅助
def ensure_subject(session, code, name, sort):
    sub = session.scalar(select(Subject).where(Subject.code == code))
    if sub is None:
        sub = Subject(code=code, name=name, track=TRACK)
        session.add(sub)
        session.flush()
    else:
        sub.track = TRACK
        sub.name = name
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


def clear_chuji(session) -> None:
    """清掉会计域旧数据（含依赖题目的用户数据，否则删题撞外键）。"""
    old_ids = list(session.scalars(
        select(Question.id).where(
            or_(
                Question.source_note.like("zhile:%"),
                Question.source_note.like("zhile_pdf:%"),
            )
        )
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
        session.execute(AnswerRecord.__table__.delete().where(
            AnswerRecord.question_id.in_(old_ids)
        ))
        session.execute(WrongItem.__table__.delete().where(
            WrongItem.question_id.in_(old_ids)
        ))
        session.execute(AiCache.__table__.delete().where(
            AiCache.question_id.in_(old_ids)
        ))
        session.execute(FavoriteQuestion.__table__.delete().where(
            FavoriteQuestion.question_id.in_(old_ids)
        ))
        card_ids = list(session.scalars(
            select(ReviewCard.id).where(
                ReviewCard.card_type == "wrong_question",
                ReviewCard.ref_id.in_(old_ids),
            )
        ).all())
        if card_ids:
            session.execute(ReviewLog.__table__.delete().where(
                ReviewLog.card_id.in_(card_ids)
            ))
            session.query(ReviewCard).filter(ReviewCard.id.in_(card_ids)).delete(
                synchronize_session=False
            )
        session.query(Question).filter(Question.id.in_(old_ids)).delete(
            synchronize_session=False
        )
    # 组：会计域的组（gtype=chuji_material）连同组内题一起清
    groups = session.scalars(
        select(QuestionGroup).where(
            QuestionGroup.extra["gtype"].astext.in_(["chuji_material", "chuji_calc"])
        )
    ).all()
    if groups:
        gids = [g.id for g in groups]
        session.query(Question).filter(Question.group_id.in_(gids)).delete(
            synchronize_session=False
        )
        session.query(QuestionGroup).filter(QuestionGroup.id.in_(gids)).delete(
            synchronize_session=False
        )
    for p in session.scalars(select(Paper).where(Paper.source == "zhile")).all():
        # 先删卷内题目挂载（paper_questions 指向 paper_sections，有外键）
        sec_ids = list(session.scalars(
            select(PaperSection.id).where(PaperSection.paper_id == p.id)
        ).all())
        if sec_ids:
            session.execute(PaperQuestion.__table__.delete().where(
                PaperQuestion.section_id.in_(sec_ids)
            ))
            session.execute(PaperSection.__table__.delete().where(
                PaperSection.paper_id == p.id
            ))
        exam_ids = list(session.scalars(
            select(ExamRecord.id).where(ExamRecord.paper_id == p.id)
        ).all())
        if exam_ids:
            session.execute(AnswerRecord.__table__.delete().where(
                AnswerRecord.exam_id.in_(exam_ids)
            ))
            session.execute(ExamRecord.__table__.delete().where(
                ExamRecord.id.in_(exam_ids)
            ))
        session.query(Paper).filter(Paper.id == p.id).delete(synchronize_session=False)
    session.flush()
    print(f"已清会计旧题 {len(old_ids)} 道")


# ------------------------------------------------------------------ 主流程
def main(reset: bool, limit: int | None, with_pdf: bool) -> None:
    # 只处理正考 5 科的卷（其余 25 科是 CPA/税务师/经济师/CMA，属别的考试体系）
    all_files = sorted(f for f in RAW.glob("*.json") if f.name != "manifest.json")
    files: list[Path] = []
    for f in all_files:
        try:
            sid = int(json.load(open(f, encoding="utf-8")).get("subject_id") or 0)
        except (ValueError, OSError):
            continue
        if sid in SUBJECTS:
            files.append(f)
    if limit:
        files = files[:limit]
    print(f"源文件: {len(files)} 卷（总库 {len(all_files)} 卷，只取正考 5 科）")

    # ---------- 图片预下载（放事务外：网络慢，别拖长数据库事务） ----------
    urls = collect_image_urls(files)
    if urls:
        ok, fail = download_images(urls)
        print(f"图片：{len(urls)} 张（成功 {ok} · 失败 {fail}）")

    with SessionLocal() as session:
        # ---- 科目与模块 ----
        subs: dict[int, Subject] = {}
        sort = 10
        for sid, (code, name, _full) in sorted(SUBJECTS.items(), key=lambda x: x[0]):
            subs[sid] = ensure_subject(session, code, name, sort)
            sort += 1
        mods: dict[tuple[int, str], Module] = {}
        for sid, sub in subs.items():
            for t, (mcode, mname) in EXAM_TYPES.items():
                mods[(sid, t)] = ensure_module(session, sub, mcode, mname, sort)
                sort += 1
        session.commit()
        print(f"科目 {len(subs)} 个 · 模块 {len(mods)} 个")
        if reset:
            clear_chuji(session)
            session.commit()

        # ---- 考点池 ----
        kp_names: dict[str, int] = {}
        for f in files:
            d = json.load(open(f, encoding="utf-8"))
            sid = int(d.get("subject_id") or 0)
            if sid not in subs:
                continue
            for q in d.get("questions") or []:
                for s in q.get("sites") or []:
                    n = (s or {}).get("name")
                    if n:
                        kp_names.setdefault(n, sid)
        print(f"考点 {len(kp_names)} 个")

        kp_rows: dict[str, KnowledgePoint] = {}
        for i, name in enumerate(sorted(kp_names), 1):
            sid = kp_names[name]
            sub = subs[sid]
            mod = mods[(sid, "chapter")]
            kp = session.scalar(
                select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mod.id, KnowledgePoint.name == name
                )
            )
            if kp is None:
                kp = KnowledgePoint(
                    module_id=mod.id, code=f"cj_kp_{i:04d}", name=name[:128], sort=i
                )
                session.add(kp)
                session.flush()
            kp_rows[name] = kp
        session.commit()
        print(f"考点入库 {len(kp_rows)} 个")

        # ---- 题目 ----
        created = skipped = 0
        sub_created = 0
        obj_by_fp: dict[str, int] = {}          # 指纹 → question_id（跨卷复用同一题）
        paper_groups: dict[tuple[int, str], list] = defaultdict(list)
        group_ids: set[int] = set()

        def attach_kp(row_id: int, names: list[str]) -> None:
            for kn in names:
                kp = kp_rows.get(kn)
                if kp is not None:
                    session.execute(question_knowledge_point.insert().values(
                        question_id=row_id, knowledge_point_id=kp.id
                    ))

        for f in files:
            d = json.load(open(f, encoding="utf-8"))
            sid = int(d.get("subject_id") or 0)
            sub = subs.get(sid)
            if sub is None:
                continue
            et = d.get("exam_type_name") or "chapter"
            mod = mods.get((sid, et)) or mods[(sid, "chapter")]
            exam_name = d.get("exam_name")
            year = paper_year(exam_name or "")
            for q in d.get("questions") or []:
                qid = q.get("question_id")
                src = f"zhile:{qid}"
                if session.scalar(select(Question).where(Question.source_note == src)):
                    skipped += 1
                    continue
                opts = q.get("options")
                answer = q.get("answer")
                solution = clean_rich_text(str(q.get("solution") or "")) or None
                kp_list = [
                    (s or {}).get("name")
                    for s in (q.get("sites") or [])
                    if (s or {}).get("name")
                ]
                qtype_raw = q.get("type")

                # ---------- 材料型（type=3）：父级 answer/solution 是 JSON 数组 ----------
                if isinstance(opts, list):
                    sub_answers = parse_json_array(answer)
                    sub_solutions = parse_json_array(q.get("solution"))
                    material = clean_rich_text(str(q.get("stem") or ""))
                    material = localize_images(material)
                    has_calc = any(str(s.get("type")) == "4" for s in opts)
                    group = QuestionGroup(
                        module_id=mod.id,
                        year=year,
                        title=(strip_html(str(q.get("stem") or ""))[:60] or f"材料题 {q.get('number')}")[:120],
                        material=material or None,
                        material_format="md",
                        extra={"gtype": "chuji_calc" if has_calc else "chuji_material",
                               "source": src},
                    )
                    session.add(group)
                    session.flush()
                    group_ids.add(group.id)
                    for si, sub_q in enumerate(opts, 1):
                        s_opts = sub_q.get("options") or {}
                        s_stem = clean_rich_text(str(sub_q.get("description") or ""))
                        s_stem = localize_images(s_stem)
                        s_sol = ""
                        if si - 1 < len(sub_solutions):
                            s_sol = clean_rich_text(str(sub_solutions[si - 1] or ""))
                        s_sol = localize_images(s_sol)
                        raw_answer = sub_answers[si - 1] if si - 1 < len(sub_answers) else ""
                        is_calc = str(sub_q.get("type")) == "4"
                        if is_calc:
                            # 计算题：主观题（qtype=essay），答案存参考答案，交给 AI 批改
                            row = Question(
                                module_id=mod.id, group_id=group.id,
                                qtype="essay", number=si, stem=s_stem,
                                options=None, answer=s_sol or None, analysis=s_sol,
                                score=sub_score_marks(s_sol),
                                year=year, source_note=f"{src}-q{si}",
                                raw={"kp": kp_list, "material": True, "calc": True},
                            )
                            session.add(row)
                            session.flush()
                            attach_kp(row.id, kp_list)
                            sub_created += 1
                            if et == "real":
                                paper_groups[(sid, exam_name)].append((row.id, q.get("number"), group.id, si))
                            continue
                        s_opts_list = opt_list(s_opts)
                        s_ans = normalize_answer(raw_answer)
                        judge = is_judge(s_opts)
                        if judge:
                            qtype = "judge"
                            ans_txt = "对" if s_ans == "A" else "错" if s_ans == "B" else ""
                        else:
                            qtype = "multi_choice" if len(s_ans) > 1 else "single_choice"
                            ans_txt = s_ans
                        row = Question(
                            module_id=mod.id, group_id=group.id,
                            qtype=qtype, number=si, stem=s_stem,
                            options=s_opts_list, answer=ans_txt,
                            analysis=s_sol or None, score=2.0,
                            year=year, source_note=f"{src}-q{si}",
                            raw={"kp": kp_list, "material": True},
                        )
                        session.add(row)
                        session.flush()
                        attach_kp(row.id, kp_list)
                        sub_created += 1
                        if et == "real":
                            paper_groups[(sid, exam_name)].append((row.id, q.get("number"), group.id, si))
                    continue

                # ---------- 顶层实操主观题（type=4）----------
                if str(qtype_raw) == "4" or (not opts and not normalize_answer(answer) and solution):
                    stem = localize_images(clean_rich_text(str(q.get("stem") or "")))
                    sol = localize_images(solution or "")
                    row = Question(
                        module_id=mod.id,
                        qtype="essay", number=q.get("number"), stem=stem,
                        options=None, answer=sol or None, analysis=sol,
                        score=sub_score_marks(sol),
                        year=year, source_note=src,
                        raw={"kp": kp_list, "calc": True},
                    )
                    session.add(row)
                    session.flush()
                    attach_kp(row.id, kp_list)
                    created += 1
                    if et == "real":
                        paper_groups[(sid, exam_name)].append((row.id, q.get("number"), None, 0))
                    continue

                # ---------- 客观题 ----------
                if not isinstance(opts, dict) or len(opts) < 2:
                    continue
                stem = localize_images(clean_rich_text(str(q.get("stem") or "")))
                if not stem:
                    continue
                s_opts = {k: clean_rich_text(str(v)) for k, v in opts.items()}
                norm = normalize_answer(answer)
                judge = is_judge(s_opts)
                if judge:
                    qtype = "judge"
                    norm_ans = "对" if norm == "A" else "错" if norm == "B" else ""
                else:
                    qtype = "multi_choice" if len(norm) > 1 else "single_choice"
                    norm_ans = norm
                if not norm_ans:
                    continue
                fp = fingerprint(stem, [{"text": v} for v in s_opts.values()])
                if fp in obj_by_fp:
                    skipped += 1
                    continue
                # 分值：单选 1 分、多选 2 分（会计类考试通用口径）
                pts = 2.0 if qtype == "multi_choice" else 1.0
                row = Question(
                    module_id=mod.id,
                    qtype=qtype,
                    number=q.get("number"),
                    stem=stem,
                    options=[{"key": k, "text": s_opts[k]} for k in sorted(s_opts)],
                    answer=norm_ans,
                    analysis=localize_images(solution) if solution else None,
                    score=pts,
                    year=year,
                    source_note=src,
                    raw={"kp": kp_list, "qid": qid, "sites": q.get("sites")},
                )
                session.add(row)
                session.flush()
                obj_by_fp[fp] = row.id
                attach_kp(row.id, kp_list)
                created += 1
                if et == "real":
                    paper_groups[(sid, exam_name)].append((row.id, q.get("number"), None, 0))
            if created and created % 2000 == 0:
                session.commit()
                print(f"  已入库 {created} 道…")
        session.commit()
        print(f"题目：新建 {created} 道独立题 + {sub_created} 道材料子题 · 跳过 {skipped}")

        # ---------- PDF 通道（真题回忆版）----------
        if with_pdf:
            npdf = pdf_import(session, subs, mods, kp_rows, obj_by_fp, paper_groups)
            print(f"PDF 通道：新建 {npdf} 道")
        # ---------- 真题卷 ----------
        npaper = 0
        for (sid, pname), items in paper_groups.items():
            sub = subs[sid]
            if not pname:
                continue
            # 同名卷已存在 → 跳过（幂等）
            if session.scalar(select(Paper).where(Paper.source == "zhile", Paper.name == pname)):
                continue
            # 卷内排序：材料子题按（母题号, 子题序）排，独立题按原题号排
            def sort_key(it):
                _qid, num, _gid, _si = it
                return (num is None, num or 0, _si or 0)

            items = sorted(items, key=sort_key)
            # 整卷满分：客观题按站点分值（单选 1 / 多选 2），材料计算题按标分；
            # 标分缺失的卷（回忆版没写分）→ 把整卷按「题数等权」摊到每道题，
            # 保证「得分 / 满分」自洽（卷面显示的分数必须等于各题分值之和）。
            obj_points = 0.0
            calc_points = 0.0
            calc_missing = 0
            for (qid, _num, _gid, _si) in items:
                row = session.get(Question, qid)
                if row is None:
                    continue
                if row.qtype == "essay":
                    if float(row.score or 0) > 0:
                        calc_points += float(row.score or 0)
                    else:
                        calc_missing += 1
                else:
                    obj_points += float(row.score or 0)
            total_points = round(obj_points + calc_points, 1)
            if calc_missing:
                # 没标分的计算题：按剩余分均摊（总卷 100 分制）
                rest = max(0.0, 100.0 - total_points)
                per = round(rest / calc_missing, 2) if calc_missing else 0.0
                for (qid, _num, _gid, _si) in items:
                    row = session.get(Question, qid)
                    if row is not None and row.qtype == "essay" and float(row.score or 0) <= 0:
                        row.score = per
                calc_points = round(calc_points + per * calc_missing, 1)
                total_points = round(obj_points + calc_points, 1)
            paper = Paper(
                name=pname[:128],
                year=paper_year(pname),
                subject_id=sub.id,
                duration_minutes=105,
                total_score=total_points,
                source="zhile",
            )
            session.add(paper)
            session.flush()
            section = PaperSection(
                paper_id=paper.id, module_id=mods[(sid, "real")].id,
                name="真题", sort=1,
                instructions="机考随机抽题，本卷为考生回忆版（题目可能与原卷不完全一致）。",
            )
            session.add(section)
            session.flush()
            for i, (qid, _num, gid, _si) in enumerate(items):
                session.add(PaperQuestion(
                    question_id=qid, section_id=section.id, sort=i, group_id=gid
                ))
            npaper += 1
        session.commit()
        print(f"真题卷：新建 {npaper} 套")


def pdf_import(session, subs, mods, kp_rows, obj_by_fp, paper_groups) -> int:
    """PDF 回忆版通道：解析 → 与 JSON 按指纹去重 → 只入 PDF 独有的题。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import chuji_pdf as cp
    except ImportError:
        print("  缺 chuji_pdf 模块，跳过 PDF 通道")
        return 0

    pdftotext = shutil_which()
    if not pdftotext:
        print("  缺 pdftotext，跳过 PDF 通道")
        return 0

    sid_by_code = {code: sid for sid, (code, _n, _f) in SUBJECTS.items()}
    created = 0
    for p in sorted(PDF_DIR.glob("*.pdf")):
        base = p.name
        code = None
        for hint, c in PDF_SUBJECT_HINTS:
            if hint in base:
                code = c
                break
        if not code:
            continue
        sid = sid_by_code.get(code)
        if sid is None:
            continue
        sub = subs[sid]
        mod = mods[(sid, "real")]
        try:
            text = subprocess.run(
                [pdftotext, "-layout", str(p), "-"], capture_output=True, text=True, timeout=120
            ).stdout
        except Exception:  # noqa: BLE001
            continue
        recs = cp.parse_pdf_text(text)
        year = cp.guess_year(base) or 2026
        batch = cp.guess_batch(base)
        paper_name = f"{year}年{code_label(code)}{batch}真题（考生回忆版）"
        for r in recs:
            stem = r["stem"]
            opts = [{"key": o["key"], "text": o["text"]} for o in r["options"]]
            fp = fingerprint(stem, opts)
            if fp in obj_by_fp:
                continue  # JSON 已有 → 跳过
            src = f"zhile_pdf:{fp}"
            if session.scalar(select(Question).where(Question.source_note == src)):
                continue
            ans = r["answer"]
            if r["qtype"] == "judge":
                norm = "对" if ans in ("√", "对", "正确") else "错"
                qtype = "judge"
                opts = [{"key": "A", "text": "对"}, {"key": "B", "text": "错"}]
            else:
                norm = normalize_answer(ans)
                if not norm:
                    continue
                qtype = "multi_choice" if len(norm) > 1 else "single_choice"
            row = Question(
                module_id=mod.id,
                qtype=qtype,
                number=r.get("number"),
                stem=stem,
                options=opts,
                answer=norm,
                analysis=r["analysis"] or None,
                score=1.0,
                year=year,
                source_note=src,
                raw={"kp": [], "pdf": p.name, "batch": batch},
            )
            session.add(row)
            session.flush()
            obj_by_fp[fp] = row.id
            created += 1
            paper_groups[(sid, paper_name)].append((row.id, r.get("number"), None, 0))
    session.commit()
    return created


def code_label(code: str) -> str:
    return {
        "chuji_sw": "《初级会计实务》",
        "chuji_fagui": "《经济法基础》",
    }.get(code, "《真题》")


def shutil_which() -> str | None:
    """找 pdftotext（系统 PATH 或 ZCode 预置工具目录）。"""
    for cand in (
        shutil_which.cache if hasattr(shutil_which, "cache") else None,
    ):
        pass
    from shutil import which

    p = which("pdftotext")
    if p:
        return p
    for base in (
        Path.home() / ".zcode/preinstalled-tools/production/bin",
        "/usr/local/bin", "/opt/homebrew/bin",
    ):
        cand = base / "pdftotext"
        if cand.exists():
            return str(cand)
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--pdf", action="store_true", help="同时导入 PDF 回忆版通道")
    args = ap.parse_args()
    main(args.reset, args.limit, args.pdf)
