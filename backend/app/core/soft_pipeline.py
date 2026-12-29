"""软考四科（分析师 / 架构师 / 网规师 / 规管师）的**数据重建管线**。

背景（2026-12-25）
------------------
「服务器部署全自动（无需手动同步数据库/传数据）」这条硬要求，
对软考四科一直没兑现 —— 原因是**数据管线是一堆散落的脚本**，不是一条管线：

    import_soft_exams.py          导入四科原始题（客观/案例/论文 + 三块卷）
    rebuild_soft_case_papers.py   按「大题 × 25 分」重建案例卷（题组 + 小问）
    rebuild_soft_essay_papers.py  清泄题 + 重建论文卷
    fix_gaoxiang_multiblank*.py   一题多空的空位归属
    extract_soft_passages.py      长材料抽成题组（材料只渲染一次）
    fix_soft_passage_attachments.py  转录附件归位 / 代码块还原
    dedupe_paper_questions.py     同卷重复题去重
    resequence_paper_questions.py 卷内 sort 重排
    clean_page_noise.py           页面上可见的噪声清洗
    clean_vendor_noise.py         厂商水印清洗
    clean_upstream_meta.py        上游元数据块清洗
    localize_soft_images.py       外链图 → 站内路径

这些脚本**各自幂等**，但**顺序敏感**（去重在抽组之后、清洗在归位之后），
而且**只有跑过全部**才会得到现在库里的那份数据。漏跑任何一步 →
新部署的服务器就是「另一个样子」的软考数据（口径不同、图挂不上、多空没归属）。

本模块把这些步骤**收敛成一条有序、可重复执行的管线**：

    run_pipeline(reset=False)
      1. import_soft_exams.import_subject × 4      原始题 + 三块卷
      2. rebuild_soft_case_papers.rebuild_term × 4  案例卷重建（大题=题组）
      3. rebuild_soft_essay_papers                  论文题面/答案清洗
      4. fix_gaoxiang_multiblank_fixtures           一题多空归属（fixtures 为事实源）
      5. fix_gaoxiang_multiblank                    一题多空归属（DB 内归组兜底）
      6. extract_soft_passages                      长材料抽题组
      7. fix_soft_passage_attachments               转录附件归位 + 代码块还原
      8. dedupe_paper_questions                     同卷重复题去重
      9. resequence_paper_questions                 卷内 sort 重排
     10. clean_page_noise / clean_vendor_noise / clean_upstream_meta
     11. localize_soft_images                       外链图 → 站内路径

**幂等**
--------
管线整体幂等：每一步都是「先查后改」，重复执行不产生新行、不改已有内容
（唯一例外是 `--reset`：显式清库重导）。每步跑完打一行「步骤 · 结果」，
便于在服务器日志里核对走到哪一步。

**为什么不在启动时自动跑**
------------------------
软考四科的数据量（~6k 题 / 200 卷）导入一次要几十秒，且**会动题**，
而 FastAPI 的 lifespan 每次启动都跑 —— 每次重启都重跑一遍导入既慢又危险
（会清掉正在进行的模考记录）。所以这里是**独立入口**
（`scripts/import_soft_exams.py --pipeline`），由 deploy.sh 在容器启动后
显式调用一次；已经是最新数据的库上跑是 no-op。

**fixture 是唯一事实源**
-----------------------
上游题库在 `data/raw/`（不入 git）。服务器上跑的是
`scripts/fixtures/ruankao_<科目>.json`（随 git 走的副本）——
本地有 data/raw 时优先用本地（更新），没有就用 fixture。
两者的内容一致性由 `scripts/export_soft_exam_fixtures.py` 保证。
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# 管线复用 backend/scripts/ 下的历史脚本（它们各自是「可执行脚本 + 库」两用）
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from app.core.soft_exam import SUBJECTS  # noqa: E402

# 管线版本 —— 步骤或顺序变了就 +1，落库到 system_settings（软考_管线版本），
# 便于「这库是第几版管线产出的」一眼可查。
PIPELINE_VERSION = 1

_VERSION_KEY = "soft_pipeline_version"


def _log(step: str, msg: str) -> None:
    print(f"[soft-pipeline] {step} · {msg}", flush=True)


def _version_store(session):
    """读写管线版本戳（system_settings，幂等）。"""
    from app.models.setting import SystemSetting

    def read() -> int:
        row = session.get(SystemSetting, _VERSION_KEY)
        if row is None or not row.value:
            return 0
        try:
            return int(row.value)
        except ValueError:
            return 0

    def write(v: int) -> None:
        row = session.get(SystemSetting, _VERSION_KEY)
        if row is None:
            session.add(SystemSetting(key=_VERSION_KEY, value=str(v)))
        else:
            row.value = str(v)
        session.commit()

    return read, write


def run_pipeline(reset: bool = False, only: str | None = None) -> dict:
    """跑一遍完整管线。返回每步的统计。

    `reset=True` 会先清掉软考四科的旧数据再重导（**会删掉这四科的模考记录**）。
    """
    import import_soft_exams
    import rebuild_soft_case_papers
    import rebuild_soft_essay_papers

    from app.core.db import SessionLocal

    stats: dict[str, object] = {}
    targets = [s for s in SUBJECTS if not only or s.code == only]
    if not targets:
        raise SystemExit(f"未知科目：{only}")

    t0 = time.time()

    # ---- 1) 原始导入 -------------------------------------------------
    with SessionLocal() as session:
        for sub in targets:
            bank = import_soft_exams.load_bank(sub)
            import_soft_exams.import_subject(session, sub, bank, reset)
    _log("1/12", f"原始导入完成（{len(targets)} 科）")

    # ---- 2) 案例卷重建（大题=题组，小问=Question）---------------------
    for sub in targets:
        rebuild_soft_case_papers.main(sub.code, dry=False)
    _log("2/12", "案例卷重建完成")

    # ---- 3) 论文卷清洗 -----------------------------------------------
    for sub in targets:
        rebuild_soft_essay_papers.main(sub.code, dry=False)
    _log("3/12", "论文卷清洗完成")

    # ---- 4/5/6) 一题多空归属 -----------------------------------------
    # 三条规则，按「证据强度」从高到低跑：
    #   4) markers —— 题干里明写「第N空」「选项（第一空）」（上游原话，最硬）
    #   5) fixtures —— 以**上游 fixture** 为事实源（同组按原卷题号排序 ↔ 空位顺序）
    #   6) DB 归组 —— 题干骨架相同的多空题在库内归组（兜底）
    #
    # **顺序很重要**：markers 必须最先跑 —— 它改写后题面留下「唯一的（ ）+ 其余
    # （不作答）」的痕迹，后面的规则靠这条痕迹做幂等判定；若顺序颠倒，
    # markers 会被当成「已改写过」而跳过（实测：架构师 2024 下半年第 1 题的
    # 「选项（第一空）」标记被漏掉 → 第二个空被误标「（不作答）」）。
    import fix_gaoxiang_multiblank_fixtures
    import fix_gaoxiang_multiblank
    import fix_gaoxiang_multiblank_markers

    fix_gaoxiang_multiblank_markers.main(dry=False)
    _log("4/12", "一题多空归属（上游标记规则）完成")

    fix_gaoxiang_multiblank_fixtures.main(dry=False)
    _log("5/12", "一题多空归属（fixtures 规则）完成")

    fix_gaoxiang_multiblank.main(dry=False)
    _log("6/12", "一题多空归属（DB 归组兜底）完成")

    # ---- 6b) 人工裁决表 ---------------------------------------------
    # 自动规则判不出、或判出冲突的多空题 → 按 `soft_multiblank_verdicts.json`
    # 固化的人工归属改写（幂等）。
    from app.core.db import SessionLocal as _SL2
    from app.core.soft_multiblank_verdict import apply_verdicts

    with _SL2() as _s:
        n_verdict = apply_verdicts(_s)
    _log("6b", f"一题多空人工裁决应用 {n_verdict} 道")

    # ---- 7/8) 抽组 + 附件归位 ----------------------------------------
    import extract_soft_passages
    import fix_soft_passage_attachments

    # **抽组要跑两遍**：第一遍把「长材料 + 多空」的兄弟题抽成题组（题面去掉
    # 材料段）；第二遍再抽一次 —— 第一遍抽完后，兄弟题的题面变成
    # 「（ ）改造，BPR过程通常以（不作答）为中心。」这种**短**题面，
    # 而**同一组里还有没被抽走的题**（材料长度不够 60 字的那些），
    # 它们仍带着完整材料段。第二遍会把剩下的同骨架题并进已有题组
    # （判据：题面归一化后相同 + 空数 == 组内题数）。
    # 少了这一遍 → 分析师 2019 上半年第 10 题这类「材料段没被抽走」的题，
    # 抽不成组（材料还在题面里，学生每题都要重读一遍）。
    extract_soft_passages.main(apply=True)
    extract_soft_passages.main(apply=True)
    _log("7/12", "长材料抽成题组完成（两遍：长材料组 + 同骨架并组）")

    fix_soft_passage_attachments.main(apply=True)
    _log("8/12", "转录附件归位 + 代码块还原完成")

    # ---- 8/9) 去重 + 重排 --------------------------------------------
    import dedupe_paper_questions
    import resequence_paper_questions

    dedupe_paper_questions.main(apply=True)
    _log("9/12", "同卷重复题去重完成")

    resequence_paper_questions.main(apply=True)
    _log("10/12", "卷内顺序重排完成")

    # ---- 10) 噪声清洗 ------------------------------------------------
    import clean_page_noise
    import clean_upstream_meta
    import clean_vendor_noise

    clean_page_noise.main(dry=False)
    clean_vendor_noise.main(dry=False)
    clean_upstream_meta.main(dry=False)
    _log("11/12", "页噪声 / 厂商水印 / 上游元数据清洗完成")

    # ---- 10b) 评分细则兜底回填 ---------------------------------------
    # 清洗会改写答案里的换行 → 重建时算出的指纹与 fixture 不一致 →
    # 这里用**清洗后**的文本再扫一遍，把漏掉的 rubric 补上。
    from app.core.db import SessionLocal as _SL
    from app.core.rubric_store import backfill_soft_rubrics

    with _SL() as _s:
        n_rub = backfill_soft_rubrics(_s)
    _log("11b", f"评分细则回填 {n_rub} 条")

    # ---- 11) 配图本地化 ----------------------------------------------
    import localize_soft_images

    localize_soft_images.main(dry=False)
    _log("12/12", "配图本地化完成")

    # ---- 版本戳 ------------------------------------------------------
    with SessionLocal() as session:
        read, write = _version_store(session)
        prev = read()
        write(PIPELINE_VERSION)
    stats["version"] = PIPELINE_VERSION
    stats["previous_version"] = prev
    stats["seconds"] = round(time.time() - t0, 1)
    _log("done", f"管线 v{prev} → v{PIPELINE_VERSION}，耗时 {stats['seconds']}s")
    return stats


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="软考四科数据重建管线")
    ap.add_argument("--reset", action="store_true", help="先清软考四科旧数据再重导")
    ap.add_argument("--only", default=None, help="只跑一个科目")
    _a = ap.parse_args()
    run_pipeline(reset=_a.reset, only=_a.only)
