from __future__ import annotations

import json
import sqlite3
from collections.abc import MutableMapping
from typing import Any

SESSION_DB_KEY = "_cricket_ads_session_db"


def create_session_database() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE settings (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL
        );
        CREATE TABLE analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT NOT NULL,
            duration_sec REAL NOT NULL,
            rows_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    return connection


def get_session_database(
    session_state: MutableMapping[str, Any],
) -> sqlite3.Connection:
    connection = session_state.get(SESSION_DB_KEY)
    if connection is None:
        connection = create_session_database()
        session_state[SESSION_DB_KEY] = connection
    return connection


def save_settings(
    connection: sqlite3.Connection, settings: dict[str, Any]
) -> None:
    connection.execute(
        """
        INSERT INTO settings (key, value_json) VALUES ('current', ?)
        ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
        """,
        (json.dumps(settings),),
    )
    connection.commit()


def load_settings(connection: sqlite3.Connection) -> dict[str, Any]:
    row = connection.execute(
        "SELECT value_json FROM settings WHERE key = 'current'"
    ).fetchone()
    return json.loads(row["value_json"]) if row else {}


def save_analysis(
    connection: sqlite3.Connection,
    file_name: str,
    duration_sec: float,
    rows: list[dict[str, Any]],
) -> int:
    cursor = connection.execute(
        "INSERT INTO analyses (file_name, duration_sec, rows_json) VALUES (?, ?, ?)",
        (file_name, duration_sec, json.dumps(rows)),
    )
    connection.commit()
    return int(cursor.lastrowid)


def load_latest_analysis(
    connection: sqlite3.Connection,
) -> dict[str, Any] | None:
    row = connection.execute(
        """
        SELECT id, file_name, duration_sec, rows_json, created_at
        FROM analyses ORDER BY id DESC LIMIT 1
        """
    ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "file_name": row["file_name"],
        "duration_sec": row["duration_sec"],
        "rows": json.loads(row["rows_json"]),
        "created_at": row["created_at"],
    }


def clear_session_database(session_state: MutableMapping[str, Any]) -> None:
    connection = session_state.pop(SESSION_DB_KEY, None)
    if connection is not None:
        connection.close()
