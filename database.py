import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "bot.db"


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                user_name   TEXT,
                phone       TEXT NOT NULL,
                service     TEXT NOT NULL,
                experience  TEXT NOT NULL,
                guests      TEXT NOT NULL,
                visit_date  TEXT NOT NULL,
                created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id   INTEGER PRIMARY KEY,
                user_name TEXT,
                joined_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                is_active INTEGER NOT NULL DEFAULT 1,
                consent   INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scheduled_notifications (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id  INTEGER NOT NULL,
                message  TEXT NOT NULL,
                send_at  TEXT NOT NULL,
                sent     INTEGER NOT NULL DEFAULT 0
            )
        """)


def upsert_user(chat_id: int, user_name: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """INSERT INTO users (chat_id, user_name)
               VALUES (?, ?)
               ON CONFLICT(chat_id) DO UPDATE SET user_name = excluded.user_name""",
            (chat_id, user_name),
        )


def set_consent(chat_id: int, value: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE users SET consent = ? WHERE chat_id = ?",
            (value, chat_id),
        )


def add_notification(chat_id: int, message: str, send_at: datetime) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO scheduled_notifications (chat_id, message, send_at) VALUES (?, ?, ?)",
            (chat_id, message, send_at.strftime("%Y-%m-%d %H:%M:%S")),
        )


def get_pending_notifications() -> list[tuple]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            "SELECT id, chat_id, message FROM scheduled_notifications WHERE sent = 0 AND send_at <= ?",
            (now,),
        ).fetchall()


def mark_sent(notification_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE scheduled_notifications SET sent = 1 WHERE id = ?",
            (notification_id,),
        )


def get_subscribers() -> list[int]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT chat_id FROM users WHERE consent = 1 AND is_active = 1"
        ).fetchall()
    return [row[0] for row in rows]


def deactivate_user(chat_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE users SET is_active = 0 WHERE chat_id = ?",
            (chat_id,),
        )


def save_application(
    user_id: int,
    user_name: str,
    phone: str,
    service: str,
    experience: str,
    guests: str,
    visit_date: str,
) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """INSERT INTO applications
                   (user_id, user_name, phone, service, experience, guests, visit_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user_id, user_name, phone, service, experience, guests, visit_date),
        )
        return cursor.lastrowid
