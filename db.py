"""SQLite persistence layer for The Overlap (PS 04: Talk About This)."""

from __future__ import annotations

import json
import os
import random
import sqlite3
import string
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent
if os.environ.get("VERCEL") or not os.access(BASE_DIR, os.W_OK):
    DATA_DIR = Path("/tmp/the-overlap-data")
else:
    DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "overlap.db"

_DB_LOCK = threading.RLock()
_INITIALIZED = False


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    _ensure_data_dir()
    with _DB_LOCK:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def ensure_initialized() -> None:
    global _INITIALIZED
    if not _INITIALIZED or not DB_PATH.exists():
        init_db()
        _INITIALIZED = True


def init_db() -> None:
    """Create tables if they do not already exist and seed sample history."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rooms (
                code TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT 'Common Ground Session',
                person_a_name TEXT NOT NULL DEFAULT 'Person A',
                person_b_name TEXT NOT NULL DEFAULT 'Person B',
                person_a_interests TEXT NOT NULL DEFAULT '[]',
                person_b_interests TEXT NOT NULL DEFAULT '[]',
                depth_mode TEXT NOT NULL DEFAULT 'light',
                status TEXT NOT NULL DEFAULT 'waiting',
                last_session_id INTEGER,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_code TEXT,
                person_a_name TEXT NOT NULL,
                person_b_name TEXT NOT NULL,
                person_a_interests TEXT NOT NULL,
                person_b_interests TEXT NOT NULL,
                depth_mode TEXT NOT NULL DEFAULT 'light',
                overlap_score INTEGER NOT NULL,
                exact_count INTEGER NOT NULL DEFAULT 0,
                related_count INTEGER NOT NULL DEFAULT 0,
                analysis_json TEXT NOT NULL,
                starters_json TEXT NOT NULL,
                ai_enhanced INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS starter_interactions (
                session_id INTEGER NOT NULL,
                starter_index INTEGER NOT NULL,
                is_starred INTEGER NOT NULL DEFAULT 0,
                is_discussed INTEGER NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                updated_at REAL NOT NULL,
                PRIMARY KEY (session_id, starter_index),
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
            """
        )


def generate_room_code() -> str:
    chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    with get_conn() as conn:
        for _ in range(20):
            code = "OVL-" + "".join(random.choices(chars, k=4))
            row = conn.execute("SELECT 1 FROM rooms WHERE code = ?", (code,)).fetchone()
            if not row:
                return code
    return "OVL-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))


def _row_to_room(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "code": row["code"],
        "title": row["title"],
        "person_a_name": row["person_a_name"],
        "person_b_name": row["person_b_name"],
        "person_a_interests": json.loads(row["person_a_interests"]),
        "person_b_interests": json.loads(row["person_b_interests"]),
        "depth_mode": row["depth_mode"],
        "status": row["status"],
        "last_session_id": row["last_session_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_room(
    person_a_name: str = "Person A",
    person_b_name: str = "Person B",
    person_a_interests: list[str] | None = None,
    person_b_interests: list[str] | None = None,
    depth_mode: str = "light",
    title: str = "Live Common Ground Room",
) -> dict[str, Any]:
    now = time.time()
    code = generate_room_code()
    a_list = person_a_interests or []
    b_list = person_b_interests or []
    status = "ready" if (a_list and b_list) else "collecting"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO rooms (
                code, title, person_a_name, person_b_name,
                person_a_interests, person_b_interests,
                depth_mode, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                title,
                person_a_name.strip() or "Person A",
                person_b_name.strip() or "Person B",
                json.dumps(a_list),
                json.dumps(b_list),
                depth_mode if depth_mode in ("light", "deep") else "light",
                status,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM rooms WHERE code = ?", (code,)).fetchone()
        return _row_to_room(row)


def get_room(code: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM rooms WHERE code = ?", (code.upper().strip(),)).fetchone()
        return _row_to_room(row) if row else None


def update_room(code: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    code = code.upper().strip()
    now = time.time()
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM rooms WHERE code = ?", (code,)).fetchone()
        if not existing:
            return None

        room = _row_to_room(existing)
        a_name = str(updates.get("person_a_name", room["person_a_name"])).strip() or "Person A"
        b_name = str(updates.get("person_b_name", room["person_b_name"])).strip() or "Person B"
        a_interests = updates.get("person_a_interests", room["person_a_interests"])
        b_interests = updates.get("person_b_interests", room["person_b_interests"])
        depth_mode = updates.get("depth_mode", room["depth_mode"])
        if depth_mode not in ("light", "deep"):
            depth_mode = room["depth_mode"]
        last_session_id = updates.get("last_session_id", room["last_session_id"])

        status = updates.get("status")
        if not status:
            status = "ready" if (a_interests and b_interests) else "collecting"

        conn.execute(
            """
            UPDATE rooms
            SET person_a_name = ?, person_b_name = ?,
                person_a_interests = ?, person_b_interests = ?,
                depth_mode = ?, status = ?, last_session_id = ?, updated_at = ?
            WHERE code = ?
            """,
            (
                a_name,
                b_name,
                json.dumps(a_interests),
                json.dumps(b_interests),
                depth_mode,
                status,
                last_session_id,
                now,
                code,
            ),
        )
        row = conn.execute("SELECT * FROM rooms WHERE code = ?", (code,)).fetchone()
        return _row_to_room(row)


def save_session(
    *,
    room_code: str | None,
    person_a_name: str,
    person_b_name: str,
    person_a_interests: list[str],
    person_b_interests: list[str],
    depth_mode: str,
    overlap_score: int,
    exact_count: int,
    related_count: int,
    analysis: dict[str, Any],
    starters: list[dict[str, Any]],
    ai_enhanced: bool = False,
) -> dict[str, Any]:
    now = time.time()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO sessions (
                room_code, person_a_name, person_b_name,
                person_a_interests, person_b_interests,
                depth_mode, overlap_score, exact_count, related_count,
                analysis_json, starters_json, ai_enhanced, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                room_code,
                person_a_name,
                person_b_name,
                json.dumps(person_a_interests),
                json.dumps(person_b_interests),
                depth_mode,
                overlap_score,
                exact_count,
                related_count,
                json.dumps(analysis),
                json.dumps(starters),
                1 if ai_enhanced else 0,
                now,
            ),
        )
        session_id = cur.lastrowid
        if room_code:
            conn.execute(
                "UPDATE rooms SET last_session_id = ?, status = 'revealed', updated_at = ? WHERE code = ?",
                (session_id, now, room_code),
            )
    return get_session(session_id)  # type: ignore[return-value]


def _hydrate_interactions(conn: sqlite3.Connection, session_id: int, starters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM starter_interactions WHERE session_id = ?", (session_id,)
    ).fetchall()
    by_idx = {r["starter_index"]: dict(r) for r in rows}
    hydrated = []
    for idx, starter in enumerate(starters):
        item = dict(starter)
        inter = by_idx.get(idx)
        item["index"] = idx
        item["is_starred"] = bool(inter["is_starred"]) if inter else False
        item["is_discussed"] = bool(inter["is_discussed"]) if inter else False
        item["note"] = inter["note"] if inter else ""
        hydrated.append(item)
    return hydrated


def get_session(session_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not row:
            return None
        starters = _hydrate_interactions(conn, row["id"], json.loads(row["starters_json"]))
        return {
            "id": row["id"],
            "room_code": row["room_code"],
            "person_a_name": row["person_a_name"],
            "person_b_name": row["person_b_name"],
            "person_a_interests": json.loads(row["person_a_interests"]),
            "person_b_interests": json.loads(row["person_b_interests"]),
            "depth_mode": row["depth_mode"],
            "overlap_score": row["overlap_score"],
            "exact_count": row["exact_count"],
            "related_count": row["related_count"],
            "analysis": json.loads(row["analysis_json"]),
            "starters": starters,
            "ai_enhanced": bool(row["ai_enhanced"]),
            "created_at": row["created_at"],
        }


def list_sessions(limit: int = 20) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, room_code, person_a_name, person_b_name,
                   person_a_interests, person_b_interests, depth_mode,
                   overlap_score, exact_count, related_count, ai_enhanced, created_at
            FROM sessions
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        result = []
        for row in rows:
            starred_count = conn.execute(
                "SELECT COUNT(*) FROM starter_interactions WHERE session_id = ? AND is_starred = 1",
                (row["id"],),
            ).fetchone()[0]
            discussed_count = conn.execute(
                "SELECT COUNT(*) FROM starter_interactions WHERE session_id = ? AND is_discussed = 1",
                (row["id"],),
            ).fetchone()[0]
            result.append(
                {
                    "id": row["id"],
                    "room_code": row["room_code"],
                    "person_a_name": row["person_a_name"],
                    "person_b_name": row["person_b_name"],
                    "person_a_interests": json.loads(row["person_a_interests"]),
                    "person_b_interests": json.loads(row["person_b_interests"]),
                    "depth_mode": row["depth_mode"],
                    "overlap_score": row["overlap_score"],
                    "exact_count": row["exact_count"],
                    "related_count": row["related_count"],
                    "ai_enhanced": bool(row["ai_enhanced"]),
                    "starred_count": starred_count,
                    "discussed_count": discussed_count,
                    "created_at": row["created_at"],
                }
            )
        return result


def update_starter_interaction(
    session_id: int,
    starter_index: int,
    *,
    is_starred: bool | None = None,
    is_discussed: bool | None = None,
    note: str | None = None,
) -> dict[str, Any] | None:
    now = time.time()
    with get_conn() as conn:
        session = conn.execute("SELECT id FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not session:
            return None
        existing = conn.execute(
            "SELECT * FROM starter_interactions WHERE session_id = ? AND starter_index = ?",
            (session_id, starter_index),
        ).fetchone()
        cur_starred = bool(existing["is_starred"]) if existing else False
        cur_discussed = bool(existing["is_discussed"]) if existing else False
        cur_note = existing["note"] if existing else ""

        new_starred = cur_starred if is_starred is None else bool(is_starred)
        new_discussed = cur_discussed if is_discussed is None else bool(is_discussed)
        new_note = cur_note if note is None else str(note)[:500]

        conn.execute(
            """
            INSERT INTO starter_interactions (session_id, starter_index, is_starred, is_discussed, note, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, starter_index) DO UPDATE SET
                is_starred = excluded.is_starred,
                is_discussed = excluded.is_discussed,
                note = excluded.note,
                updated_at = excluded.updated_at
            """,
            (
                session_id,
                starter_index,
                1 if new_starred else 0,
                1 if new_discussed else 0,
                new_note,
                now,
            ),
        )
        return {
            "session_id": session_id,
            "starter_index": starter_index,
            "is_starred": new_starred,
            "is_discussed": new_discussed,
            "note": new_note,
        }


def delete_session(session_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0
