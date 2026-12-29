"""考试域配置接口：公开可访问 + 下发考试日期。"""
from tests.conftest import make_user


def test_tracks_list_is_public(client):
    """登录页在登录前就要显示各域的科目与考试日期 → 接口必须公开。"""
    res = client.get("/api/tracks")
    assert res.status_code == 200, res.text
    body = res.json()
    keys = {t["key"] for t in body["tracks"]}
    assert {"kaoyan", "gaoxiang", "chuji", "gongkao"} <= keys


def test_tracks_includes_exam_date(client):
    res = client.get("/api/tracks")
    assert res.status_code == 200
    kaoyan = next(t for t in res.json()["tracks"] if t["key"] == "kaoyan")
    # 考研域有考试日期（前端顶栏倒计时读它，不再写死）
    assert kaoyan["exam_date"]
    # 科目里也带日期字段
    assert all("exam_date" in s for s in kaoyan["subjects"])


def test_tracks_one_public(client):
    res = client.get("/api/tracks/kaoyan")
    assert res.status_code == 200
    assert res.json()["key"] == "kaoyan"
