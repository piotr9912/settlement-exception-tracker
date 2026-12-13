"""SQLite persistence; immutable trade imports and append-only case audit events."""
import sqlite3
from datetime import datetime, timezone
from tracker.core import FIELDS, WORKFLOW, classify, parse_csv

SCHEMA = """
CREATE TABLE IF NOT EXISTS batches (
 id INTEGER PRIMARY KEY, imported_at TEXT NOT NULL, row_count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trades (
 trade_id TEXT PRIMARY KEY, counterparty TEXT NOT NULL, currency TEXT NOT NULL,
 amount TEXT NOT NULL, settlement_date TEXT NOT NULL, settlement_status TEXT NOT NULL,
 exception_reason TEXT NOT NULL, batch_id INTEGER NOT NULL REFERENCES batches(id),
 workflow_status TEXT NOT NULL DEFAULT 'OPEN', owner TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY, trade_id TEXT NOT NULL REFERENCES trades(trade_id),
 created_at TEXT NOT NULL, actor TEXT NOT NULL, old_status TEXT NOT NULL,
 new_status TEXT NOT NULL, old_owner TEXT NOT NULL, new_owner TEXT NOT NULL, note TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS audit_trade ON audit(trade_id, id);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db


def import_csv(db, text):
    rows, errors = parse_csv(text)
    if errors:
        return {"imported": 0, "errors": errors}
    try:
        with db:
            # A write lock makes duplicate detection and insertion one atomic operation.
            db.execute("BEGIN IMMEDIATE")
            existing = {r[0] for r in db.execute("SELECT trade_id FROM trades")}
            duplicates = [r["trade_id"] for r in rows if r["trade_id"] in existing]
            if duplicates:
                raise ValueError("Already imported trade_id(s): " + ", ".join(duplicates))
            batch = db.execute("INSERT INTO batches(imported_at,row_count) VALUES (?,?)", (datetime.now(timezone.utc).isoformat(), len(rows))).lastrowid
            db.executemany("INSERT INTO trades(" + ",".join(FIELDS) + ",batch_id) VALUES (?,?,?,?,?,?,?,?)", [tuple(row[k] for k in FIELDS) + (batch,) for row in rows])
    except (ValueError, sqlite3.IntegrityError) as exc:
        return {"imported": 0, "errors": [{"row": None, "error": str(exc)}]}
    return {"imported": len(rows), "errors": []}


def cases(db, as_of, include_resolved=False):
    result = []
    for record in db.execute("SELECT * FROM trades"):
        trade = dict(record)
        details = classify(trade, as_of)
        if details and (include_resolved or trade["workflow_status"] != "RESOLVED"):
            result.append({**trade, **details})
    return sorted(result, key=lambda x: (x["priority"], -x["days_overdue"], x["trade_id"]))


def update_case(db, trade_id, status, owner, actor, note, as_of):
    if status not in WORKFLOW:
        raise ValueError("Unknown workflow status")
    if not isinstance(owner, str) or len(owner) > 80:
        raise ValueError("Owner must be a string up to 80 characters")
    if not isinstance(actor, str) or not actor.strip() or len(actor) > 80:
        raise ValueError("Actor must contain 1–80 characters")
    if not isinstance(note, str) or not note.strip() or len(note) > 1000:
        raise ValueError("A note of 1–1000 characters is required")
    with db:
        db.execute("BEGIN IMMEDIATE")
        record = db.execute("SELECT * FROM trades WHERE trade_id=?", (trade_id,)).fetchone()
        if not record or not classify(dict(record), as_of):
            raise ValueError("Exception not found for the selected as-of date")
        db.execute("UPDATE trades SET workflow_status=?,owner=? WHERE trade_id=?", (status, owner.strip(), trade_id))
        db.execute("INSERT INTO audit(trade_id,created_at,actor,old_status,new_status,old_owner,new_owner,note) VALUES (?,?,?,?,?,?,?,?)", (trade_id, datetime.now(timezone.utc).isoformat(), actor.strip(), record["workflow_status"], status, record["owner"], owner.strip(), note.strip()))


def history(db, trade_id):
    return [dict(row) for row in db.execute("SELECT * FROM audit WHERE trade_id=? ORDER BY id DESC", (trade_id,))]
