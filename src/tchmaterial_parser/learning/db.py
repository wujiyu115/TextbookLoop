# -*- coding: utf-8 -*-
"""学习闭环的 SQLite 数据底座、迁移、事务与备份。"""
from __future__ import annotations

import json
import shutil
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ..web.paths import data_dir, ensure_dirs, records_file, settings_file

_SCHEMA_VERSION = 3
_lock = threading.RLock()


def db_path() -> Path:
    return data_dir() / "learning.db"


def connect() -> sqlite3.Connection:
    ensure_dirs()
    connection = sqlite3.connect(db_path(), timeout=30, isolation_level=None, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=NORMAL")
    return connection


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    with _lock:
        connection = connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS learner_profiles (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, grade INTEGER, avatar TEXT, is_default INTEGER NOT NULL DEFAULT 0,
 created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS textbooks (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, subject TEXT, grade INTEGER, edition TEXT, volume TEXT,
 file_path TEXT NOT NULL UNIQUE, file_sha256 TEXT, status TEXT NOT NULL DEFAULT 'downloaded',
 created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS chapters (
 id TEXT PRIMARY KEY, textbook_id TEXT NOT NULL REFERENCES textbooks(id) ON DELETE CASCADE,
 parent_id TEXT REFERENCES chapters(id) ON DELETE CASCADE, title TEXT NOT NULL, level INTEGER NOT NULL DEFAULT 1,
 order_index INTEGER NOT NULL, page_start INTEGER NOT NULL, page_end INTEGER NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS content_blocks (
 id TEXT PRIMARY KEY, textbook_id TEXT NOT NULL REFERENCES textbooks(id) ON DELETE CASCADE,
 chapter_id TEXT REFERENCES chapters(id) ON DELETE SET NULL, page_number INTEGER NOT NULL,
 block_type TEXT NOT NULL DEFAULT 'text', content TEXT NOT NULL, bbox_json TEXT, content_hash TEXT NOT NULL,
 created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge_points (
 id TEXT PRIMARY KEY, textbook_id TEXT NOT NULL REFERENCES textbooks(id) ON DELETE CASCADE,
 chapter_id TEXT REFERENCES chapters(id) ON DELETE SET NULL, name TEXT NOT NULL, domain TEXT,
 point_type TEXT NOT NULL DEFAULT 'conceptual', description TEXT NOT NULL, mastery_criteria_json TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'draft', revision INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge_sources (
 id INTEGER PRIMARY KEY AUTOINCREMENT, knowledge_point_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 content_block_id TEXT REFERENCES content_blocks(id) ON DELETE SET NULL, page_number INTEGER NOT NULL,
 quote TEXT NOT NULL, confidence REAL NOT NULL DEFAULT .7
);
CREATE TABLE IF NOT EXISTS knowledge_edges (
 id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 target_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 edge_type TEXT NOT NULL DEFAULT 'prerequisite', confidence REAL NOT NULL DEFAULT .7,
 UNIQUE(source_id,target_id,edge_type), CHECK(source_id<>target_id)
);
CREATE TABLE IF NOT EXISTS learning_artifacts (
 id TEXT PRIMARY KEY, knowledge_point_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 artifact_type TEXT NOT NULL, title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
 scenes_json TEXT NOT NULL, source_json TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
 created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS artifact_outlines (
 artifact_id TEXT PRIMARY KEY REFERENCES learning_artifacts(id) ON DELETE CASCADE,
 goals_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
 id TEXT PRIMARY KEY, knowledge_point_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 question_type TEXT NOT NULL, difficulty TEXT NOT NULL, prompt TEXT NOT NULL, options_json TEXT NOT NULL,
 answer_json TEXT NOT NULL, explanation TEXT NOT NULL, misconception_json TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'draft', revision INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS study_sessions (
 id TEXT PRIMARY KEY, learner_id TEXT NOT NULL REFERENCES learner_profiles(id) ON DELETE CASCADE,
 session_type TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active', started_at REAL NOT NULL, ended_at REAL
);
CREATE TABLE IF NOT EXISTS attempts (
 id TEXT PRIMARY KEY, session_id TEXT REFERENCES study_sessions(id) ON DELETE SET NULL,
 learner_id TEXT NOT NULL REFERENCES learner_profiles(id) ON DELETE CASCADE,
 question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
 answer_json TEXT NOT NULL, correct INTEGER NOT NULL, score REAL NOT NULL, duration_ms INTEGER NOT NULL DEFAULT 0,
 hints_used INTEGER NOT NULL DEFAULT 0, feedback TEXT, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS mistake_records (
 id TEXT PRIMARY KEY, learner_id TEXT NOT NULL REFERENCES learner_profiles(id) ON DELETE CASCADE,
 question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
 knowledge_point_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 attempt_id TEXT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE, misconception TEXT,
 status TEXT NOT NULL DEFAULT 'open', correct_streak INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, resolved_at REAL
);
CREATE TABLE IF NOT EXISTS mastery_states (
 learner_id TEXT NOT NULL REFERENCES learner_profiles(id) ON DELETE CASCADE,
 knowledge_point_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 alpha REAL NOT NULL DEFAULT 1.4, beta REAL NOT NULL DEFAULT 2.6, evidence_count INTEGER NOT NULL DEFAULT 0,
 last_practiced REAL, updated_at REAL NOT NULL, PRIMARY KEY(learner_id,knowledge_point_id)
);
CREATE TABLE IF NOT EXISTS review_items (
 id TEXT PRIMARY KEY, learner_id TEXT NOT NULL REFERENCES learner_profiles(id) ON DELETE CASCADE,
 knowledge_point_id TEXT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
 question_id TEXT REFERENCES questions(id) ON DELETE SET NULL, due_at REAL NOT NULL, interval_days REAL NOT NULL DEFAULT 0,
 stability REAL NOT NULL DEFAULT 1, difficulty REAL NOT NULL DEFAULT 5, repetitions INTEGER NOT NULL DEFAULT 0,
 state TEXT NOT NULL DEFAULT 'new', updated_at REAL NOT NULL,
 UNIQUE(learner_id,knowledge_point_id,question_id)
);
CREATE TABLE IF NOT EXISTS generation_jobs (
 id TEXT PRIMARY KEY, job_type TEXT NOT NULL, entity_type TEXT, entity_id TEXT, status TEXT NOT NULL DEFAULT 'queued',
 progress REAL NOT NULL DEFAULT 0, input_json TEXT NOT NULL, output_json TEXT, error TEXT,
 created_at REAL NOT NULL, started_at REAL, finished_at REAL
);
CREATE TABLE IF NOT EXISTS generation_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL REFERENCES generation_jobs(id) ON DELETE CASCADE,
 event_type TEXT NOT NULL, payload_json TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS assistant_sessions (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS assistant_turns (
 id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES assistant_sessions(id) ON DELETE CASCADE,
 prompt TEXT NOT NULL, make_lesson INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'pending',
 answer TEXT, lesson_title TEXT, lesson_json TEXT, error TEXT, created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assistant_turns_session ON assistant_turns(session_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_assistant_pending ON assistant_turns(session_id) WHERE status='pending';
CREATE INDEX IF NOT EXISTS idx_chapters_textbook ON chapters(textbook_id,order_index);
CREATE INDEX IF NOT EXISTS idx_blocks_textbook_page ON content_blocks(textbook_id,page_number);
CREATE INDEX IF NOT EXISTS idx_kp_textbook ON knowledge_points(textbook_id,status);
CREATE INDEX IF NOT EXISTS idx_questions_kp ON questions(knowledge_point_id,status);
CREATE INDEX IF NOT EXISTS idx_attempts_learner ON attempts(learner_id,created_at DESC);
CREATE INDEX IF NOT EXISTS idx_mistakes_learner ON mistake_records(learner_id,status);
CREATE INDEX IF NOT EXISTS idx_reviews_due ON review_items(learner_id,due_at,state);
"""


def initialize() -> None:
    with _lock:
        connection = connect()
        try:
            connection.executescript(SCHEMA)
            connection.execute("BEGIN IMMEDIATE")
            # Capture learning goals once for courseware created before outlines were stored.
            connection.execute("""INSERT OR IGNORE INTO artifact_outlines(artifact_id,goals_json)
                SELECT a.id,k.mastery_criteria_json FROM learning_artifacts a
                JOIN knowledge_points k ON k.id=a.knowledge_point_id
                WHERE NOT EXISTS (SELECT 1 FROM artifact_outlines o WHERE o.artifact_id=a.id)""")
            connection.execute("INSERT OR REPLACE INTO schema_meta(key,value) VALUES('version',?)", (str(_SCHEMA_VERSION),))
            now = time.time()
            if not connection.execute("SELECT 1 FROM learner_profiles LIMIT 1").fetchone():
                connection.execute(
                    "INSERT INTO learner_profiles(id,name,is_default,created_at,updated_at) VALUES('default','默认学习者',1,?,?)",
                    (now, now),
                )
            connection.execute("COMMIT")
        finally:
            connection.close()
    migrate_json_once()


def migrate_json_once() -> None:
    with transaction() as connection:
        if connection.execute("SELECT value FROM schema_meta WHERE key='json_migrated'").fetchone():
            return
        now = time.time()
        for key, path in (("legacy_settings", settings_file()), ("legacy_records", records_file())):
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            connection.execute(
                "INSERT OR REPLACE INTO app_settings(key,value_json,updated_at) VALUES(?,?,?)",
                (key, json.dumps(value, ensure_ascii=False), now),
            )
        connection.execute("INSERT INTO schema_meta(key,value) VALUES('json_migrated',?)", (str(now),))


def backup(target: Path | None = None) -> Path:
    initialize()
    backup_dir = target or (data_dir() / "backups" / time.strftime("%Y%m%d-%H%M%S"))
    backup_dir.mkdir(parents=True, exist_ok=True)
    source = connect()
    destination = sqlite3.connect(backup_dir / "learning.db")
    try:
        source.backup(destination)
    finally:
        source.close(); destination.close()
    for path in (records_file(), settings_file()):
        if path.is_file():
            shutil.copy2(path, backup_dir / path.name)
    manifest = {"schema_version": _SCHEMA_VERSION, "created_at": time.time(), "database": "learning.db"}
    (backup_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return backup_dir


def restore(source_dir: Path) -> None:
    candidate = source_dir / "learning.db"
    if not candidate.is_file():
        raise FileNotFoundError("备份中缺少 learning.db")
    with _lock:
        shutil.copy2(candidate, db_path())
    initialize()


def rows(connection: sqlite3.Connection, sql: str, parameters: tuple = ()) -> list[dict]:
    return [dict(item) for item in connection.execute(sql, parameters).fetchall()]
