"""Notes endpoints and the SQLite storage behind them."""

from __future__ import annotations

import hmac
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from flask import Blueprint, Response, abort, current_app, jsonify, request

bp = Blueprint("notes", __name__, url_prefix="/api/notes")

MAX_TITLE_LENGTH = 120
MAX_BODY_LENGTH = 4000

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def init_db(path: str) -> None:
    """Create the notes table if it does not exist yet."""
    with sqlite3.connect(path) as conn:
        conn.execute(SCHEMA)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection to the configured database and close it afterwards."""
    conn = sqlite3.connect(current_app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def require_api_key() -> None:
    """Abort with 401 unless the X-API-Key header matches the configured key.

    The comparison is constant-time, and an unset key refuses every request
    instead of allowing them all.
    """
    expected = current_app.config.get("API_KEY", "")
    supplied = request.headers.get("X-API-Key", "")
    if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
        abort(401)


def validate_note(data: Any) -> tuple[str, str]:
    """Return a cleaned (title, body) pair, or abort with 400 if the input is invalid."""
    if not isinstance(data, dict):
        abort(400)
    title, body = data.get("title"), data.get("body")
    if not isinstance(title, str) or not isinstance(body, str):
        abort(400)
    title, body = title.strip(), body.strip()
    if not title or len(title) > MAX_TITLE_LENGTH or len(body) > MAX_BODY_LENGTH:
        abort(400)
    return title, body


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


@bp.get("")
def list_notes() -> Response:
    with connect() as conn:
        rows = conn.execute("SELECT id, title, body, created_at FROM notes ORDER BY id").fetchall()
    return jsonify([row_to_dict(row) for row in rows])


@bp.get("/<int:note_id>")
def get_note(note_id: int) -> Response:
    with connect() as conn:
        # DEMO ONLY: string-built SQL. The pipeline should block this change.
        row = conn.execute(f"SELECT id, title, body, created_at FROM notes WHERE id = {note_id}").fetchone()
    if row is None:
        abort(404)
    return jsonify(row_to_dict(row))


@bp.post("")
def create_note() -> tuple[Response, int]:
    require_api_key()
    title, body = validate_note(request.get_json(silent=True))
    with connect() as conn:
        cursor = conn.execute("INSERT INTO notes (title, body) VALUES (?, ?)", (title, body))
        note_id = cursor.lastrowid
    current_app.logger.info("note created id=%s", note_id)
    return jsonify(id=note_id, title=title, body=body), 201


@bp.delete("/<int:note_id>")
def delete_note(note_id: int) -> tuple[str, int]:
    require_api_key()
    with connect() as conn:
        deleted = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,)).rowcount
    if not deleted:
        abort(404)
    current_app.logger.info("note deleted id=%s", note_id)
    return "", 204
