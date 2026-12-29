"""重建高项「综合知识」真题卷：多源合并 → 指纹聚类 → 择优 → 重建卷。

背景（2026-12-17）：
  高项综合知识是 75 题 × 1 分的整卷。库里的题来自 4 个互相独立的源，
  每一源都有**各自的噪声**，而且**题号体系互不相同**：

    ┌ 源             题号可信？   典型问题
    │ ruankao        ✗ 半可信     questionNo 是它自己库里的顺序，**不是原卷题号**
    │  (itpm.json)               2019 上半年它把「生命周期」题编成 6，原卷是 3；
    │                            65 道题的题干被存成 base64 乱码（不可读）
    │ ocr            ✓ 原卷号     扫描件 OCR：合题没拆、答案变体、选项折行
    │  (xmb_itpm)                案例段混进客观段 → 题号被覆盖
    │ cnitpm         ✓ 原卷号     信管网 DOCX 回忆版，题干带「67、」这种印刷题号
    │  (*.docx)
    │ awesome        ✓ 原卷号     md 真题；一份 md 里混两个批次（头部会声明批次）
    │  (真题/*.md)
    │
    └ extra          = 上面 4 源的解析产物汇总（随 git 走）
      (itpm_extra.json)

  **题号不可跨源对齐**（实测 2019 上半年：ruankao no=6 与 cnitpm no=3 是同一道题）
  → 所以不能用「卷 + 题号」建槽位，必须用**题干指纹聚类**来认「同一道题」。

本脚本（幂等，带 --dry）重建全部「综合知识」真题卷：
  1. **收集候选**：4 个源的所有「四选项齐全 + 有答案」的题，按卷归拢。
  2. **指纹聚类**：题干指纹相同 → 同一道；指纹不同但相似度 ≥0.90 且**选项一一
     对应** → 也是同一道（OCR 常把题干里的字读错几个，指纹对不上但选项能对上）。
  3. **簇内择优**：题干取**最干净**的那份（ruankao/cnitpm 干净，OCR 噪声多）；
     答案优先用**有解析佐证**的；解析取最全的。
  4. **答案冲突**：簇内两个来源对同一道题给的答案不一致 → 打
     `raw.answer_disputed=True`（前端显示「答案存在版本争议」标签）。
  5. **题号**：簇内取「原卷题号」的众数（cnitpm/ocr/awesome 的号可信；
     只有 ruankao 时才用它的号）。最后按题号排序。
  6. **重建卷**：题号重排 1..N（题号只表示卷内顺序），题数 > 75 的截断；
     题数不足 75 的保留（列表页照旧标「源卷收录不全」——如实告知，不编题）。
  7. **换代即清模考记录**：题目换代 → 这张卷上的历史模考记录整条删除。

用法（backend 目录）：.venv/bin/python -I scripts/rebuild_gaoxiang_objective_papers.py [--dry]
"""

from __future__ import annotations

import argparse
import difflib
import itertools
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
# 别名：本地已有一个 `clean_stem`（洗页眉噪声），这里的是「去老师点评」的口径
from app.core.gaoxiang_mineru import MINERU_TERM2PAPER, parse_mineru_md  # noqa: E402
from app.core.gaoxiang_multiblank import _skeleton, parse_blanks  # noqa: E402
from app.core.itpm_clean import clean_analysis as _clean_ana  # noqa: E402
from app.core.itpm_clean import clean_stem as _clean_teacher  # noqa: E402
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_questions,
    purge_exam_records_for_paper,
)
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    FavoriteQuestion,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    ReviewCard,
    ReviewLog,
    Subject,
    WrongItem,
    question_knowledge_point,
)

TRACK = "gaoxiang"
MODULE_CODE = "gx_real"
BLOCK = "综合知识"
FULL = 75                      # 综合知识整卷题数 = 满分
BLOCK_TOTAL = 75.0
DURATION = 150
BLOCK_INSTR = "单项选择题，每题 1 分。从 A/B/C/D 中选择最恰当的一项。"

_FIXTURES = Path(__file__).resolve().parent / "fixtures"

PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")
# 题干里的印刷题号前缀（cnitpm 源：「67、某炼油厂…」）
LEAD_NO = re.compile(r"^\s*[(（]?\s*(\d{1,3})\s*[)）]?\s*[.、,，:：]")
# 脏题干（上游把题干存成了 base64）
GARBLED = re.compile(r"^[A-Za-z0-9+/=]{20,}$")
# OCR 页面噪声
NOISE_PAT = re.compile(
    r"(软考达人|ruankaodaren|ruankaokao|PC版題库|PC版题库|手机端题库|微信扫一扫|CSDN|"
    r"获取免费资料|加\s*Q[:：]|ruankaodaren\.com|kaod|aren\.com)"
)
# 解析里的「答案B」之类，用来判断答案有没有佐证
ANSWER_HINT = re.compile(r"(?:答案|选择|故选|应选)\s*([A-D])")

# 题号可信度：源名 → 权重（越大越可信）。ruankao 的号不是原卷号 → 最低。
#
# **supplement** 是人工核对过的补缺题（题号就是原卷题号）→ 权重最高。
NO_WEIGHT = {
    "ruankao": 0, "extra": 3, "cnitpm": 3, "ocr": 3, "awesome": 3,
    "mineru": 1, "supplement": 4,
}


def fingerprint(text: str) -> str:
    """题干归一化指纹：去空白/标点/空位括号 → 小写。

    **保留题干的「骨架字符」** —— 之前把空括号整个删掉，导致模板化题干
    「（ ）不是 V 模型的特点。」和「（ ）不属于识别干系人的输入。」都塌成
    「是不正确的」这种极短的串 → 指纹相同 → 不同源的不同题被判成同一道
    → 同卷里出现重复题。
    现在把空括号换成固定的占位符「◻」，题干骨架完整保留。
    """
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    # 空括号 / 带题号的括号 → 统一占位符（保留它在题干里的位置）
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    t = PUNCT.sub("", t)
    return t.lower()


def clean_stem(text: str) -> str:
    """洗题干：去掉页眉页脚噪声、压空白。"""
    t = text or ""
    t = re.sub(r"\r\n?", "\n", t)
    lines = [l.rstrip() for l in t.split("\n")]
    kept = [l for l in lines if not NOISE_PAT.search(l)]
    t = "\n".join(kept) if kept else t
    return re.sub(r"[ \t]{2,}", " ", t).strip()


def _norm_lead(stem: str) -> str:
    """去掉题干开头的印刷题号（「67、…」→「…」）。"""
    t = stem.lstrip()
    m = LEAD_NO.match(t)
    if not m:
        return t
    rest = t[m.end():].strip()
    # 只在去掉后仍有实质内容时才剥
    return rest if len(rest) >= 8 else t


# OCR 常见形近字（大小写/数字互换）—— 用来判「两段文字只差一个被 OCR 读错的字」
_OCR_CONFUSION = {
    "0OoDQq", "1lI|", "2Zz", "5Ss", "6b", "8B", "9g", "RP",
    "CG", "UV", "nfh", "mn", "cC", "oO0", "lI1", "tT", "fF",
    "wW", "vV", "xX", "yY", "pP", "kK", "hH", "bB", "mM", "nN",
    "rR", "qQ", "gG", "jJ",
}


def _is_confusion(a: str, b: str) -> bool:
    """两个字符是不是常见的 OCR 形近字。"""
    if a == b:
        return True
    return any(a in grp and b in grp for grp in _OCR_CONFUSION)


def _positional_score(ta: str, tb: str) -> float:
    """逐位比对：每个位置「相同或形近」就算命中。

    只在**所有不同的位置都能用形近字解释**时才给分（否则「10 天」vs「10 周」
    这种只是长度相同的不同答案会被误判成同一项）。

    **允许「重排」**：OCR 把「R/O矩阵」读成「P/0矩阵」时，两边都含一个形近字，
    位置对不上但字符集合几乎一致 → 用「最长公共块」+「字符覆盖」再兜一层。
    """
    if not ta or not tb or abs(len(ta) - len(tb)) > 1:
        return 0.0
    n = min(len(ta), len(tb))
    hits = 0
    diffs = 0
    for i in range(n):
        if ta[i] == tb[i]:
            hits += 1
        elif _is_confusion(ta[i], tb[i]):
            hits += 1
            diffs += 1
        else:
            return 0.0     # 有解释不了的差异 → 不是同一项
    if diffs == 0:
        return 0.0     # 完全一样，走上面那条规则
    return hits / n


def _confusion_score(ta: str, tb: str) -> float:
    """「字符集合几乎一样」的宽松匹配：处理 OCR 读错后**位置也变了**的情况。

    例：「R/O矩阵」vs「P/0矩阵」—— 位置对不上（R↔P、O↔0），但两边各有一个
    形近字、其余字符全同 → 用「逐位形近 + 长度相近」找出对齐。
    """
    if not ta or not tb or abs(len(ta) - len(tb)) > 2:
        return 0.0
    # 每个位置要么相同、要么形近；允许**一处**完全不同的字符（OCR 彻底读错）
    n = min(len(ta), len(tb))
    best = 0
    for shift in (0, 1, -1):
        hits = 0
        exact = 0
        bad = 0
        for i in range(n):
            x = ta[i]
            y = tb[i + shift] if 0 <= i + shift < len(tb) else ""
            if not y:
                continue
            if x == y:
                hits += 1
                exact += 1
            elif _is_confusion(x, y):
                hits += 1
            else:
                bad += 1
        if bad > 1:
            continue
        if hits:
            sc = hits / n
            if sc > best:
                best = sc
    return best * 0.95 if best else 0.0


def _pair_score(ta: str, tb: str) -> float:
    """两个选项文本像不像（0~1）。"""
    if not ta or not tb:
        return 0.0
    r = difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio()
    ca, cb = set(ta), set(tb)
    if ca and cb and len(ca & cb) / len(ca) >= 0.85:
        r = max(r, 0.92)
    # **短选项被 OCR 改了一个字**（「开放化」vs「开放性」）：
    # 字符覆盖不够（0.67），但两个串**长度相近**且**前半段相同** → 也是同一选项。
    if abs(len(ta) - len(tb)) <= 2 and ta[:max(1, len(ta) - 2)] == tb[:max(1, len(tb) - 2)]:
        r = max(r, 0.9)
    # **选项被 OCR 截短**（「调整项目基准或资源配置提升项目价值」→「调整项目」）：
    # 短选项的字符是长选项的**前缀** → 也是同一个选项。
    if tb.startswith(ta) or ta.startswith(tb):
        r = max(r, 0.9)
    # **选项被 OCR 截掉了前缀/中间的修饰语**：
    #   长：「为方便…网络管理员将详细标注设备型号…关键信息的网络拓扑图共享至学校内部技术交流群」
    #   短：「将网络拓扑图共享至学校内部技术交流群」
    # 这时 difflib 的 ratio 只有 0.47（长选项多出几十个字），字符集覆盖
    # 相对**长**的一侧也只有 0.35 → 上面两条规则都不触发。
    # 但**短选项是长选项的一段连续子串**（最长公共块覆盖短选项 ≥85%），
    # 且这条判据对长短方向对称（取 min/max）→ 两个源谁先谁后都能配上。
    sm, lg = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    blk = difflib.SequenceMatcher(None, sm, lg, autojunk=False) \
        .find_longest_match(0, len(sm), 0, len(lg)).size
    if len(sm) >= 8 and blk / len(sm) >= 0.85:
        r = max(r, 0.92)
    # **选项被 OCR 读错了一两个字**（「RERT 图」vs「PERT 图」、「R/O矩阵」vs「P/0矩阵」）
    r = max(r, _positional_score(ta, tb), _confusion_score(ta, tb))
    return r


def _opt_map(
    opts_a: dict[str, str],
    opts_b: dict[str, str],
    floor: float = 0.75,
) -> dict[str, str] | None:
    """把 opts_a 的选项字母映射到 opts_b 的字母；两组不是同一组选项则返回 None。

    判据（与 `fix_gaoxiang_real_orphans.py` 同一套）：
      * difflib 相似度；
      * **字符包含**：同一个选项被截短（md 解析时截掉了修饰语）→ 短选项的字符
        有 ≥85% 落在某个长选项里。

    **用全局最优配对，不是贪心** —— 贪心会抢走别人的完美匹配：
    实测 2021 下半年「信息化系统规划中，制定项目计划通常用到( )」这题，
    ruankao 源把选项 OCR 读成「RERT 图 / R/O矩阵 / R/D矩阵 / Pareto图」，
    另一源读成「PERT 图 / P/0 矩阵 / R/D矩阵 / Pareto图」：
      * 贪心：B（R/O矩阵）先抢走 C（R/D矩阵，1.0）→ 轮到 C 时只剩 B（P/0矩阵，
        相似度只有 0.6）→ 映射失败 → 两道题被当成两道 → **同一卷里出现重复题**；
      * 全局最优：B→B、C→C、A→A、D→D → 一一对应 → 判为同一道题。
    """
    if not opts_a or not opts_b or len(opts_a) != len(opts_b):
        return None
    fa = {k: fingerprint(v) for k, v in opts_a.items()}
    fb = {k: fingerprint(v) for k, v in opts_b.items()}
    keys_a = sorted(fa)
    keys_b = sorted(fb)
    scores = {
        (ka, kb): _pair_score(fa[ka], fb[kb])
        for ka in keys_a
        for kb in keys_b
    }
    # 完全一致（同一份选项，只是字母顺序可能不同）→ 直接按字母一一对应
    if all(scores[(ka, kb)] >= 0.99 for ka, kb in zip(keys_a, keys_b)):
        return {ka: kb for ka, kb in zip(keys_a, keys_b)}
    ranked = []
    for perm in itertools.permutations(keys_b):
        total = sum(scores[(ka, kb)] for ka, kb in zip(keys_a, perm))
        ranked.append((total, perm))
    ranked.sort(key=lambda x: -x[0])
    total, perm = ranked[0]
    # **整体够像就行**（不要求每一项都过线）—— 同一道题在不同来源里，
    # 有一两个选项被 OCR 读短/读错是常态（实测「适用于用户需求不明确或动态变化的
    # 情形」vs「适用于需求不明确的项目」相似度只有 0.62）。
    # 判据改成：**平均相似度**过线，且最优配对明显优于其它配对。
    avg = total / len(keys_a)
    if avg < floor:
        return None
    # 有单项严重不像（差得离谱）→ 不是同一组选项
    if any(scores[(ka, kb)] < 0.25 for ka, kb in zip(keys_a, perm)):
        return None
    # 次优分配与最优差得不多 → 分不出「谁对应谁」→ 判不准
    if len(ranked) > 1 and abs(ranked[1][0] - total) < 0.05:
        return None
    return {ka: kb for ka, kb in zip(keys_a, perm)}


def _same_question(a: dict, b: dict) -> tuple[bool, bool]:
    """两道题是不是同一道？返回 (是同一道, 答案是否一致)。

    题干指纹相同 → 同一道；指纹不同但相似度 ≥0.90 且**选项一一对应** → 同一道
    （OCR 把题干里的字读错几个是常事，指纹对不上但选项能对上）。

    **只有「选项文本完全对应」才能判同一道** —— 题干短且模板化时，光靠指纹会
    误判（实测「关于XX的描述，不正确的是（）」这类题，题干只有 12 个字但
    **选项完全不同** → 是两道不同的题）。

    **合题兄弟（同一道大题的两个空）不算同一道** —— 见 `_is_sibling`。
    """
    if _is_sibling(a, b) or _is_sibling_blankcount(a, b):
        return False, False
    fa, fb = fingerprint(a["stem"]), fingerprint(b["stem"])
    if not fa or not fb:
        return False, False
    if fa == fb:
        m = _opt_map(a["options"], b["options"])
        if m is None:
            # 题干一样但选项不是一组 → 不是同一道（题干模板化）
            return False, False
        return True, m.get(a["answer"] or "") == (b["answer"] or "")
    if abs(len(fa) - len(fb)) > 80:
        return False, False
    if difflib.SequenceMatcher(None, fa, fb, autojunk=False).ratio() < 0.90:
        return False, False
    m = _opt_map(a["options"], b["options"])
    if m is None:
        return False, False
    return True, m.get(a["answer"] or "") == (b["answer"] or "")


# ---------------------------------------------------------------- 合题兄弟
#
# 一道原题含多个空时，上游会拆成多条 Question，每条只考一个空。
# 这两条的**题干骨架完全一样**（只是「本题的空」留白 vs 兄弟空标题号），
# 而**选项组常常能错位映射**（`15/20/25/30` ↔ `20/25/30/35` 被映射成
# A→D、B→A、C→B、D→C）→ `_same_question` 判成同一道 → **另一道直接丢了**。
#
# 判据：题干骨架相同 + **答案文本不同** → 是同一道大题的两个空，不是同一道题。
# （答案文本相同 → 是同一道题在不同源里的副本，该合并。）
_SIBLING_SKELETONS: dict[tuple[str, str], list[dict]] = {}


def _sibling_key(item: dict) -> tuple[str, str] | None:
    """共享题干的多空题的分组键；不是多空题返回 None。"""
    stem = item.get("stem") or ""
    text, blanks = parse_blanks(stem)
    if len(blanks) < 2:
        return None
    return (item.get("vol") or "", _skeleton(text, blanks))


# **单空版的合题兄弟**：上游把「一道大题的两个空」拆成两条 Question 时，
# 两条的题干里**各只留一个空**（另一个空的答案已经写死在题干里），于是
# `parse_blanks` 只数得出 1 个空 → 上面的 `_sibling_key` 返回 None →
# 两条被判成「同一道题」→ **另一条直接丢了**。
#
# 实测（2017 上半年 13~14 题）：
#   #13「…评估和改进一个过程是提高（ ）的一种手段。」              答案 A（产品质量）
#   #14「…评估和改进一个过程是提高产品质量的一种手段，并据此成为提高（ ）的一种方法。」答案 B（使用质量）
# 两条的**题干骨架相似度 ≥0.90**（一个把第二空的答案写死成「提高产品质量」，
# 另一个把第一空留白）→ 用「骨架相似 + 答案文本不同」判成兄弟题。
#
# 阈值 0.90 与 `_same_question` 的指纹阈值一致；这里再加一道保险：
# **两条必须落在同一卷**（`vol` 相同），且**选项组能一一对应**（是同一道大题）。
_SIB_SIM = 0.90


def _answer_written_in_stem(a: dict, b: dict) -> bool:
    """一方（非空）的**答案文字**被写死在另一方的题干里。

    这是「同一道大题的两个空」的**硬特征**：上游的单空版存法就是把兄弟空的
    答案直接写进题干（「…提高**产品质量**的一种手段，并据此成为提高（ ）…」）。

    缺了这一条，`_is_sibling` 会把**跨源的同一道题**判成兄弟题 →
    两份副本都留在卷里 → 学生看到「题面一字不差、答案不同」的两道题。
    实测误判 8 组：干系人管理的输入 / 软件测试 / 变更初审 / 企业战略 /
    信息系统规划的工具 / 系统规划 / 规划沟通 / 控制范围。
    """
    va = _norm_opt(_answer_text(a))
    vb = _norm_opt(_answer_text(b))
    if not va or not vb:
        return False
    sa = re.sub(r"\s+", "", a.get("stem") or "")
    sb = re.sub(r"\s+", "", b.get("stem") or "")
    return va in sb or vb in sa


def _is_sibling(a: dict, b: dict) -> bool:
    """两道是不是「同一道大题的两个空」。"""
    ka = _sibling_key(a)
    kb = _sibling_key(b)
    if ka and kb:
        if ka != kb:
            return False
        if not a.get("answer") or not b.get("answer"):
            return False
        va = _answer_text(a)
        vb = _answer_text(b)
        if not va or not vb:
            return False
        # 答案文本不同 → 答的是不同的空 → 是兄弟题
        return _norm_opt(va) != _norm_opt(vb)
    # ---- 单空版：骨架相似 + 答案不同 + **答案被写死在对方题干里** ----
    if (a.get("vol") or "") != (b.get("vol") or ""):
        return False
    ta, ba = parse_blanks(a.get("stem") or "")
    tb, bb = parse_blanks(b.get("stem") or "")
    if len(ba) != 1 or len(bb) != 1:
        return False
    if not a.get("answer") or not b.get("answer"):
        return False
    va = _answer_text(a)
    vb = _answer_text(b)
    if not va or not vb or _norm_opt(va) == _norm_opt(vb):
        return False
    sa = _skeleton(ta, ba)
    sb = _skeleton(tb, bb)
    if not sa or not sb:
        return False
    if difflib.SequenceMatcher(None, sa, sb, autojunk=False).ratio() < _SIB_SIM:
        return False
    # 必须是同一道大题 → 选项组能一一对应
    if _opt_map(a.get("options") or {}, b.get("options") or {}) is None:
        return False
    # **最后一道保险**：一方答案的**文字**必须出现在另一方的题干里 ——
    # 否则这是「同一道题的两个来源副本」（上游答案不同），不是「两个空」。
    return _answer_written_in_stem(a, b)


def _is_sibling_blankcount(a: dict, b: dict) -> bool:
    """「单空版」与「双空版」的两条 —— 同一道大题的两个空。

    上游有两种存法：
      * **单空版**：只留本题要答的那个空，另一个空的答案被写死在题干里
        （2017 上半年 #14「…提高**产品质量**的一种手段，并据此成为提高（ ）的一种方法。」）；
      * **双空版**：两个空都在（2017 上半年 #13「…提高（ ）的一种手段，并据此称为提高（ ）的一种方法。」）。

    两者**答案不同**（A=产品质量 / B=使用质量）→ 说明答的是不同的空 → 是兄弟题。
    若不判成兄弟题，两条会被合并成一道 → **另一个空直接丢了**（2017 上半年缺号 14）。

    判据：同一卷 + 答案文本不同 + 空位数不同 + 选项组一一对应。
    """
    if (a.get("vol") or "") != (b.get("vol") or ""):
        return False
    if not a.get("answer") or not b.get("answer"):
        return False
    va = _answer_text(a)
    vb = _answer_text(b)
    if not va or not vb or _norm_opt(va) == _norm_opt(vb):
        return False
    _ta, ba = parse_blanks(a.get("stem") or "")
    _tb, bb = parse_blanks(b.get("stem") or "")
    if len(ba) == len(bb):
        # 空数相同 → 要么是同一道题的副本（该合并），要么是「双空版 vs 双空版」
        # 且**空位角色互换**（同一道大题的两个空，如 2021 上半年 46/47：
        #   #46「（ ）万元，B应投入（不作答）万元。」  #47「（不作答）万元，B应投入（ ）万元。」
        # → 角色互换才是兄弟；角色相同才是副本）。
        return _blank_roles_swapped(ba, bb)
    if len(ba) < 1 or len(bb) < 1:
        return False
    # 选项组要能一一对应（是同一道大题）
    return _opt_map(a.get("options") or {}, b.get("options") or {}) is not None


def _blank_roles_swapped(ba: list, bb: list) -> bool:
    """两条的空位**角色互换**（empty↔noask 逐位对调）→ 是同一道大题的两个空。

    上游的「双空版」把一道大题的两个空各存一条：本题要答的那个空留成
    「（ ）」，兄弟空标成「（不作答）」 → 两条的**空序列正好互为倒序**
    （empty,noask）↔（noask,empty）。

    反过来，两条的空序列**完全相同** → 是同一道题在不同源的副本 → 该合并。
    （实测：干系人管理的输入 / 软件测试 / 变更初审 / 企业战略这几组「同题两答案」
    都是空序列相同 → 副本，不是兄弟。）
    """
    if len(ba) != len(bb) or not ba:
        return False
    kinds_a = [b.kind for b in ba]
    kinds_b = [b.kind for b in bb]
    if kinds_a == kinds_b:
        return False
    if sorted(kinds_a) != sorted(kinds_b):
        return False
    # 逐位必须是「一空 empty ↔ 一空 noask」的对调
    for ka, kb in zip(kinds_a, kinds_b):
        if ka == kb:
            return False
        if {ka, kb} != {"empty", "noask"}:
            return False
    return True


def _norm_opt(text: str) -> str:
    """选项文本归一化（NFKC + 去空白 + 去首尾杂字符）。

    **NFKC 归一**是关键：同一道题在不同源里 OCR 常把全角/半角搞混
    （「过程／组织矩阵」vs「过程/组织矩阵」、「ARP 协议」vs「ARP协议」、
    「联机事务处理OLTP」vs「联机实务处理 OLTP」）—— 不归一就会把
    「同一道题的两份副本」误判成「两个不同的空」→ 不合并 → 同一卷里出现重复题。
    """
    t = unicodedata.normalize("NFKC", text or "")
    t = re.sub(r"[\s　]+", "", t)
    return t.strip("。．.、,，;；:：")


def _answer_text(item: dict) -> str:
    """本题答案对应的选项文本（**已归一化**）。

    归一化很关键：同一道题在不同源里 OCR 会把「过程／组织矩阵」写成
    「过程/组织矩阵」、「ARP 协议」写成「ARP协议」→ 不归一就会把
    「同一道题的两份副本」误判成「两个不同的空」→ 不合并 → 重复题。
    """
    opts = item.get("options") or {}
    ans = (item.get("answer") or "").strip().upper()
    return _norm_opt(opts.get(ans) or "")



def _quality(item: dict) -> tuple:
    """择优打分（越大越好）：题干干净 > 解析有佐证 > 题干/解析完整。

    注意**不能把「源可信度」放第一位** —— extra（cnitpm/ocr/awesome 的解析产物）
    的题干也可能来自 OCR（脏），而 ruankao 的题干干净。真正的取舍是：
      1. 题干里有没有明显的页面噪声（`NOISE_PAT`）；
      2. **解析是否完整**（ruankao 的解析基本都带完整知识点讲解；extra 里
         cnitpm 的解析被截成一行、ocr 的解析是原文扫描，两者常常是空的）；
      3. 题干/解析的长度（太短的多半被 OCR 截断）。
    「原卷题号可信度」只影响 `_pick_number`（题号），不影响题干/答案的取舍。
    """
    stem = item.get("stem") or ""
    noise = -5 * len(NOISE_PAT.findall(stem))
    ana = item.get("analysis") or ""
    has_ans = 1 if item.get("answer") in ("A", "B", "C", "D") else 0
    # 解析里出现「答案X / 选择X」→ 这个答案有自证，可信度高
    ans_hint = 1 if ANSWER_HINT.search(ana) else 0
    ana_len = min(len(ana), 300)
    stem_len = min(len(stem), 400)
    # 同一档时优先 extra（它的导出顺序是 cnitpm → emacle → ocr → awesome，
    # 指纹去重时**先到先得** → 同一题里留下的是最靠前、最干净的源）
    src_pref = 1 if item.get("src") == "extra" else 0
    return (noise, ana_len, ans_hint, has_ans, stem_len, src_pref)


# ---------------------------------------------------------------- 源装载

# 选项文本首尾的 OCR 垃圾字符（扫描件把标点读到了下一段里）。
#
# 例：2016 上半年第 3 题的选项 B「需求分析、」、C「』详细设计」——
# 原文其实是「（3）A. 概要设计 B. 需求分析、C. 详细设计 D. 架构设计」，
# OCR 把「需求分析、C.」连成了一段 → 选项里带上了别的选项的标点。
# 不清掉，学生看到的选项就是「需求分析、」「』详细设计」。
_OPT_JUNK = re.compile(r"^[\s　、，,；;：:』「『]+|[\s　、，,；;：:』」『]+$")
# 纯数字型选项的尾点（「3.」「90%.」）—— 是 OCR 把选项分隔符读进了文本
_NUMERIC_OPT = re.compile(r"^[\d\s.,%+-]+$")
# 落单的括号（选项文本里出现未配对的左括号 → 是 OCR 残片）
_UNBALANCED_OPEN = re.compile(r"[（(〈【《]\s*$")
_UNBALANCED_CLOSE = re.compile(r"^\s*[）)〉】》]")


def _clean_opt_text(text: str) -> str:
    """清选项文本首尾的 OCR 垃圾（标点残留、落单括号）。

    **只清首尾** —— 选项中间的标点是内容的一部分（「A=35,B=15」这种）。

    引号**不动** —— 成对的引号是内容（「“正式发布”变迁为…”），不成对的
    往往是中英文引号混用（「“Checkin"…」），剥掉反而会把内容改坏。
    """
    t = (text or "").strip()
    t = _OPT_JUNK.sub("", t)
    # 落单括号：开括号在末尾（没有配对的右括号）→ 去掉
    if _UNBALANCED_OPEN.search(t):
        t = _UNBALANCED_OPEN.sub("", t)
    # 落单括号：闭括号在开头（没有配对的左括号）→ 去掉
    if _UNBALANCED_CLOSE.search(t):
        t = _UNBALANCED_CLOSE.sub("", t)
    t = _OPT_JUNK.sub("", t)
    t = t.strip()
    # 纯数字选项的尾点
    if _NUMERIC_OPT.match(t) and t.endswith("."):
        t = t[:-1].strip()
    return t


def _norm_opts(opts: dict) -> dict[str, str]:
    return {k: _clean_opt_text(v) for k, v in (opts or {}).items()}


def _mk(no: int, stem: str, opts: dict, answer: str, analysis: str, src: str,
        vol: str = "") -> dict | None:
    if len(opts) != 4 or answer not in ("A", "B", "C", "D"):
        return None
    # **清老师点评残渣**（老师扫描件 OCR 的题干里混进了【江山老师点评】和
    # 解析正文）—— 详见 `app/core/itpm_clean.py`。
    stem = _clean_teacher(clean_stem(stem))
    analysis = _clean_ana(analysis)
    if not stem or GARBLED.match(stem.strip()):
        return None
    return {
        "no": int(no),
        "stem": stem,
        "options": opts,
        "answer": answer,
        "analysis": (analysis or "").strip(),
        "src": src,
        # 所在卷（期次）—— 合题兄弟判定要按卷分组
        "vol": vol,
    }


def _load_itpm() -> dict[str, list[dict]]:
    """scripts/fixtures/itpm.json → {期次: [题]}（只取 real）。"""
    f = _FIXTURES / "itpm.json"
    if not f.exists():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    out: dict[str, list[dict]] = defaultdict(list)
    for q in data.get("choices") or []:
        if q.get("sourceType") != "real" or q.get("questionNo") is None:
            continue
        item = _mk(
            q["questionNo"], q.get("stem") or "", _norm_opts(q.get("options") or {}),
            q.get("answer") or "", q.get("analysis") or "", "ruankao",
            vol=q["term"],
        )
        if item:
            out[q["term"]].append(item)
    return out


def _load_verdicts() -> dict[str, dict]:
    """scripts/fixtures/gaoxiang_answer_verdicts.json → {"期次|题号": {...}}。

    **答案裁决表**（遗留 C 的终局裁决）：信管网 / 开源题库 / extra fixture
    三方交叉 + 教材推理产出。裁决**优先于任何来源的答案** ——
    重建时会把上游的错值改回裁决值，并清掉 `answer_disputed` 标记。

    文件不存在就跳过（不报错）。
    """
    f = _FIXTURES / "gaoxiang_answer_verdicts.json"
    if not f.exists():
        return {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data.get("verdicts") or {}


VERDICTS: dict[str, dict] = {}


def _load_mineru() -> dict[str, list[dict]]:
    """data/raw/mineru/*/full.md → {期次: [题]}。

    MinerU 是**本地可选源**（`data/raw/` 已 gitignore）——目录不存在就静默跳过。
    **默认不启用**（要显式设 `GAOXIANG_MINERU=1`）：它的题号不是卷面原卷号
    （2017a 整段偏移），全量灌进聚类会把整卷题号冲掉；所以它只作为
    **人工核对题目**的底稿，恢复缺号走 `_load_supplements()`（带出处、可审计）。

    启用方式：`GAOXIANG_MINERU=1 .venv/bin/python -I scripts/rebuild_gaoxiang_objective_papers.py`
    """
    if os.environ.get("GAOXIANG_MINERU") != "1":
        return {}
    root = Path(__file__).resolve().parents[2] / "data" / "raw" / "mineru"
    if not root.exists():
        return {}
    out: dict[str, list[dict]] = defaultdict(list)
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        term = MINERU_TERM2PAPER.get(d.name)
        if not term:
            continue
        md = d / "full.md"
        if not md.exists():
            continue
        try:
            text = md.read_text(encoding="utf-8")
        except OSError:
            continue
        for q in parse_mineru_md(text):
            item = _mk(
                q["no"], q.get("stem") or "", _norm_opts(q.get("options") or {}),
                q.get("answer") or "", q.get("analysis") or "", "mineru",
                vol=term,
            )
            if item:
                out[term].append(item)
    return out


def _load_supplements() -> dict[str, list[dict]]:
    """scripts/fixtures/gaoxiang_supplements.json → {期次: [题]}。

    **人工核对的补缺题**：题号来自原卷（人工核对过），每题都带 `source`
    出处（哪个文件哪一行）。缺号题不能靠自动聚类补 —— 自动聚类拿到的是
    「某个源的题号」，不是原卷题号。

    题号权重最高（`NO_WEIGHT["supplement"] = 4`）：它已经是原卷题号，
    比任何自动源的号都可信。
    """
    f = _FIXTURES / "gaoxiang_supplements.json"
    if not f.exists():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    items_by_term = data.get("supplements") or data
    out: dict[str, list[dict]] = defaultdict(list)
    for term, items in items_by_term.items():
        if not isinstance(items, list):
            continue
        for q in items:
            if q.get("no") is None:
                continue
            item = _mk(
                q["no"], q.get("stem") or "", _norm_opts(q.get("options") or {}),
                q.get("answer") or "", q.get("analysis") or "", "supplement",
                vol=term,
            )
            if item:
                item["source_note"] = q.get("source")
                out[term].append(item)
    return out


def _load_extra() -> dict[str, list[dict]]:
    """scripts/fixtures/itpm_extra.json → {期次: [题]}。

    extra 是 cnitpm/ocr/awesome/emacle 四个源的解析产物汇总，**每个源分开算**：
    extra 里同期的题可能来自不同源，不能只标一个 src。
    """
    f = _FIXTURES / "itpm_extra.json"
    if not f.exists():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    out: dict[str, list[dict]] = defaultdict(list)
    for term, items in data.items():
        for q in items:
            if q.get("no") is None:
                continue
            item = _mk(
                q["no"], q.get("stem") or "", _norm_opts(q.get("options") or {}),
                q.get("answer") or "", q.get("analysis") or "", "extra",
                vol=term,
            )
            if item:
                out[term].append(item)
    return out


# 期次 → 卷名（卷名 = 期次 + " 综合知识"）
TERM2PAPER = {
    "2016年上半年", "2016年下半年", "2017年上半年", "2017年下半年",
    "2018年上半年", "2018年下半年", "2019年上半年", "2019年下半年",
    "2020年下半年", "2021年上半年", "2021年下半年", "2022年上半年",
    "2022年下半年", "2023年上半年",
    "2023年下半年 第1批次", "2023年下半年 第2批次",
    "2023年下半年 第3批次", "2023年下半年 第4批次",
    "2024年上半年 第1批次", "2024年上半年 第2批次",
    "2025年上半年 第1批次", "2025年上半年 第2批次",
    "2026年上半年 第一批次", "2026年上半年 第二批次",
}
# extra 的老期次名 → 批次（extra 的 2024/2025 目录名没有批次号，按 awesome md
# 头部声明的批次归属：2024 上半年 = 第 1 批次，2025 上半年 = 第 2 批次）
EXTRA_TERM2PAPER = {t: t for t in TERM2PAPER}
EXTRA_TERM2PAPER.update({
    "2024年上半年": "2024年上半年 第1批次",
    "2025年上半年": "2025年上半年 第2批次",
})


def _mapped_answer(base: dict, other: dict) -> str:
    """把 other 的答案字母映射到 base 的选项语义，返回 base 坐标系下的答案。

    不同源的**选项顺序可能不同**（同一道题，一份 A=业务/B=软件，另一份 A=硬件/
    B=软件/C=网络/D=业务）→ 直接比字母会误报「答案冲突」。
    这里用 `_opt_map` 把 other 的选项映射到 base，再取映射后的答案。
    """
    if other.get("answer") not in ("A", "B", "C", "D"):
        return ""
    if other.get("answer") == base.get("answer"):
        return base.get("answer") or ""
    m = _opt_map(other["options"], base["options"])
    if m:
        return m.get(other["answer"], "") or ""
    return other["answer"] or ""


def _cluster(items: list[dict]) -> list[list[dict]]:
    """把「同一道题」的多个来源聚成一群（并查集）。"""
    n = len(items)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    # 先按指纹分桶，避免 O(n²) 全比。
    # **同指纹不一定是同一道题**：合题（`36~37、`）的两个小问共用一段公共题干，
    # 指纹完全一样但**选项各自不同**（实测 2016a 的 2~3 / 36~37 / 61~62 三组合题，
    # 无条件合并会把 6 道题压成 3 道）→ 必须再过一遍「选项一一对应」。
    by_fp: dict[str, list[int]] = defaultdict(list)
    for i, it in enumerate(items):
        by_fp[fingerprint(it["stem"])].append(i)
    for idxs in by_fp.values():
        for i in idxs[1:]:
            j = idxs[0]
            same, _ = _same_question(items[j], items[i])
            if same:
                parent[find(i)] = find(j)
    # 再处理「近似 + 选项一一对应」
    for i in range(n):
        fi = fingerprint(items[i]["stem"])
        for j in range(i + 1, n):
            if find(i) == find(j):
                continue
            fj = fingerprint(items[j]["stem"])
            if fi == fj:
                continue  # 上面按指纹分桶时已按选项判过
            if not fi or not fj or abs(len(fi) - len(fj)) > 80:
                continue
            if difflib.SequenceMatcher(None, fi, fj, autojunk=False).ratio() < 0.90:
                continue
            if _opt_map(items[i]["options"], items[j]["options"]) is None:
                continue
            # **合题兄弟不能合并** —— 这一段本来没判兄弟，导致「一道大题的两个空」
            # 被并成一道（并查集是**传递**的：#13 与「双空版」的指纹像 → 先合并，
            # #14 与「双空版的另一空」再合并 → 两个空挤成一道 → 另一个空直接丢了）。
            # 实测 2017 上半年 13~14 题就是这样丢掉第 14 题的。
            if _is_sibling(items[i], items[j]) or _is_sibling_blankcount(items[i], items[j]):
                continue
            parent[find(i)] = find(j)
    groups: dict[int, list[dict]] = defaultdict(list)
    for i, it in enumerate(items):
        groups[find(i)].append(it)
    return list(groups.values())


def _pick_number(cluster: list[dict]) -> int:
    """簇内题号：取「原卷题号」的众数（ruankao 权重最低）。"""
    weighted: Counter = Counter()
    for it in cluster:
        w = NO_WEIGHT.get(it["src"], 1)
        weighted[it["no"]] += w
    # 众数；平手取小的
    best = max(weighted.items(), key=lambda kv: (kv[1], -kv[0]))
    return best[0]


def build_kept(cands: list[dict]) -> list[dict]:
    """把一个期次的候选题收敛成「卷里该有的题」（聚类 → 定题号 → 补缺 → 截断）。

    单独抽出来是为了让**对拍脚本**能算出「重建后的预期」，
    而不必真的落库（落库会清模考记录、改题号）。
    """
    # ---- 1) 聚类 → 每簇一道题 ----
    # **补缺题不参与聚类**：它们的题号是人工核对过的**原卷题号**（可信度最高），
    # 但题干写法与其它源不同（表格/空位标记不一样）→ 聚不到一起，
    # 硬塞进聚类只会产生「同号两簇」→ 撞号顺延把整卷题号冲掉。
    # 补缺题走下面 1.5 的「按题号直接补」通道。
    pool_c = [i for i in cands if i["src"] != "supplement"]
    clusters = _cluster(pool_c)
    kept: list[dict] = []
    for cl in clusters:
        best = max(cl, key=_quality)
        item = dict(best)
        item["no"] = _pick_number(cl)
        # 簇内答案是否一致 —— **必须按选项语义比**，不能直接比字母：
        # 不同源的**选项顺序不同**是常态（实测 2024 上半年第 1 批次：
        # ruankao 的 A=硬件/B=软件/C=网络/D=业务 vs extra 的 A=业务/B=软件/
        # C=网络/D=硬件 —— 同一道题、答案都是「业务」，但字母一个是 D 一个是 A）。
        answers = {_mapped_answer(item, it) for it in cl}
        item["disputed"] = len(answers) > 1
        item["srcs"] = sorted({it["src"] for it in cl})
        item["merged"] = len(cl)
        kept.append(item)
    kept.sort(key=lambda i: (i["no"], i["stem"]))
    # 同号的两道题（不同簇撞号）→ 后面的往后挪
    for idx in range(1, len(kept)):
        if kept[idx]["no"] <= kept[idx - 1]["no"]:
            kept[idx]["no"] = kept[idx - 1]["no"] + 1

    # ---- 1.5) 补缺题：题号是**人工核对过的原卷题号**（可信度最高），
    # 但它们**不参与聚类**（题干写法与其它源不同，聚不到一起）→
    # 这里按「题号」直接补进卷；卷内已有同号题 → 视为同一道题，
    # 用补缺题的答案/选项覆盖（补缺题的选项更完整）。
    supp_by_no = {
        int(i["no"]): i for i in cands
        if i["src"] == "supplement" and i.get("no") is not None
    }
    if supp_by_no:
        by_no: dict[int, dict] = {}
        for i in kept:
            by_no.setdefault(int(i["no"]), i)
        for no, s in sorted(supp_by_no.items()):
            if no in by_no:
                # 已有同号题 → 补缺题的内容覆盖上去（但保留原解析）
                tgt = by_no[no]
                tgt["answer"] = s["answer"]
                tgt["options"] = s["options"]
                tgt["stem"] = s["stem"]
                tgt["disputed"] = False
                tgt["srcs"] = sorted(set(tgt["srcs"]) | {"supplement"})
                tgt["supplement"] = True
            else:
                item = dict(s)
                item["disputed"] = False
                item["srcs"] = ["supplement"]
                item["merged"] = 1
                item["supplement"] = True
                kept.append(item)
                by_no[no] = item
        kept.sort(key=lambda i: (i["no"], i["stem"]))
        # 补缺后可能撞号 → 再顺一次
        for idx in range(1, len(kept)):
            if kept[idx]["no"] <= kept[idx - 1]["no"]:
                kept[idx]["no"] = kept[idx - 1]["no"] + 1

    # ---- 2) 截断到 75 ----
    if len(kept) > FULL:
        kept = kept[:FULL]
    return kept


def resolve_verdict(key: str, stem: str, no: int, answer: str):
    """按「题干指纹」优先、「期次|题号」兜底查裁决表，返回 (最终答案, 裁决条目)。"""
    # 裁决表（schema 3）的**生效键是题干指纹**（`fingerprint`），题号只作兜底：
    #   * 题号在重建时是**重新分配**的（`_pick_number` 取簇内众数 + 撞号顺延）
    #     → 上游聚类一变，「期次|题号」就指向另一道题（实测 35 条裁决里 23 条键漂移）；
    #   * 题干指纹稳定（题干文字不变就不变）→ 用它匹配。
    # 裁决优先于任何来源的答案。
    vfp = fingerprint(stem)
    verdict = None
    for v in VERDICTS.values():
        if v.get("fingerprint") and v["fingerprint"] == vfp:
            verdict = v
            break
    if verdict is None:
        verdict = VERDICTS.get(f"{key}|{no}")
    if not verdict:
        return answer, None
    return verdict["answer"], verdict


def main(dry: bool) -> None:
    global VERDICTS
    itpm = _load_itpm()
    extra = _load_extra()
    mineru = _load_mineru()
    supplements = _load_supplements()
    VERDICTS = _load_verdicts()
    if VERDICTS:
        print(f"答案裁决表 {len(VERDICTS)} 条（重建时优先于上游答案）")

    # 卷 → 候选题
    pool: dict[str, list[dict]] = defaultdict(list)
    for term, items in itpm.items():
        if term in TERM2PAPER:
            pool[term].extend(items)
    for term, items in extra.items():
        paper = EXTRA_TERM2PAPER.get(term)
        if paper:
            pool[paper].extend(items)
    # MinerU（本地可选源，目录不存在就没有）
    for term, items in mineru.items():
        if term in TERM2PAPER:
            pool[term].extend(items)
    # 人工核对的补缺题（题号即原卷题号）
    for term, items in supplements.items():
        if term in TERM2PAPER:
            pool[term].extend(items)

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        real_mod = session.scalar(
            select(Module).where(
                Module.subject_id == subject.id, Module.code == MODULE_CODE
            )
        )
        if real_mod is None:
            print("没找到历年真题模块")
            return

        papers = session.scalars(
            select(Paper).where(Paper.subject_id == subject.id)
        ).all()
        target_papers = [
            p for p in papers
            if p.source == "ruankao" and (p.name or "").endswith(BLOCK)
        ]

        for paper in sorted(target_papers, key=lambda p: (p.year, p.name)):
            section = session.scalar(
                select(PaperSection).where(PaperSection.paper_id == paper.id)
            )
            if section is None:
                continue
            key = (paper.name or "").replace(f" {BLOCK}", "").strip()
            cands = pool.get(key, [])
            if not cands:
                # 模拟卷（押题密卷 / 综合知识模拟题）不在本题库的重建范围
                continue

            # ---- 1) 聚类 → 每簇一道题（+ 补缺 + 截断）----
            kept = build_kept(cands)

            # ---- 3) 换代 → 清模考记录 + 清旧题引用 ----
            purge_exam_records_for_paper(session, paper.id)
            old_qids = [
                r[0] for r in session.execute(
                    select(PaperQuestion.question_id).where(
                        PaperQuestion.section_id == section.id
                    )
                ).all()
            ]
            if old_qids:
                purge_exam_records_for_questions(session, old_qids)
                session.execute(delete(AiCache).where(AiCache.question_id.in_(old_qids)))
                session.execute(
                    delete(AnswerRecord).where(
                        AnswerRecord.question_id.in_(old_qids),
                        AnswerRecord.exam_id.is_(None),
                    )
                )
                session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(old_qids)))
            session.flush()

            # ---- 4) 落库（尽量复用旧题行，避免制造重复记录）----
            old_by_fp: dict[str, int] = {}
            old_by_no: dict[int, int] = {}
            if old_qids:
                for qid, stem, no in session.execute(
                    select(Question.id, Question.stem, Question.number).where(
                        Question.id.in_(old_qids)
                    )
                ).all():
                    old_by_fp.setdefault(fingerprint(stem or ""), qid)
                    old_by_no.setdefault(int(no or 0), qid)

            used_old: set[int] = set()
            n_new = 0
            n_reuse = 0
            for sort_i, item in enumerate(kept, start=1):
                stem = _norm_lead(item["stem"])
                fp = fingerprint(stem)
                qid = old_by_fp.get(fp)
                if qid is None:
                    qid = old_by_no.get(item["no"])
                if qid is not None and qid in used_old:
                    qid = None
                options = [
                    {"key": k, "text": item["options"][k]}
                    for k in ("A", "B", "C", "D")
                    if k in item["options"]
                ]
                raw = {
                    "term": key,
                    "source_type": "real",
                    "via": "+".join(item["srcs"]),
                }
                if item.get("disputed"):
                    raw["answer_disputed"] = True
                # ---- 答案裁决表覆盖（指纹优先，期次|题号兜底）----
                answer, verdict = resolve_verdict(key, stem, item["no"], item["answer"])
                if verdict:
                    raw.pop("answer_disputed", None)
                    raw["answer_verdict"] = {
                        "old": item["answer"],
                        "final": answer,
                        "reason": verdict.get("reason"),
                        "source": verdict.get("source"),
                        "date": "2026-12-26",
                    }
                if qid is None:
                    row = Question(
                        module_id=real_mod.id,
                        qtype="single_choice",
                        number=item["no"],
                        stem=stem,
                        options=options,
                        answer=answer,
                        analysis=item.get("analysis") or None,
                        year=paper.year,
                        score=1.0,
                        source_note=f"gx:{key}:{item['no']}",
                        raw=raw,
                    )
                    session.add(row)
                    session.flush()
                    qid = row.id
                    n_new += 1
                else:
                    row = session.get(Question, qid)
                    row.stem = stem
                    row.options = options
                    row.answer = answer
                    row.analysis = item.get("analysis") or None
                    row.score = 1.0
                    row.number = item["no"]
                    row.raw = raw
                    used_old.add(qid)
                    n_reuse += 1
                session.add(
                    PaperQuestion(
                        question_id=qid, section_id=section.id, sort=sort_i, group_id=None
                    )
                )
            session.flush()

            # ---- 5) 没被复用的旧题行 → 删掉（连带引用）----
            leftover = [q for q in old_qids if q not in used_old]
            if leftover:
                purge_exam_records_for_questions(session, leftover)
                session.execute(delete(AiCache).where(AiCache.question_id.in_(leftover)))
                session.execute(
                    delete(AnswerRecord).where(
                        AnswerRecord.question_id.in_(leftover),
                        AnswerRecord.exam_id.is_(None),
                    )
                )
                session.execute(delete(WrongItem).where(WrongItem.question_id.in_(leftover)))
                session.execute(
                    delete(FavoriteQuestion).where(FavoriteQuestion.question_id.in_(leftover))
                )
                card_ids = [
                    r[0] for r in session.execute(
                        select(ReviewCard.id).where(
                            ReviewCard.card_type == "wrong_question",
                            ReviewCard.ref_id.in_(leftover),
                        )
                    ).all()
                ]
                if card_ids:
                    session.execute(delete(ReviewLog).where(ReviewLog.card_id.in_(card_ids)))
                session.execute(
                    delete(ReviewCard).where(
                        ReviewCard.card_type == "wrong_question",
                        ReviewCard.ref_id.in_(leftover),
                    )
                )
                session.execute(
                    delete(question_knowledge_point).where(
                        question_knowledge_point.c.question_id.in_(leftover)
                    )
                )
                session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(leftover)))
                session.execute(delete(Question).where(Question.id.in_(leftover)))
                session.flush()

            # ---- 6) 卷面口径 ----
            paper.total_score = BLOCK_TOTAL
            paper.duration_minutes = DURATION
            if section.instructions != BLOCK_INSTR:
                section.instructions = BLOCK_INSTR
            disputed_n = sum(1 for i in kept if i.get("disputed"))
            print(
                f"  {paper.name:<30} 题 {len(kept):>3}（新建 {n_new} / 复用 {n_reuse}）"
                + (f"，答案争议 {disputed_n}" if disputed_n else "")
            )

        session.flush()
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
