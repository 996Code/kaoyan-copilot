"""考试域配置接口：前端据此裁剪功能与科目，不需要在前端硬编码域判断。"""

from fastapi import APIRouter, Depends

from app.core.auth import current_user
from app.core.tracks import CATEGORIES, all_tracks, get_track
from app.models.user import User

router = APIRouter(prefix="/api/tracks", tags=["tracks"])


@router.get("")
def list_tracks(user: User = Depends(current_user)):
    """全部考试域配置（含各域科目与功能开关）。"""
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
def one_track(key: str, user: User = Depends(current_user)):
    t = get_track(key)
    return t.to_dict()
