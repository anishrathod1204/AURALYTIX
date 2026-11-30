"""Local conversation history with a short, explicit retention window."""

import os
import sqlite3
import threading
import tempfile
import time
import json
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, List, Optional

_lock = threading.RLock()
_retention_seconds = 24 * 60 * 60


def _database_path() -> Path:
    configured = os.getenv("AURALYTIX_DB_PATH", "").strip()
    if configured:
        path = Path(configured).expanduser()
    elif os.getenv("VERCEL") == "1":
        # Vercel's function bundle is read-only. /tmp is writable for the life
        # of an instance, so use it for best-effort session context when no
        # external database has been configured.
        path = Path(tempfile.gettempdir()) / "auralytix.sqlite3"
    else:
        path = Path(__file__).resolve().parent / "data" / "auralytix.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(_database_path(), timeout=10)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS messages ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, role TEXT NOT NULL, "
        "content TEXT NOT NULL, created_at INTEGER NOT NULL)"
    )
    connection.execute("CREATE INDEX IF NOT EXISTS messages_session_time ON messages(session_id, created_at, id)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS query_history ("
        "id TEXT PRIMARY KEY, session_id TEXT NOT NULL, query_text TEXT NOT NULL, modality TEXT NOT NULL, "
        "intent TEXT NOT NULL, plan_json TEXT NOT NULL, created_at INTEGER NOT NULL)"
    )
    connection.execute("CREATE INDEX IF NOT EXISTS query_history_session_time ON query_history(session_id, created_at)")
    return connection


@contextmanager
def _connection():
    connection = _connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def get_history(session_id: str, limit: int = 10) -> List[Dict[str, str]]:
    now = int(time.time())
    with _lock, _connection() as connection:
        connection.execute("DELETE FROM messages WHERE created_at < ?", (now - _retention_seconds,))
        rows = connection.execute(
            "SELECT role, content FROM messages WHERE session_id = ? AND created_at >= ? ORDER BY id DESC LIMIT ?",
            (session_id, now - _retention_seconds, max(1, min(limit, 20))),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in reversed(rows)]


def append_exchange(session_id: str, query: str, answer: str) -> None:
    now = int(time.time())
    with _lock, _connection() as connection:
        connection.executemany(
            "INSERT INTO messages(session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            [(session_id, "user", query[:2000], now), (session_id, "assistant", answer[:12000], now)],
        )
        connection.execute("DELETE FROM messages WHERE created_at < ?", (now - _retention_seconds,))


def replace_last_exchange_answer(session_id: str, query: str, answer: str) -> None:
    """Replace the stored fallback answer for the matching latest query, if it still exists."""
    with _lock, _connection() as connection:
        connection.execute(
            "UPDATE messages SET content = ? WHERE id = ("
            "SELECT answer.id FROM messages AS answer "
            "JOIN messages AS question ON question.session_id = answer.session_id "
            "WHERE answer.session_id = ? AND answer.role = 'assistant' "
            "AND question.role = 'user' AND question.content = ? AND question.id < answer.id "
            "AND NOT EXISTS (SELECT 1 FROM messages AS later_question "
            "WHERE later_question.session_id = question.session_id AND later_question.role = 'user' "
            "AND later_question.id > question.id AND later_question.id < answer.id) "
            "ORDER BY question.id DESC LIMIT 1)",
            (answer[:12000], session_id, query[:2000]),
        )


def clear_history(session_id: str) -> None:
    with _lock, _connection() as connection:
        connection.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))


def prune_expired_history() -> None:
    now = int(time.time())
    with _lock, _connection() as connection:
        connection.execute("DELETE FROM messages WHERE created_at < ?", (now - _retention_seconds,))


def storage_ready() -> bool:
    try:
        with _lock, _connection() as connection:
            connection.execute("SELECT 1").fetchone()
        prune_expired_history()
        return True
    except (OSError, sqlite3.Error):
        return False


def save_query_history(session_id: str, query: str, modality: str, intent: str, plan: Dict[str, object]) -> str:
    history_id = str(uuid.uuid4())
    with _lock, _connection() as connection:
        connection.execute(
            "INSERT INTO query_history(id, session_id, query_text, modality, intent, plan_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (history_id, session_id, query[:2000], modality[:20], intent[:80], json.dumps(plan), int(time.time())),
        )
    return history_id


def list_query_history(session_id: str, page: int = 1, page_size: int = 20, search: str = "") -> List[Dict[str, object]]:
    offset = max(0, page - 1) * max(1, min(page_size, 50))
    limit = max(1, min(page_size, 50))
    with _lock, _connection() as connection:
        rows = connection.execute(
            "SELECT id, query_text, modality, intent, created_at FROM query_history "
            "WHERE session_id = ? AND query_text LIKE ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (session_id, f"%{search[:100]}%", limit, offset),
        ).fetchall()
    return [
        {"id": row[0], "query": row[1], "modality": row[2], "intent": row[3], "timestamp": row[4]}
        for row in rows
    ]


def get_query_history(session_id: str, history_id: str) -> Optional[Dict[str, object]]:
    with _lock, _connection() as connection:
        row = connection.execute(
            "SELECT id, query_text, modality, intent, plan_json, created_at FROM query_history "
            "WHERE session_id = ? AND id = ?",
            (session_id, history_id),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row[0], "query": row[1], "modality": row[2], "intent": row[3],
        "plan": json.loads(row[4]), "timestamp": row[5],
    }


def delete_query_history(session_id: str, history_id: str) -> bool:
    with _lock, _connection() as connection:
        cursor = connection.execute("DELETE FROM query_history WHERE session_id = ? AND id = ?", (session_id, history_id))
        return cursor.rowcount > 0
