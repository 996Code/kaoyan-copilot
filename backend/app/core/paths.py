"""项目根目录定位（本地源码布局 / 容器布局通用）。

背景（2026-12-26）
------------------
素材目录（`data/assets/`）在两种布局下位置不同：

  * 本地源码：`<root>/backend/app/core/xxx.py` → 素材在 `<root>/data/assets/`
  * 容器：    `/app/app/core/xxx.py`            → 素材在 `/app/data/assets/`
    （Dockerfile 把前端产物 COPY 到 `/app/frontend/dist`；`deploy.sh` 用
     `-v <host>/data/assets:/app/data/assets:ro` 把宿主素材目录挂进来）

早先各素材模块各自写死 `Path(__file__).resolve().parents[3]`：

  * 本地对（`parents[3]` = 仓库根）✓
  * 容器里 `/app/app/core/xxx.py` 的 `parents[3]` = `/` → 素材目录算成
    **`/data/assets/soft`** → 拉图脚本把图下载到**根本没人挂载**的目录，
    页面上的图永远 404（2026-12-26 部署链路审计发现）。

统一改成按「有没有 frontend 子目录」判断（容器里有 `/app/frontend`，
本地 `backend/frontend` 不存在）→ 与 `app/main.py` 的 `PROJECT_ROOT` 口径一致。

用法
----
    from app.core.paths import project_root
    asset_dir = project_root() / "data" / "assets" / "soft"
"""

from __future__ import annotations

from pathlib import Path


def project_root(module_file: Path | str | None = None) -> Path:
    """项目根目录。

    `module_file` 只给测试用（默认取本模块自身的位置）：

      * `module_file` 指向 `<root>/backend/app/core/x.py` → 返回 `<root>`
      * `module_file` 指向 `/app/app/core/x.py`（且 `/app/frontend` 存在）
        → 返回 `/app`
    """
    here = Path(module_file or __file__).resolve()
    # <root>/backend/app/core/x.py → parents[2] = <root>/backend
    backend = here.parents[2]
    # 容器布局：/app/frontend 存在 → 根就是 /app（= backend）
    if (backend / "frontend").is_dir():
        return backend
    # 本地布局：backend/frontend 不存在 → 根是 backend 的上一级
    return backend.parent


def assets_dir(module_file: Path | str | None = None) -> Path:
    """素材根目录 `data/assets/`（后端以 `/paper-assets` 挂载它）。"""
    return project_root(module_file) / "data" / "assets"
