"""Save calls and reviews in a small local SQLite database."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import CALLS, DB, prepare_folders


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(db=DB):
    Path(db).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.create_function("casefold",1,lambda value:str(value or "").casefold())
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(db=DB):
    with connect(db) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS calls (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                journal_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ready',
                stage TEXT NOT NULL DEFAULT 'ready',
                progress REAL NOT NULL DEFAULT 0,
                pid INTEGER,
                error_code TEXT,
                options TEXT NOT NULL,
                result TEXT,
                review TEXT NOT NULL DEFAULT '{}'
            );
            CREATE INDEX IF NOT EXISTS calls_date ON calls(journal_date);
        """)


def add_call(title, source_name, options, db=DB, created_at=None, call_id=None):
    identifier = call_id or uuid.uuid4().hex
    created = created_at or now()
    journal_date = datetime.fromisoformat(created).astimezone(
        ZoneInfo("Africa/Casablanca")).date().isoformat()
    with connect(db) as connection:
        connection.execute(
            "INSERT INTO calls (id,title,source_name,created_at,journal_date,options) VALUES (?,?,?,?,?,?)",
            (identifier, title.strip() or "Untitled call", Path(source_name).name,
             created, journal_date, json.dumps(options)))
    return identifier


def unpack(row):
    if row is None:
        return None
    item = dict(row)
    for name in ("options", "result", "review"):
        item[name] = json.loads(item[name]) if item[name] else None
    return item


def get_call(identifier, db=DB):
    with connect(db) as connection:
        return unpack(connection.execute("SELECT * FROM calls WHERE id=?", (identifier,)).fetchone())


def list_calls(db=DB, search=""):
    # List screens need summaries, not every word and timestamp from every call.
    query = """SELECT id,title,source_name,created_at,journal_date,status,stage,
               progress,pid,error_code,options,'{}' AS review,
               CASE WHEN result IS NULL THEN NULL ELSE
                 json_object('metrics',json_extract(result,'$.metrics')) END AS result
               FROM calls"""
    values=()
    if search.strip():
        query += """ WHERE instr(casefold(title),?)>0
                 OR EXISTS (SELECT 1 FROM json_each(calls.result,'$.segments')
                            WHERE instr(casefold(json_extract(value,'$.text')),?)>0)
                 OR EXISTS (SELECT 1 FROM json_each(calls.review,'$.edits')
                            WHERE instr(casefold(value),?)>0)"""
        values=(search.casefold(),)*3
    query += " ORDER BY created_at DESC"
    with connect(db) as connection:
        return [unpack(row) for row in connection.execute(query,values)]


def set_state(identifier, stage, progress, status="processing", error_code=None, pid=None, db=DB):
    with connect(db) as connection:
        connection.execute(
            "UPDATE calls SET stage=?,progress=?,status=?,error_code=?,pid=COALESCE(?,pid) WHERE id=?",
            (stage, progress, status, error_code, pid, identifier))


def finish_call(identifier, result, db=DB):
    with connect(db) as connection:
        connection.execute(
            "UPDATE calls SET result=?,review='{}',status='complete',stage='complete',progress=1,error_code=NULL,pid=NULL WHERE id=?",
            (json.dumps(result, ensure_ascii=False), identifier))


def save_review(identifier, roles, edits, note="", db=DB):
    call = get_call(identifier, db)
    if not call or not call["result"]:
        raise ValueError("No completed call was found.")
    speakers = {t["speaker"] for t in call["result"]["turns"]}
    if any(key not in speakers for key in roles):
        raise ValueError("Unknown speaker.")
    texts = {str(i): str(text) for i, text in edits.items()
             if str(i).isdigit() and 0 <= int(i) < len(call["result"]["segments"])}
    review = {"roles": roles, "edits": texts, "note": note, "saved_at": now()}
    with connect(db) as connection:
        connection.execute("UPDATE calls SET review=? WHERE id=?",
                           (json.dumps(review, ensure_ascii=False), identifier))


def call_folder(identifier):
    # A database ID must never become an arbitrary filesystem path.
    if len(identifier) != 32 or any(c not in "0123456789abcdef" for c in identifier):
        raise ValueError("Invalid call ID.")
    return CALLS / identifier


def delete_call(identifier, db=DB):
    call = get_call(identifier, db)
    if call and call["status"] in ("queued", "processing"):
        raise ValueError("Wait for analysis to stop before deleting this call.")
    folder = call_folder(identifier)
    if folder.is_symlink() or not folder.resolve().is_relative_to(CALLS.resolve()):
        raise ValueError("The call folder must remain inside local call storage.")
    # Only known direct files belonging to this call are removed.
    if folder.exists():
        for file in folder.iterdir():
            if file.is_file() and not file.is_symlink():
                file.unlink()
        folder.rmdir()
    with connect(db) as connection:
        connection.execute("DELETE FROM calls WHERE id=?", (identifier,))


def backup_database(db=DB):
    """Use SQLite's backup API so the WAL is included consistently."""
    import tempfile
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "calls.sqlite3"
        with connect(db) as source:
            destination = sqlite3.connect(target)
            try:
                source.backup(destination)
            finally:
                destination.close()
        return target.read_bytes()
