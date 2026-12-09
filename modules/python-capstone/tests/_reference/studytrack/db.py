"""Saving study sessions in SQLite, and reading them back."""

import sqlite3
from datetime import date


def connect(path):
    """Open the database at `path`, make the sessions table if it isn't there, and return
    the connection."""
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY,
            subject TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            day TEXT NOT NULL,
            note TEXT
        )
    """)
    return conn


def add_session(conn, session):
    """Save one Session for good."""
    conn.execute(
        "INSERT INTO sessions (subject, minutes, day, note) VALUES (?, ?, ?, ?)",
        (session.subject, session.minutes, session.day.isoformat(), session.note),
    )
    conn.commit()


def totals(conn, since=None):
    """Minutes per subject, biggest first, ties in name order: [("Python", 120), ...].

    With `since` (a date), only sessions on that day or later count."""
    sql = "SELECT subject, SUM(minutes) AS total FROM sessions"
    params = []
    if since is not None:
        sql = sql + " WHERE day >= ?"
        params.append(since.isoformat())
    sql = sql + " GROUP BY subject ORDER BY total DESC, subject"
    rows = conn.execute(sql, params).fetchall()
    return [(row[0], row[1]) for row in rows]


def study_days(conn):
    """Every day with at least one session, as a set of dates."""
    rows = conn.execute("SELECT DISTINCT day FROM sessions").fetchall()
    return {date.fromisoformat(row[0]) for row in rows}
