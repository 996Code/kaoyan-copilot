"""考试域（track）配置中心 —— 多考试体系的唯一事实来源。

平台会不断接入新的考试体系（考研 / 软考高项 / 会计职称 / 公务员 / …），
每加一个域如果要在前后端各处加 if，最后会变成不可维护的分支地狱。
本模块把「一个考试域有什么」收敛成声明式配置：

  * 域的展示信息（名称/简称/描述/首页主标题）
  * 域包含哪些科目、每科的目标分/满分/考试日期
  * 域开启哪些功能（背单词、冲刺日历、写作模板、AI 出卷、过线预测…）

前端通过 GET /api/tracks 拿到同一份配置（frontend/src/track.js 也有同名镜像
兜底离线），两端语义一致；新增域 = 写一份配置 + 一个导入器，前端零改动。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

# ---------------------------------------------------------------- 功能开关语义
# 全站功能按域裁剪的清单。新增功能时在此登记，前端按 has() 自动隐藏入口。
FEATURES = {
    "vocab": "背单词页 / 单词复习卡 / 首页单词任务卡",
    "calendar": "冲刺日历（按考试日倒计时）",
    "exam_countdown": "顶栏与首页的「距考试 N 天」",
    "writing_templates": "写作模板页签",
    "knowledge_cards": "知识速成卡页签",
    "ai_paper_gen": "AI 出卷",
    "goal_probability": "过线概率预测（达标制考试才有意义，排名制须关闭）",
    "auto_grade": "交卷后 AI 自动批改主观题",
    "kp_mastery": "考点掌握页签",
    "material_share": "共享材料题组（资料分析/阅读/案例）",
}


@dataclass(frozen=True)
class SubjectCfg:
    """域内一个科目。"""

    code: str
    name: str
    short: str
    goal: float  # 及格线 / 目标分
    full: float  # 满分
    exam_date: Optional[str] = None  # YYYY-MM-DD，用于倒计时
    note: str = ""


@dataclass(frozen=True)
class TrackCfg:
    """一个考试域。"""

    key: str
    name: str
    short: str
    desc: str
    subjects: tuple[SubjectCfg, ...]
    features: dict[str, bool] = field(default_factory=dict)
    # 排序制考试（排名/分数线），过线模型不适用
    ranking_based: bool = False
    # 大类分组（登录页手风琴）：postgrad 研究生 / pro 专业技术资格 /
    # finance 财税审计 / civil 公务员选调
    category: str = "postgrad"
    # 首页主标题（各域文案差异大，声明在配置里，视图不再硬编码）
    hero: str = ""

    def has(self, feature: str) -> bool:
        return bool(self.features.get(feature))

    def subject(self, code: str) -> Optional[SubjectCfg]:
        for s in self.subjects:
            if s.code == code:
                return s
        return None

    def hero_text(self) -> str:
        """首页主标题。考研域的「距 20xx 考研初试」必须跟考试日走（见 kaoyan_hero），
        其余域用配置里声明的文案。"""
        if self.key == DEFAULT_TRACK:
            return kaoyan_hero(exam_date_for(self.key))
        return self.hero or f"{self.name}备考"

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "short": self.short,
            "desc": self.desc,
            "hero": self.hero_text(),
            "ranking_based": self.ranking_based,
            "category": self.category,
            "features": {k: self.has(k) for k in FEATURES},
            # 该域的考试日期（后台配置 > 代码登记 > 默认域的全局设置）。
            # 前端顶栏/登录页的倒计时读这个值 —— 之前前端写死 2026-12-19，
            # 管理员改了日期就出现「首页显示新天数、顶栏显示旧天数」两个数字打架。
            "exam_date": exam_date_for(self.key),
            "subjects": [
                {
                    "code": s.code,
                    "name": s.name,
                    "short": s.short,
                    "goal": s.goal,
                    "full": s.full,
                    "exam_date": s.exam_date,
                    "note": s.note,
                }
                for s in self.subjects
            ],
        }


# ------------------------------------------------------------------ 域定义
# 考研：199 管综 + 英语二。内置默认考试日 2026-12-19（2027 考研初试），
# 后台「系统管理 → 考试日期」可覆盖；首页主标题的年份由 kaoyan_hero 按生效日期推出来。
KAOYAN = TrackCfg(
    key="kaoyan",
    name="考研冲刺",
    short="考研",
    desc="199 管综 + 英语二",
    ranking_based=False,
    category="postgrad",
    subjects=(
        SubjectCfg("gz199", "199 管理类联考综合能力", "管综", 120, 200, "2026-12-19"),
        SubjectCfg("en2", "考研英语（二）", "英二", 55, 100, "2026-12-19"),
    ),
    features={
        "vocab": True,
        "calendar": True,
        "exam_countdown": True,
        "writing_templates": True,
        "knowledge_cards": True,
        "ai_paper_gen": True,
        "goal_probability": True,
        "auto_grade": True,
        "kp_mastery": True,
        "material_share": True,
    },
)

# 软考高级资格：信息系统项目管理师（高项）+ 系统分析师 + 系统架构设计师
#                   + 网络规划设计师 + 系统规划与管理师
#
# **为什么五个科目放一个域**：它们是同一考试体系（软考高级资格），考试结构
# 完全一致（综合知识 75 道单选 / 案例分析 3×25 / 论文 N 选 1），卷的形态、
# 判分口径、选做语义全都一样 —— 与「会计职称」域含 5 科同构。
#
# 域 key 保持 `gaoxiang` 不变（改 key 会让已有的
# goals/papers/exam_records 的 track 全部失配 —— 那是数据迁移，
# 而显示名改一下就够了）。**注意**：域 key 与显示名不必同名，
# `gaoxiang` 是历史包袱，不是语义。
#
# 考试日期：软考一年两考（5 月 / 11 月），具体日期每年由人社部公布，
# 逐年变 → 不在代码里写死，走后台「系统管理 → 考试日期」按域配置。
GAOXIANG = TrackCfg(
    key="gaoxiang",
    name="软考高级资格",
    short="软考",
    desc="高项 / 分析师 / 架构师 / 网规师 / 规管师",
    ranking_based=False,
    category="pro",
    hero="软考备考",
    subjects=(
        SubjectCfg("gaoxiang", "信息系统项目管理师", "高项", 45, 75),
        SubjectCfg("analyst", "系统分析师", "分析师", 45, 75),
        SubjectCfg("architect", "系统架构设计师", "架构师", 45, 75),
        SubjectCfg("network", "网络规划设计师", "网规师", 45, 75),
        SubjectCfg("planner", "系统规划与管理师", "规管师", 45, 75),
    ),
    features={
        "vocab": False,
        "calendar": False,
        "exam_countdown": False,
        "writing_templates": False,
        "knowledge_cards": False,
        "ai_paper_gen": False,
        "goal_probability": True,
        "auto_grade": True,
        "kp_mastery": True,
        "material_share": True,
    },
)

# 会计职称：初级 + 中级共 5 科，60 分及格（机考抽题，无整卷真题卷语义）。
CHUJI = TrackCfg(
    key="chuji",
    name="会计职称",
    short="会计",
    desc="初级会计 + 中级会计（5 科）",
    ranking_based=False,
    category="finance",
    hero="会计职称备考",
    subjects=(
        SubjectCfg("chuji_sw", "初级会计实务", "初级实务", 60, 100),
        SubjectCfg("chuji_fagui", "初级经济法基础", "初级经济法", 60, 100),
        SubjectCfg("zhongji_sw", "中级会计实务", "中级实务", 60, 100),
        SubjectCfg("zhongji_fagui", "中级经济法", "中级经济法", 60, 100),
        SubjectCfg("zhongji_caiwu", "中级财务管理", "中级财管", 60, 100),
    ),
    features={
        "vocab": False,
        "calendar": False,
        "exam_countdown": False,
        "writing_templates": False,
        "knowledge_cards": False,
        "ai_paper_gen": False,
        "goal_probability": True,
        "auto_grade": True,
        "kp_mastery": True,
        "material_share": True,
    },
)

# 公务员：行测（国考 + 省考）+ 申论。行测 100 分制但按排名录取 → 过线模型不适用。
GONGKAO = TrackCfg(
    key="gongkao",
    name="公务员考试",
    short="公考",
    desc="行测 + 申论（国考 / 省考）",
    ranking_based=True,
    category="civil",
    hero="公务员考试备考",
    subjects=(
        SubjectCfg("xingce", "行政能力测验", "行测", 60, 100),
        SubjectCfg("shenlun", "申论", "申论", 60, 100),
    ),
    features={
        "vocab": False,
        "calendar": False,
        "exam_countdown": False,
        "writing_templates": False,
        "knowledge_cards": False,
        "ai_paper_gen": False,
        "goal_probability": False,  # 排名制：分数线随岗位与报考比浮动
        "auto_grade": True,
        "kp_mastery": True,
        "material_share": True,
    },
)

TRACKS: dict[str, TrackCfg] = {
    t.key: t for t in (KAOYAN, GAOXIANG, CHUJI, GONGKAO)
}
DEFAULT_TRACK = "kaoyan"

# 域 → 考试日期的后台配置缓存：(单调时钟, 值)
_EXAM_DATE_CACHE: dict[str, tuple[float, str | None]] = {}


def invalidate_exam_date_cache(track_key: str | None = None) -> None:
    """后台改完考试日期后清缓存（让改动立即生效，不必等 30 秒 TTL）。

    后台配置是「改动即生效」的产品承诺，不能靠缓存过期来兑现。
    """
    global _EXAM_DATE_CACHE
    if track_key:
        _EXAM_DATE_CACHE.pop(track_key, None)
    else:
        _EXAM_DATE_CACHE.clear()

# 大类分组（登录页手风琴用）：一个分类下若干考试体系
CATEGORIES: tuple[dict, ...] = (
    {"key": "postgrad", "name": "研究生考试", "desc": "选拔性录取 · 看总分与院校线"},
    {"key": "pro", "name": "专业技术资格", "desc": "机考 · 固定及格线"},
    {"key": "finance", "name": "财税与审计", "desc": "机考 · 固定及格线"},
    {"key": "civil", "name": "公务员与选调", "desc": "排名录取 · 看岗位竞争"},
)


def get_track(key: str | None) -> TrackCfg:
    return TRACKS.get(key or DEFAULT_TRACK, TRACKS[DEFAULT_TRACK])


def all_tracks() -> list[TrackCfg]:
    return [TRACKS[k] for k in TRACKS]


def subject_goal(code: str) -> tuple[float, float]:
    """(目标分, 满分)；未知科目返回 (0, 0)。"""
    for t in TRACKS.values():
        s = t.subject(code)
        if s:
            return s.goal, s.full
    return 0.0, 0.0


def exam_date_for(track: str | None) -> str | None:
    """该域的考试日期（YYYY-MM-DD）；没配返回 None。

    **不要直接用 `settings.exam_date`**：那是全局单一值（当前是考研 2026-12-19），
    新域若没在 `SubjectCfg.exam_date` 里登记自己的日期，就会把考研的日期当成
    自己的考试日 —— 倒计时、冲刺日历、过线预测全错。域级日期以配置为准；
    考研域（默认域）没配时再回落到全局设置。

    **后台配置的优先级最高**（`system_settings.exam_date_<域key>`）：
    管理员在「系统管理 → 考试日期」里改的日期应当立即生效，不用改代码发版。
    优先级：后台配置 > 代码里登记的 `SubjectCfg.exam_date` > 全局 `settings.exam_date`（仅默认域）。
    """
    cfg = get_track(track)
    override = _exam_date_override(cfg.key)
    if override:
        return override
    for s in cfg.subjects:
        if s.exam_date:
            return s.exam_date
    if cfg.key == DEFAULT_TRACK:
        from app.core.config import settings

        return settings.exam_date or None
    return None


def kaoyan_hero(exam_iso: str | None, today: date | None = None) -> str:
    """考研域首页主标题「距 20xx 考研初试」的年份必须跟考试日走：
    初试在 12 月、录取在下一年 → 年份 = 考试年份 + 1。之前写死「2027」，
    管理员把日期改到下一季（2027-12）就立刻对不上；日期已过 / 未配置时
    也不再报一个过期的年份，回落「考研备考」。考试当天仍算本届。"""
    today = today or datetime.now().astimezone().date()
    try:
        d = date.fromisoformat(exam_iso or "")
    except ValueError:
        return "考研备考"
    if d < today:
        return "考研备考"
    return f"距 {d.year + 1} 考研初试"


def _exam_date_override(track_key: str) -> str | None:
    """后台（system_settings）里配的该域考试日期；没有或已过期则 None。

    数据库连接不可用时静默降级（返回 None），不让配置查询拖垮整个接口。

    **进程内缓存 30 秒**：原来每次调用都新开一条 DB 连接，
    plan.today / trends / calendar 各调一次 → 每个请求多开连接；
    后台改考试日期后 30 秒内生效（用户能接受）。
    """
    global _EXAM_DATE_CACHE
    now = time.monotonic()
    cached = _EXAM_DATE_CACHE.get(track_key)
    if cached and now - cached[0] < 30:
        return cached[1]
    try:
        from app.core.db import SessionLocal
        from app.core.settings_store import get_exam_dates

        with SessionLocal() as session:
            raw = (get_exam_dates(session).get(track_key) or "").strip()
    except Exception:  # noqa: BLE001 —— 配置读不到就回落到代码里的默认值
        _EXAM_DATE_CACHE[track_key] = (now, None)
        return None
    value: str | None = None
    if raw:
        try:
            date.fromisoformat(raw)
            value = raw
        except ValueError:
            value = None
    _EXAM_DATE_CACHE[track_key] = (now, value)
    return value
