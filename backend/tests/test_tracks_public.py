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


def test_kaoyan_hero_follows_exam_date():
    """「距 20xx 考研初试」的年份 = 考试年份 + 1（初试 12 月、录取下一年）；已过/未配置不报过期年份。"""
    from datetime import date

    from app.core.tracks import kaoyan_hero

    today = date(2026, 12, 29)
    assert kaoyan_hero("2027-12-18", today) == "距 2028 考研初试"
    # 考试当天仍算本届
    assert kaoyan_hero("2026-12-29", today) == "距 2027 考研初试"
    assert kaoyan_hero("2026-12-19", today) == "考研备考"
    assert kaoyan_hero(None, today) == "考研备考"
    assert kaoyan_hero("bad", today) == "考研备考"


def test_tracks_hero_matches_exam_date(client):
    """接口下发的 hero 与 exam_date 同源：后台把考研日期设到 2027-12-18 → 「距 2028 考研初试」。"""
    admin = client.post("/api/auth/login", json={"username": "admin", "password": "kaoyan2026"}).json()
    headers = {"Authorization": f"Bearer {admin['token']}"}
    client.put("/api/admin/exam-dates", headers=headers, json={"track": "kaoyan", "exam_date": "2099-12-18"})
    try:
        kaoyan = next(t for t in client.get("/api/tracks").json()["tracks"] if t["key"] == "kaoyan")
        assert kaoyan["exam_date"] == "2099-12-18"
        assert kaoyan["hero"] == "距 2100 考研初试"
    finally:
        client.put("/api/admin/exam-dates", headers=headers, json={"track": "kaoyan", "exam_date": ""})
    # 其余域的 hero 仍是配置里的文案
    gaoxiang = next(t for t in client.get("/api/tracks").json()["tracks"] if t["key"] == "gaoxiang")
    assert gaoxiang["hero"] == "软考备考"
