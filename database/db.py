import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional
from models import Job
from utils.logger import logger


class Database:
    def __init__(self, db_path: str = "applications.db"):
        self.db_path = db_path

    def init(self):
        """Create tables if they do not exist."""
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS seen_jobs (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform  TEXT NOT NULL,
                    job_id    TEXT NOT NULL,
                    seen_at   TEXT NOT NULL,
                    UNIQUE(platform, job_id)
                );

                CREATE TABLE IF NOT EXISTS applications (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform     TEXT NOT NULL,
                    job_id       TEXT NOT NULL,
                    title        TEXT,
                    company      TEXT,
                    location     TEXT,
                    url          TEXT,
                    match_score  REAL DEFAULT 0,
                    match_reason TEXT,
                    cover_letter TEXT,
                    status       TEXT DEFAULT 'found',
                    applied_at   TEXT,
                    created_at   TEXT NOT NULL
                );
            """)
        logger.info("Database initialised")

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ── seen-jobs tracking ─────────────────────────────────────────────────

    def is_job_seen(self, platform: str, job_id: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM seen_jobs WHERE platform=? AND job_id=?",
                (platform, job_id),
            ).fetchone()
        return row is not None

    def mark_job_seen(self, platform: str, job_id: str):
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO seen_jobs (platform, job_id, seen_at) VALUES (?,?,?)",
                (platform, job_id, datetime.utcnow().isoformat()),
            )

    # ── application tracking ───────────────────────────────────────────────

    def save_application(
        self,
        job: Job,
        cover_letter: str = "",
        status: str = "found",
    ):
        applied_at = datetime.utcnow().isoformat() if status == "applied" else None
        with self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO applications
                   (platform, job_id, title, company, location, url,
                    match_score, match_reason, cover_letter, status, applied_at, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    job.platform,
                    job.job_id,
                    job.title,
                    job.company,
                    job.location,
                    job.url,
                    job.match_score,
                    job.match_reason,
                    cover_letter,
                    status,
                    applied_at,
                    datetime.utcnow().isoformat(),
                ),
            )

    def stats(self) -> dict:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) as cnt FROM applications GROUP BY status"
            ).fetchall()
        return {r["status"]: r["cnt"] for r in rows}
