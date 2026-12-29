"""项目根目录定位（`app/core/paths.py`）的单测。

钉死 2026-12-26 发现的部署级 bug：素材模块各自写死
`Path(__file__).resolve().parents[3]`，在**容器布局**下算成 `/`，
素材目录落到 `/data/assets/soft` —— 而 `deploy.sh` 挂载的是
`/app/data/assets` → 拉下来的图没人看得到，页面配图永远 404。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import paths  # noqa: E402


def test_local_layout_resolves_repo_root():
    """本地源码布局：`<root>/backend/app/core/x.py` → `<root>`。"""
    fake = Path("/srv/kaoyan/backend/app/core/soft_assets.py")
    assert paths.project_root(fake) == Path("/srv/kaoyan")


def test_container_layout_resolves_app_dir(tmp_path, monkeypatch):
    """容器布局：`/app/app/core/x.py` + `/app/frontend` → `/app`（不是 `/`）。"""
    app = tmp_path / "app"
    (app / "app" / "core").mkdir(parents=True)
    (app / "frontend" / "dist").mkdir(parents=True)
    fake = app / "app" / "core" / "soft_assets.py"
    assert paths.project_root(fake) == app


def test_assets_dir_follows_project_root(tmp_path):
    """素材目录跟着根走 → 容器里是 `/app/data/assets`。"""
    app = tmp_path / "app"
    (app / "app" / "core").mkdir(parents=True)
    (app / "frontend").mkdir()
    fake = app / "app" / "core" / "x.py"
    assert paths.assets_dir(fake) == app / "data" / "assets"


def test_asset_modules_use_shared_paths():
    """三个素材模块的 `project_root()` 必须与 paths 口径一致。"""
    from app.core import ruankao_assets, scan_assets, soft_assets

    assert soft_assets.project_root() == paths.project_root(soft_assets.__file__)
    assert ruankao_assets.project_root() == paths.project_root(
        ruankao_assets.__file__
    )
    assert scan_assets.project_root() == paths.project_root(scan_assets.__file__)


def test_asset_modules_point_into_repo_data_dir():
    """真实布局下：素材目录落在仓库的 `data/assets/` 里（不是 `/data/assets`）。"""
    from app.core import soft_assets

    root = soft_assets.project_root()
    assert root.name != ""  # 必须是绝对路径
    assert soft_assets.asset_dir() == root / "data" / "assets" / "soft"
    assert not str(soft_assets.asset_dir()).startswith("/data/assets")
