import io
import json
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from src.tchmaterial_parser.learning import db, service
from src.tchmaterial_parser.web.server import create_app


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setenv("TCHMATERIAL_DATA_DIR", str(tmp_path))
    db.initialize()
    now = time.time()
    scenes = [{"title": "试一试", "type": "checkpoint", "body": "估一估", "prompt": "走十步有多远？", "answer": "约五米"}]
    with db.transaction() as connection:
        connection.execute("INSERT INTO textbooks(id,title,file_path,created_at,updated_at) VALUES('book','数学','math.pdf',?,?)", (now, now))
        connection.execute("""INSERT INTO knowledge_points(id,textbook_id,name,description,mastery_criteria_json,status,created_at,updated_at)
            VALUES('kp','book','估测距离','用步长估测','[\"估算步长\"]','published',?,?)""", (now, now))
        connection.execute("INSERT INTO learning_artifacts VALUES('art','kp','lesson','估测距离','draft',?,?,1,?,?)",
                           (json.dumps(scenes), json.dumps([{"page_number": 23, "quote": "课本节选"}]), now, now))
        connection.execute("""INSERT INTO questions VALUES('q','kp','numeric','basic','十步多远？','[]','{"value":5}',
            '每步半米','{}','draft',1,?,?)""", (now, now))
    with TestClient(create_app()) as client:
        yield client


def test_publish_edit_and_withdraw_existing_lesson(studio):
    base = "/api/learning"
    lesson = f"{base}/lessons/art"
    artifact = f"{base}/artifacts/art"
    assert studio.get(f"{base}/lessons").json() == []
    assert studio.get(lesson).status_code == studio.get(f"{lesson}/export").status_code == 404
    assert studio.get(artifact).json()["outline"]["goals"] == ["估算步长"]
    edited = {"goals": ["选择步长并计算距离"], "topics": ["练习估测"], "revision": 1}
    assert studio.patch(f"{artifact}/outline", json={**edited, "topics": []}).status_code == 400
    saved = studio.patch(f"{artifact}/outline", json=edited).json()
    assert saved["scenes"][0]["title"] == "练习估测"
    assert studio.patch(f"{artifact}/publication", json={"published": True, "revision": 1}).status_code == 400
    assert studio.patch(f"{artifact}/publication", json={"published": True, "revision": saved["revision"]}).status_code == 200
    assert [item["id"] for item in studio.get(f"{base}/lessons").json()] == ["art"]
    service.update_knowledge("kp", {"mastery_criteria": ["另一个目标"]})
    assert studio.get(lesson).json()["outline"] == {"topics": edited["topics"], "goals": edited["goals"], "pages": [23]}
    assert studio.patch(f"{artifact}/outline", json=edited).status_code == 400
    archive = studio.get(f"{lesson}/export?format=zip")
    assert archive.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(archive.content)) as files:
        assert set(files.namelist()) == {"outline.md", "index.html", "course.json"}
        assert "选择步长并计算距离" in files.read("outline.md").decode()
        assert "走十步有多远？" in files.read("index.html").decode()
        assert "<details>" in files.read("index.html").decode() and "约五米" in files.read("index.html").decode()
        assert json.loads(files.read("course.json"))["sources"] == [{"page_number": 23}]
    assert studio.patch(f"{artifact}/publication", json={"published": False}).status_code == 200
    assert studio.get(f"{lesson}/export?format=md").status_code == 404


def test_draft_questions_and_withdrawn_knowledge(studio):
    base = "/api/learning"
    attempt = {"question_id": "q", "answer": "4"}
    assert studio.get(f"{base}/practice?knowledge_point_id=kp").json() == []
    assert studio.post(f"{base}/attempts", json=attempt).status_code == 400
    assert studio.post(f"{base}/questions/publish", json={"ids": ["q"]}).json() == {"published": 1}
    [question] = studio.get(f"{base}/practice?knowledge_point_id=kp").json()
    assert not {"answer", "explanation", "misconceptions"}.intersection(question)
    for answer in (4, 5, 4, 5):
        assert studio.post(f"{base}/attempts", json={**attempt, "answer": answer}).status_code == 200
    assert len(service.mistakes("default", "open")) == 2
    assert len(studio.get(f"{base}/mistakes/active").json()) == 1
    assert studio.get(f"{base}/dashboard").json()["open_mistakes"] == 1
    with db.transaction() as connection:
        connection.execute("UPDATE review_items SET due_at=0")
    assert len(studio.get(f"{base}/reviews/due").json()) == 1
    service.set_artifact_published("art", True)
    service.update_knowledge("kp", {"status": "draft"})
    assert studio.get(f"{base}/lessons/art").status_code == 404
    assert studio.get(f"{base}/practice?knowledge_point_id=kp").json() == []
    assert studio.get(f"{base}/reviews/due").json() == []
    assert studio.get(f"{base}/mistakes/active").json() == []
    assert studio.post(f"{base}/attempts", json=attempt).status_code == 400
    assert len(service.mistakes("default")) == 2
