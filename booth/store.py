"""Each worker uses its own connection. Only the locked main process recovers jobs."""

import json
import sqlite3
import uuid
from dataclasses import asdict

from .config import Event
from .layout import PDF, PrintBlocked


class Store:
    def __init__(self, path):
        self.path = path
        self.db = sqlite3.connect(path, timeout=10)
        self.db.row_factory = sqlite3.Row

    def startup(self):
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,data TEXT);
        CREATE TABLE IF NOT EXISTS sessions(
          id TEXT PRIMARY KEY,event INTEGER,state TEXT,original TEXT,photo TEXT,
          created TEXT DEFAULT CURRENT_TIMESTAMP, config TEXT);
        CREATE TABLE IF NOT EXISTS jobs(
          id INTEGER PRIMARY KEY,session TEXT,printer TEXT,copies INTEGER,
          state TEXT,receipt TEXT,guest INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE UNIQUE INDEX IF NOT EXISTS guest_once ON jobs(session) WHERE guest=1;
        CREATE UNIQUE INDEX IF NOT EXISTS pending ON jobs(session) WHERE state IN ('queued','sending');
        UPDATE jobs SET state='uncertain' WHERE state='sending';
        UPDATE sessions SET state='interrupted' WHERE state IN ('capturing','preview','accepted');
        """)
        # Old pending orders must retain the original 4 × 6 restriction.
        fields = {r["name"] for r in self.db.execute("PRAGMA table_info(jobs)")}
        if "paper" not in fields:
            self.db.execute("ALTER TABLE jobs ADD COLUMN paper TEXT DEFAULT '4 × 6'")
        if "layout" not in fields:
            self.db.execute(
                "ALTER TABLE jobs ADD COLUMN layout TEXT DEFAULT 'Fit to page'"
            )
        if not self.events():
            self.save(Event())

    def get(self, key):
        row = self.db.execute(
            "SELECT value FROM settings WHERE key=?", (key,)
        ).fetchone()
        return row[0] if row else None

    def set(self, key, value):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value)
            )

    def events(self):
        return {
            r[0]: Event(**json.loads(r[1]))
            for r in self.db.execute("SELECT * FROM events ORDER BY id")
        }

    def save(self, event, id=None):
        with self.db:
            row = self.db.execute(
                "INSERT OR REPLACE INTO events VALUES (?,?)",
                (id, json.dumps(asdict(event))),
            )
            self.db.execute(
                "INSERT OR REPLACE INTO settings VALUES ('active',?)", (row.lastrowid,)
            )
        return row.lastrowid

    def begin(self, event_id, event):
        sid = uuid.uuid4().hex
        with self.db:
            self.db.execute(
                "INSERT INTO sessions(id,event,state,config) VALUES(?,?,'capturing',?)",
                (sid, event_id, json.dumps(asdict(event))),
            )
        return sid

    def update(self, sid, state, original=None, photo=None):
        with self.db:
            self.db.execute(
                "UPDATE sessions SET state=?,original=coalesce(?,original),photo=coalesce(?,photo) WHERE id=?",
                (state, original, photo, sid),
            )

    def history(self, event):
        return self.db.execute(
            """SELECT s.*, (SELECT group_concat('#' || j.id || ' ' || j.state || ' ×' || j.copies || CASE WHEN j.state='submitted' THEN ' (Windows ' || j.receipt || ')' ELSE '' END, ', ') FROM jobs j WHERE j.session=s.id) prints
        FROM sessions s WHERE event=? ORDER BY s.rowid DESC""",
            (event,),
        ).fetchall()

    def enqueue(self, sid, event, copies, guest=True):
        if not 1 <= copies <= event.copies:
            raise ValueError("Copy limit exceeded.")
        with self.db:
            row = self.db.execute(
                "SELECT * FROM sessions WHERE id=?", (sid,)
            ).fetchone()
            if (
                not row
                or not row["photo"]
                or row["event"] != self.get("active")
                or (guest and row["state"] != "accepted")
            ):
                raise ValueError("Photo unavailable or already ordered.")
            job = self.db.execute(
                "INSERT INTO jobs(session,printer,copies,state,guest,paper,layout) VALUES(?,?,?,'queued',?,?,?)",
                (sid, event.printer, copies, int(guest), event.paper, event.layout),
            )
            if guest:
                self.db.execute(
                    "UPDATE sessions SET state='complete' WHERE id=?", (sid,)
                )
            return job.lastrowid

    def dispatch(self, adapter):
        import logging

        with self.db:
            job = self.db.execute("""UPDATE jobs SET state='sending' WHERE id=(
              SELECT min(id) FROM jobs WHERE state='queued') RETURNING *""").fetchone()
        if not job:
            return False
        try:
            path = self.db.execute(
                "SELECT photo FROM sessions WHERE id=?", (job["session"],)
            ).fetchone()[0]
            receipt = adapter(job["printer"]).submit(
                path, job["copies"], job["id"], job["paper"], job["layout"]
            )
            state = {"Simulation": "simulated", PDF: "pdf"}.get(
                job["printer"], "submitted"
            )
        except PrintBlocked as error:
            logging.warning(
                "Print job %s blocked before submission: %s", job["id"], error
            )
            state, receipt = "blocked", str(error)
        except Exception as error:
            logging.exception("Check print job %s before reprinting", job["id"])
            state, receipt = "uncertain", str(error)
        with self.db:
            self.db.execute(
                "UPDATE jobs SET state=?,receipt=? WHERE id=?",
                (state, str(receipt), job["id"]),
            )
        return True
