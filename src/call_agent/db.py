"""Saves and loads leads in a local SQLite database (a single file).

All database code lives in this one file, so moving to a bigger database
later means changing only this file.

Security note: every query passes values through "?" placeholders instead
of pasting text into the SQL. That stops a caller's words (for example, a
name containing SQL commands) from ever being run as SQL.
"""

import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .models import Lead

DEFAULT_DB_PATH = "data/leads.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT NOT NULL,
    prospect_name TEXT,
    urgency       TEXT NOT NULL,
    lead_json     TEXT NOT NULL,
    summary       TEXT NOT NULL
)
"""


@dataclass(frozen=True)
class StoredLead:
    """A lead as saved in the database."""

    id: int
    created_at: str
    lead: Lead
    summary: str


def get_db_path() -> Path:
    """Where the database file lives. Override with DATABASE_PATH in .env."""
    return Path(os.getenv("DATABASE_PATH", DEFAULT_DB_PATH))


def _connect(db_path=None) -> sqlite3.Connection:
    path = Path(db_path) if db_path is not None else get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)  # creates the table only if it is missing
    return connection


def _to_stored_lead(row: sqlite3.Row) -> StoredLead:
    return StoredLead(
        id=row["id"],
        created_at=row["created_at"],
        lead=Lead.model_validate_json(row["lead_json"]),
        summary=row["summary"],
    )


def init_db(db_path=None) -> None:
    """Create the database file and table if they do not exist yet.

    Safe to run any number of times: existing leads are never erased.
    """
    with closing(_connect(db_path)):
        pass


def save_lead(lead: Lead, summary: str, db_path=None) -> int:
    """Save one lead and its summary. Returns the new lead's id."""
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(_connect(db_path)) as connection:
        with connection:  # saves (commits) the change, or undoes it on error
            cursor = connection.execute(
                "INSERT INTO leads "
                "(created_at, prospect_name, urgency, lead_json, summary) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    created_at,
                    lead.prospect_name,
                    lead.urgency.value,
                    lead.model_dump_json(),
                    summary,
                ),
            )
            new_id = cursor.lastrowid
    return new_id


def get_lead(lead_id: int, db_path=None) -> StoredLead | None:
    """Fetch one saved lead, or None if there is no lead with that id."""
    with closing(_connect(db_path)) as connection:
        row = connection.execute(
            "SELECT * FROM leads WHERE id = ?", (lead_id,)
        ).fetchone()
    return _to_stored_lead(row) if row else None


def list_leads(limit: int = 50, offset: int = 0, db_path=None) -> list[StoredLead]:
    """Newest leads first. `offset` skips that many leads (for paging)."""
    if limit < 1 or offset < 0:
        raise ValueError("limit must be at least 1 and offset cannot be negative.")
    with closing(_connect(db_path)) as connection:
        rows = connection.execute(
            "SELECT * FROM leads ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [_to_stored_lead(row) for row in rows]