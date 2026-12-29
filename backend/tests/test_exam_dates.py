"""后台「考试日期」配置：读写、校验、清除回落、域级生效。"""

from app.core.tracks import exam_date_for
from tests.conftest import make_user


def _admin_headers(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "kaoyan2026"})
    assert res.status_code == 200
    body = res.json()
    assert body["is_admin"] is True
    return {"Authorization": f"Bearer {body['token']}"}


def test_exam_dates_list_includes_all_tracks(client):
    admin = _admin_headers(client)
    res = client.get("/api/admin/exam-dates", headers=admin)
    assert res.status_code == 200
    items = res.json()["items"]
    keys = {i["key"] for i in items}
    assert {"kaoyan", "gaoxiang", "chuji", "gongkao"} <= keys
    kaoyan = next(i for i in items if i["key"] == "kaoyan")
    # 考研域有内置日期
    assert kaoyan["current"]


def test_exam_date_forbidden_for_normal_user(client):
    pleb = make_user(client, "pleb2")
    assert client.get("/api/admin/exam-dates", headers=pleb).status_code == 403
    assert client.put(
        "/api/admin/exam-dates", headers=pleb, json={"track": "kaoyan", "exam_date": "2026-12-19"}
    ).status_code == 403


def test_set_and_clear_exam_date_overrides_config(client):
    admin = _admin_headers(client)
    res = client.put(
        "/api/admin/exam-dates", headers=admin,
        json={"track": "gaoxiang", "exam_date": "2026-11-07"},
    )
    assert res.status_code == 200
    item = next(i for i in res.json()["items"] if i["key"] == "gaoxiang")
    assert item["configured"] == "2026-11-07"
    assert item["current"] == "2026-11-07"
    # 域级生效（不再返回 None）
    assert exam_date_for("gaoxiang") == "2026-11-07"

    # 清除 → 回落到代码内置值（高项没登记 → None）
    res = client.put(
        "/api/admin/exam-dates", headers=admin,
        json={"track": "gaoxiang", "exam_date": ""},
    )
    assert res.status_code == 200
    item = next(i for i in res.json()["items"] if i["key"] == "gaoxiang")
    assert item["configured"] == ""
    assert exam_date_for("gaoxiang") is None


def test_exam_date_overrides_builtin_date(client):
    admin = _admin_headers(client)
    client.put(
        "/api/admin/exam-dates", headers=admin,
        json={"track": "kaoyan", "exam_date": "2026-12-26"},
    )
    assert exam_date_for("kaoyan") == "2026-12-26"
    client.put(
        "/api/admin/exam-dates", headers=admin,
        json={"track": "kaoyan", "exam_date": ""},
    )
    assert exam_date_for("kaoyan") == "2026-12-19"


def test_invalid_exam_date_rejected(client):
    admin = _admin_headers(client)
    res = client.put(
        "/api/admin/exam-dates", headers=admin,
        json={"track": "kaoyan", "exam_date": "2026/12/19"},
    )
    assert res.status_code == 400
    res = client.put(
        "/api/admin/exam-dates", headers=admin,
        json={"track": "nonexistent", "exam_date": "2026-12-19"},
    )
    assert res.status_code == 400
