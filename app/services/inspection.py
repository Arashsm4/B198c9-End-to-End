"""Read back the run, compare the actual rows, and retain every exception."""
import csv
import hashlib
import io
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from itertools import islice
from zipfile import ZipFile

from app.catalog import BASELINE, CHANNELS
# Five profile indicators describe source conditions, not the verdict of our software.
PROFILE = ("cooler_pct", "valve_pct", "pump_leakage_class", "accumulator_bar", "unstable_flag")
FIELDS = ("event_id", "sensor", "cycle", "sample", "offset_ms", "unit", "quantity", "value")


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

# Publish through a temporary file before replacing the record. No half-written paperwork.
def publish(path, document):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)

# Read consistent evidence, not two snapshots taken in different universes.
def read_rows(path):
    # One read transaction keeps the two tables consistent while a batch moves.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        final = db.execute("SELECT * FROM readings ORDER BY offset_ms, sensor").fetchall()
        pending = db.execute("SELECT * FROM pending ORDER BY offset_ms, sensor").fetchall()
        integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
    return final, pending, integrity

# Look at the original ZIP again; never grade the adapter using its own homework.
def source_row(archive, name, cycle):
    with archive.open(name + ".txt") as member:
        line = next(islice(member, cycle - 1, cycle), None)
    if line is None:
        raise ValueError(f"{name} has no row for cycle {cycle}")
    return line.decode("ascii").rstrip("\r\n").split("\t")

# This is the actual inspection. A good row count alone does not earn a green tick.
def review(path, source, record):
    """Report source coverage separately from process counters and instrument condition."""
    final, pending, integrity = read_rows(path)
    config = record["config"]
    cycle = config["cycle"]
    expected = {}
    channels = {}
    with source.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    with ZipFile(source) as archive:
        labels = dict(zip(PROFILE, map(int, source_row(archive, "profile", cycle)), strict=True))
        for tag in config["sensors"]:
            quantity, unit, hz = CHANNELS[tag]
            samples = source_row(archive, tag, cycle)
            if len(samples) != 60 * hz:
                raise ValueError(f"Incorrect width for {tag}")
            count = 0
            for index, value in enumerate(samples):
                offset = index * (1000 // hz)
                if offset >= config["seconds"] * 1000:
                    break
                key = f"{cycle}:{tag}:{index}"
                expected[key] = (key, tag, cycle, index, offset, unit, quantity, float(value))
                count += 1
            channels[tag] = dict(expected=count, matched=0, unit=unit, rate_hz=hz)
    # Compare identity AND payload. 424 rows of nonsense would still be 424 rows.
    stored = {r[0]: r for r in final}
    waiting = {r[0]: r for r in pending}
    exceptions = []
    matched = 0
    for key, wanted in expected.items():
        if key in stored and key in waiting:
            reason = "in_both_tables"
        elif key in waiting:
            reason = "pending" if waiting[key] == wanted else "pending_mismatch"
        elif key not in stored:
            reason = "absent"
        elif stored[key] != wanted:
            reason = "payload_mismatch"
        else:
            matched += 1
            channels[wanted[1]]["matched"] += 1
            continue
        exceptions.append(dict(event_id=key, issue=reason, expected=wanted,
                               actual=stored.get(key), pending=waiting.get(key)))
    for key in sorted((stored.keys() | waiting.keys()) - expected.keys()):
        exceptions.append(dict(event_id=key, issue="unexpected", actual=stored.get(key),
                               pending=waiting.get(key)))
    checks = {
        "archive_matches": digest == BASELINE,
        "database_consistent": integrity == "ok",
        "scope_matches": len(expected) == record["expected"],
        "final_rows_match": not exceptions and len(final) == len(expected) and not pending,
    }
    return dict(run=record, checked_utc=utc(), source_sha256=digest, profile=labels,
                checks=checks, disposition="Matched" if all(checks.values()) else "Review",
                expected=len(expected), stored=len(final), matched=matched, pending=len(pending),
                missing=len(expected.keys() - stored.keys() - waiting.keys()),
                channels=channels, exceptions=exceptions)

# Export both states with a label; pending is not secretly final.
def readings_csv(path):
    final, pending, _ = read_rows(path)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("run_id", "state", *FIELDS))
    for stage, rows in (("final", final), ("pending", pending)):
        for row in rows:
            writer.writerow((path.stem, stage, *row))
    return output.getvalue()

# One record per run, so next week's inspection has somewhere to start.
def register(path, key, cfg, planned):
    record = dict(id=key, started_utc=utc(), config=cfg.model_dump(), expected=planned,
                  control_log=[], outcome="running")
    publish(path / f"{key}.json", record)
    return record
