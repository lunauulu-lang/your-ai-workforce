"""Memory that survives restarts, stored in one SQLite file.

Three kinds of memory, kept apart on purpose:
  * messages - the recent conversation with one customer (short-term)
  * facts    - durable notes a person approved, such as "prefers email"
  (long-term)
  * jobs     - receipts of finished work, so you can audit what happened
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, thread TEXT NOT NULL, role TEXT NOT NULL,
    content TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY, subject TEXT NOT NULL, fact TEXT NOT NULL,
    source TEXT NOT NULL, approved_by TEXT NOT NULL,
    created REAL NOT NULL,
    UNIQUE(subject, fact));
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY, worker TEXT NOT NULL, task TEXT NOT NULL,
    status TEXT NOT NULL, receipt TEXT NOT NULL, created REAL NOT NULL);
"""


class Memory:
    def __init__(self, path: str | Path = "workforce.db"):
        self.db = sqlite3.connect(str(path))
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    # short-term
    # -----------------------------------------------------------
    def add_message(self, thread: str, role: str, content: str) -> None:
        if role not in {"user", "assistant"}:
            raise ValueError("role must be 'user' or 'assistant'")
        with self.db:
            self.db.execute(
                "INSERT INTO messages(thread, role, content, created) "
                "VALUES (?,?,?,?)",
                (thread, role, content, time.time()),
            )

    def recent(self, thread: str, limit: int = 6) -> list[dict]:
        rows = self.db.execute(
            "SELECT role, content FROM messages WHERE thread=? "
            "ORDER BY id DESC LIMIT ?",
            (thread, limit),
        ).fetchall()
        return [{"role": r, "content": c} for r, c in reversed(rows)]

    # long-term
    # ------------------------------------------------------------
    def remember(
        self, subject: str, fact: str, source: str, approved_by: str
    ) -> bool:
        """Store a fact only with a named approver. Returns False if
        already known."""
        if not approved_by.strip():
            raise ValueError("a person must approve every long-term fact")
        with self.db:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO facts"
                "(subject, fact, source, approved_by, created) "
                "VALUES (?,?,?,?,?)",
                (
                    subject,
                    fact.strip(),
                    source,
                    approved_by,
                    time.time(),
                ),
            )
        return cur.rowcount == 1

    def facts_about(self, subject: str) -> list[str]:
        rows = self.db.execute(
            "SELECT fact FROM facts WHERE subject=? ORDER BY id",
            (subject,),
        ).fetchall()
        return [r[0] for r in rows]

    def forget(self, subject: str) -> int:
        with self.db:
            cur = self.db.execute(
                "DELETE FROM facts WHERE subject=?", (subject,)
            )
            self.db.execute(
                "DELETE FROM messages WHERE thread=?", (subject,)
            )
        return cur.rowcount

    # receipts
    # -------------------------------------------------------------
    def save_job(
        self, worker: str, task: str, status: str, receipt: dict
    ) -> int:
        with self.db:
            cur = self.db.execute(
                "INSERT INTO jobs"
                "(worker, task, status, receipt, created) "
                "VALUES (?,?,?,?,?)",
                (
                    worker,
                    task,
                    status,
                    json.dumps(receipt, ensure_ascii=False),
                    time.time(),
                ),
            )
        return int(cur.lastrowid)

    def job_counts(self) -> dict[str, int]:
        rows = self.db.execute(
            "SELECT status, COUNT(*) FROM jobs GROUP BY status"
        ).fetchall()
        return dict(rows)
