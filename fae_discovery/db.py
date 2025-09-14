import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Iterable, List


def init_db(db_path: str):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT,
                role TEXT,
                contact_name TEXT,
                email TEXT,
                source_url TEXT NOT NULL,
                source_title TEXT,
                notes TEXT,
                score REAL,
                date_posted TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_leads_url ON leads(source_url);")


@contextmanager
def connect(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def insert_leads(db_path: str, leads: Iterable[Dict[str, Any]]):
    now = datetime.utcnow().isoformat()
    with connect(db_path) as conn:
        cur = conn.cursor()
        for lead in leads:
            cur.execute(
                """
                INSERT INTO leads (
                    company, role, contact_name, email, source_url,
                    source_title, notes, score, date_posted, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lead.get("company"),
                    lead.get("role"),
                    lead.get("contact_name"),
                    lead.get("email"),
                    lead["source_url"],
                    lead.get("source_title"),
                    lead.get("notes"),
                    lead.get("score"),
                    lead.get("date_posted"),
                    now,
                ),
            )
        conn.commit()


def list_leads(db_path: str, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
    with connect(db_path) as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM leads ORDER BY COALESCE(score, -1) DESC, created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
        return [dict(r) for r in cur.fetchall()]

