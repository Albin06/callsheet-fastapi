"""Storage: Postgres when DATABASE_URL/POSTGRES_URL is set (Vercel), otherwise local SQLite."""
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager

SCHEMA = "CREATE TABLE IF NOT EXISTS sheets (id TEXT PRIMARY KEY, token TEXT NOT NULL, data TEXT NOT NULL)"


def _pg_url() -> str | None:
    return os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")


@contextmanager
def _db():
    """Yields (connection, placeholder). Commits on success, closes always."""
    url = _pg_url()
    if url:
        import psycopg

        with psycopg.connect(url, connect_timeout=10) as conn:  # commits on clean exit
            conn.execute(SCHEMA)
            yield conn, "%s"
        return
    if os.getenv("VERCEL"):
        raise RuntimeError("Set DATABASE_URL (a Postgres connection string) in the Vercel project settings.")
    conn = sqlite3.connect(os.getenv("DB_PATH", "callsheet.db"))
    try:
        with conn:
            conn.execute(SCHEMA)
            yield conn, "?"
    finally:
        conn.close()


def create(data: dict) -> tuple[str, str]:
    sheet_id, token = secrets.token_urlsafe(6), secrets.token_urlsafe(16)
    with _db() as (c, p):
        c.execute(f"INSERT INTO sheets (id, token, data) VALUES ({p},{p},{p})", (sheet_id, token, json.dumps(data)))
    return sheet_id, token


def get(sheet_id: str) -> tuple[dict, str] | None:
    with _db() as (c, p):
        row = c.execute(f"SELECT data, token FROM sheets WHERE id={p}", (sheet_id,)).fetchone()
    return (json.loads(row[0]), row[1]) if row else None


def update(sheet_id: str, data: dict) -> None:
    with _db() as (c, p):
        c.execute(f"UPDATE sheets SET data={p} WHERE id={p}", (json.dumps(data), sheet_id))
