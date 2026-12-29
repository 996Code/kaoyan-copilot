"""考公（行测）题库导入器：三个 GitHub 库 → 本平台数据模型。

数据源（data/raw/gwy/）：
  1. xingcezhenti/        —— 行测真题按六模块分卷（437 套，2025-2026）
  2. kaogongzhentizhengliu/10-真题 —— 按考点深标的题（11282 道，2008-2026，含推理链/易错点）
  3. gwy-zhenti/          —— 全年份整卷（国考 + 31 省区，2008-2026，行测 + 申论）

导入策略（去重优先，量大者优先）：
  - 以「题干指纹」为唯一键：同一题在三个库重复出现只入库一次（source_note 记录首见来源）
  - 题目 → questions（qtype=single_choice），考点 → knowledge_points（挂到模块）
  - 整卷 → papers + paper_sections + paper_questions（模考载体）
  - 资料分析共享材料 → question_groups（group.material）+ 组内子题
  - 图片：题目图/公式图复制到 data/assets/gwy/，题干里的相对路径改写成 /paper-assets/gwy/...

用法（backend 目录）：.venv/bin/python -I scripts/import_gongkao.py [--reset] [--limit N]
幂等：source_note='gwy:<指纹>' 查重，重复导入跳过；--reset 只清公考域数据。
"""

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AiCache, AnswerRecord, ExamRecord, FavoriteQuestion, KnowledgePoint, Module,
    Paper, PaperGenJob, PaperQuestion, PaperSection, Question, QuestionGroup,
    ReviewCard, ReviewLog, Subject, WrongItem, question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[2]
GWY = _ROOT / "data/raw/gwy"
XY = GWY / "xingcezhenti"
KL = GWY / "kaogongzhentizhengliu"
PZ = GWY / "gwy-zhenti"
ASSETS = _ROOT / "data/assets"

SUBJECT_CODE = "xingce"
SUBJECT_NAME = "行政能力测验"
TRACK = "gongkao"

# 行测六大模块（卷目录名 → 模块 code/name）
MODULES = [
    ("01-政治理论", "gw_political", "政治理论"),
    ("02-常识判断", "gw_common", "常识判断"),
    ("03-言语理解与表达", "gw_verbal", "言语理解与表达"),
    ("04-数量关系", "gw_math", "数量关系"),
    ("05-判断推理", "gw_reason", "判断推理"),
    ("06-资料分析", "gw_data", "资料分析"),
]
FIXED_MODULES = [("gw_real", "历年真题"), ("gw_mock", "模拟试卷"), ("gw_shenlun", "申论")]

# module code → 展示名（合并卷时新建分区用）
MODULES_NAME = {code: name for _d, code, name in MODULES}
MODULES_NAME.update({code: name for code, name in FIXED_MODULES})

# 模块名 → module code（整卷概览表用中文模块名）。
# 不同卷的模块叫法不统一：上海卷叫「常识应用能力/数理能力/综合分析能力」，
# 江苏卷把数量关系与资料分析合写，黑龙江卷还多出「知觉速度与准确性」——
# 全部映射到行测六大模块，否则这些卷的题会全落到「历年真题」杂模块里。
PZ_MODULE_MAP = {
    # 政治理论
    "政治理论": "gw_political",
    # 常识判断
    "常识判断": "gw_common", "常识应用能力": "gw_common", "常识应用": "gw_common",
    "常识部分": "gw_common", "常识": "gw_common", "基本常识": "gw_common",
    "常识判断（单选题）": "gw_common", "常识判断（多选题）": "gw_common",
    "法律基础知识": "gw_common", "科学素养": "gw_common", "综合知识": "gw_common",
    "公共基础知识": "gw_common", "综合基础知识": "gw_common",
    "公共基础知识-单项选择题": "gw_common",
    "公共基础知识-多项选择题": "gw_common",
    "公共基础知识-判断题": "gw_common",
    "人文常识": "gw_common", "科技常识": "gw_common", "经济常识": "gw_common",
    # 言语理解与表达
    "言语理解与表达": "gw_verbal", "言语理解与表达能力": "gw_verbal",
    "言语理解": "gw_verbal", "言语表达与理解": "gw_verbal",
    "言语能力与表达": "gw_verbal", "选词填空": "gw_verbal",
    "语句表达": "gw_verbal", "段落阅读": "gw_verbal",
    "阅读理解": "gw_verbal", "实词填空": "gw_verbal",
    "片段阅读": "gw_verbal", "逻辑填空": "gw_verbal",
    # 数量关系
    "数量关系": "gw_math", "数理能力": "gw_math", "数学运算": "gw_math",
    "数字推理": "gw_math", "数量关系（数字推理）": "gw_math",
    "数量关系（数学运算）": "gw_math",
    # 判断推理
    "判断推理": "gw_reason", "判断推理能力": "gw_reason", "图形推理": "gw_reason",
    "类比推理": "gw_reason", "逻辑判断": "gw_reason", "推理判断": "gw_reason",
    "定义判断": "gw_reason", "科学推理": "gw_reason", "演绎推理": "gw_reason",
    "知觉速度与准确性": "gw_reason", "思维能力测验": "gw_reason",
    # 资料分析
    "资料分析": "gw_data", "综合分析能力": "gw_data", "资科分析": "gw_data",
    "资料分斩": "gw_data", "数量关系与资料分析": "gw_data",
    # 政治理论
    "时事政治": "gw_political", "新思想": "gw_political",
}


def pz_module_code(name: str) -> str:
    """概览表模块名 → 六大模块 code（认不出时返回空串，交由调用方兜底）。"""
    n = (name or "").strip()
    if not n:
        return ""
    if n in PZ_MODULE_MAP:
        return PZ_MODULE_MAP[n]
    for key, code in PZ_MODULE_MAP.items():
        if key in n:
            return code
    return ""


# 深标库的大类 → 模块（深标库只有判断推理/资料分析两类）
KL_CATEGORY_TO_MODULE = {
    "逻辑判断": "gw_reason",
    "图形推理": "gw_reason",
    "类比推理": "gw_reason",
    "定义判断": "gw_reason",
    "科学推理": "gw_reason",
    "增长": "gw_data",
    "比重": "gw_data",
    "综合": "gw_data",
    "平均数": "gw_data",
    "其他": "gw_data",
    "倍数": "gw_data",
    "基期计算（增长类）": "gw_data",
}

# ---------- 考试事件归一（同一场考试在三个源库里卷名各写各的） ----------
# 行测卷的身份 = （年份, 地区, 卷型）。xingcezhenti 的卷名是中文长句，
# gwy-zhenti 的卷名是文件路径，两边必须归一到同一个键，否则同一场考试
# 会在库里出现两张几乎一样的卷（模考页看着像出 bug）。
PROVINCES = [
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海",
    "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南",
    "广东", "广西", "海南", "重庆", "四川", "贵州", "云南", "西藏", "陕西",
    "甘肃", "青海", "宁夏", "新疆",
]


def norm_region(raw: str, paper_name: str = "") -> str:
    """地区归一：江西/江西省/江西省考 → 江西；深圳市考 → 深圳；选调 → 从卷名取省。"""
    r = (raw or "").strip()
    if r in ("国考", "国家"):
        return "国考"
    if "兵团" in r:
        return "新疆兵团"
    if r.startswith("深圳"):
        return "深圳"
    if r.startswith("广州"):
        return "广州"
    if r == "选调":
        for p in PROVINCES:
            if p in (paper_name or ""):
                return p
        return "选调"
    r = r.replace("市考", "").replace("省考", "").replace("区考", "")
    r = r.replace("省", "").replace("市", "")
    return r or (raw or "").strip()


# xingcezhenti 中文卷名里的卷型 → gwy-zhenti 文件名里的卷型
XY_BAND_PATTERNS = [
    ("副省级", "副省级"), ("地市级", "地市级"), ("行政执法", "行政执法"),
    ("公检法", "公检法"), ("法检", "法检"), ("甲级", "甲级"), ("乙级", "乙级"),
    ("选调生", "选调生"), ("选调", "选调生"), ("乡镇", "乡镇卷"),
    ("县级以上", "县级以上"), ("县级", "县级卷"),
    ("A类", "A类"), ("B类", "B类"), ("C类", "C类"),
]


def xy_band(paper_name: str) -> str:
    """从中文卷名里认卷型（顺序敏感：先长后短）。"""
    for pat, band in XY_BAND_PATTERNS:
        if pat in paper_name:
            return band
    return "统考"


def pz_band(path: Path) -> str:
    """从 gwy-zhenti 文件名认卷型（行测-统考.md → 统考）。

    文件名比 frontmatter 的「卷型」更细：吉林 2015 有 甲级-4月/甲级-9月 两个文件，
    frontmatter 都写「甲级」→ 只能靠文件名区分这两场不同的考试。
    """
    stem = path.stem
    return stem[len("行测-"):] if stem.startswith("行测-") else stem


# 卷型归一：两个源库写法不同（XY「A类/乡镇卷/选调生」 vs PZ「A类/乡镇卷/选调生」），
# 归一后才能把同一场考试的两份卷认成一件事。
_BAND_ALIAS = {
    "选调生": "选调", "乡镇": "乡镇", "县级以上": "县级以上",
    "县级、乡镇统一": "县乡", "县级+乡镇": "县乡", "县乡": "县乡",
    "区级及以上": "县级以上", "A": "A", "B": "B", "C": "C",
    "思维能力测验": "选调", "联考天津": "统考", "联考9": "统考", "联考4": "统考",
    "联考2": "统考",
}


def canon_band(band: str) -> str:
    """卷型归一：去掉「卷」后缀，A类→A，选调生→选调，保留批次变体（甲级·4月）。"""
    s = (band or "").strip()
    if not s:
        return ""
    s = s.replace("-", "·").replace("—", "·").replace("_", "·").replace("+", "")
    parts = [p for p in s.split("·") if p]
    base = parts[0].replace("卷", "")
    base = _BAND_ALIAS.get(base, base)
    rest = "·".join(parts[1:])
    return f"{base}·{rest}" if rest else base


# 地区展示名（卷名用）：江西 → 江西省；国考 → 国家
_REGION_SUFFIX = {
    "北京": "北京市", "天津": "天津市", "上海": "上海市", "重庆": "重庆市",
    "内蒙古": "内蒙古自治区", "广西": "广西壮族自治区", "宁夏": "宁夏回族自治区",
    "新疆": "新疆维吾尔自治区", "西藏": "西藏自治区",
    "深圳": "深圳市", "广州": "广州市",
}

# 卷型展示（卷名后缀）
_BAND_SUFFIX = {
    "统考": "", "A": "（A类）", "B": "（B类）", "C": "（C类）",
    "副省级": "（副省级）", "地市级": "（地市级）", "行政执法": "（行政执法）",
    "选调": "（选调）", "乡镇": "（乡镇卷）", "县级以上": "（县级以上卷）",
    "县级": "（县级卷）", "公检法": "（公检法）", "法检": "（法检）",
    "甲级": "（甲级）", "乙级": "（乙级）",
}


def paper_display_name(year: int | None, region: str, band: str) -> str:
    """统一卷名：2026年江西省公务员录用考试《行测》题。

    原来 PZ 卷在库里叫「省考/江西/2026/行测-统考」（路径），XY 卷叫
    「2026年江西省公务员录用考试《行测》题（网友回忆版）」（超长）——
    两种风格混在模考列表里既难看又难认，这里统一成「年份 + 地区 + 卷型」。
    """
    y = year or 0
    base, _, variant = band.partition("·")
    if region == "国考":
        head = f"{y}年国家公务员录用考试"
    elif region == "新疆兵团":
        head = f"{y}年新疆生产建设兵团公务员录用考试"
    else:
        head = f"{y}年{_REGION_SUFFIX.get(region, region + '省')}公务员录用考试"
    suffix = _BAND_SUFFIX.get(base, f"（{base}）" if base else "")
    if variant:
        suffix = f"{suffix[:-1]}·{variant}）" if suffix.endswith("）") and suffix else f"（{variant}）"
    return f"{head}《行测》题{suffix}"



IMG_RE = re.compile(r'<img[^>]*src="([^"]+)"[^>]*>')
# markdown 图片（gwy-zhenti 申论卷：![](图片/assets-fenbi-xxx/yyy.png)）
IMG_MD_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
SUB_RE = re.compile(r"<sub>\s*qid\s*(\d+)(?:\s*·\s*([^<]*))?\s*</sub>")
# 两种选项写法：`- **A**. 文本`（真题分模块卷）与 `- A. 文本`（深标库）
OPT_RE = re.compile(r"^-\s*(?:\*\*([A-E])\*\*\.?|\*\*([A-E])\*\*|([A-E])[.、])\s*(.*)$", re.M)
# 整卷库（PZ）有三种选项排版：裸行 `A. 文本`、markdown 行 `- **A**. 文本`、
# 独立加粗行 `**A**. 文本`。只认裸行会让 上海2017 / 北京2024 / 北京2025 / 江苏2024C
# 四卷（494 题）整卷解析不出来（江苏 2024C 只剩 1 题，模考列表里是一张「1 分 · 1 题」的怪卷）。
PZ_OPT_BARE_RE = re.compile(r"^\s*([A-E])[.、]\s*(.+)$", re.M)
PZ_OPT_MD_RE = re.compile(r"^\s*-\s*\*\*([A-E])\*\*[.、]?\s*(.+)$", re.M)
PZ_OPT_BOLD_RE = re.compile(r"^\s*\*\*([A-E])\*\*[.、]?\s*(.+)$", re.M)
# 题干结束：第一个选项行（三种排版任一）或 <details>
PZ_STEM_CUT_RE = re.compile(
    r"\n\s*(?:[A-E][.、]\s|-\s*\*\*[A-E]\*\*[.、]?\s|\*\*[A-E]\*\*[.、]?\s)"  # 选项行
    r"|\n<details>"  # 答案折叠块
)
ANS_RE = re.compile(r"\*\*答案\*\*\s*[:：]\s*([A-E])")
# 解析段：PZ 整卷库用「**考点**/**来源**」收尾；XY 分模块卷用下一个题头/分隔线收尾
SOL_RE = re.compile(r"\*\*解析\*\*\s*\n(.*?)(?=\n\*\*考点\*\*|\n\*\*来源\*\*|\n</details>)", re.S)
SOL_RE_XY = re.compile(r"\*\*官方解析\*\*\s*\n(.*?)(?=\n---|\n##\s|\n###\s|\Z)", re.S)
# 题头（匹配 ## / ### 两种层级，题号后可能带 <sub> 考点标注）
Q_ANY_RE = re.compile(r"(?m)^#{2,3}\s*第\s*(\d+)\s*题")
# 共享材料块标题：「## 材料 1」/「### 材料 1（第10、11题共用）」
MAT_HEAD_RE = re.compile(r"(?m)^#{2,4}\s*材料\s*(\d+)\s*(.*)$")
# 材料标题里显式写出的共用题号（第10、11题共用 / 第41—45题共用 / 第22、23、24、25、26题共用）
MAT_QNUM_RE = re.compile(
    r"第\s*((?:\d+\s*[、,，]\s*)*\d+(?:\s*[—\-–~]\s*\d+)?)\s*题"
)
# 整卷库（PZ）的题干结束位置：第一个裸选项行或 <details>
PZ_STEM_END_RE = re.compile(r"\n\s*[A-E][.、]|\n<details>")
# 判断「这道题依赖共享材料」的两个信号
# 题干显式引用材料（阅读题/资料分析的标准说法）
DEP_STEM_REF = re.compile(
    r"上文|上述材料|上述资料|以上材料|以上资料|根据材料|结合材料|由材料|据材料"
    r"|根据上述|结合上述|根据以上|该材料|材料中|材料已知|给定材料|上述的"
)
# 解析里出现「定位表/定位图/定位文字材料」→ 题要回材料里取数。
# 注意不能收「图1」「该图」这类（图1 常常是图形推理题自己题干里的那组图），
# 否则 28 道图形推理题会被挂到无关的赛程表材料下。
DEP_SOL_LOCATE = re.compile(
    r"定位(?:统计)?(?:图|表|文字|材料)|结合材料|由材料|据材料|材料中|材料已知"
    r"|上述资料|以上资料|根据上述|结合上述|上述材料"
    r"|材料第[一二三四五六七八九十]+段|文字材料第[一二三四五六七八九十]+段"
    r"|根据统计(?:表|图)|统计(?:表|图)可得"
)
# 题干里的配图标记（markdown 图片引用）
IMG_MD_ONLY_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>")
# 解析里的数值（≥4 位）：资料分析的材料是一张统计表，解析会引用表里的数字
NUM_RE = re.compile(r"\d{4,}")
# 题干长到这个字数 → 语段已写全，不依赖共享材料
DEP_LONG_STEM = 90
FRONT_RE = re.compile(r"^---\n(.*?)\n---", re.S)

# 图片按「文件名」兜底索引：gwy-zhenti 的各省卷里，同一张图被不同省份目录引用
# （markdown 写的是别的省份路径，实际文件在别的省），按文件名全局找一次即可对上。
_IMG_INDEX: dict[str, Path] | None = None


def img_index() -> dict[str, Path]:
    """仓库内所有图片 → 文件名索引（惰性构建一次）。"""
    global _IMG_INDEX
    if _IMG_INDEX is None:
        idx: dict[str, Path] = {}
        for root in (PZ, XY, KL):
            if not root.exists():
                continue
            for p in root.rglob("*"):
                if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"):
                    idx.setdefault(p.name, p)
        _IMG_INDEX = idx
    return _IMG_INDEX



def opt_key(m) -> str:
    return m.group(1) or m.group(2) or m.group(3)


def strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "")
    s = html.unescape(s)
    s = unescape_md(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


# markdown 转义反斜杠：源库把行测卷的 markdown 特殊字符写成 \X（PZ 库逐字保留了
# PDF 转出的反斜杠），入库必须还原，否则页面上会看到「1/4\-1/3」「Y=(N-X)\*T」
# 「擅长\_\_\_\_\_\_\_\_」这类原文噪音。
# 需要还原的字符：markdown 里被转义的标点 + 下划线（填空题的下划线要显示成下划线）。
# LaTeX 行内公式（$...$）与 \frac \sqrt 等命令不能动 —— 公式里的反斜杠是语法。
_MD_ESCAPES = r"\\_\*`\[\]{}()#+\-.!~=<>|"


def unescape_md(s: str) -> str:
    """还原 markdown 转义字符，但保留 LaTeX 公式内部与图片路径里的反斜杠。"""
    if not s or "\\" not in s:
        return s or ""
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        # 公式段 $...$ 内整体保留
        if i > 0 and s[i - 1] == "$":
            out.append(ch)
            i += 1
            continue
        nxt = s[i + 1] if i + 1 < n else ""
        if nxt == "$":
            out.append(ch)
            i += 1
            continue
        # 双反斜杠：源库把一个「\」写成 \\（图形推理里“\”形斜线很常见）
        if nxt == "\\":
            out.append("\\")
            i += 2
            continue
        if nxt in _MD_ESCAPES:
            out.append(nxt)
            i += 2
            continue
        if nxt.isalpha():
            # \frac \sqrt \times 之类的 LaTeX 命令：保留整条命令
            m = re.match(r"\\[A-Za-z]+", s[i:])
            if m:
                out.append(m.group(0))
                i += len(m.group(0))
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def clean_rich_text(s: str) -> str:
    """清洗富文本正文：去掉裸 HTML 块标签，保留 <img>。

    源库的解析写成 `<p>…</p><p>…</p>`（深标库）或 `<p>…` 起始（整卷库），
    前端 markdown-it 关了 html，这些标签会原样显示成文本（"<p>" 露在页面上）。
    这里在入库前就把 p/br/div 等块级标签摘掉，只保留 <img>（配图不能丢）。
    """
    if not s:
        return ""
    # 段级容器标签换成换行，其余标签（含 img）原样保留
    s = re.sub(r"</?p[^>]*>", "\n", s)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</?div[^>]*>", "\n", s)
    s = re.sub(r"</?li[^>]*>", "\n", s)
    s = re.sub(r"</?section[^>]*>", "\n", s)
    # 剩余的非 img 标签（span/b/i 等）去标签保留内容
    s = re.sub(r"<(?!\/?img\b)[^>]+>", "", s)
    s = html.unescape(s)
    s = unescape_md(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s


def strip_tags_keep_imgs(s: str) -> str:
    """去掉 HTML 标签但保留 <img>（题干/选项里的配图不能丢）。

    <img> 原样留下（src 随后由 rewrite_images 改写），其余标签转义为纯文本。
    """
    if not s:
        return ""
    imgs: list[str] = []

    def keep(m):
        imgs.append(m.group(0))
        return f"\n@@IMG{len(imgs) - 1}@@\n"

    s = IMG_RE.sub(keep, s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = unescape_md(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    for i, tag in enumerate(imgs):
        s = s.replace(f"@@IMG{i}@@", tag)
    return s


def strip_md_headings(s: str) -> str:
    r"""去掉正文里残留的 markdown 小节标题（### 给定材料 等）。

    深标库的「官方解析」段与后面的「### 给定材料」小节之间只隔空行，
    用 `(?=\n---|\n## |\Z)` 收尾时会把材料一并吞进来 → 解析尾部出现
    "### 给定材料" 字样。这里再兜一层：删掉以 # 开头的标题行。
    """
    if not s:
        return ""
    s = re.sub(r"(?m)^\s*#{1,6}\s+.*$", "", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


_IMG_HASH_CACHE: dict[str, str] = {}


def img_content_hash(src: str) -> str:
    """图片内容哈希（短）：同一张图在三个源库里路径不同但字节相同 → 哈希相同。

    题干指纹要把图片换算成内容哈希，否则「同一道图形推理题」在
    xingcezhenti（90-图片/题目图/xxx.png）与 gwy-zhenti（图片/assets-fenbi-xxx/yyy.png）
    会算成两道题 → 库里出现 ~5000 道重复题。
    """
    if not src:
        return ""
    if src in _IMG_HASH_CACHE:
        return _IMG_HASH_CACHE[src]
    path = None
    if src.startswith("/paper-assets/gwy/"):
        path = ASSETS / "gwy" / src[len("/paper-assets/gwy/"):]
    h = ""
    if path is not None and path.exists():
        try:
            h = hashlib.md5(path.read_bytes()).hexdigest()[:10]
        except OSError:
            h = ""
    if not h:
        h = Path(src).name[:24]  # 找不到文件 → 退化为文件名（仍比整条路径稳）
    _IMG_HASH_CACHE[src] = h
    return h


def normalize_for_fp(text: str) -> str:
    """指纹归一化：图片换内容哈希 + 去掉所有空白与标点。"""
    s = text or ""
    s = IMG_RE.sub(lambda m: f"IMG{img_content_hash(m.group(1))}", s)
    s = IMG_MD_RE.sub(lambda m: f"IMG{img_content_hash(m.group(1))}", s)
    s = re.sub(r"[\s　\xa0]+", "", s)
    s = re.sub(r"[，。、；：？！“”‘’（）()《》【】…—\-·,.;:?!\"']+", "", s)
    return s


def fingerprint(stem: str, options: list | None = None) -> str:
    """题干指纹：图片按内容哈希折算后，去掉所有空白与标点取 md5 前 12 位。

    带选项时把选项文本也算进指纹：资料分析里「能够从上述资料中推出的是」
    这种模板题干会在同一份卷里出现两次（对应不同材料），只按题干会把两道
    不同的题算成同一道（江西 2026 卷实测 130 题只剩 129 个指纹）。
    """
    s = normalize_for_fp(stem)
    if options:
        for o in options:
            s += normalize_for_fp(o.get("text") or "")
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:12]


def material_fingerprint(material: str) -> str:
    """共享材料指纹：同一材料跨省卷复用同一个题组。

    优先按正文文字算（同一份材料在各省卷里文字相同）；
    纯图片材料（资料分析常见：材料是一张表格截图）文字为空，
    退化为按图片内容哈希算（源库按内容哈希命名 → 同图同哈希）。
    """
    src = material or ""
    text = re.sub(r"<img[^>]*>|!\[[^\]]*\]\([^)]*\)", " ", src)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[\s　\xa0]+", "", text)
    text = re.sub(r"[，。、；：？！“”‘’（）()《》【】…—\-·,.;:?!\"']+", "", text)
    if not text:
        imgs = sorted(
            img_content_hash(m.group(1))
            for m in list(IMG_RE.finditer(src)) + list(IMG_MD_RE.finditer(src))
        )
        if not imgs:
            return ""
        return hashlib.md5(("IMG:" + "|".join(imgs)).encode("utf-8")).hexdigest()[:12]
    return hashlib.md5(("TXT:" + text).encode("utf-8")).hexdigest()[:12]


def strip_tags_keep_text(s: str) -> str:
    """去标签但保留文字（用于材料/题干的文本比对）。"""
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    s = s.replace("　", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def compact_text(s: str) -> str:
    """只保留字母数字与汉字（比对共享片段用）。"""
    return re.sub(r"[^0-9A-Za-z一-鿿%]+", "", s or "")


def shares_text_run(a: str, b: str, minlen: int = 10) -> bool:
    """a 与 b 是否共享 ≥minlen 字的连续片段（解析会引用材料原句）。"""
    ca, cb = compact_text(a), compact_text(b)
    if len(ca) < minlen or len(cb) < minlen:
        return False
    short, long_ = (ca, cb) if len(ca) <= len(cb) else (cb, ca)
    for i in range(len(short) - minlen + 1):
        if short[i:i + minlen] in long_:
            return True
    return False


def parse_questions_for_dependency(text: str) -> dict[int, dict]:
    """抽出每道题的「题干 + 解析」纯文本（判定是否依赖共享材料用）。"""
    out: dict[int, dict] = {}
    chunks = Q_ANY_RE.split(text)
    for i in range(1, len(chunks) - 1, 2):
        num = int(chunks[i])
        body = chunks[i + 1]
        stem_raw = body.split("- **A**")[0]
        # 整卷库（PZ）的题干到第一个「A. 」选项行为止
        m = PZ_STEM_END_RE.search(stem_raw)
        if m and "- **A**" not in stem_raw:
            stem_raw = stem_raw[: m.start()]
        stem = strip_tags_keep_text(re.sub(r"<sub>.*?</sub>", "", stem_raw, flags=re.S))
        # 题干里的配图引用不算「语段长度」：图形推理/饼图题的题干本来就很短，
        # 但 markdown 图片路径有 100 来字符，会把「题干自带语段」的判据冲掉。
        stem_text = strip_tags_keep_text(IMG_MD_ONLY_RE.sub(" ", stem))
        sm = SOL_RE_XY.search(body) or SOL_RE.search(body)
        sol = strip_tags_keep_text(sm.group(1)) if sm else ""
        out[num] = {"stem": stem, "stem_text": stem_text, "sol": sol}
    return out


def question_depends_on(info: dict, material_text: str) -> bool:
    """这道题是否真的依赖共享材料。

    强信号：题干显式引用材料（上文/上述材料/根据材料…），
            或解析里直接引用了材料原文的连续片段。
    弱信号：解析出现「定位表/定位图/结合材料…」→ 题要回材料里取数，
            但只在题干没自带语段时成立（题干长说明语段已经写全了）。
    """
    stem, sol = info.get("stem", ""), info.get("sol", "")
    stem_text = info.get("stem_text", stem)
    if DEP_STEM_REF.search(stem):
        return True
    if shares_text_run(sol, material_text):
        return True
    if len(stem_text) < DEP_LONG_STEM and DEP_SOL_LOCATE.search(sol):
        return True
    return False


def extract_materials(text: str, path: Path) -> list[dict]:
    """抽取「## 材料 N」共享材料块 → [{no, material, questions}]。

    结构固定：材料块在前，其后紧跟若干道引用该材料的题
    （行测资料分析：1 张材料 + 5 道题；题干写「根据上述资料」，
    没有材料根本答不了）。XY（分模块卷）与 PZ（整卷库）两种源库都遵循此结构，
    差别只在题号：XY 是模块内题号（1~20），PZ 是整卷题号（111~130）。

    但材料块在源文件里是一路延伸到下一个「材料 N」标题的，块里夹着的题
    **不一定**属于它：上海 A 类卷「材料 1」（赛程表）后面跟着 28 道图形推理题，
    显然不共用那份材料。之前按块全覆盖 → 图形推理题全被挂到赛程表下，
    答题时左边显示一张无关的表 → 题目读不懂。
    所以这里按「这道题是否真的依赖这份材料」逐题判定（见 question_depends_on）。
    """
    mats = [(m.start(), int(m.group(1)), m.group(2) or "") for m in MAT_HEAD_RE.finditer(text)]
    if not mats:
        return []
    qs = [(m.start(), int(m.group(1))) for m in Q_ANY_RE.finditer(text)]
    qinfo = parse_questions_for_dependency(text)
    out: list[dict] = []
    for idx, (pos, no, tail) in enumerate(mats):
        nxt = mats[idx + 1][0] if idx + 1 < len(mats) else len(text)
        block = text[pos:nxt]
        first_q = next((p for p, _q in qs if pos < p < nxt), None)
        if first_q is None:
            continue
        mat_text = block[: first_q - pos]
        # 去掉材料块标题行（组标题已经写了「资料分析 材料 N」，正文里再出现一次是冗余）
        mat_text = re.sub(r"(?m)^\s*#{1,6}\s*材料\s*\d+.*$", "", mat_text, count=1)
        qnums = [q for p, q in qs if pos < p < nxt]
        # 材料标题里显式写了共用题号（「第22、23、24、25、26题共用」）→ 以它为准，
        # 避免把材料后面不属于它的题（如下一个模块的开头题）也挂进来。
        mm = MAT_QNUM_RE.search(tail or "")
        if mm:
            nums = [int(x) for x in re.findall(r"\d+", mm.group(1))]
            if nums:
                lo, hi = min(nums), max(nums)
                qnums = [q for q in qnums if lo <= q <= hi]
        else:
            # 没有明示题号 → 按「是否真的依赖这份材料」截取（连续段）
            mat_text_clean = strip_tags_keep_text(mat_text)
            kept: list[int] = []
            for q in qnums:
                info = qinfo.get(q)
                if info is None or not question_depends_on(info, mat_text_clean):
                    break
                kept.append(q)
            qnums = kept
        if not qnums:
            continue
        mat = clean_rich_text(rewrite_images(mat_text, path.parent))
        if not mat.strip():
            continue
        out.append({"no": no, "material": mat, "questions": qnums})
    return out


def parse_frontmatter(text: str) -> dict:
    m = FRONT_RE.search(text)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip().strip('"')
    return out


def rewrite_images(text: str, base_dir: Path) -> str:
    """把仓库内相对路径的图片复制到 data/assets/gwy/ 并改写为可访问路径。

    支持两种写法：HTML <img src="..."> 与 markdown ![](...)。
    路径找不到时按文件名在仓库内全局兜底（gwy-zhenti 的跨省引用）。
    """
    def repl(m):
        src = m.group(1)
        if src.startswith(("http", "data:")):
            return m.group(0)
        src_path = (base_dir / src).resolve()
        if not src_path.exists():
            # 兜底：同文件名在仓库别处（跨省/跨卷共用图片）
            hit = img_index().get(Path(src).name)
            if hit is None:
                return m.group(0)
            src_path = hit
        try:
            rel = src_path.relative_to(GWY.resolve())
        except ValueError:
            return m.group(0)
        dest = ASSETS / "gwy" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copy2(src_path, dest)
        return m.group(0).replace(src, f"/paper-assets/gwy/{rel.as_posix()}")
    out = IMG_RE.sub(repl, text or "")
    return IMG_MD_RE.sub(repl, out)


def parse_xy_paper(path: Path) -> dict | None:
    """解析 xingcezhenti 的一卷（模块级）。"""
    text = path.read_text(encoding="utf-8", errors="ignore")
    fm = parse_frontmatter(text)
    if not fm.get("题数"):
        return None
    questions = []
    # XY 分模块卷的题头是「## 第 N 题」（可带 <sub> 考点），也可能是「### 第 N 题」
    chunks = Q_ANY_RE.split(text)
    # chunks[0]=前言, 之后 (num, body) 交替
    for i in range(1, len(chunks) - 1, 2):
        num = int(chunks[i])
        body = chunks[i + 1]
        m = SUB_RE.search(body)
        qid = m.group(1) if m else None
        kp_name = (m.group(2) or "").strip() if m else ""
        stem_part = body.split("- **A**")[0]
        stem_part = re.sub(r"<sub>.*?</sub>", "", stem_part, flags=re.S)
        stem = rewrite_images(strip_tags_keep_imgs(stem_part), path.parent)
        if not stem:
            continue
        options = []
        ok_keys = []
        for om in OPT_RE.finditer(body):
            key = opt_key(om)
            raw = om.group(4)
            if "✅" in raw:
                ok_keys.append(key)
                raw = raw.split("✅")[0]
            raw = raw.strip()
            options.append({"key": key, "text": rewrite_images(strip_tags_keep_imgs(raw), path.parent)})
        am = ANS_RE.search(body)
        if not am or len(options) < 2:
            continue
        ans = am.group(1)
        # 选项里的 ✅ 与「**答案**」不一致时以 ✅ 为准（多选题答案行可能只写一个字母）
        if ok_keys and "".join(sorted(set(ok_keys))) != ans:
            ans = "".join(sorted(set(ok_keys)))
        qtype = "multi_choice" if len(ans) > 1 else "single_choice"
        sm = SOL_RE_XY.search(body)
        analysis = clean_rich_text(rewrite_images(sm.group(1), path.parent)) if sm else ""
        paper_year = int(fm["年份"]) if fm.get("年份", "").isdigit() else None
        questions.append({
            "number": num, "qid": qid, "kp": kp_name, "stem": stem,
            "options": options, "answer": ans, "qtype": qtype, "analysis": analysis,
            "year": paper_year,
        })
    if not questions:
        return None
    materials = extract_materials(text, path)
    # 材料覆盖的题号（模块内题号）→ 题干指纹（跨源库稳定，用于建组与跨卷复用）
    fp_by_no = {q["number"]: fingerprint(q["stem"], q.get("options")) for q in questions}
    for m in materials:
        m["fps"] = [fp_by_no[n] for n in m.get("questions") or [] if n in fp_by_no]
    paper_name = fm.get("试卷") or path.stem
    region = norm_region(fm.get("地区") or "", paper_name)
    band = canon_band(xy_band(paper_name))
    return {
        "name": paper_name,
        "paper_name": paper_name,
        "region": region,
        "band": band,
        "year": int(fm["年份"]) if fm.get("年份", "").isdigit() else None,
        "module_dir": path.parent.name,
        "questions": questions,
        "materials": materials,
        "source": "gwy",
    }


def parse_kl_note(path: Path) -> dict | None:
    """解析 kaogongzhentizhengliu 的一篇深标题。"""
    text = path.read_text(encoding="utf-8", errors="ignore")
    fm = parse_frontmatter(text)
    qid = fm.get("qid")
    if not qid:
        return None
    parts = path.parts
    try:
        i = parts.index("10-真题")
        cat = parts[i + 2]
    except (ValueError, IndexError):
        cat = ""
    # 题干 / 选项 / 解析
    m_stem = re.search(r"###\s*题干\s*\n(.*?)(?=\n###)", text, re.S)
    m_opts = re.search(r"###\s*选项\s*\n(.*?)(?=\n###)", text, re.S)
    # 「官方解析」到下一个 ### 小节为止（含「### 给定材料」这一节）
    m_ans = re.search(r"###\s*官方解析\s*\n(.*?)(?=\n###|\n---|\n## |\Z)", text, re.S)
    if not m_stem or not m_opts:
        return None
    stem = rewrite_images(strip_tags_keep_imgs(m_stem.group(1)), path.parent)
    if not stem:
        return None
    options = []
    ok_keys = []
    for line in m_opts.group(1).splitlines():
        om = OPT_RE.match(line.strip())
        if not om:
            continue
        key = opt_key(om)
        raw = om.group(4)
        if "✅" in raw:
            ok_keys.append(key)
            raw = raw.split("✅")[0]
        options.append({"key": key, "text": rewrite_images(strip_tags_keep_imgs(raw.strip()), path.parent)})
    if not options:
        return None
    if not ok_keys:
        return None
    ans = "".join(sorted(set(ok_keys)))
    qtype = "multi_choice" if len(ans) > 1 else "single_choice"
    analysis = ""
    if m_ans:
        analysis = strip_md_headings(clean_rich_text(rewrite_images(m_ans.group(1), path.parent)))
    # 给定材料（资料分析共享材料）→ 单独抓出来，供建题组
    m_mat = re.search(r"###\s*给定材料\s*\n(.*?)(?=\n###|\n---|\n## |\Z)", text, re.S)
    material = ""
    if m_mat:
        material = clean_rich_text(rewrite_images(m_mat.group(1), path.parent))
    # 深度笔记：推理链 / 最快解法 / 易错点 / 母题抽象
    deep = {}
    for key in ("问法模型", "推理链", "最快解法", "易错点", "母题抽象"):
        mm = re.search(rf"##\s*{key}\s*\n(.*?)(?=\n##\s|\Z)", text, re.S)
        if mm:
            deep[key] = strip_tags(mm.group(1))
    return {
        "qid": qid,
        "category": cat,
        "kp": fm.get("考点") or "",
        "paper": fm.get("试卷") or "",
        "region": fm.get("地区") or "",
        "year": int(fm["年份"]) if fm.get("年份", "").isdigit() else None,
        "stem": stem,
        "options": options,
        "answer": ans,
        "qtype": qtype,
        "analysis": analysis,
        "material": material,
        "deep": deep,
        "source": "gwy",
    }


def parse_pz_paper(path: Path) -> dict | None:
    """解析 gwy-zhenti 的整卷（行测/申论）。

    整卷的选项写成裸行 `A. ①②`（无 `- ` 前缀），答案在 <details> 里的
    「参考答案（粉笔题库参考内容）」段落，解析在「**解析**」之后。
    概览表给出「模块 → 题号区间」，用于把题挂到正确的六大模块下。
    """
    text = path.read_text(encoding="utf-8", errors="ignore")
    fm = parse_frontmatter(text)
    subject = fm.get("科目") or ""
    if subject != "行测":
        return None
    year = int(fm["年份"]) if fm.get("年份", "").isdigit() else None
    region = norm_region(fm.get("地区") or "", path.stem)
    band = canon_band(pz_band(path))
    # 统一卷名：原来 PZ 卷在库里叫「省考/江西/2026/行测-统考」（路径），
    # 与 XY 的「2026年江西省公务员录用考试《行测》题（网友回忆版）」两套风格混排，
    # 模考列表既难看又难认（同一场考试还会出现两张卷）→ 统一成「年份 + 地区 + 卷型」。
    full_name = paper_display_name(year, region, band)
    # 概览表：| 政治理论 | 20 | 1–20 | → 题号区间 → 模块
    ranges: list[tuple[int, int, str]] = []
    for m in re.finditer(r"^\|\s*([^|]+?)\s*\|\s*\d+\s*\|\s*(\d+)\s*[–\-—]\s*(\d+)\s*\|", text, re.M):
        mod_name = m.group(1).strip()
        if mod_name in ("题型模块", "合计"):
            continue
        ranges.append((int(m.group(2)), int(m.group(3)), mod_name))

    def module_of(num: int) -> str:
        for lo, hi, nm in ranges:
            if lo <= num <= hi:
                return nm
        return ""

    # 少选计分口径（按官方模块说明判定）——写进 raw.partial_credit，
    # 判分只读这个字段（app/core/grading_objective.py 是唯一判分入口）。
    # 口径见 fix_gongkao_multi_choice_grading.py：none / proportional / half。
    instr: dict[str, str] = {}
    for m in re.finditer(r"^\-\s+\*\*(.+?)\*\*（\d+题）\s*(.*)$", text, re.M):
        instr[m.group(1).strip()] = m.group(2).strip()

    def penalty_of(mod_name: str) -> str | None:
        """该官方模块的少选口径；没写明细则 → None（落库后按历史默认）。"""
        rule = instr.get(mod_name or "", "")
        if "少选按比例" in rule:
            return "proportional"
        if "少选" in rule and ("不得分" in rule or "不给分" in rule):
            return "none"
        return None

    # 少数卷没有概览表（上海2017/北京2025/江苏2024-C），
    # 但题头带 <sub>模块名</sub> → 用它兜底认模块，否则这些题全落「历年真题」杂模块。
    sub_modules: dict[int, str] = {}
    for m in re.finditer(r"(?m)^#{2,3}\s*第\s*(\d+)\s*题\s*<sub>(.*?)</sub>", text):
        hint = re.sub(r"^qid\s*\d+\s*·?\s*", "", m.group(2).strip())
        if hint:
            sub_modules[int(m.group(1))] = hint

    # 资料分析共享材料：## 材料 N 块 → 覆盖其后、下一个材料块之前的题
    # （结构固定：材料块在前，其后跟 5~6 道引用该材料的题）
    materials = extract_materials(text, path)

    questions = []
    chunks = Q_ANY_RE.split(text)
    for i in range(1, len(chunks) - 1, 2):
        num = int(chunks[i])
        body = chunks[i + 1]
        # 题头后面的 <sub>qid 123 · 题型</sub> 是题库元信息，不是题干
        body = re.sub(r"<sub>.*?</sub>", "", body, flags=re.S)
        # 题干：到第一个选项行或 details 为止
        stem_part = PZ_STEM_CUT_RE.split(body)[0]
        stem = rewrite_images(strip_tags_keep_imgs(stem_part), path.parent)
        if not stem:
            continue
        # 选项：裸行 A. / B. …（到 details 前）；少数卷用 markdown 行 `- **A**. …`
        # 或独立加粗行 `**A**. …`
        opt_block = body.split("<details>")[0]
        options = []
        seen_keys = set()
        for pat in (PZ_OPT_BARE_RE, PZ_OPT_MD_RE, PZ_OPT_BOLD_RE):
            for om in pat.finditer(opt_block):
                key = om.group(1)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                options.append({
                    "key": key,
                    "text": rewrite_images(strip_tags_keep_imgs(om.group(2).strip()), path.parent),
                })
        options.sort(key=lambda o: o["key"])
        if len(options) < 2:
            continue
        # 答案：<details> 里的「参考答案…」段落（可能是单字母或多字母，如 "AD"）
        am = re.search(r"\*\*参考答案[^*]*\*\*\s*\n\s*([A-E](?:\s*[、,，]?\s*[A-E])*)\b", body)
        if not am:
            am = re.search(r"\*\*答案\*\*\s*[:：]\s*([A-E](?:\s*[、,，]?\s*[A-E])*)", body)
        if not am:
            continue
        ans_raw = re.sub(r"[^A-E]", "", am.group(1).upper())
        # 多答案 → 多选题（行测少见但存在，如「AD」）；单答案 → 单选
        qtype = "multi_choice" if len(ans_raw) > 1 else "single_choice"
        sm = re.search(r"\*\*解析\*\*\s*\n(.*?)(?=\n\*\*考点\*\*|\n\*\*来源\*\*|\n</details>)", body, re.S)
        analysis = clean_rich_text(rewrite_images(sm.group(1), path.parent)) if sm else ""
        km = re.search(r"\*\*考点\*\*\s*[:：]\s*(.+)", body)
        mod_name = module_of(num) or sub_modules.get(num, "")
        questions.append({
            "number": num, "qid": None, "kp": (km.group(1).strip() if km else ""),
            "stem": stem, "options": options, "answer": ans_raw, "qtype": qtype,
            "analysis": analysis, "year": year,
            "module_name": mod_name,
            # 少选计分口径（多选题才需要）：none / proportional / None=未写明
            "penalty": penalty_of(mod_name) if qtype == "multi_choice" else None,
        })
    if not questions:
        return None
    return {
        "name": full_name, "year": year, "region": region, "band": band,
        "subject": subject, "questions": questions, "materials": materials,
        "source": "gwy",
    }


def merge_same_event_papers(papers: list[dict]) -> list[dict]:
    """把同一场考试的多份源卷合并成一张卷。

    XY（xingcezhenti）与 PZ（gwy-zhenti）都收录了 2025/2026 的行测真题，
    同一场考试在两个库各有一份「网友回忆版」，题重叠 90%+ 但互有出入。
    之前直接建成两张卷 → 模考列表里同一场考试出现两次（江西 2026 两张卷、
    国考 2026 副省级两张卷…），用户看着像出 bug。

    合并规则：按「年份 + 地区 + 卷型」分组，组内题按题干指纹去重取并集，
    同一道题保留先出现的那份（题号取该卷的题号）。
    """
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for p in papers:
        ev = p.get("event")
        if not ev or not ev[0]:
            groups[("__solo__", id(p))].append(p)
        else:
            groups[ev].append(p)
    out: list[dict] = []
    for ev, lst in groups.items():
        # 组内合并（单卷也要走一遍，统一产出 sections / materials）
        merged_q: list[dict] = []
        seen_fp: set[str] = set()
        for p in lst:
            for q in p.get("questions") or []:
                fp = fingerprint(q["stem"], q.get("options"))
                if fp in seen_fp:
                    continue
                seen_fp.add(fp)
                qq = dict(q)
                qq["fp"] = fp
                merged_q.append(qq)
        # 重排卷内题号（连续）
        for i, q in enumerate(merged_q, start=1):
            q["number"] = i
        # 分区：以「概览表模块区间」为准（PZ 的 module_name 是官方六模块口径，
        # XY 的文件夹分类偶有偏差，如上海卷把时政题放进「常识判断」文件夹）。
        # 只有 PZ 没有的题才回落到 XY 的文件夹分类。
        pz_mod_by_fp: dict[str, str] = {}
        for p in lst:
            for q in p.get("questions") or []:
                mc = pz_module_code(q.get("module_name") or "")
                if mc:
                    pz_mod_by_fp.setdefault(
                        q.get("fp") or fingerprint(q["stem"], q.get("options")), mc
                    )
        by_mod: dict[str, list[dict]] = defaultdict(list)
        for q in merged_q:
            fp = q.get("fp") or fingerprint(q["stem"], q.get("options"))
            mc = pz_mod_by_fp.get(fp) or q.get("module_code") or "gw_real"
            q["module_code"] = mc
            by_mod[mc].append(q)
        order = [c for _d, c, _n in MODULES] + ["gw_real"]
        sections = []
        for mc in order:
            if by_mod.get(mc):
                sections.append({
                    "code": mc, "name": MODULES_NAME.get(mc, "历年真题"),
                    "questions": by_mod[mc],
                })
        for mc, qs in by_mod.items():
            if mc not in order:
                sections.append({
                    "code": mc, "name": MODULES_NAME.get(mc, "历年真题"), "questions": qs,
                })
        # 共享材料：同一材料在 XY（纯图片）与 PZ（图片+表格文字）里文本不同，
        # 内容指纹对不上 → 改用「该材料覆盖的题目指纹集合」作为身份：
        # 同一场考试里，两份源卷的材料覆盖的是同一批题 → 天然对得上。
        #
        # 注意：源卷里存在同一道题重复出现（江西 2026 的第 114 题与第 125 题
        # 题干完全相同），会让两份材料的指纹集合出现 1 题的重叠 →
        # 不能用「有交集就算同一份」，要按 Jaccard 相似度择优匹配。
        materials: list[dict] = []
        fp_to_new_no: dict[str, int] = {q["fp"]: q["number"] for q in merged_q}
        for p in lst:
            src_fp_by_no: dict[int, str] = {}
            for q in p.get("questions") or []:
                src_fp_by_no.setdefault(
                    q.get("number") or 0,
                    q.get("fp") or fingerprint(q["stem"], q.get("options")),
                )
            for m in p.get("materials") or []:
                nums: list[int] = []
                fps: set[str] = set()
                for on in m.get("questions") or []:
                    fp = src_fp_by_no.get(on)
                    if fp and fp in fp_to_new_no:
                        nums.append(fp_to_new_no[fp])
                        fps.add(fp)
                if not nums:
                    continue
                # 找最相似的一份已有材料（Jaccard）
                best = None
                best_score = 0.0
                for rec in materials:
                    inter = len(rec["fps"] & fps)
                    if not inter:
                        continue
                    union = len(rec["fps"] | fps)
                    score = inter / union if union else 0.0
                    if score > best_score:
                        best, best_score = rec, score
                if best is not None and best_score >= 0.5:
                    best["questions"] = sorted(set(best["questions"]) | set(nums))
                    best["fps"] |= fps
                    if len(m["material"]) > len(best["material"]):
                        best["material"] = m["material"]
                    continue
                materials.append({
                    "no": m["no"], "material": m["material"],
                    "questions": sorted(set(nums)), "fps": fps,
                })
        base = lst[0]
        out.append({
            "name": base["name"],
            "year": base.get("year"),
            "region": base.get("region"),
            "module_code": "gw_real",
            "questions": merged_q,
            "materials": materials,
            "sections": sections,
            "source": "gwy",
        })
    return out


def ensure_subject(session) -> Subject:
    sub = session.scalar(select(Subject).where(Subject.code == SUBJECT_CODE))
    if sub is None:
        sub = Subject(code=SUBJECT_CODE, name=SUBJECT_NAME, track=TRACK)
        session.add(sub)
        session.flush()
    else:
        sub.track = TRACK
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
    with SessionLocal() as session:
        subject = ensure_subject(session)
        session.flush()

        mods = {}
        sort = 10
        for _dir, code, name in MODULES:
            mods[code] = ensure_module(session, subject, code, name, sort)
            sort += 10
        for code, name in FIXED_MODULES:
            mods[code] = ensure_module(session, subject, code, name, sort)
            sort += 10
        # 申论是独立科目（subject=shenlun）：行测科目下的 gw_shenlun 模块是历史残留，清掉
        stale = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == "gw_shenlun")
        )
        if stale is not None:
            session.query(Question).filter(Question.module_id == stale.id).delete(
                synchronize_session=False
            )
            session.query(Module).filter(Module.id == stale.id).delete(
                synchronize_session=False
            )
            session.flush()
        print(f"模块: {list(mods)}")

        if reset:
            old_ids = list(session.scalars(
                select(Question.id).where(Question.source_note.like("gwy:%"))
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
                # 依赖题目的用户数据也要清，否则删题撞外键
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
                # 错题记忆卡：ref_id 指向 question_id（无外键，靠应用层约束）
                wrong_card_ids = list(session.scalars(
                    select(ReviewCard.id).where(
                        ReviewCard.card_type == "wrong_question",
                        ReviewCard.ref_id.in_(old_ids),
                    )
                ).all())
                if wrong_card_ids:
                    # 复习流水有外键指向 review_cards → 先删流水再删卡
                    session.execute(
                        ReviewLog.__table__.delete().where(
                            ReviewLog.card_id.in_(wrong_card_ids)
                        )
                    )
                    session.execute(
                        ReviewCard.__table__.delete().where(
                            ReviewCard.id.in_(wrong_card_ids)
                        )
                    )
                session.query(Question).filter(Question.id.in_(old_ids)).delete(
                    synchronize_session=False
                )
            for p in session.scalars(select(Paper).where(Paper.source == "gwy")).all():
                session.execute(PaperSection.__table__.delete().where(
                    PaperSection.paper_id == p.id
                ))
                # 模考记录挂卷：删卷前先删记录（含其作答）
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
                session.execute(PaperGenJob.__table__.delete().where(
                    PaperGenJob.paper_id == p.id
                ))
                session.query(Paper).filter(Paper.id == p.id).delete(synchronize_session=False)
            # 行测共享材料题组（gtype=gwy_data）：整卷重建时旧组也要清，
            # 否则组会挂到已删的题上（组内题被删 → 组变孤儿 → 前端渲染空材料）。
            for g in session.scalars(
                select(QuestionGroup).where(
                    QuestionGroup.extra["gtype"].astext == "gwy_data"
                )
            ).all():
                session.query(QuestionGroup).filter(QuestionGroup.id == g.id).delete(
                    synchronize_session=False
                )
            session.flush()
            print(f"已清公考旧题 {len(old_ids)} 道")

        # ---------- 收集题目（指纹去重，先到先得） ----------
        pool: dict[str, dict] = {}   # 指纹 → 题
        kp_pool: dict[str, set] = defaultdict(set)  # 指纹 → 考点名集合
        papers: list[dict] = []

        def offer(rec: dict, module_code: str):
            fp = fingerprint(rec["stem"], rec.get("options"))
            if fp in pool:
                if rec.get("kp"):
                    kp_pool[fp].add(rec["kp"])
                # 深标库的分析更丰富 → 覆盖
                if rec.get("deep") and not pool[fp].get("deep"):
                    pool[fp].update(rec)
                    pool[fp]["module_code"] = module_code
                # 题干带图的版本优先（图形推理/资料分析题的配图不能丢）
                if "<img" in (rec.get("stem") or "") and "<img" not in (pool[fp].get("stem") or ""):
                    keep_kp = kp_pool[fp]
                    pool[fp].update(rec)
                    pool[fp]["module_code"] = module_code
                    kp_pool[fp] = keep_kp
                return
            rec["fp"] = fp
            rec["module_code"] = module_code
            pool[fp] = rec
            if rec.get("kp"):
                kp_pool[fp].add(rec["kp"])

        # 1) 深标库（题量最大、含考点与深度笔记）
        n_kl = 0
        for f in sorted(KL.glob("10-真题/**/*.md")):
            if limit and n_kl >= limit:
                break
            rec = parse_kl_note(f)
            if not rec:
                continue
            mc = KL_CATEGORY_TO_MODULE.get(rec["category"], "gw_reason")
            offer(rec, mc)
            n_kl += 1
        print(f"深标库解析 {n_kl} 篇")

        # 2) xingcezhenti（按模块分卷）：同一套卷的 6 个模块文件合并成一张整卷
        #    （单模块文件只含该模块题，直接当卷会让「30 题」冒充整卷）
        xy_by_paper: dict[str, list[dict]] = defaultdict(list)
        for f in sorted(XY.glob("0*/*.md")):
            rec = parse_xy_paper(f)
            if not rec:
                continue
            xy_by_paper[rec["paper_name"]].append(rec)
        n_xy = 0
        for paper_name, mod_recs in xy_by_paper.items():
            # 按模块目录顺序（01→06）拼题号：整卷题号要连续
            mod_recs.sort(key=lambda r: [c for d, c, _ in MODULES].index(
                next(c for d, c, _ in MODULES if d == r["module_dir"])
            ))
            merged: list[dict] = []
            # 材料块里的题号是「模块内题号」，合并成整卷后要重映射。
            # 每个模块各自一套题号（各模块都从「第 1 题」开始）→ 必须按模块分别记映射。
            mod_remaps: list[dict[int, list[int]]] = []
            for r in mod_recs:
                dir_code = next((c for d, c, _ in MODULES if d == r["module_dir"]), "gw_reason")
                remap: dict[int, list[int]] = {}
                for q in r["questions"]:
                    q = dict(q)
                    q["module_code"] = dir_code
                    old_no = q.get("number")
                    q["number"] = len(merged) + 1   # 重新编号，保证整卷题号连续
                    if old_no is not None:
                        remap.setdefault(old_no, []).append(q["number"])
                    merged.append(q)
                mod_remaps.append(remap)
            for q in merged:
                offer(q, q["module_code"])
            # 共享材料：把模块内题号换成整卷题号
            xy_materials: list[dict] = []
            for r, remap in zip(mod_recs, mod_remaps):
                for m in r.get("materials") or []:
                    nums: list[int] = []
                    for on in m.get("questions") or []:
                        nums.extend(remap.get(on, []))
                    if not nums:
                        continue
                    xy_materials.append({
                        "no": m["no"], "material": m["material"], "questions": sorted(nums),
                    })
            e = mod_recs[0]
            papers.append({
                "event": (e["year"], e["region"], e.get("band") or ""),
                "name": paper_display_name(e["year"], e["region"], e.get("band") or ""),
                "year": e["year"], "region": e["region"],
                "module_code": "gw_real", "questions": merged, "source": "gwy",
                "materials": xy_materials,
                "sections": [
                    {"code": c, "name": n, "questions": [q for q in merged if q["module_code"] == c]}
                    for _d, c, n in MODULES
                    if any(q["module_code"] == c for q in merged)
                ],
            })
            n_xy += 1
        print(f"行测分模块卷 {n_xy} 套（合并为整卷）")

        # 3) gwy-zhenti 整卷（国考 + 省考，组模考卷）
        n_pz = 0
        for f in sorted(PZ.glob("**/行测*.md")):
            rec = parse_pz_paper(f)
            if not rec:
                continue
            for q in rec["questions"]:
                mc = pz_module_code(q.get("module_name") or "") or "gw_real"
                offer(q, mc)
            papers.append({
                "event": (rec["year"], rec["region"], rec.get("band") or ""),
                "name": rec["name"], "year": rec["year"], "region": rec["region"],
                "module_code": "gw_real", "questions": rec["questions"],
                "materials": rec.get("materials") or [], "source": "gwy",
            })
            n_pz += 1
        print(f"整卷 {n_pz} 套")

        # 4) 同场考试合并：XY 与 PZ 收录了同一场考试的两个回忆版（题重叠 90%+），
        #    直接建两张卷 → 模考列表里同一场考试出现两次，用户看着像出 bug。
        #    这里按「年份 + 地区 + 卷型」把同一场考试的题并成一张卷（题去重后取并集）。
        papers = merge_same_event_papers(papers)
        print(f"合并同场考试后: {len(papers)} 套")

        print(f"去重后题目: {len(pool)} 道")

        # ---------- 考点 ----------
        kp_names = sorted({n for s in kp_pool.values() for n in s if n})
        kp_rows = {}
        for i, name in enumerate(kp_names, 1):
            kp = session.scalar(
                select(KnowledgePoint).where(
                    KnowledgePoint.module_id == mods["gw_reason"].id,
                    KnowledgePoint.name == name,
                )
            )
            if kp is None:
                kp = KnowledgePoint(
                    module_id=mods["gw_reason"].id,
                    code=f"gw_kp_{i:04d}",
                    name=name[:128],
                    sort=i,
                )
                session.add(kp)
                session.flush()
            kp_rows[name] = kp
        print(f"考点 {len(kp_rows)} 个")

        # ---------- 题目入库 ----------
        created = skipped = 0
        qid_by_fp = {}
        # 共享材料题组：材料内容指纹 → QuestionGroup（同一材料被多省卷共用 → 复用同一组）
        group_by_mat_fp: dict[str, QuestionGroup] = {}
        for fp, rec in pool.items():
            src = f"gwy:{fp}"
            existing = session.scalar(select(Question).where(Question.source_note == src))
            if existing is not None:
                qid_by_fp[fp] = existing.id
                skipped += 1
                continue
            mod = mods.get(rec.get("module_code")) or mods["gw_real"]
            options = [{"key": o["key"], "text": o["text"]} for o in rec["options"]]
            deep = rec.get("deep") or {}
            structured = None
            if deep:
                structured = {
                    "core": deep.get("母题抽象") or deep.get("问法模型") or "",
                    "trap": deep.get("易错点") or "",
                    "model": deep.get("问法模型") or "",
                    "chain": deep.get("推理链") or "",
                    "fastest": deep.get("最快解法") or "",
                }
            row = Question(
                module_id=mod.id,
                qtype=rec.get("qtype") or "single_choice",
                number=rec.get("number"),
                stem=rec["stem"],
                options=options,
                answer=rec["answer"],
                analysis=rec.get("analysis") or None,
                structured_analysis=structured,
                year=rec.get("year"),
                score=1.0,
                source_note=src,
                raw={
                    "qid": rec.get("qid"),
                    "paper": rec.get("paper") or rec.get("name"),
                    "region": rec.get("region"),
                    "kp": sorted(kp_pool.get(fp, [])),
                    "deep": bool(deep),
                    # 少选计分口径（多选才有）：none / proportional；
                    # 源卷没写明细则 → 不写这个字段（判分按历史默认）
                    **({"partial_credit": rec["penalty"]} if rec.get("penalty") else {}),
                },
            )
            session.add(row)
            session.flush()
            qid_by_fp[fp] = row.id
            for kname in kp_pool.get(fp, []):
                kp = kp_rows.get(kname)
                if kp is not None:
                    session.execute(question_knowledge_point.insert().values(
                        question_id=row.id, knowledge_point_id=kp.id
                    ))
            created += 1
            if created % 2000 == 0:
                session.commit()
                print(f"  已入库 {created} 道…")
        session.commit()
        print(f"题目：新建 {created} · 跳过 {skipped}")

        # ---------- 试卷 ----------
        # 试卷：一张 paper 多个 section（按模块分段），题挂到对应 section
        npaper = 0
        for p in papers:
            if session.scalar(select(Paper).where(Paper.source == "gwy", Paper.name == p["name"])):
                continue
            # 分区统一用合并后的 sections（按官方六模块口径）
            # 每项记 (module_code, [(卷内题号, question_id), ...])
            sections: list[tuple[str, list[tuple[int, int]]]] = []
            for sec in p.get("sections") or []:
                items: list[tuple[int, int]] = []
                seen = set()
                for q in sec["questions"]:
                    fp = q.get("fp") or fingerprint(q["stem"], q.get("options"))
                    qid = qid_by_fp.get(fp)
                    if qid and qid not in seen:
                        seen.add(qid)
                        items.append((q.get("number") or 0, qid))
                if items:
                    sections.append((sec["code"], items))
            if not sections:
                continue
            n_q = sum(len(q) for _c, q in sections)
            # 整卷满分 = 题数（行测每题 1 分）；源卷收录不全时按实际题数给分，
            # 不再硬写 100 分（否则卷面显示「30 题 · 100 分」自相矛盾）。
            paper = Paper(
                name=p["name"][:128],
                year=p["year"] or 2020,
                subject_id=subject.id,
                duration_minutes=120,
                total_score=float(n_q),
                source="gwy",
            )
            session.add(paper)
            session.flush()
            sort_i = 0
            # 共享材料题组：材料内容指纹 → QuestionGroup（同一材料被多省卷共用 → 复用同一组）
            # 注意：材料题组按「内容指纹」复用后，一份卷里的材料号 1/2/3 可能对应不同的组，
            # 所以挂载时按「题号 → 题组」逐题查，不能按材料号反查。
            mat_groups: dict[str, QuestionGroup] = {}
            qno_to_group: dict[int, int] = {}
            for m in p.get("materials") or []:
                mq = m.get("questions") or []
                if not mq:
                    continue
                mat_fp = material_fingerprint(m["material"])
                if not mat_fp:
                    continue
                g = mat_groups.get(mat_fp) or group_by_mat_fp.get(mat_fp)
                if g is None:
                    g = QuestionGroup(
                        module_id=mods["gw_data"].id,
                        year=p["year"],
                        title=f"资料分析 材料 {m['no']}",
                        material=m["material"],
                        material_format="md",
                        extra={"gtype": "gwy_data", "source": "gwy"},
                    )
                    session.add(g)
                    session.flush()
                    group_by_mat_fp[mat_fp] = g
                mat_groups[mat_fp] = g
                for qnum in mq:
                    qno_to_group[qnum] = g.id
            for mc, qitems in sections:
                section = PaperSection(
                    paper_id=paper.id, module_id=mods[mc].id,
                    name=mods[mc].name, sort=sort_i,
                    instructions="单项选择题，每题 1 分。从 A/B/C/D 中选择最恰当的一项。",
                )
                session.add(section)
                session.flush()
                for j, (qnum, qid) in enumerate(qitems):
                    session.add(PaperQuestion(
                        question_id=qid, section_id=section.id, sort=j,
                        group_id=qno_to_group.get(qnum),
                    ))
                sort_i += 1
            npaper += 1
            if npaper % 100 == 0:
                session.commit()
                print(f"  已建卷 {npaper} 套…")
        session.commit()
        print(f"试卷：新建 {npaper} 套")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    main(args.reset, args.limit)
