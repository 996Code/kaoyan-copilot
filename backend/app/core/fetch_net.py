"""素材下载用的网络出口（代理可选 + 直连兜底）。

背景（2026-12-26）
------------------
素材拉取脚本（`scripts/fetch_soft_images.py` / `fetch_gaoxiang_images.py`）
原先**写死**走 Clash 代理 `http://127.0.0.1:7897` —— 那台机器上有 Clash，
服务器上**没有** → 每次请求都 `Connection refused` → 一张图都拉不下来
（2026-12-26 部署链路审计发现）。

实测上游各镜像站**直连就能通**（2026-12-26 逐站验证）：

    image-t.chaiding.com        200
    files.lightsoft.tech        200
    www.rkpass.cn               200
    static.educity.cn           200
    ebook.qicoder.com           200
    doquestion.docdev.cn        404（该站已挂，靠回退镜像站兜底）

所以口径改成：**代理能用就走代理（更快），代理连不上就直连**。
代理地址从环境变量读（`SOFT_FETCH_PROXY` > `HTTPS_PROXY`/`HTTP_PROXY`），
读不到就不挂代理。
"""

from __future__ import annotations

import os
import socket
import urllib.error
import urllib.request

DEFAULT_PROXY = "http://127.0.0.1:7897"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


def proxy_url() -> str | None:
    """要用的代理地址（没有 → None，走直连）。

    优先级：`SOFT_FETCH_PROXY` > `HTTPS_PROXY` > `HTTP_PROXY` > 内置默认值
    （内置默认只在本机 7897 端口**确实可达**时才用）。
    """
    for key in ("SOFT_FETCH_PROXY", "HTTPS_PROXY", "HTTPS_PROXY_URL",
                "HTTP_PROXY", "HTTP_PROXY_URL"):
        v = (os.environ.get(key) or "").strip()
        if v:
            return v
    if _port_open("127.0.0.1", 7897):
        return DEFAULT_PROXY
    return None


def _port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    """端口是否可达（一次 TCP 握手）。"""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def openers() -> list[urllib.request.OpenerDirector]:
    """按优先级排好的 opener 列表（代理优先，其次直连）。

    下载时**逐个试**：第一个失败就换下一个 → 代理挂了不影响出图。

    直连那个必须显式给 `ProxyHandler({})` —— `build_opener()` 默认会塞一个
    「读环境变量」的 ProxyHandler 进来（`HTTPS_PROXY` 一设就走代理），
    那就不是直连了（服务器上环境变量里常常有代理 → 反而拉不到）。
    """
    out: list[urllib.request.OpenerDirector] = []
    p = proxy_url()
    if p:
        out.append(
            urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": p, "https": p}),
                urllib.request.HTTPRedirectHandler(),
            )
        )
    out.append(
        urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPRedirectHandler(),
        )
    )
    return out


def fetch(url: str, timeout: float = 30.0) -> tuple[bytes | None, str]:
    """下载一个 URL → (数据, 状态说明)。

    依次尝试各 opener；全部失败时返回 `(None, 最后一次的错误说明)`。
    """
    last = "?"
    for op in openers():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with op.open(req, timeout=timeout) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "")
            return data, (f"ok:{ctype}")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
    return None, last
