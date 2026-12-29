"""考试域配置接口：前端据此裁剪功能与科目，不需要在前端硬编码域判断。"""

from fastapi import APIRouter

from app.core.tracks import CATEGORIES, all_tracks, get_track

router = APIRouter(prefix="/api/tracks", tags=["tracks"])


@router.get("")
def list_tracks():
    """全部考试域配置（含各域科目与功能开关）。

    **公开接口**（不需登录）：登录页在选考试体系之前就要显示各域的考试日期
    与科目，前端据此拉一次权威配置（本地镜像只是兜底）。
    """
    tracks = [t.to_dict() for t in all_tracks()]
    return {
        "default": "kaoyan",
        "tracks": tracks,
        # 大类分组（登录页手风琴）：分类下挂各考试体系
        "categories": [
            {
                **c,
                "tracks": [t["key"] for t in tracks if t.get("category") == c["key"]],
            }
            for c in CATEGORIES
        ],
    }


@router.get("/{key}")
def one_track(key: str):
    return get_track(key).to_dict()
