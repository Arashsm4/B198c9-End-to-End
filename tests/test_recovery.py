import asyncio
import os
import subprocess
import sys
import threading
from time import perf_counter as clock
import pytest
from app.adapters.hydraulic import events
from app.processing.engine import Engine
from app.services.replay import produce

# Kill the child process after acknowledgement; very dramatic but only a temporary database.
def test_process_death(tmp_path):
    path = tmp_path / "crash.db"
    code = """
import os,sys,time
from app.adapters.hydraulic import events
from app.processing.engine import Engine
e=Engine(sys.argv[1],"async")
for raw in events(seconds=.1):
    e.accept(raw,time.perf_counter())
    print(raw["event_id"],flush=True)
os._exit(17)
"""
    p = subprocess.run([sys.executable,"-c",code,str(path)],capture_output=True,text=True)
    assert p.returncode == 17, p.stderr
    e = Engine(path, "async", 6)
    assert e.pending == len(events(seconds=.1))
    while e.pending:
        assert e.drain()
    assert set(p.stdout.splitlines()) == set(e.commits)
    assert e.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    e.close()

# The duplicate is boring, the conflict is not. Try both modes.
@pytest.mark.parametrize("mode", ["sync","async"])
def test_outage_and_duplicate(tmp_path, mode):
    e = Engine(tmp_path/"events.db", mode)
    raw = events(seconds=.01)[0]
    e.fault, e.end_fault = "database", clock()+5
    assert e.accept(raw,clock()) == (mode=="async")
    assert len(e.acked) == int(mode=="async")
    assert e.drain() == 0
    e.fault = ""
    if not e.acked:
        e.accept(raw,clock())
    e.accept(raw,clock())
    e.drain()
    e.accept(raw,clock())
    e.accept({**raw, "value":-99.0},clock())
    assert (e.duplicates, e.rejected, len(e.commits)) == (2,1,1)
    e.close()

# Force the promotion to fail halfway through. Rollback must leave the pending rows intact.
def test_rollback(tmp_path):
    e = Engine(tmp_path/"rollback.db","async")
    for row in events(seconds=.01):
        e.accept(row,clock())
    e.db.execute("CREATE TRIGGER broken BEFORE DELETE ON pending BEGIN SELECT RAISE(ABORT,'rollback'); END")
    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):
        e.drain()
    assert e.db.execute("SELECT count(*) FROM readings").fetchone()[0] == 0
    assert e.db.execute("SELECT count(*) FROM pending").fetchone()[0] == 5
    e.db.execute("DROP TRIGGER broken")
    assert e.drain() == 5
    e.close()

# Run worker and producer together, then verify the backlog drained.
def test_end_to_end(tmp_path):
    async def run():
        e = Engine(tmp_path/"test.db","async",8)
        stop = threading.Event()
        data = events(seconds=.2)
        e.fault,e.end_fault = "worker",clock()+.1
        task = asyncio.create_task(e.worker(stop))
        await asyncio.to_thread(produce,e,data,10,clock(),clock()+2)
        await asyncio.sleep(.2)
        stop.set()
        await task
        assert e.pending == 0 and len(data)==len(e.commits)
        assert e.stats()["commit_ms"]["p99"] >= e.stats()["ack_ms"]["p99"]
        e.close()
    asyncio.run(run())
