"""选做题（候选题池）分区的语义 —— 全站唯一的「选做」口径来源。

背景（2026-12-16）：
  软考高项下午两块的考试语义与「整卷必答」完全不同，库里数据形态也更乱：
    * **论文**：从 N 道候选论文里选 1 道，每道 75 分 → 该块满分 75；
    * **案例分析**：一场考试 3 道大题，每道 25 分 → 该块满分 75
      （2021 起机考分多批次，同一场不同批次题目不同；库里把多个批次/多份回忆版
      合进了同一张卷 —— 2024 上半年一张卷收了 23 条候选记录）。
  导入器原来给每个候选单元都写 75 分（论文对、案例错），卷面满分又按「候选题
  分值之和」给（225 / 1725），于是报告页出现「主观题 225 分 / 卷面满分 150」
  这种自相矛盾的数字。

模型：
  * Unit（候选单元）= 一道候选题。
  * 机考回忆版把同一道大题的小问拆成了多条记录（「试题1」「试题10」…，共享同
    一段案例背景）→ 用**背景指纹**把它们归并回一道大题，否则考生会误选 3 个
    候选，实际却是同一道题的三个小问。
  * PaperSection.choose_count = 该分区要选几个单元；NULL = 全部必答（普通卷）。
  * ExamRecord.chosen_units = 学生选中的单元，形如 {"<section_id>": ["c:ab12", ...]}。

普通卷（choose_count 为空）走原逻辑，不受本模块影响。
"""

from __future__ import annotations

import difflib
import hashlib
import re
from typing import Iterable, Optional

from sqlalchemy import select

from app.models import AnswerRecord, PaperQuestion, PaperSection, Question, QuestionGroup

# 候选单元键前缀
GROUP_PREFIX = "g:"      # 题组（老卷：一个题组 = 一道大题）
QUESTION_PREFIX = "q:"   # 独立题（论文）
CASE_PREFIX = "c:"       # 按背景指纹归并的大题（机考回忆版拆散的小问）

# 「试题一（25 分）」这类标记：标记之后是案例背景正文
CASE_MARK_RE = re.compile(r"试题\s*([一二三四五六七八九十0-9]{1,3})\s*[（(]\s*(\d+(?:\.\d+)?)\s*分")
# 「问题3（12 分）」这类小问分值
SUBQ_SCORE_RE = re.compile(r"问题\s*\d*\s*[（(]\s*(\d+(?:\.\d+)?)\s*分")
# 小问起始标记（截断背景正文用）：「问题3」「【部题3】」「问题 3」
SUBQ_START_RE = re.compile(r"(?:【\s*[部部]?题\s*\d+\s*】|问题\s*\d)")
# 题面图片（同一道大题的小问常带同一批图）
# **两种路径都要认**：
#   ① 上游原始路径「/assets/images/<hash>.png」；
#   ② 入库后改写的前端放行路径「/paper-assets/<子目录>/<hash>.png」
#      （见 app/core/ruankao_assets.public_src —— 前端只放行 /paper-assets/ 与 data:）
# 只认 ① 的话，入库后的高项案例图证据全部失效：同一道大题的「背景+配图」
# 再也归并不回去；反过来只能靠背景文字硬凑 → 不同年份/不同图的题被并成一道。
IMAGE_RE = re.compile(r"/(?:assets/images|paper-assets/[a-z0-9_-]+)/([0-9a-f]{8,})\.png")
# 模板套话（各版本题目都有，去掉后才能看出背景是否同源）
BOILERPLATE_RE = re.compile(
    r"阅读下列说明[^。\n]*[。\n]|回答问题\s*\d*\s*至\s*问题\s*\d*|将解答填入[^。\n]*[。\n]|"
    r"【\s*说\s*明\s*】|题目描述|主要问题|参考答案要点|^\s*问题\s*$",
    re.M,
)
_CJK_RE = re.compile(r"[一-鿿]")
# 背景指纹取前 N 个汉字（够区分不同案例，又不会被小问正文带偏）
BG_PREFIX_LEN = 30
MIN_BG_LEN = 20
# 背景相似度阈值：同一道大题的不同来源版本措辞会略有出入
SIM_THRESHOLD = 0.72


def _cjk(text: str) -> str:
    return "".join(_CJK_RE.findall(text or ""))


def _clean(text: str) -> str:
    return BOILERPLATE_RE.sub(" ", text or "")


def unit_key(group_id: Optional[int], question) -> str:
    """候选单元键（未做背景归并时的基础键）。"""
    gid = group_id or getattr(question, "group_id", None)
    return f"{GROUP_PREFIX}{gid}" if gid else f"{QUESTION_PREFIX}{question.id}"


# 重建脚本曾把内部标记 `__CASE__<期次> …` 写进题组标题（用于按期次删旧题组）——
# 标记不能露给学生：导出/展示前一律剥掉（新脚本已不再写，这里兜底旧数据）。
_INTERNAL_TITLE_MARK = re.compile(r"^__[A-Z]+__")


def clean_group_title(title: Optional[str]) -> str:
    """题组标题去掉内部标记前缀（`__CASE__2024年上半年 …` → `2024年上半年 …`）。"""
    return _INTERNAL_TITLE_MARK.sub("", (title or "").strip()).strip()


def _unit_title(group_id: Optional[int], question, group_lookup: dict | None) -> str:
    """候选单元标题：题组取「试题N」（去掉年份前缀），独立题取题干首行。"""
    gid = group_id or getattr(question, "group_id", None)
    if gid and group_lookup:
        g = group_lookup.get(gid)
        if g is not None:
            title = clean_group_title(g.title)
            if title:
                m = re.search(r"试题[^\s]*", title)
                return m.group(0) if m else title
            return f"试题{gid}"
    lines = (question.stem or "").strip().splitlines()
    head = lines[0].strip() if lines else ""
    if len(head) > 40:
        head = head[:40] + "…"
    if head:
        return head
    if question.number:
        return f"第{question.number}题"
    return f"题目{question.id}"


def background_signature(material: str, stem: str) -> Optional[tuple]:
    """判断一条记录属于哪道大题，返回该大题的签名（相同签名 = 同一道大题）。

    依据（按可靠性排序）：
      1. **案例背景**：题组材料（说明/题目背景）去掉模板套话后的前 N 个汉字；
      2. **图片**：同一道大题的小问常带同一批图表 → 图片集合相同即同一道大题；
      3. **题干**：都没有材料时退化为题干开头。
    指纹太短说明不是完整大题 → 返回 None（该条自成一题）。
    """
    text = (material or "") + "\n" + (stem or "")
    imgs = sorted(set(IMAGE_RE.findall(text)))
    c = _cjk(_clean(material))
    if len(c) >= MIN_BG_LEN:
        return ("mat", c[:BG_PREFIX_LEN])
    if imgs:
        return ("img", "|".join(imgs))
    c = _cjk(_clean(stem))
    if len(c) >= MIN_BG_LEN:
        return ("stem", c[:BG_PREFIX_LEN])
    return None


def _background_segment(material: str, stem: str) -> str:
    """取一条记录里「案例背景」那段文字。

    两种数据形态：
      * 材料本身就是背景（2023 机考回忆版：material = 题目描述 + 背景）；
      * 材料是「小问 + 案例背景」拼在一起（2024 回忆版：问题1（6分）…试题一（25 分）背景），
        背景在「试题X（Y 分）」标记之后。
    两种都要在下一个小问标记处截断。

    **先去模板套话再截断**（顺序不能反）：老卷材料开头是
    「阅读下列说明，回答问题1至问题4，将解答填入答题纸的对应栏内。」——如果先按
    小问标记截断，会把「回答问题1」当成小问起点，背景就只剩「阅读下列说明回答」
    七个字 → 背景指纹失效 → 同一道大题被拆成多个候选。
    """
    text = _clean((material or "") + "\n" + (stem or ""))
    m = CASE_MARK_RE.search(text)
    if m:
        tail = text[m.end():]
    else:
        tail = _clean(material or "")
    nq = SUBQ_START_RE.search(tail)
    if nq:
        tail = tail[: nq.start()]
    return tail


# 背景正文前面的引导词（各来源写法不同，归一化后才能比对）
_BG_LEAD_RE = re.compile(r"^(?:题目描述|题目背景|背景|说明|【说明】|案例描述|案例背景|请阅读)")
_LEAD_TOKENS = ("题目描述", "题目背景", "背景", "说明", "【说明】", "案例描述", "案例背景", "请阅读")


def background_text(material: str, stem: str) -> str:
    """案例背景正文（去掉模板套话与引导词），用于同源判定。"""
    c = _cjk(_clean(_background_segment(material, stem)))
    changed = True
    while changed:
        changed = False
        for tok in _LEAD_TOKENS:
            if c.startswith(tok):
                c = c[len(tok):]
                changed = True
                break
    return c


def _evidence_keys(material: str, stem: str) -> list[tuple]:
    """一条记录归属大题的**精确**证据（相同证据 → 同一道大题）。

      * **配图集合**（强证据）：同一道大题的不同来源记录带同一批图表。
      * **背景前缀**（弱证据）：**仅当这条记录没有配图时**才用。

    为什么配图存在时就不看背景：不同年份的真题背景文字可能一字不差
    （「下图给出了一个信息系统项目的进度计划网络图（含活动历时）…」在
    2018/2022/2023 好几套卷里都一样），只有配图能区分 —— 用背景硬凑会把
    两道不同的计算题并成一道（合并后分值翻倍，学生选一道却答两题）。

    注意：**不**用题干开头做证据 —— 「判断下列说法的正误」这类模板题干在多道
    大题里都会出现，会把不同大题错误地并到一起。
    """
    imgs, bg = _unit_evidence(material, stem)
    if imgs:
        return [("img", "|".join(sorted(imgs)))]
    return [("bg", bg)] if bg else []


def _unit_evidence(material: str, stem: str) -> tuple[frozenset[str], str]:
    """(配图集合, 背景指纹)。配图是强证据，背景是弱证据。"""
    text = (material or "") + "\n" + (stem or "")
    imgs = frozenset(IMAGE_RE.findall(text))
    bg = background_text(material, stem)
    return imgs, (bg[:BG_PREFIX_LEN] if len(bg) >= MIN_BG_LEN else "")


def _cluster(keys_per_unit: list[list[tuple]]) -> list[int]:
    """按共享精确证据做并查集聚类，返回每个单元的簇号。"""
    n = len(keys_per_unit)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    owner: dict[tuple, int] = {}
    for i, keys in enumerate(keys_per_unit):
        for k in keys:
            if k in owner:
                union(owner[k], i)
            else:
                owner[k] = i

    remap: dict[int, int] = {}
    out: list[int] = []
    for i in range(n):
        r = find(i)
        if r not in remap:
            remap[r] = len(remap)
        out.append(remap[r])
    return out


def _preview_text(material: str, stem: str, limit: int = 46) -> str:
    """候选单元的一行预览（这道大题的第一个小问），给选择弹窗用。

    机考回忆版的题干形如「问题1（6分）结合案例，…试题一（25 分）<背景>」——
    小问在前、背景在后。预览只取小问那段（到「试题X（Y 分）」标记为止），否则
    弹窗里会塞进整段背景。
    """
    text = (stem or "").strip() or (material or "").strip()
    if not text:
        return ""
    # 小问在「试题X（Y 分）」之前 → 先截断
    m = CASE_MARK_RE.search(text)
    if m:
        text = text[: m.start()]
    # 去掉「问题1（6分）」这类前缀，只留问题正文
    text = SUBQ_START_RE.sub("", text, count=1)
    text = re.sub(r"[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]", "", text, count=1)
    text = text.strip(" \t\r\n:：。.,、")
    if not text:
        text = (stem or "").strip()
        m2 = CASE_MARK_RE.search(text)
        if m2:
            text = text[: m2.start()].strip()
    if len(text) > limit:
        text = text[:limit] + "…"
    return text.replace("\n", " ")


# 「参考答案」标记：题干里带它 = 这条记录是**整道大题**（背景 + 全部小问 + 答案）
WHOLE_MARK_RE = re.compile(r"参考答案")
# 小问标签（「问题1（12 分）」「【部题3】（3分）」「问题：」「问题」）——归并时要去掉
LABEL_RE = re.compile(
    r"^\s*(?:【\s*[部部]?题\s*\d+\s*】|问题\s*\d*\s*(?:[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]|[:：])?)\s*"
)
# 归一化：去掉所有空白，便于做子串包含判断
_WS_RE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS_RE.sub("", text or "")


def _core_text(material: str, stem: str) -> str:
    """记录的「小问正文」部分（背景之前的题干）。

    机考回忆版把背景拼在题干后面（「问题1（6 分）…试题一（25 分）<背景>」），
    归并时只用前半段。
    """
    text = (stem or "").strip() or (material or "").strip()
    m = CASE_MARK_RE.search(text)
    if m:
        text = text[: m.start()]
    return text.strip()


def _frag_core(material: str, stem: str) -> str:
    """零散小问记录里「纯问题正文」（去掉标签、背景与内嵌答案）。"""
    text = (stem or "").strip() or (material or "").strip()
    m = CASE_MARK_RE.search(text)
    if m:
        text = text[: m.start()]
    a = WHOLE_MARK_RE.search(text)
    if a:
        text = text[: a.start()]
    text = LABEL_RE.sub("", text, count=1)
    return text.strip()


def _absorb_orphans(
    merged: dict[str, dict], merged_order: list[str], qmap: dict[int, str]
) -> list[str]:
    """把「只有某个小问、没有背景」的零散记录并回它所属的那道大题。

    数据形态（2023 上半年最典型）：
      * 整道大题从 md 解析 → **一条**记录里含背景 + 全部小问 + 参考答案；
      * 同一批小问又从结构化题库单独入库 → 每条只有小问正文，没有背景。
    背景指纹对后者无效（它们没背景），于是小问被当成独立候选，考生会误选
    「3 个碎片」而不是「3 道大题」。

    判据（从强到弱）：
      1. 碎片正文是某道整卷大题题干的一部分（归一化后子串包含）；
      2. 碎片正文与整卷大题里的**某个小问**高度相似（编号写法不同时靠这个）。
    """
    whole_keys = [
        k
        for k in merged_order
        if WHOLE_MARK_RE.search(merged[k].get("_stem_all") or "")
    ]
    if not whole_keys:
        return merged_order
    whole_norms = {k: _norm(merged[k].get("_stem_all") or "") for k in whole_keys}

    # 整卷大题里的小问核心文本（用于相似度匹配）
    whole_subqs: dict[str, list[str]] = {}
    for k in whole_keys:
        cores = []
        for _label, _score, core, _ans in _whole_subqs(merged[k].get("_material") or "", merged[k].get("_stem_all") or ""):
            if len(core) >= 8:
                cores.append(core)
        whole_subqs[k] = cores

    dup_of: dict[str, str] = {}
    for key in merged_order:
        if key in whole_keys:
            continue
        u = merged[key]
        core = _norm(_frag_core(u.get("_material") or "", u.get("_core") or ""))
        if len(core) < 8:
            continue
        target = None
        for wk in whole_keys:
            if core in whole_norms[wk]:
                target = wk
                break
        if target is None:
            # 相似度匹配：碎片 ≈ 某道大题里的某个小问
            best, best_ratio = None, 0.0
            for wk in whole_keys:
                for sub in whole_subqs.get(wk, []):
                    ratio = difflib.SequenceMatcher(None, core, sub).ratio()
                    if ratio > best_ratio:
                        best, best_ratio = wk, ratio
            if best is not None and best_ratio >= 0.78:
                target = best
        if target is not None:
            dup_of[key] = target

    if not dup_of:
        return merged_order

    new_order: list[str] = []
    for key in merged_order:
        target_key = dup_of.get(key)
        if target_key is None:
            if key not in new_order:
                new_order.append(key)
            continue
        # 重复小问：归到整道大题名下（qmap 指向它），但不再单列候选
        for qid in merged[key]["question_ids"]:
            qmap[qid] = target_key
    return new_order


def _whole_subqs(material: str, stem: str) -> list[tuple[str, float | None, str, str]]:
    """整道大题记录里的 (小问名, 分值, 归一化核心文本, 答案)。"""
    from app.core.case_split import parse_record

    bg, subs = parse_record(material, stem, "")
    out: list[tuple[str, float | None, str, str]] = []
    for sq in subs:
        out.append((sq.label, sq.score, _norm(sq.text), sq.answer))
    return out


def build_section_units(
    items: Iterable[tuple], group_lookup: dict | None = None
) -> tuple[list[dict], dict[int, str]]:
    """把一个分区里的题目聚成候选单元。

    items: [(sort, group_id, question)]（已按卷内顺序排好）
    返回 (units, qmap)：units = [{"key","title","question_ids","score","count"}]，
    qmap = {question_id: unit_key}。
    """
    base: dict[str, dict] = {}
    order: list[str] = []
    for sort, group_id, q in items:
        key = unit_key(group_id, q)
        u = base.get(key)
        if u is None:
            gid = group_id or getattr(q, "group_id", None)
            g = (group_lookup or {}).get(gid) if gid else None
            material = (g.material if g is not None else "") or ""
            u = {
                "key": key,
                "title": _unit_title(group_id, q, group_lookup),
                "question_ids": [],
                "score": 0.0,
                "count": 0,
                "_material": material,
                "_stem": q.stem or "",
                "_preview": _preview_text(material, q.stem or ""),
            }
            base[key] = u
            order.append(key)
        u["question_ids"].append(q.id)
        u["score"] = round(u["score"] + float(q.score or 0), 2)
        u["count"] += 1
        u["_stem_all"] = u.get("_stem_all", "") + "\n" + (q.stem or "")
        u["_core"] = u.get("_core", "") + "\n" + _core_text(material, q.stem or "")

    # 背景指纹归并：机考回忆版把同一道大题的小问拆成多条 → 合回一个候选单元
    # 用「共享证据并查集」聚类：一条记录可能只有背景、只有图表、两者都有，
    # 共享任一证据即视为同一道大题。
    keys_per_unit = [_evidence_keys(u["_material"], u["_stem"]) for u in (base[k] for k in order)]
    clusters = _cluster(keys_per_unit)
    merged: dict[int, dict] = {}
    merged_order: list[int] = []
    qmap: dict[int, str] = {}
    for idx, key in enumerate(order):
        u = base[key]
        cid = clusters[idx]
        target_key = f"{CASE_PREFIX}{cid:03d}" if len(keys_per_unit[idx]) else key
        target = merged.get(target_key)
        if target is None:
            target = {
                "key": target_key,
                "title": u["title"],
                "question_ids": [],
                "score": 0.0,
                "count": 0,
                "preview": u["_preview"],
                "_stem_all": u.get("_stem_all") or "",
                "_core": u.get("_core") or "",
            }
            merged[target_key] = target
            merged_order.append(target_key)
        else:
            target["_stem_all"] = (target.get("_stem_all") or "") + "\n" + (u.get("_stem_all") or "")
            target["_core"] = (target.get("_core") or "") + "\n" + (u.get("_core") or "")
        target["question_ids"].extend(u["question_ids"])
        target["score"] = round(target["score"] + u["score"], 2)
        target["count"] += u["count"]
        for qid in u["question_ids"]:
            qmap[qid] = target_key

    merged_order = _absorb_orphans(merged, merged_order, qmap)
    out = []
    for k in merged_order:
        u = merged[k]
        out.append(
            {
                "key": u["key"],
                "title": u["title"],
                "question_ids": u["question_ids"],
                "score": u["score"],
                "count": u["count"],
                "preview": u.get("preview") or "",
            }
        )
    return out, qmap


def selected_units(
    section: PaperSection,
    units: list[dict],
    chosen_keys: Optional[Iterable[str]] = None,
    answered_keys: Optional[Iterable[str]] = None,
) -> list[dict]:
    """该分区实际生效的候选单元。

    choose_count 为空 → 全部单元（普通卷 / 必做卷）。
    否则取学生选中的；没选但有作答 → 取有作答的（兜底，别丢学生的活）；
    都没选 → 取前 N 个（默认选法）。超过 N 个时截断到 N。
    """
    n = section.choose_count
    if not n or n <= 0:
        return units
    chosen = list(chosen_keys or ())
    chosen_set = set(chosen)
    picked = [u for u in units if u["key"] in chosen_set]
    if not picked and answered_keys:
        answered = set(answered_keys)
        picked = [u for u in units if u["key"] in answered]
    if not picked:
        picked = units[:n]
    return picked[:n]


# 兼容旧名
resolve_units = selected_units


# ------------------------------------------------------------------ 数据读取


def _paper_items(session, paper_id: int):
    """[(section_id, sort, group_id, question)]，按分区序 + 卷内序。"""
    rows = session.execute(
        select(PaperSection, PaperQuestion, Question)
        .join(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
        .join(Question, PaperQuestion.question_id == Question.id)
        .where(PaperSection.paper_id == paper_id)
        .order_by(PaperSection.sort, PaperQuestion.sort)
    ).all()
    return [(sec.id, pq.sort, pq.group_id, q) for sec, pq, q in rows]


def _group_lookup(session, items) -> dict[int, QuestionGroup]:
    gids = {gid for _s, _o, gid, _q in items if gid}
    gids |= {q.group_id for _s, _o, _g, q in items if q.group_id}
    if not gids:
        return {}
    return {
        g.id: g
        for g in session.scalars(select(QuestionGroup).where(QuestionGroup.id.in_(gids))).all()
    }


def _paper_items_bulk(session, paper_ids: list[int]):
    """**一次性**取多张卷的题目条目 + 题组。

    为什么要有这个批量版：`/api/papers?subject=xingce` 会遍历**全部 736 张
    行测卷**，逐卷调 `paper_units()` → 每卷 3 次 SQL（题目 / 题组 / 分区）
    → 实测 7.7 秒，页面白屏十几秒（用户体感=「卡死」）。

    批量版把 736×3 次查询压成 2 次 —— 列表页秒开。
    """
    pids = [int(p) for p in (paper_ids or [])]
    if not pids:
        return {}, {}
    rows = session.execute(
        select(PaperSection, PaperQuestion, Question)
        .join(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
        .join(Question, PaperQuestion.question_id == Question.id)
        .where(PaperSection.paper_id.in_(pids))
        .order_by(PaperSection.paper_id, PaperSection.sort, PaperQuestion.sort)
    ).all()
    per_paper: dict[int, list] = {pid: [] for pid in pids}
    all_gids: set[int] = set()
    for sec, pq, q in rows:
        per_paper.setdefault(sec.paper_id, []).append(
            (sec.id, pq.sort, pq.group_id, q)
        )
        if pq.group_id:
            all_gids.add(pq.group_id)
        if q.group_id:
            all_gids.add(q.group_id)
    groups: dict[int, QuestionGroup] = {}
    if all_gids:
        groups = {
            g.id: g
            for g in session.scalars(
                select(QuestionGroup).where(QuestionGroup.id.in_(all_gids))
            ).all()
        }
    return per_paper, groups


def paper_units(session, paper_id: int) -> dict[int, list[dict]]:
    """整卷各分区的候选单元：{section_id: [unit, ...]}。"""
    items = _paper_items(session, paper_id)
    lookup = _group_lookup(session, items)
    out: dict[int, list[dict]] = {}
    for sec_id in {i[0] for i in items}:
        sec_items = [(o, g, q) for (s, o, g, q) in items if s == sec_id]
        units, _qmap = build_section_units(sec_items, lookup)
        out[sec_id] = units
    return out


def paper_units_bulk(
    session, paper_ids: list[int]
) -> dict[int, dict[int, list[dict]]]:
    """**多张卷**的候选单元：{paper_id: {section_id: [unit, ...]}}。

    列表页要用 —— 逐卷查会 7.7 秒，批量查 0.2 秒。
    """
    per_paper, groups = _paper_items_bulk(session, paper_ids)
    out: dict[int, dict[int, list[dict]]] = {}
    for pid, items in per_paper.items():
        by_sec: dict[int, list[dict]] = {}
        for sec_id in {i[0] for i in items}:
            sec_items = [(o, g, q) for (s, o, g, q) in items if s == sec_id]
            units, _qmap = build_section_units(sec_items, groups)
            by_sec[sec_id] = units
        out[pid] = by_sec
    return out


def paper_unit_maps(session, paper_id: int) -> dict[int, dict[int, str]]:
    """{section_id: {question_id: unit_key}}（归并后的映射）。"""
    items = _paper_items(session, paper_id)
    lookup = _group_lookup(session, items)
    out: dict[int, dict[int, str]] = {}
    for sec_id in {i[0] for i in items}:
        sec_items = [(o, g, q) for (s, o, g, q) in items if s == sec_id]
        _units, qmap = build_section_units(sec_items, lookup)
        out[sec_id] = qmap
    return out


def answered_unit_keys(
    session, exam_id: int, units_by_section: dict | None = None
) -> dict[int, set[str]]:
    """已作答题目所在的候选单元键，按分区归类：{section_id: {unit_key, ...}}。"""
    rows = session.execute(
        select(AnswerRecord.question_id, AnswerRecord.answer)
        .where(AnswerRecord.exam_id == exam_id)
    ).all()
    answered = {qid for qid, ans in rows if ans is not None and str(ans).strip() != ""}
    if not answered or not units_by_section:
        return {}
    out: dict[int, set[str]] = {}
    for sec_id, units in units_by_section.items():
        for u in units:
            if answered.intersection(u["question_ids"]):
                out.setdefault(sec_id, set()).add(u["key"])
    return out


def exam_units(session, rec) -> dict[int, list[dict]]:
    """一次模考实际生效的候选单元（按分区分组）。"""
    sections = session.scalars(
        select(PaperSection).where(PaperSection.paper_id == rec.paper_id)
    ).all()
    if not sections:
        return {}
    units_by_section = paper_units(session, rec.paper_id)
    chosen = rec.chosen_units or {}
    answered = answered_unit_keys(session, rec.id, units_by_section)
    out: dict[int, list[dict]] = {}
    for sec in sections:
        units = units_by_section.get(sec.id, [])
        picked = chosen.get(str(sec.id)) or chosen.get(sec.id) or []
        out[sec.id] = selected_units(sec, units, picked, answered.get(sec.id))
    return out


def effective_question_ids(session, rec) -> set[int]:
    """本次模考计入成绩的题目 id 集合（只含生效候选单元里的题）。"""
    ids: set[int] = set()
    for units in exam_units(session, rec).values():
        for u in units:
            ids.update(u["question_ids"])
    return ids
