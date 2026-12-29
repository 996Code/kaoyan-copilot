"""软考配图本地化（`app/core/soft_assets.py`）的判据单测。

覆盖 2026-12-26 移动端页面评审时实测到的几类真问题：

  * 上游网规师客观题的**选项**用「[图片: <url>]」这种方括号写法，
    而上游清洗只处理了行首的「图片：<url>」那一支 →
    本地化后残留成 `[图片: ![](/paper-assets/soft/xxx.jpg)]`，
    页面上会显示一行「[图片:」的字样（学生看到的不是题，是垃圾字符）；
  * 同一个外链 URL 的两种形态（带 / 不带 chaiding 的 `-ruankao` 后缀）
    必须落到**同一个**素材文件 —— 否则下载了一份、库里引用另一份 → 404；
  * 改写必须**幂等**（管线第 12 步每次部署都跑）。

用例都是上游真实数据里的片段（可回溯到具体期次）。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import soft_assets as sa  # noqa: E402

# 网规师 2024 下半年第 55 题（PERT 期望工期）的四个选项
_BRACKET_URL = (
    "https://www.rkpass.cn/ruankao_work_version_0103/userfile/image/"
    "wlghsjs-11-x-s-65-3.jpg"
)


# ---------------------------------------------------------------- 方括号写法


def test_bracket_label_is_stripped():
    """`[图片: <url>]` → 只剩可渲染的 markdown 图片，方括号壳子要拆掉。"""
    out, changed = sa.rewrite_images(f"[图片: {_BRACKET_URL}]")
    assert changed > 0
    assert out.startswith("![](/paper-assets/soft/")
    assert "图片" not in out
    assert "[图片" not in out


def test_bracket_label_already_localized_is_stripped():
    """本地化过的形态 `[图片: ![](站内路径)]` 也要把壳子拆掉（幂等收尾）。"""
    inner = "![](/paper-assets/soft/1c2d244016149667.jpg)"
    out, _ = sa.rewrite_images(f"[图片: {inner}]")
    assert out == inner
    assert "图片" not in out


def test_rewrite_is_idempotent():
    """管线第 12 步每次部署都跑 → 改写必须幂等。"""
    once, _ = sa.rewrite_images(f"[图片: {_BRACKET_URL}]")
    twice, changed = sa.rewrite_images(once)
    assert twice == once
    assert changed == 0


def test_embed_also_handles_bracket_form():
    """`embed()`（案例重建时用）同样要处理方括号那一支。"""
    out = sa.embed(f"[图片: {_BRACKET_URL}]")
    assert out.startswith("![](/paper-assets/soft/")
    assert "图片" not in out


def test_strip_images_removes_bracket_form():
    """生成 rubric 采分点时要连图片一起删干净。"""
    out = sa.strip_images(f"题干\n[图片: {_BRACKET_URL}]\n尾注")
    assert "图片" not in out
    assert "http" not in out
    assert "题干" in out and "尾注" in out


# ---------------------------------------------------------------- 命名口径


def test_same_image_two_url_forms_share_one_hash():
    """chaiding 的两种 URL 形态（带/不带 `-ruankao`）→ 同一个素材文件。"""
    a = "https://image-t.chaiding.com/ruankao/xxx.jpg-ruankao"
    b = "https://image-t.chaiding.com/ruankao/xxx.jpg"
    assert sa.url_hash(a) == sa.url_hash(b)
    assert sa.public_src(a) == sa.public_src(b)


def test_filename_with_parenthesis_is_kept():
    """上游文件名带括号（`q9(1).jpg`）→ 不能被正则吃掉右括号。"""
    u = "https://www.rkpass.cn/ruankao_work_version_0103/userfile/image/q9(1).jpg"
    assert sa.urls_in(f"图片：{u}") == [u]


def test_space_before_extension_is_encoded():
    """扩展名前有空格（上游 PDF 抽取残留）→ 规范化时转 %20。"""
    u = "https://www.rkpass.cn/ruankao_work_version_0103/userfile/image/wlghsjs-09-x-x-1-1 .jpg"
    assert "%20" in sa.canonical_url(u)


def test_public_src_keeps_internal_path_untouched():
    """已经是站内路径的，重复改写不能动它。"""
    p = "/paper-assets/soft/1c2d244016149667.jpg"
    assert sa.public_src(p) == p
