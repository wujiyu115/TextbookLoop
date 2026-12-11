"""Persistent conversations and standalone courseware for the learning assistant."""
from __future__ import annotations

import json
import logging
import time
import uuid
from functools import partial

from . import db, generation, pi_agent
from .structured import request_object

logger = logging.getLogger(__name__)


def sessions() -> list[dict]:
    with db.connect() as connection:
        return db.rows(connection, "SELECT * FROM assistant_sessions ORDER BY updated_at DESC, id")


def history() -> list[dict]:
    with db.connect() as connection:
        return db.rows(connection, """SELECT t.id,t.session_id,t.prompt,t.lesson_title,t.status,t.created_at,
            substr(t.answer,1,140) AS answer_preview,s.title AS session_title FROM assistant_turns t
            JOIN assistant_sessions s ON s.id=t.session_id WHERE t.status!='pending' ORDER BY t.rowid DESC""")


def create_session() -> dict:
    now = time.time()
    session = {"id": uuid.uuid4().hex, "title": "新会话", "created_at": now, "updated_at": now}
    with db.transaction() as connection:
        connection.execute("INSERT INTO assistant_sessions VALUES(:id,:title,:created_at,:updated_at)", session)
    return session


def get_session(session_id: str) -> dict:
    with db.connect() as connection:
        row = connection.execute("SELECT * FROM assistant_sessions WHERE id=?", (session_id,)).fetchone()
        if not row:
            raise KeyError("会话不存在")
        turns = db.rows(connection, """SELECT id,prompt,make_lesson,status,answer,lesson_title,error,created_at
            FROM assistant_turns WHERE session_id=? ORDER BY rowid""", (session_id,))
    return {**dict(row), "turns": turns}


def submit(session_id: str, prompt: str, make_lesson: bool) -> dict:
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("请输入你的问题或课件主题。")
    now = time.time()
    turn_id = uuid.uuid4().hex
    with db.transaction() as connection:
        if not connection.execute("SELECT 1 FROM assistant_sessions WHERE id=?", (session_id,)).fetchone():
            raise KeyError("会话不存在")
        previous = connection.execute("SELECT status FROM assistant_turns WHERE session_id=? ORDER BY rowid DESC LIMIT 1", (session_id,)).fetchone()
        if previous and previous["status"] == "pending":
            raise ValueError("这段会话还有一条消息正在处理，请稍候。")
        connection.execute("""INSERT INTO assistant_turns(id,session_id,prompt,make_lesson,created_at)
            VALUES(?,?,?,?,?)""", (turn_id, session_id, prompt, int(make_lesson), now))
        title = " ".join(prompt.split())[:36]
        connection.execute("UPDATE assistant_sessions SET updated_at=?,title=CASE WHEN ? THEN title ELSE ? END WHERE id=?",
                           (now, bool(previous), title, session_id))
    return {"id": turn_id, "prompt": prompt, "make_lesson": int(make_lesson), "status": "pending", "created_at": now}


def _validate_reply(value: dict, *, make_lesson: bool) -> tuple[str, dict | None]:
    answer = value.get("answer")
    if not isinstance(answer, str) or not 0 < len(answer.strip()) <= 6000:
        raise ValueError("答复应是一段简明、完整的文字")
    lesson = value.get("lesson")
    if lesson is None:
        if make_lesson:
            raise ValueError("需要生成带有动画图解的课件")
        return answer, None
    if not isinstance(lesson, dict):
        raise ValueError("课件必须是结构化对象")
    title, goals = lesson.get("title"), lesson.get("goals")
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 100:
        raise ValueError("课件缺少有效标题")
    if not isinstance(goals, list) or not 1 <= len(goals) <= 8 or not all(isinstance(goal, str) and 0 < len(goal.strip()) <= 300 for goal in goals):
        raise ValueError("请给出1到8项明确的学习目标")
    scenes = generation.lesson_scenes(lesson, custom=True)
    return answer, {"title": title.strip(), "scenes": scenes, "textbook_title": "自定义课件",
                    "outline": {"goals": goals, "topics": [scene["title"] for scene in scenes], "pages": []}}


def respond(turn_id: str) -> None:
    with db.connect() as connection:
        turn = connection.execute("SELECT rowid,* FROM assistant_turns WHERE id=? AND status='pending'", (turn_id,)).fetchone()
        if not turn:
            return
        history = db.rows(connection, """SELECT prompt,answer,lesson_json FROM assistant_turns
            WHERE session_id=? AND status='completed' AND rowid<? ORDER BY rowid DESC LIMIT 8""", (turn["session_id"], turn["rowid"]))

    try:
        recent = []
        for entry in reversed(history):
            item = {"question": entry["prompt"], "answer": entry["answer"][:1800]}
            if entry["lesson_json"]:
                lesson = json.loads(entry["lesson_json"])
                item["lesson"] = {"title": lesson["title"], "goals": lesson["outline"]["goals"], "topics": lesson["outline"]["topics"]}
            recent.append(item)
        context = json.dumps({"previous_turns": recent, "current_request": turn["prompt"]}, ensure_ascii=False)
        make_lesson = bool(turn["make_lesson"])
        mode = "本轮必须生成带图解的课件。" if make_lesson else "只回答时令lesson为null；明确要求生成或修改课件、图解时填写lesson。"
        answer, lesson = request_object(
            "你是面向学生的学习助手。围绕学习问题解释概念与步骤，按要求制作对应年级、学科和主题的课件。"
            "之前的问答仅为上下文优先处理当前请求。按最近一次课件及当前修改要求生成新版。"
            '只返回JSON {"answer":"给学生看的回复","lesson":null或课件对象}。'
            '课件对象包含title、goals和scenes。scenes含1至8个场景，每个场景有title、body及type，'
            'type可为explain、example、diagram、checkpoint或summary。至少有一个diagram场景，'
            '并含diagram字段。checkpoint须有题干prompt和答案answer。' + mode + generation.ANIMATION_INSTRUCTIONS,
            context, "AI 对话", validate=partial(_validate_reply, make_lesson=make_lesson), chat=pi_agent.chat,
        )
        with db.transaction() as connection:
            connection.execute("""UPDATE assistant_turns SET status='completed',answer=?,lesson_title=?,lesson_json=?
                WHERE id=? AND status='pending'""", (answer, lesson["title"] if lesson else None,
                                                      json.dumps(lesson, ensure_ascii=False) if lesson else None, turn_id))
    except (RuntimeError, ValueError) as error:
        _fail(turn_id, str(error))
    except Exception as error:
        logger.error("AI assistant turn failed (%s)", type(error).__name__)
        _fail(turn_id, "处理失败，请稍后重试。")


def _fail(turn_id: str, message: str) -> None:
    with db.transaction() as connection:
        connection.execute("UPDATE assistant_turns SET status='failed',error=? WHERE id=? AND status='pending'", (message, turn_id))


def recover() -> None:
    with db.transaction() as connection:
        connection.execute("UPDATE assistant_turns SET status='failed',error='服务重启，消息处理已中断。' WHERE status='pending'")


def get_lesson(turn_id: str) -> dict:
    with db.connect() as connection:
        row = connection.execute("SELECT session_id,lesson_json FROM assistant_turns WHERE id=? AND status='completed'", (turn_id,)).fetchone()
    if not row or not row["lesson_json"]:
        raise KeyError("课件不存在")
    return {**json.loads(row["lesson_json"]), "id": turn_id, "session_id": row["session_id"]}
