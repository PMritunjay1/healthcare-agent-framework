"""One private SQLite connection per demo workspace."""

import sqlite3
from datetime import date


class Workspace:
    def __init__(self, path=":memory:"):
        # A Streamlit session may rerun on a different thread. Never cache this globally.
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY,
                name TEXT COLLATE NOCASE NOT NULL,
                dob TEXT NOT NULL,
                created TEXT NOT NULL,
                body TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS appointments (
                name TEXT COLLATE NOCASE NOT NULL,
                day TEXT NOT NULL,
                facility TEXT COLLATE NOCASE NOT NULL,
                UNIQUE(name, day, facility)
            );
            CREATE TABLE IF NOT EXISTS seed (version INTEGER PRIMARY KEY);
        """)
        with self.conn:
            if self.conn.execute("INSERT OR IGNORE INTO seed VALUES (1)").rowcount:
                self.conn.executemany(
                    "INSERT INTO notes(name,dob,created,body) VALUES (?,?,?,?)",
                    [
                        (
                            "Sarah Tancredi",
                            "1992-06-03",
                            "2025-05-10",
                            "Routine follow-up requested.",
                        ),
                        (
                            "Michael Chen",
                            "1989-04-12",
                            "2025-06-04",
                            "Requested a copy of the visit summary.",
                        ),
                    ],
                )

    def notes(self, name):
        return self.conn.execute(
            "SELECT created, body FROM notes WHERE name=? ORDER BY id DESC", (name,)
        ).fetchall()

    def add(self, name, dob, body):
        with self.conn:
            existing = self.conn.execute(
                "SELECT dob FROM notes WHERE name=? LIMIT 1", (name,)
            ).fetchone()
            if existing and existing[0] != dob:
                return "That demo name has a different birth date. Check the name and date."
            self.conn.execute(
                "INSERT INTO notes(name,dob,created,body) VALUES (?,?,?,?)",
                (name, dob, date.today().isoformat(), body),
            )
        return f"Saved a demo note for {name}."

    def update(self, name, body):
        with self.conn:
            changed = self.conn.execute(
                "UPDATE notes SET body=? WHERE id=(SELECT max(id) FROM notes WHERE name=?)",
                (body, name),
            ).rowcount
        return (
            f"Updated the latest note for {name}." if changed else "No matching notes."
        )

    def delete(self, name):
        with self.conn:
            count = self.conn.execute(
                "DELETE FROM notes WHERE name=?", (name,)
            ).rowcount
        return f"Deleted {count} demo note(s) for {name}."

    def book(self, name, day, facility):
        with self.conn:
            added = self.conn.execute(
                "INSERT INTO appointments VALUES (?,?,?) ON CONFLICT DO NOTHING",
                (name, day, facility),
            ).rowcount
        if not added:
            return "This demo appointment already exists."
        return f"Confirmed demo appointment for {name} on {day} at {facility}."

    def appointments(self, name):
        return self.conn.execute(
            "SELECT day, facility FROM appointments WHERE name=? ORDER BY day, facility",
            (name,),
        ).fetchall()
