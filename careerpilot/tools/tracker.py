"""The agent's persistent memory: a tiny SQLite table of applications.

Every completed run is saved here so CareerPilot remembers what you've applied
to - with its fit score and full generated content - across sessions. The extra
helpers at the bottom power the dashboard (averages, status counts, all gaps).
"""

import json
import sqlite3
from datetime import datetime

from ..config import DB_PATH


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                company    TEXT,
                role       TEXT,
                fit_score  INTEGER,
                status     TEXT DEFAULT 'drafted',
                revisions  INTEGER DEFAULT 0,
                data       TEXT
            )
            """
        )


def save_application(result: dict) -> int:
    """Store a full pipeline result. Returns the new row id."""
    init_db()
    match = result.get("match") or {}
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO applications "
            "(created_at, company, role, fit_score, status, revisions, data) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                datetime.now().isoformat(timespec="seconds"),
                result.get("company"),
                result.get("role"),
                match.get("fit_score"),
                "drafted",
                result.get("revisions", 0),
                json.dumps(result),
            ),
        )
        return cur.lastrowid


def list_applications() -> list:
    """Lightweight rows (no heavy JSON) for the history list and dashboard."""
    init_db()
    with _conn() as c:
        rows = c.execute(
            "SELECT id, created_at, company, role, fit_score, status, revisions "
            "FROM applications ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_application(app_id: int) -> dict | None:
    """The full stored result for one application."""
    init_db()
    with _conn() as c:
        row = c.execute(
            "SELECT data FROM applications WHERE id = ?", (app_id,)
        ).fetchone()
        return json.loads(row["data"]) if row else None


def update_status(app_id: int, status: str) -> None:
    """Move an application along your pipeline: drafted -> applied -> interview..."""
    init_db()
    with _conn() as c:
        c.execute(
            "UPDATE applications SET status = ? WHERE id = ?", (status, app_id)
        )


def delete_application(app_id: int) -> None:
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM applications WHERE id = ?", (app_id,))


# --- dashboard helpers ------------------------------------------------------

def stats() -> dict:
    """A quick summary of everything you've run: totals, average fit, statuses."""
    apps = list_applications()
    scores = [a["fit_score"] for a in apps if a["fit_score"] is not None]
    status_counts: dict = {}
    for a in apps:
        status_counts[a["status"]] = status_counts.get(a["status"], 0) + 1
    return {
        "total": len(apps),
        "avg_fit": round(sum(scores) / len(scores), 1) if scores else 0,
        "status_counts": status_counts,
    }


def all_gaps() -> list:
    """Every 'gap' across every application - feeds the Gap Coach agent."""
    init_db()
    gaps = []
    with _conn() as c:
        for row in c.execute("SELECT data FROM applications"):
            data = json.loads(row["data"])
            gaps.extend((data.get("match") or {}).get("gaps", []))
    return gaps


# Statuses you can move an application through (used by the UI dropdown).
STATUSES = ["drafted", "applied", "interview", "offer", "rejected"]
