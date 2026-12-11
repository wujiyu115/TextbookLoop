"""全书知识点分析：先收集全部结果，全部校验成功后单事务替换当前知识版本。"""
from __future__ import annotations

import hashlib
import json
import time
import uuid

from . import db, service
from .analysis import summarize


def analyze_textbook(textbook_id: str, report=None) -> dict:
    book = service.get_textbook(textbook_id)
    chapters = book["chapters"]
    leaves = [chapter for chapter in chapters if not any(child.get("parent_id") == chapter["id"] for child in chapters)]
    if not leaves:
        raise ValueError("教材没有章节，请先提取章节")
    staged = []
    for index, chapter in enumerate(leaves):
        if report:
            report(index + 1, len(leaves), chapter)
        with db.connect() as connection:
            blocks = db.rows(connection, "SELECT * FROM content_blocks WHERE chapter_id=? ORDER BY page_number", (chapter["id"],))
        points = summarize(chapter["title"], blocks, [])
        for point in points:
            staged.append((chapter, blocks, point))
    if not staged:
        raise ValueError("全书未生成可核验的知识点，旧结果保持不变")
    revision = uuid.uuid4().hex
    now = time.time()
    with db.transaction() as connection:
        # 保留历史学习记录的外键；旧版本退出当前知识列表，不级联删除作答/错题。
        old_ids = {row[0] for row in connection.execute("SELECT id FROM knowledge_points WHERE textbook_id=? AND status!='deprecated'", (textbook_id,))}
        for chapter, blocks, point in staged:
            block = next(item for item in blocks if item["page_number"] == point["page_number"])
            # Only carry publication and progress forward for an unambiguously identical learning goal and source.
            matches = connection.execute("""SELECT k.id,k.mastery_criteria_json,s.id AS source_id FROM knowledge_points k
                JOIN knowledge_sources s ON s.knowledge_point_id=k.id WHERE k.textbook_id=? AND k.chapter_id=?
                AND k.status!='deprecated' AND k.name=? AND k.description=? AND s.page_number=? AND s.quote=?""",
                (textbook_id, chapter["id"], point["name"], point["description"], point["page_number"], point["quote"])).fetchall()
            identical = [row for row in matches if row["id"] in old_ids and json.loads(row["mastery_criteria_json"]) == point["mastery_criteria"]]
            if len(identical) == 1:
                match = identical[0]
                connection.execute("UPDATE knowledge_sources SET content_block_id=? WHERE id=?", (block["id"], match["source_id"]))
                old_ids.remove(match["id"])
                continue
            kp_id = "kp_" + hashlib.sha1(f"{revision}:{chapter['id']}:{point['name']}".encode()).hexdigest()[:16]
            connection.execute("""INSERT INTO knowledge_points(id,textbook_id,chapter_id,name,description,mastery_criteria_json,status,created_at,updated_at)
                VALUES(?,?,?,?,?,?,'draft',?,?)""", (kp_id, textbook_id, chapter["id"], point["name"], point["description"], json.dumps(point["mastery_criteria"], ensure_ascii=False), now, now))
            connection.execute("INSERT INTO knowledge_sources(knowledge_point_id,content_block_id,page_number,quote,confidence) VALUES(?,?,?,?,?)", (kp_id, block["id"], point["page_number"], point["quote"], .7))
        for old_id in old_ids:
            connection.execute("UPDATE knowledge_points SET status='deprecated',updated_at=? WHERE id=?", (now, old_id))
            connection.execute("UPDATE questions SET status='archived' WHERE knowledge_point_id=?", (old_id,))
            connection.execute("UPDATE learning_artifacts SET status='archived' WHERE knowledge_point_id=?", (old_id,))
            connection.execute("UPDATE review_items SET state='archived' WHERE knowledge_point_id=?", (old_id,))
    return {"textbook_id": textbook_id, "chapters_analyzed": len(leaves), "knowledge_points": len(staged), "replaced": len(old_ids)}
