import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT,
    title TEXT,
    company TEXT,
    location TEXT,
    url TEXT,
    tags TEXT,
    posted_at TEXT,
    scraped_at TEXT
);
CREATE TABLE IF NOT EXISTS ingest_runs (
    run_at TEXT,
    source_used TEXT,
    count INTEGER,
    errors TEXT
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def upsert_jobs(jobs: list[dict]):
    """Insert new listings, update existing ones. Dedup key is the job id."""
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        for j in jobs:
            conn.execute(
                """INSERT INTO jobs (id, source, title, company, location, url, tags, posted_at, scraped_at)
                   VALUES (:id, :source, :title, :company, :location, :url, :tags, :posted_at, :scraped_at)
                   ON CONFLICT(id) DO UPDATE SET
                     title=excluded.title, company=excluded.company, location=excluded.location,
                     tags=excluded.tags, posted_at=excluded.posted_at, scraped_at=excluded.scraped_at
                """,
                {**j, "scraped_at": now},
            )


def log_run(source_used: str | None, count: int, errors: list[str]):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO ingest_runs (run_at, source_used, count, errors) VALUES (?, ?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), source_used, count, "; ".join(errors)),
        )


def list_jobs(limit: int = 100, query: str | None = None):
    with get_conn() as conn:
        if query:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE title LIKE ? OR company LIKE ? ORDER BY scraped_at DESC LIMIT ?",
                (f"%{query}%", f"%{query}%", limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY scraped_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


def last_run():
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM ingest_runs ORDER BY run_at DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None
