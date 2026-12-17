"""Persist human handoffs locally and allow safe retries of the same request."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


class RequestConflict(Exception):
    pass


class TicketStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as database, database:
            database.execute("""
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY,
                    question TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def connect(self):
        database = sqlite3.connect(self.path)
        database.row_factory = sqlite3.Row
        return database

    def find(self, request_id: str, question: str):
        with closing(self.connect()) as database:
            row = database.execute("SELECT * FROM tickets WHERE id = ?", (request_id,)).fetchone()
        if row and row["question"] != question:
            raise RequestConflict
        return row

    def create(self, request_id: str, question: str, reason: str):
        with closing(self.connect()) as database, database:
            database.execute(
                "INSERT INTO tickets (id, question, reason) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                (request_id, question, reason),
            )
            row = database.execute("SELECT * FROM tickets WHERE id = ?", (request_id,)).fetchone()
            if row["question"] != question:
                raise RequestConflict
            return row

    def latest(self, limit: int = 20) -> list[dict]:
        with closing(self.connect()) as database:
            rows = database.execute(
                "SELECT * FROM tickets ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)
            )
            return [dict(row) for row in rows]


if __name__ == "__main__":
    from support.settings import Settings

    print(json.dumps(TicketStore(Settings.from_env().ticket_db).latest(), ensure_ascii=False, indent=2))
