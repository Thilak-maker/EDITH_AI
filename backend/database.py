import sqlite3
from datetime import datetime
from typing import Any, Dict, List

from backend.config import Config


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(Config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                language TEXT DEFAULT 'english',
                action_info TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                done INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        conn.commit()


def health_check() -> None:
    conn = _connect()
    try:
        conn.execute("SELECT 1")
    finally:
        conn.close()


def add_message(role: str, content: str, language: str = "english", action_info: str = "") -> Dict[str, Any]:
    created_at = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO messages (role, content, language, action_info, created_at) VALUES (?, ?, ?, ?, ?)",
            (role, content, language, action_info, created_at),
        )
        conn.commit()
        return {
            "id": cur.lastrowid,
            "role": role,
            "content": content,
            "language": language,
            "action_info": action_info,
            "created_at": created_at,
        }


def get_messages(limit: int = 50) -> List[Dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, role, content, language, action_info, created_at FROM messages ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def clear_messages() -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM messages")
        conn.commit()


def add_reminder(text: str) -> Dict[str, Any]:
    created_at = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO reminders (text, created_at, done) VALUES (?, ?, 0)",
            (text, created_at),
        )
        conn.commit()
        return {"id": cur.lastrowid, "text": text, "created_at": created_at, "done": False}


def get_reminders() -> List[Dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, text, created_at, done FROM reminders ORDER BY id DESC LIMIT 30"
        ).fetchall()
    return [
        {"id": r["id"], "text": r["text"], "created_at": r["created_at"], "done": bool(r["done"])}
        for r in rows
    ]


def delete_reminder(reminder_id: int) -> bool:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        conn.commit()
        return cur.rowcount > 0


def get_setting(key: str, default: str = "") -> str:
    with _connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()
