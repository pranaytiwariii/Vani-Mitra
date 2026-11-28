import hashlib
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import closing, contextmanager
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

router = APIRouter(prefix="/api/memory")
COOKIE = "voicemitra_learner"
HISTORY_LIMIT = 5
CLAIM_SECONDS = 120

SCHEMA = """
CREATE TABLE IF NOT EXISTS learners (
    id TEXT PRIMARY KEY, enabled INTEGER NOT NULL, revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS learning_sessions (
    id TEXT PRIMARY KEY, learner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL, mode TEXT NOT NULL, created INTEGER NOT NULL,
    target TEXT, digest TEXT, claim TEXT, claimed_at INTEGER, completed INTEGER,
    reliable INTEGER, UNIQUE (learner, target, digest)
);
CREATE INDEX IF NOT EXISTS learning_sessions_status ON learning_sessions(learner, completed);
CREATE TABLE IF NOT EXISTS learning_patterns (
    learner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    target TEXT NOT NULL, pattern TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'identified',
    mistakes INTEGER NOT NULL DEFAULT 0, recurrences INTEGER NOT NULL DEFAULT 0,
    practice_attempts INTEGER NOT NULL DEFAULT 0, original TEXT, correction TEXT,
    last_seen INTEGER NOT NULL, PRIMARY KEY (learner, target, pattern)
);
CREATE TABLE IF NOT EXISTS spontaneous_evidence (
    learner TEXT NOT NULL, target TEXT NOT NULL, pattern TEXT NOT NULL,
    expression TEXT NOT NULL, session TEXT NOT NULL REFERENCES learning_sessions(id) ON DELETE CASCADE,
    PRIMARY KEY (learner, target, pattern, expression),
    FOREIGN KEY (learner, target, pattern) REFERENCES learning_patterns ON DELETE CASCADE
);
"""


def words(text):
    return "".join(char if unicodedata.category(char)[0] in "LMN" else " "
                   for char in unicodedata.normalize("NFKC", text).casefold()).split()


def distinct_evidence(transcript, expressions):
    spoken = []
    for sentence in re.split(r"[.!?।！？\n]+", transcript):
        spoken.extend((*words(sentence), None))
    occupied = set()
    accepted = []
    candidates = {tuple(words(text)) for text in expressions}
    for phrase in sorted(candidates, key=lambda p: (-len(p), p)):
        if len(phrase) < 2 or any(
            previous[start:start + len(phrase)] == phrase
            for previous in accepted for start in range(len(previous) - len(phrase) + 1)
        ):
            continue
        # Use only one occurrence of a phrase, even when it was repeated.
        for start in range(len(spoken) - len(phrase) + 1):
            if tuple(spoken[start:start + len(phrase)]) != phrase:
                continue
            positions = set(range(start, start + len(phrase)))
            if positions.isdisjoint(occupied):
                occupied.update(positions)
                accepted.append(phrase)
                yield " ".join(phrase)
                break


class Memory:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def connect(self, *, write=False):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn

    def initialize(self):
        with self.connect() as db:
            db.executescript(SCHEMA)

    def configure(self, learner, enabled):
        with self.connect(write=True) as db:
            db.execute(
                "INSERT INTO learners (id, enabled) VALUES (?, ?) "
                "ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled, revision=revision+1 "
                "WHERE enabled != excluded.enabled", (learner, enabled),
            )

    def delete(self, learner):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM learners WHERE id=?", (learner,))

    def snapshot(self, learner):
        with self.connect() as db:
            profile = db.execute("SELECT enabled FROM learners WHERE id=?", (learner,)).fetchone()
            patterns = db.execute("""
                SELECT p.target, p.pattern AS pattern_id, p.state, p.mistakes, p.recurrences,
                       p.practice_attempts, p.last_seen, COUNT(e.expression) AS correct_uses,
                       COUNT(DISTINCT e.session) AS correct_sessions
                FROM learning_patterns AS p LEFT JOIN spontaneous_evidence AS e
                  USING (learner, target, pattern)
                WHERE p.learner=? GROUP BY p.target, p.pattern ORDER BY p.last_seen DESC, p.pattern
            """, (learner,)).fetchall()
            sessions = db.execute("""
                SELECT id, mode, target, completed, reliable FROM learning_sessions
                WHERE learner=? AND completed IS NOT NULL ORDER BY completed DESC, rowid DESC LIMIT 20
            """, (learner,)).fetchall()
        return {"enabled": bool(profile and profile["enabled"]), "exists": profile is not None,
                "patterns": [dict(row) for row in patterns], "sessions": [dict(row) for row in sessions]}

    def new_session(self, learner, mode="spontaneous"):
        if mode not in ("spontaneous", "practice"):
            raise ValueError("Unknown session mode")
        session = uuid4().hex
        with self.connect(write=True) as db:
            result = db.execute("""
                INSERT INTO learning_sessions (id, learner, revision, mode, created)
                SELECT ?, id, revision, ?, ? FROM learners WHERE id=? AND enabled=1
            """, (session, mode, int(time.time()), learner))
            if not result.rowcount:
                raise HTTPException(409, "Learning memory is disabled.")
        return session

    def claim(self, learner, session, target, digest, mode=None):
        now = int(time.time())
        claim = uuid4().hex
        with self.connect(write=True) as db:
            db.execute("""
                DELETE FROM learning_sessions WHERE learner=? AND completed IS NULL
                AND created < ? AND (claim IS NULL OR claimed_at < ?)
            """, (learner, now - 86400, now - CLAIM_SECONDS))
            db.execute("""
                UPDATE learning_sessions SET claim=NULL, claimed_at=NULL, digest=NULL, target=NULL
                WHERE learner=? AND completed IS NULL AND claimed_at < ?
            """, (learner, now - CLAIM_SECONDS))
            if db.execute("""
                SELECT 1 FROM learning_sessions WHERE learner=? AND claim IS NOT NULL AND completed IS NULL
            """, (learner,)).fetchone():
                raise HTTPException(409, "A learning session is already being analysed.")
            try:
                updated = db.execute("""
                    UPDATE learning_sessions SET target=?, digest=?, claim=?, claimed_at=?
                    WHERE id=? AND learner=? AND completed IS NULL AND (? IS NULL OR mode=?) AND revision=(
                        SELECT revision FROM learners WHERE id=? AND enabled=1
                    )
                """, (target, digest, claim, now, session, learner, mode, mode, learner))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "This recording was already analysed for this target language.") from None
            if not updated.rowcount:
                raise HTTPException(409, "This learning session is unavailable or already analysed.")
            history = db.execute("""
                SELECT pattern FROM learning_patterns
                WHERE learner=? AND target=? AND state != 'mastered'
                ORDER BY last_seen DESC, pattern LIMIT ?
            """, (learner, target, HISTORY_LIMIT)).fetchall()
        return claim, [row["pattern"] for row in history]

    def release(self, session, claim):
        with self.connect(write=True) as db:
            db.execute("""
                UPDATE learning_sessions SET claim=NULL, claimed_at=NULL, digest=NULL, target=NULL
                WHERE id=? AND claim=? AND completed IS NULL
            """, (session, claim))

    def complete(self, learner, session, claim, analysis, historical_patterns):
        now = int(time.time())
        with self.connect(write=True) as db:
            row = db.execute("""
                SELECT s.target, s.mode FROM learning_sessions s JOIN learners l ON l.id=s.learner
                WHERE s.id=? AND s.learner=? AND s.claim=? AND s.completed IS NULL
                      AND l.enabled=1 AND l.revision=s.revision
            """, (session, learner, claim)).fetchone()
            if row is None:
                return False
            db.execute("""
                UPDATE learning_sessions SET completed=?, reliable=?, claim=NULL WHERE id=?
            """, (now, analysis.transcript_reliable, session))
            if analysis.transcript_reliable:
                self.record_patterns(db, learner, session, row, analysis, historical_patterns, now)
        return True

    @staticmethod
    def record_practice(db, learner, target, pattern, successful):
        db.execute("""
            UPDATE learning_patterns SET practice_attempts=practice_attempts+1,
                state=CASE WHEN ? AND state='identified' THEN 'practised' ELSE state END
            WHERE learner=? AND target=? AND pattern=?
        """, (successful, learner, target, pattern))

    def record_patterns(self, db, learner, session, row, analysis, historical_patterns, now):
        patterns = {}
        for mistake in analysis.mistakes:
            patterns.setdefault(mistake.pattern_id.value, {})[
                " ".join(words(mistake.original_expression))
            ] = mistake
        if row["mode"] == "practice":
            correct = {use.pattern_id.value for use in getattr(analysis, "correct_uses", [])
                       if use.confident and list(distinct_evidence(analysis.transcript, [use.expression]))}
            for pattern in set(patterns) | correct:
                self.record_practice(db, learner, row["target"], pattern, pattern in correct and pattern not in patterns)
            return

        for pattern, mistakes in patterns.items():
            key = (learner, row["target"], pattern)
            mistake = next(iter(mistakes.values()))
            db.execute("""
                INSERT INTO learning_patterns (learner,target,pattern,mistakes,original,correction,last_seen)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(learner,target,pattern) DO UPDATE SET state='recurring',
                    mistakes=mistakes+excluded.mistakes, recurrences=recurrences+1,
                    original=excluded.original, correction=excluded.correction, last_seen=excluded.last_seen
            """, (*key, len(mistakes), mistake.original_expression, mistake.corrected_expression, now))
            db.execute("DELETE FROM spontaneous_evidence WHERE learner=? AND target=? AND pattern=?", key)

        supporting = {}
        for use in getattr(analysis, "correct_uses", []):
            pattern = use.pattern_id.value
            if use.confident and pattern in historical_patterns and pattern not in patterns:
                supporting.setdefault(pattern, []).append(use.expression)
        for pattern, expressions in supporting.items():
            key = (learner, row["target"], pattern)
            known = db.execute(
                "SELECT 1 FROM learning_patterns WHERE learner=? AND target=? AND pattern=?", key
            ).fetchone()
            if not known:
                continue
            changed = False
            for expression in distinct_evidence(analysis.transcript, expressions):
                inserted = db.execute("""
                    INSERT OR IGNORE INTO spontaneous_evidence VALUES (?,?,?,?,?)
                """, (*key, expression, session))
                changed |= bool(inserted.rowcount)
            if changed:
                uses, sessions = db.execute("""
                    SELECT COUNT(*), COUNT(DISTINCT session) FROM spontaneous_evidence
                    WHERE learner=? AND target=? AND pattern=?
                """, key).fetchone()
                state = "mastered" if uses >= 5 and sessions >= 3 else "improving"
                db.execute("""
                    UPDATE learning_patterns SET state=?, last_seen=? WHERE learner=? AND target=? AND pattern=?
                """, (state, now, *key))


def learner_id(request):
    token = request.cookies.get(COOKIE)
    return hashlib.sha256(token.encode()).hexdigest() if token else None


def no_store(response):
    response.headers["Cache-Control"] = "no-store"


class Preference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool


@router.get("")
def learning_progress(request: Request, response: Response):
    no_store(response)
    return request.app.state.memory.snapshot(learner_id(request))


@router.put("")
def learning_preference(preference: Preference, request: Request, response: Response):
    no_store(response)
    learner = learner_id(request)
    if preference.enabled and not request.app.state.memory.snapshot(learner)["exists"]:
        token = secrets.token_urlsafe(32)
        learner = hashlib.sha256(token.encode()).hexdigest()
        response.set_cookie(
            COOKIE, token, httponly=True, samesite="strict", secure=request.url.scheme == "https",
            max_age=365 * 24 * 3600,
        )
    if learner and (preference.enabled or request.app.state.memory.snapshot(learner)["exists"]):
        request.app.state.memory.configure(learner, preference.enabled)
    return request.app.state.memory.snapshot(learner)


@router.delete("")
def delete_learning_data(request: Request, response: Response):
    no_store(response)
    request.app.state.memory.delete(learner_id(request))
    response.delete_cookie(COOKIE, httponly=True, samesite="strict", secure=request.url.scheme == "https")
    return {"enabled": False, "exists": False, "patterns": [], "sessions": []}


@router.post("/sessions", status_code=201)
def create_learning_session(request: Request, response: Response):
    no_store(response)
    return {"session_id": request.app.state.memory.new_session(learner_id(request))}
