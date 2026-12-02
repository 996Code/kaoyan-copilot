"""AI 出卷 + 交卷自动批改全链路（mock LLM，不真实调用网关）。

覆盖：出卷任务（含校验不一致→重生成→复验仍不一致→丢弃）→ 开考 → 作答 →
交卷（客观即时判分 + 主观挂后台批改）→ 轮询批改完成 → 分数/缓存命中。
"""

import json
import re
import time

import pytest

from app.core.paper_gen import GZ_CDS_OPTIONS

H = None  # Authorization 头（module 级初始化）


class FakeLLM:
    """按提示词内容分发：生成（题组/作文）/独立校验/批改。

    内置一个坑：题干以「CDS题3」开头的题，独立校验永远返回错误字母 E——
    用于验证「重生成→复验仍不一致→丢弃」链路。
    """

    def __init__(self):
        self.gen_answers: dict[str, str] = {}  # stem -> answer
        self.grade_calls = 0

    async def __call__(self, messages, cfg, temperature=0.3, timeout=120):
        system = messages[0]["content"] if messages[0].get("role") == "system" else ""
        prompt = messages[-1]["content"]

        if "阅卷组长" in system:  # 主观题批改
            self.grade_calls += 1
            return json.dumps({
                "score": 18, "max_score": 30,
                "dimensions": [{"name": "缺陷识别", "score": 8, "max": 12, "comment": "找到2处"}],
                "strengths": ["结构清晰"], "weaknesses": ["漏了2处缺陷"], "suggestions": ["按要点逐条写"],
            }, ensure_ascii=False)

        if "请独立解答" in prompt:  # 独立校验
            blocks = prompt.split("【第 ")[1:]
            letters = []
            for b in blocks:
                if "CDS题3" in b:
                    letters.append("E")  # 恒错：触发重生成→复验→丢弃
                else:
                    letters.append(next(
                        (ans for stem, ans in self.gen_answers.items() if stem in b), "A"
                    ))
            return json.dumps(letters)

        if "论证有效性分析题" in prompt:  # gz_small 作文生成
            return json.dumps({
                "material": "某公司利润逐年上升，由此可见明年利润也必然上升……",
                "answer": "## 参考范文\n该论证存在多处缺陷……",
                "analysis": "1. 诉诸将来 2. 单纯外推",
            }, ensure_ascii=False)
        if "论说文题" in prompt:
            return json.dumps({
                "material": "愚公移山的故事……",
                "answer": "## 参考范文\n坚持的力量……",
                "analysis": "立意：持之以恒",
            }, ensure_ascii=False)

        # 客观题批次生成（含重生成；重生成题干沿用「CDS题3」前缀以复现复验不一致→丢弃）
        n = int(re.search(r"命制 (\d+) 道", prompt).group(1))
        tag = "CDS" if "「条件充分性判断」" in prompt else "PS"
        regen = "只命制 1 道题" in prompt
        qs = []
        for i in range(1, n + 1):
            stem = f"{tag}题3新" if (regen and i == 1) else f"{tag}题{i}"
            ans = "A"
            self.gen_answers[stem] = ans
            options = (
                [{"key": o["key"], "text": o["text"]} for o in GZ_CDS_OPTIONS]
                if tag == "CDS"
                else [{"key": k, "text": f"选项{k}"} for k in "ABCDE"]
            )
            qs.append({"stem": stem, "options": options, "answer": ans, "analysis": f"{stem}解析"})
        return json.dumps(qs, ensure_ascii=False)


@pytest.fixture
def fake_llm(monkeypatch):
    # 种假 LLM 配置（system_settings），网关地址不会被真实访问
    from app.core.db import SessionLocal
    from app.models import SystemSetting

    with SessionLocal() as s:
        for k, v in {
            "llm_base_url": "http://fake.local/v1",
            "llm_api_key": "sk-fake",
            "llm_model": "fake-model",
        }.items():
            if s.get(SystemSetting, k) is None:
                s.add(SystemSetting(key=k, value=v))
        s.commit()

    fl = FakeLLM()

    async def _chat(messages, cfg, temperature=0.3, timeout=120):
        return await fl(messages, cfg, temperature, timeout)

    monkeypatch.setattr("app.core.paper_gen.chat_complete", _chat)
    monkeypatch.setattr("app.core.grading.chat_complete", _chat)
    # 专项卷写作题类型固定为第一项（管综=论证有效性分析 30 分）
    monkeypatch.setattr("app.core.paper_gen.random.choice", lambda seq: seq[0])
    return fl


def _wait_job(client, headers, job_id: dict, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.get(f"/api/ai-paper/jobs/{job_id['id']}", headers=headers)
        assert r.status_code == 200, r.text
        job = r.json()
        if job["status"] == "done":
            return job
        if job["status"] == "failed":
            pytest.fail(f"出卷失败：{job['error']}")
        time.sleep(0.2)
    pytest.fail("出卷任务超时")


def _wait_grading(client, headers, exam_id: int, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.get(f"/api/exams/{exam_id}/grading", headers=headers)
        assert r.status_code == 200, r.text
        d = r.json()
        if d["grading_status"] in ("done", "partial", "failed", "none"):
            return d
        time.sleep(0.2)
    pytest.fail("自动批改超时")


def test_ai_paper_full_flow(client, seed, fake_llm):
    headers = {"Authorization": "Bearer " + _token(client)}
    # 1. 出卷：管综专项（数学+写作），CDS题3 走「重生成→复验不一致→丢弃」
    r = client.post("/api/ai-paper/jobs", headers=headers, json={
        "subject": "gz199", "mode": "partial", "difficulty": "basic",
        "modules": ["math", "writing"],
    })
    assert r.status_code == 200, r.text
    job = _wait_job(client, headers, r.json())
    assert job["question_count"] == 5 + 4 + 1  # PS5 + CDS4（题3被丢弃）+ 作文1
    paper_id = job["paper_id"]
    assert paper_id

    # 2. AI 卷不混入真题列表
    r = client.get("/api/papers?subject=gz199", headers=headers)
    years = [p["year"] for p in r.json()]
    assert years == [2099]  # 只有种子真题卷

    # 3. AI 卷可正常开考：答案不泄漏
    r = client.post("/api/exams", headers=headers, json={"paper_id": paper_id})
    assert r.status_code == 200, r.text
    data = r.json()
    exam_id = data["exam"]["id"]
    flat = []
    for sec in data["paper"]["sections"]:
        for b in sec["blocks"]:
            if b["kind"] == "group":
                flat += [q for q in b["group"]["questions"]]
            else:
                flat.append(b["question"])
    assert len(flat) == 10
    assert all("answer" not in q for q in flat)
    essay = next(q for q in flat if q["qtype"] == "essay")
    assert essay["score"] == 30.0

    # 4. 作答：客观题全对（A）+ 作文写一段
    answers = {str(q["id"]): ("A" if q["qtype"] == "single_choice" else "学生作文：该论证以偏概全……")
               for q in flat}
    r = client.post(f"/api/exams/{exam_id}/submit", headers=headers, json={"answers": answers})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["exam"]["objective_score"] == 27.0  # 9 题 × 3 分
    assert body["exam"]["grading_status"] == "pending"

    # 5. 后台自动批改完成
    g = _wait_grading(client, headers, exam_id)
    assert g["grading_status"] == "done"
    assert g["subjective_score"] == 18.0
    assert g["subjective_total"] == 30.0
    assert fake_llm.grade_calls == 1  # 只真实调用一次

    # 6. 报告数据含主观得分；手动批改直接命中缓存
    r = client.get(f"/api/exams/{exam_id}", headers=headers)
    exam = r.json()["exam"]
    assert exam["grading_status"] == "done"
    assert exam["subjective_score"] == 18.0
    assert r.json()["results"][str(essay["id"])]["score_earned"] == 18.0

    r = client.post("/api/ai/grade", headers=headers,
                    json={"exam_id": exam_id, "question_id": essay["id"]})
    assert r.status_code == 200
    assert r.json()["cached"] is True
    assert fake_llm.grade_calls == 1


def _token(client) -> str:
    import uuid

    name = f"aiuser{uuid.uuid4().hex[:8]}"
    r = client.post("/api/auth/register", json={"username": name, "password": "pass1234"})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def test_ai_paper_validation(client):
    headers = {"Authorization": "Bearer " + _token(client)}
    r = client.post("/api/ai-paper/jobs", headers=headers, json={
        "subject": "gz199", "mode": "partial", "modules": []})
    assert r.status_code == 400
    r = client.post("/api/ai-paper/jobs", headers=headers, json={
        "subject": "gz199", "mode": "partial", "modules": ["cloze"]})  # 管综无完形
    assert r.status_code == 400
    r = client.post("/api/ai-paper/jobs", headers=headers, json={
        "subject": "unknown", "mode": "full"})
    assert r.status_code == 400
