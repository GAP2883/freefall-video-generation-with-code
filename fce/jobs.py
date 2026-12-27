from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

class JobStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    output_path TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    message TEXT
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS render_lock (
                    lock_id INTEGER PRIMARY KEY CHECK(lock_id = 1),
                    owner TEXT NOT NULL
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=10)

    def create(self, job_id: str, kind: str, output_path: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute(
                "INSERT INTO jobs VALUES (?, ?, 'QUEUED', ?, ?, ?, NULL)",
                (job_id, kind, output_path, now, now),
            )

    def update(self, job_id: str, status: str, message: str | None = None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute(
                "UPDATE jobs SET status=?, updated_at=?, message=? WHERE job_id=?",
                (status, now, message, job_id),
            )

    def get(self, job_id: str):
        with self._connect() as db:
            row = db.execute(
                "SELECT job_id,kind,status,output_path,created_at,updated_at,message "
                "FROM jobs WHERE job_id=?", (job_id,)
            ).fetchone()
        if not row:
            return None
        keys = ("job_id","kind","status","output_path","created_at","updated_at","message")
        return dict(zip(keys, row))

    @contextmanager
    def render_lease(self, owner: str):
        acquired = False
        try:
            with self._connect() as db:
                try:
                    db.execute("INSERT INTO render_lock(lock_id,owner) VALUES (1,?)", (owner,))
                    acquired = True
                except sqlite3.IntegrityError:
                    raise RuntimeError("Another FCE render is already active.")
            yield
        finally:
            if acquired:
                with self._connect() as db:
                    db.execute("DELETE FROM render_lock WHERE lock_id=1 AND owner=?", (owner,))
