"""What was asked, what came out, and what people thought of it."""

import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, release TEXT NOT NULL, question TEXT NOT NULL,
    outcome TEXT NOT NULL, reason TEXT NOT NULL, answer TEXT NOT NULL, cited TEXT,
    passages TEXT NOT NULL, seconds REAL NOT NULL, tokens INTEGER NOT NULL,
    trace TEXT, vote INTEGER CHECK (vote IN (-1, 1)), note TEXT
);
"""


class Store:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.db.executescript(SCHEMA)

    def add(self, release: str, question: str, result, tokens: int, trace: str | None = None) -> int:
        with self.lock, self.db:
            return self.db.execute(
                "INSERT INTO questions (at, release, question, outcome, reason, answer, cited,"
                " passages, seconds, tokens, trace) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (datetime.now(UTC).isoformat(timespec="seconds"), release, question,
                 result.outcome, result.reason, result.answer, result.cited,
                 json.dumps(result.passages), result.seconds["total"], tokens, trace),
            ).lastrowid  # fmt: skip

    def vote(self, id: int, vote: int, note: str) -> bool:
        with self.lock, self.db:
            done = self.db.execute("UPDATE questions SET vote = ?, note = ? WHERE id = ?",
                                   (vote, note, id))  # fmt: skip
            return done.rowcount == 1

    def trace(self, id: int) -> str | None:
        with self.lock:
            return self.db.execute("SELECT trace FROM questions WHERE id = ?", (id,)).fetchone()[0]

    def insights(self) -> dict:
        def rows(sql):
            with self.lock:
                return [dict(r) for r in self.db.execute(sql)]

        return {
            "totals": rows("""
                SELECT release, count(*) AS asked, sum(outcome = 'answered') AS answered,
                       sum(outcome = 'unknown') AS unknown, sum(outcome = 'failed') AS failed,
                       ifnull(sum(vote = 1), 0) AS up, ifnull(sum(vote = -1), 0) AS down,
                       round(avg(seconds), 1) AS seconds, sum(tokens) AS tokens
                FROM questions GROUP BY release ORDER BY max(id) DESC"""),
            # A page whose answers people don't like needs an editor.
            "pages": rows("""
                SELECT substr(cited, 1, instr(cited, '#') - 1) AS page, count(*) AS cited,
                       ifnull(sum(vote = 1), 0) AS up, sum(vote = -1) AS down
                FROM questions WHERE cited IS NOT NULL GROUP BY page HAVING down > 0
                ORDER BY down DESC, cited DESC LIMIT 20"""),
            # A question without an answer means a gap in the documents or in the search.
            "gaps": rows("""
                SELECT question, count(*) AS asked, reason, max(at) AS last FROM questions
                WHERE outcome = 'unknown' GROUP BY lower(trim(question))
                ORDER BY asked DESC, last DESC LIMIT 20"""),
            # Why answers were refused points at the prompt.
            "reasons": rows("""
                SELECT reason, count(*) AS n FROM questions WHERE outcome <> 'answered'
                GROUP BY reason ORDER BY n DESC"""),
            "notes": rows("""
                SELECT question, answer, note, cited, at FROM questions
                WHERE vote = -1 ORDER BY id DESC LIMIT 20"""),
        }
