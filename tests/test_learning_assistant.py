import json

import pytest
from fastapi.testclient import TestClient

from src.tchmaterial_parser.learning import ai, assistant, db
from src.tchmaterial_parser.web.server import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TCHMATERIAL_DATA_DIR", str(tmp_path))
    with TestClient(create_app()) as client:
        yield client


def test_sessions_history_generate_and_open_courseware(client, monkeypatch):
    requests = []
    diagram = {"kind": "animation", "frames": [
        {"caption": f"第{index}步", "shapes": [{"type": "rect", "color": "blue", "x": 10, "y": 10, "width": index * 30, "height": 20}]}
        for index in (1, 2)
    ]}
    artifact = {"title": "从面积学乘法", "goals": ["会拆分面积"], "scenes": [
        {"type": "diagram", "title": "画一画", "body": "画出两块面积", "diagram": diagram},
    ]}

    def chat(system, user, json_mode=False):
        assert json_mode
        context = json.loads(user)
        requests.append(context)
        if "课件" in context["current_request"]:
            return json.dumps({"answer": "课件已经生成。", "lesson": artifact})
        return json.dumps({"answer": "可以用面积图理解乘法。", "lesson": None})

    monkeypatch.setattr(assistant.pi_agent, "chat", chat)
    url = "/api/learning/assistant"
    sid = client.post(f"{url}/sessions").json()["id"]
    other = client.post(f"{url}/sessions").json()["id"]
    session = f"{url}/sessions/{sid}"
    question = client.post(f"{session}/turns", json={"prompt": "怎样理解乘法？"})
    assert question.status_code == 202
    generated = client.post(f"{session}/turns", json={"prompt": "根据刚才的答案生成课件", "make_lesson": True})
    assert generated.status_code == 202
    assert requests[1]["previous_turns"] == [{"question": "怎样理解乘法？", "answer": "可以用面积图理解乘法。"}]
    first, second = client.get(session).json()["turns"]
    assert first["status"] == "completed" and first["lesson_title"] is None
    assert second["status"] == "completed" and second["lesson_title"] == artifact["title"]
    assert client.get(f"{url}/sessions/{other}").json()["turns"] == []
    assert client.get(f"{url}/history").json()[0]["id"] == second["id"]
    assert client.get(f"{url}/sessions").json()[0]["title"] == "怎样理解乘法？"
    lesson = f"{url}/lessons/{second['id']}"
    assert client.get(lesson).json()["outline"]["topics"] == ["画一画"]
    assert "data-step hidden" in client.get(f"{lesson}/export").text
    assert client.get("/api/learning/lessons").json() == []
    db.initialize()
    assert client.get(lesson).json()["session_id"] == sid


def test_pending_turn_and_invalid_generated_reply(client, monkeypatch):
    session = assistant.create_session()["id"]
    pending = assistant.submit(session, "请生成图解", True)
    with pytest.raises(ValueError, match="正在处理"):
        assistant.submit(session, "重复发送", True)
    assistant.recover()
    assert assistant.get_session(session)["turns"][0]["status"] == "failed"
    monkeypatch.setattr(assistant.pi_agent, "chat", lambda *_args, **_kwargs: '{"answer":"只有文字","lesson":null}')
    assert client.post(f"/api/learning/assistant/sessions/{session}/turns", json={"prompt": "图解课件", "make_lesson": True}).status_code == 202
    failed = assistant.get_session(session)["turns"][-1]
    assert failed["status"] == "failed" and failed["lesson_title"] is None
    with pytest.raises(KeyError):
        assistant.get_lesson(pending["id"])


def test_skill_directory_setting_is_validated_and_clearable(client, tmp_path):
    url = "/api/learning/ai/provider"
    payload = {"base_url": "http://localhost:6789/v1", "model": "test-model", "api_key": "fake-key"}
    folder = tmp_path / "skills" / "teaching-animation"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: teaching-animation\ndescription: Test skill\n---\n", encoding="utf-8")
    assert client.put(url, json={**payload, "skill_directory": "missing"}).status_code == 400
    saved = client.put(url, json={**payload, "skill_directory": "skills"}).json()
    assert saved["skill_directory"] == "skills" and saved["api_key"] == "***"
    assert ai.resolve_skill_directory(saved["skill_directory"]) == folder.resolve()
    assert client.put(url, json={**payload, "skill_directory": str(folder)}).json()["skill_directory"] == str(folder)
    assert client.put(url, json=payload).json()["skill_directory"] == str(folder)
    assert client.put(url, json={**payload, "skill_directory": ""}).json()["skill_directory"] == ""
