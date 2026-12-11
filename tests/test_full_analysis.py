import json
import time
from unittest.mock import patch

import pytest

from src.tchmaterial_parser.learning import db, service
from src.tchmaterial_parser.learning.analysis import validate_points
from src.tchmaterial_parser.learning.full_analysis import analyze_textbook
from src.tchmaterial_parser.learning.structured import parse_object, request_object


def test_json_fence_and_retry():
    assert parse_object('```json\n{"ok":true}\n```') == {"ok": True}
    with patch('src.tchmaterial_parser.learning.structured.ai.chat', side_effect=['{"a":1,}', '{"a":1}']) as chat:
        assert request_object('system', 'user', '分析') == {"a": 1}
        assert chat.call_count == 2
    with patch('src.tchmaterial_parser.learning.structured.ai.chat', return_value="{broken}"), pytest.raises(ValueError, match='连续3次'):
        request_object('system', 'user', '第一章')


def test_pdf_whitespace_evidence_and_wrong_page():
    blocks = [{"page_number": 31, "content": "我的一步大约有５０厘米，两步大约是\n1 米。"}]
    point = {"name": "步长估测", "description": "两步约1米", "mastery_criteria": ["会用步长估测"], "page_number": 31, "quote": "我的一步大约有50厘米，两步大约是1米。"}
    assert validate_points('估测距离', blocks, {"points": [point]})
    with pytest.raises(ValueError, match='页码'):
        validate_points('估测距离', blocks, {"points": [{**point, "page_number": 26}]})
    with pytest.raises(ValueError, match='无法与教材原文匹配'):
        validate_points('估测距离', blocks, {"points": [{**point, "quote": "我的一步有100米"}]})


@pytest.fixture
def staged_env(tmp_path, monkeypatch):
    monkeypatch.setenv('TCHMATERIAL_DATA_DIR', str(tmp_path)); db.initialize(); now = time.time()
    with db.transaction() as c:
        c.execute("INSERT INTO textbooks(id,title,file_path,created_at,updated_at) VALUES('tb','数学','math.pdf',?,?)", (now, now))
        for i in range(2):
            c.execute("INSERT INTO chapters(id,textbook_id,title,order_index,page_start,page_end,created_at) VALUES(?,?,?,?,?,?,?)", (f'ch{i}', 'tb', f'章节{i}', i, i+1, i+1, now))
            c.execute("INSERT INTO content_blocks(id,textbook_id,chapter_id,page_number,content,content_hash,created_at) VALUES(?,?,?,?,?,?,?)", (f'b{i}', 'tb', f'ch{i}', i+1, '教材真实证据', f'h{i}', now))
        c.execute("INSERT INTO knowledge_points(id,textbook_id,chapter_id,name,description,mastery_criteria_json,status,created_at,updated_at) VALUES('old','tb','ch0','旧点','旧内容','[]','published',?,?)", (now, now))
    return tmp_path


def point(page):
    return [{"name": f"新知识{page}", "description": "具体规则", "mastery_criteria": ["目标"], "page_number": page, "quote": "教材真实证据"}]


def test_full_analysis_failure_preserves_old(staged_env):
    with patch('src.tchmaterial_parser.learning.full_analysis.summarize', side_effect=[point(1), ValueError('JSON无效')]), pytest.raises(ValueError):
        analyze_textbook('tb')
    assert [item['id'] for item in service.list_knowledge('tb')] == ['old']


def test_full_analysis_success_replaces_published_old(staged_env):
    with patch('src.tchmaterial_parser.learning.full_analysis.summarize', side_effect=[point(1), point(2)]):
        result = analyze_textbook('tb')
    assert result['replaced'] == 1
    assert len(service.list_knowledge('tb')) == 2
    assert service.get_knowledge_point('old')['status'] == 'deprecated'


def test_repeat_analysis_preserves_identical_published_point(staged_env):
    with patch('src.tchmaterial_parser.learning.full_analysis.summarize', side_effect=[point(1), point(2)]):
        analyze_textbook('tb')
    first = next(item for item in service.list_knowledge('tb') if item['name'] == '新知识1')
    service.update_knowledge(first['id'], {'status': 'published'})
    with patch('src.tchmaterial_parser.learning.full_analysis.summarize', side_effect=[point(1), point(2)]):
        assert analyze_textbook('tb')['replaced'] == 0
    assert service.list_knowledge('tb', 'published')[0]['id'] == first['id']
    changed = [{**point(1)[0], 'mastery_criteria': ['另一个目标']}]
    with patch('src.tchmaterial_parser.learning.full_analysis.summarize', side_effect=[changed, point(2)]):
        assert analyze_textbook('tb')['replaced'] == 1
    assert service.get_knowledge_point(first['id'])['status'] == 'deprecated'
