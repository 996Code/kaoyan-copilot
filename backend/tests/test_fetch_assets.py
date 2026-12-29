"""配图素材链路（`app/core/fetch_net.py` + `scripts/fetch_soft_images.py`）单测。

钉死 2026-12-26 部署链路审计发现的三个问题：

  1. 拉图脚本**写死 Clash 代理** 127.0.0.1:7897 → 服务器上没有 Clash，
     每张图都 `Connection refused` → 服务器上的配图永远缺失；
  2. **公式图**（原卷选项就是一张公式图片）的来源 URL 不在 `ruankao_*.json`
     fixture 里 → 只扫 fixture 会漏掉这 21 张；
  3. 来源映射表里的文件名与 URL 对不上时**不能**照拉（否则素材文件名与
     站内路径对不上 → 404）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app.core import fetch_net, soft_assets  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "scripts" / "fixtures"


# ---------------------------------------------------------------- 出口选择


def test_no_proxy_env_means_direct(monkeypatch):
    """没配代理且本机 7897 不可达 → 直连（不挂代理）。"""
    for k in ("SOFT_FETCH_PROXY", "HTTPS_PROXY", "HTTPS_PROXY_URL",
              "HTTP_PROXY", "HTTP_PROXY_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(fetch_net, "_port_open", lambda *a: False)
    assert fetch_net.proxy_url() is None


def test_env_proxy_wins(monkeypatch):
    """`SOFT_FETCH_PROXY` 优先于内置默认值。"""
    monkeypatch.setenv("SOFT_FETCH_PROXY", "http://10.0.0.1:8888")
    assert fetch_net.proxy_url() == "http://10.0.0.1:8888"


def test_local_clash_is_used_when_reachable(monkeypatch):
    """本机 Clash 可达时用内置代理（更快）。"""
    for k in ("SOFT_FETCH_PROXY", "HTTPS_PROXY", "HTTPS_PROXY_URL",
              "HTTP_PROXY", "HTTP_PROXY_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(fetch_net, "_port_open", lambda *a: True)
    assert fetch_net.proxy_url() == fetch_net.DEFAULT_PROXY


def test_openers_always_include_a_direct_one():
    """**永远**要有直连兜底（代理挂了也能出图）。"""
    ops = fetch_net.openers()
    assert len(ops) >= 1
    # 直连 opener 不带 ProxyHandler
    assert any(
        not any(type(h).__name__ == "ProxyHandler" for h in op.handlers)
        for op in ops
    )


# ---------------------------------------------------------------- 来源映射表


def test_source_mapping_filenames_match_urls():
    """表里每个文件名都必须等于 url_hash(url)+ext(url)（否则拉下来也对不上）。"""
    data = json.loads(
        (FIXTURES / "soft_image_sources.json").read_text(encoding="utf-8")
    )
    sources = data["sources"]
    assert sources, "来源映射表不能为空"
    for name, url in sources.items():
        assert soft_assets.url_hash(url) + soft_assets.ext_of(url) == name, name


def test_needed_urls_include_source_mapping(monkeypatch):
    """拉图清单必须**包含**来源映射表里的 URL（公式图不在 fixture 里）。"""
    import fetch_soft_images as fsi

    urls = fsi.needed_urls()
    data = json.loads(
        (FIXTURES / "soft_image_sources.json").read_text(encoding="utf-8")
    )
    for url in data["sources"].values():
        assert url in urls


def test_source_mapping_mismatch_is_skipped(tmp_path, monkeypatch, capsys):
    """文件名与 URL 对不上的条目 → 跳过并提示（宁可少图也不错图）。"""
    import fetch_soft_images as fsi

    bad = tmp_path / "soft_image_sources.json"
    bad.write_text(
        json.dumps(
            {"sources": {"deadbeefdeadbeef.png": "https://example.com/a.png"}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(fsi, "SOURCES_FILE", bad)
    assert fsi.source_urls() == []
    assert "不符" in capsys.readouterr().out
