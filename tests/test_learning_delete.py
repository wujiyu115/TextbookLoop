import time

import pytest
from fastapi.testclient import TestClient

from src.tchmaterial_parser.learning import db, service
from src.tchmaterial_parser.web.server import create_app


@pytest.fixture
def deletion_env(tmp_path, monkeypatch):
    monkeypatch.setenv('TCHMATERIAL_DATA_DIR', str(tmp_path))
    db.initialize()
    now = time.time()
    with db.transaction() as c:
        c.execute("INSERT INTO textbooks(id,title,file_path,created_at,updated_at) VALUES('tb','数学','book.pdf',?,?)", (now, now))
        c.execute("INSERT INTO knowledge_points(id,textbook_id,name,description,mastery_criteria_json,status,created_at,updated_at) VALUES('kp','tb','估测距离','每分钟路程乘时间','[]','published',?,?)", (now, now))
        c.execute("INSERT INTO learning_artifacts VALUES('art','kp','lesson','课件','draft','[]','[]',1,?,?)", (now, now))
        for qid in ('q1','q2'):
            c.execute("INSERT INTO questions VALUES(?,'kp','numeric','basic','每分钟60米，走10分钟多少米？','[]','{\"value\":600}','60×10=600米','{}','published',1,?,?)", (qid, now, now))
    return tmp_path


def test_delete_artifact_keeps_knowledge_and_questions(deletion_env):
    exports = deletion_env / 'exports'
    exports.mkdir()
    (exports / 'art.html').write_text('cached')
    assert service.delete_artifact('art')['deleted'] == 'art'
    assert not (exports / 'art.html').exists()
    assert service.get_knowledge_point('kp')['name'] == '估测距离'
    assert len(service.list_questions('kp')) == 2
    with pytest.raises(KeyError):
        service.get_artifact('art')


def test_delete_unused_question_and_archive_used_question(deletion_env):
    assert service.delete_question('q1')['archived'] is False
    attempt = service.submit_attempt('default', 'q2', 100)
    assert service.delete_question('q2')['archived'] is True
    assert service.list_questions('kp') == []
    assert service.list_questions('kp', 'published', False) == []
    assert len(service.mistakes('default')) == 1
    assert service.due_reviews('default', time.time() + 7 * 86400) == []
    with db.connect() as c:
        assert c.execute('SELECT 1 FROM attempts WHERE id=?', (attempt['attempt_id'],)).fetchone()


def test_delete_routes(deletion_env):
    with TestClient(create_app()) as client:
        assert client.delete('/api/learning/artifacts/art').status_code == 200
        assert client.delete('/api/learning/questions/q1').json()['archived'] is False
        assert client.delete('/api/learning/questions/missing').status_code == 400
