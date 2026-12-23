"""Small SQLite data layer.

SQLite keeps the first deployment simple. The table layout maps cleanly to
PostgreSQL when the product needs multiple server instances.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import settings


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    settings.ensure_directories()
    connection = sqlite3.connect(settings.database_path)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db() -> None:
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                owner TEXT NOT NULL,
                source TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                pages INTEGER NOT NULL DEFAULT 0,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'ready',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                owner TEXT NOT NULL,
                instruction TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'processing',
                output_path TEXT,
                output_name TEXT,
                message TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY(document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                direction TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                owner TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def insert_document(document: dict[str, Any]) -> None:
    with connect() as db:
        db.execute(
            """
            INSERT INTO documents
                (id, owner, source, filename, stored_path, pages, size_bytes, status, created_at)
            VALUES (:id, :owner, :source, :filename, :stored_path, :pages,
                    :size_bytes, :status, :created_at)
            """,
            document,
        )


def get_document(document_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    return dict(row) if row else None


def latest_documents(owner: str, limit: int = 2) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM documents WHERE owner = ? ORDER BY created_at DESC LIMIT ?",
            (owner, limit),
        ).fetchall()
    return rows_to_dicts(rows)


def list_documents(limit: int = 50) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM documents ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return rows_to_dicts(rows)


def insert_job(job: dict[str, Any]) -> None:
    with connect() as db:
        db.execute(
            """
            INSERT INTO jobs
                (id, document_id, owner, instruction, action, status, created_at)
            VALUES (:id, :document_id, :owner, :instruction, :action, :status, :created_at)
            """,
            job,
        )


def finish_job(job_id: str, status: str, output_path: str | None,
               output_name: str | None, message: str) -> None:
    with connect() as db:
        db.execute(
            """
            UPDATE jobs
            SET status = ?, output_path = ?, output_name = ?, message = ?, completed_at = ?
            WHERE id = ?
            """,
            (status, output_path, output_name, message, utc_now(), job_id),
        )


def get_job(job_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return dict(row) if row else None


def list_jobs(limit: int = 50) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return rows_to_dicts(rows)


def log_message(owner: str, direction: str, body: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO messages (owner, direction, body, created_at) VALUES (?, ?, ?, ?)",
            (owner, direction, body[:4000], utc_now()),
        )


def log_download(job_id: str, owner: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO downloads (job_id, owner, created_at) VALUES (?, ?, ?)",
            (job_id, owner, utc_now()),
        )


def dashboard_stats() -> dict[str, Any]:
    with connect() as db:
        total_documents = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        completed_jobs = db.execute(
            "SELECT COUNT(*) FROM jobs WHERE status = 'completed'").fetchone()[0]
        failed_jobs = db.execute(
            "SELECT COUNT(*) FROM jobs WHERE status = 'failed'").fetchone()[0]
        active_users = db.execute(
            "SELECT COUNT(DISTINCT owner) FROM documents").fetchone()[0]
        downloads = db.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
        recent_activity = db.execute(
            "SELECT owner, direction, body, created_at FROM messages "
            "ORDER BY created_at DESC LIMIT 10"
        ).fetchall()

    return {
        "total_pdfs_processed": completed_jobs,
        "total_documents": total_documents,
        "failed_jobs": failed_jobs,
        "active_users": active_users,
        "downloads": downloads,
        "recent_activity": rows_to_dicts(recent_activity),
    }
