import sqlite3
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
