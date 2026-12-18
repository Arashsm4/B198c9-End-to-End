"""Offline historian import. Each job has a fresh evidence directory."""
import argparse
import hashlib
import json
import time
from pathlib import Path

from app.adapters.workshop import load_tags, workshop_rows
from app.processing.engine import Engine
from app.schemas.event import Measurement
from app.services.inspection import publish, read_rows

# Fingerprint the tag register and log. Keep the evidence attached to the right job.
def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

# A new log has to pass preflight before a job directory gets created.
def import_log(tags, source, output, mode="async", batch=64):
    # Preflight the whole log first. A conflict cannot hide by landing in another batch.
    # The database should not be the first place we discover inconsistent input.
    catalog = load_tags(tags)
    hashes = {"source": digest(source), "tags": digest(tags)}
    events = list(workshop_rows(source, catalog))
    expected = {}
    cycles = set()
    for data in events:
        event = Measurement.model_validate(data, context=catalog)
        if expected.setdefault(event.event_id, event.row()) != event.row():
            raise ValueError(f"Conflicting readings for {event.event_id}")
        cycles.add(event.cycle)
    if not events:
        raise ValueError("Empty workshop log")
    if hashes != {"source": digest(source), "tags": digest(tags)}:
        raise ValueError("Inputs changed during preflight")

    # Missing readings only have meaning against a declared scope.
    # The contract is 60 seconds per observed cycle, not whatever the CSV happens to contain.
    gaps = []
    for cycle in sorted(cycles):
        for tag, (_, _, hz) in catalog.items():
            missing = [i for i in range(60 * hz) if f"{cycle}:{tag}:{i}" not in expected]
            if missing:
                gaps.append(dict(cycle=cycle, tag=tag, count=len(missing), first=missing[0]))
    # Fresh job folder. Please do not bulldoze a previous inspection.
    output.mkdir(parents=True, exist_ok=False)
    path = output / "measurements.db"
    engine = Engine(path, mode, batch, catalog=catalog)
    try:
        for data in events:
            if not engine.accept(data, time.perf_counter()):
                raise RuntimeError("Import interrupted. Preserve the job directory for review.")
            if engine.pending >= batch and not engine.drain():
                raise RuntimeError("Pending batch could not be committed")
        if engine.pending and not engine.drain():
            raise RuntimeError("Final batch could not be committed")
        duplicates = engine.duplicates
    finally:
        engine.close()
    # All storage work is finished; now check what has actually been stored.
    readings, pending, integrity = read_rows(path)
    matches = {r[0]:r for r in readings} == expected
    report = dict(source_file=source.name, hashes=hashes, tags=catalog, mode=mode,
                  received=len(events), duplicates=duplicates, final=len(readings),
                  pending=len(pending), integrity=integrity, supplied_values_match=matches,
                  gaps=gaps, disposition="Matched" if matches and integrity=="ok"
                  and not pending and not gaps else "Review")
    publish(output/"inspection.json", report)
    return report

# Exit 2 means Review, not some mysterious Python catastrophe.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tags", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("sync","async"), default="async")
    parser.add_argument("--batch", type=int, default=64)
    args = parser.parse_args()
    result = import_log(args.tags, args.source, args.output, args.mode, args.batch)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["disposition"] == "Matched" else 2)
