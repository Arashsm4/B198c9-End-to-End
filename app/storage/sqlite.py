"""One WAL store per replay or benchmark run. Rows are in Measurement field order."""
import sqlite3
from contextlib import contextmanager
# Two tables, one agreement on the fields. No mystery columns, please.
COLUMNS = """event_id TEXT PRIMARY KEY, sensor TEXT NOT NULL, cycle INTEGER NOT NULL,
sample INTEGER NOT NULL, offset_ms INTEGER NOT NULL, unit TEXT NOT NULL,
quantity TEXT NOT NULL, value REAL NOT NULL, UNIQUE(cycle,sensor,sample)"""
VALUES = "(?,?,?,?,?,?,?,?)"

# WAL + FULL for durable transactions; this is not a race to the fastest unsafe write.
def connect(path):
    db = sqlite3.connect(path, timeout=.2, isolation_level=None, check_same_thread=False)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    return db

# A pending reading has a home even if the worker has a bad day.
def initialize(path):
    db = connect(path)
    for table in ("readings", "pending"):
        db.execute(f"CREATE TABLE IF NOT EXISTS {table} ({COLUMNS})")
    return db

# One transaction or nothing. Half a handover is not much of a handover.
@contextmanager
def write(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise

# Check BOTH tables before insertion. The same receipt does not get two birthday parties.
def insert(db, row, buffered=False):
    with write(db):
        for table in ("readings", "pending"):
            prior = db.execute(f"SELECT * FROM {table} WHERE event_id=?", row[:1]).fetchone()
            if prior:
                return "duplicate" if prior == row else "conflict"
        target = "pending" if buffered else "readings"
        db.execute(f"INSERT INTO {target} VALUES {VALUES}", row)
    return "new"
