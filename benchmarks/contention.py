"""Exploratory paired trial. Measure worker lock wait under two admission policies."""
import asyncio
import csv
import tempfile
import threading
import time
from pathlib import Path
from statistics import median

from app.catalog import ROOT
from app.adapters.hydraulic import events
from app.processing.engine import Engine, distribution
from app.services.replay import produce
from benchmarks.run import manifest, compare

# The producer and worker both want the lock. Grown-up queueing, basically.
class TimedLock:
    """Track only database-lock waits. Thread scheduling before entry is excluded."""
    def __init__(self, fifo):
        self.fifo = fifo
        self.mutex = threading.Lock()
        self.condition = threading.Condition()
        self.next_ticket = self.serving = 0
        self.waits = {"producer": [], "worker": []}
        self.role = threading.local()
    # Measure actual lock waiting from entry, not time spent outside this wrapper.
    def __enter__(self):
        started = time.perf_counter()
        if self.fifo:
            with self.condition:
                ticket = self.next_ticket
                self.next_ticket += 1
                self.condition.wait_for(lambda: ticket == self.serving)
        else:
            self.mutex.acquire()
        elapsed = (time.perf_counter() - started) * 1000
        name = getattr(self.role, "name", None)
        if name:
            self.waits[name].append(elapsed)
        return self
    # Give the next ticket a turn even when the previous operation had a bad day.
    def __exit__(self, kind, value, trace):
        if self.fifo:
            with self.condition:
                self.serving += 1
                self.condition.notify_all()
        else:
            self.mutex.release()

# The instrumented engine is confined to this experiment; the main engine stays alone.
class InstrumentedEngine(Engine):
    def accept(self, raw, due):
        self.lock.role.name = "producer"
        return super().accept(raw, due)

    def drain(self):
        self.lock.role.name = "worker"
        return super().drain()

# Paired contention probe. Do not mix this exploratory series into the performance campaign.
async def probe(path, cycle, policy):
    source = events(cycle, seconds=10)
    expected = manifest(cycle, 10)
    rig = InstrumentedEngine(path, "async", 64)
    rig.lock = TimedLock(fifo=policy=="fifo")
    begin = time.perf_counter()
    rig.started = begin
    rig.fault = "database"
    rig.start_fault, rig.end_fault = begin + .5, begin + 1.25
    deadline = begin + 4
    worker = asyncio.create_task(rig.worker(threading.Event(), deadline))
    await asyncio.to_thread(produce, rig, source, 5, begin, deadline)
    await worker
    ack = {key for key, t in rig.acked.items() if t <= deadline}
    final = {key for key, t in rig.commits.items() if t <= deadline}
    backlogged = [key for key,r in expected.items() if r[4] < 6250]
    recovery = None
    if all(key in final for key in backlogged):
        recovery = max(0, max(rig.commits[key] for key in backlogged) - rig.end_fault) * 1000
    values = dict(cycle=cycle, policy=policy, accepted=len(ack), committed=len(final),
                  backlog_ms=recovery, peak=rig.peak,
                  **compare(expected, rig.db, final, ack))
    for role, delays in rig.lock.waits.items():
        values[role+"_calls"] = len(delays)
        values[role+"_wait_p95_ms"] = distribution(delays).get("p95")
        values[role+"_wait_max_ms"] = max(delays, default=None)
    rig.close()
    return values

# Exclusive creation avoids overwriting the existing CSV. The evidence is not a whiteboard.
async def run():
    output = ROOT / "results/contention.csv"
    with output.open("x", newline="") as stream:
        writer = None
        for cycle in range(1,6):
            order = ("mutex","fifo") if cycle%2 else ("fifo","mutex")
            for policy in order:
                with tempfile.TemporaryDirectory() as folder:
                    row = await probe(Path(folder)/"test.db",cycle,policy)
                if writer is None:
                    writer = csv.DictWriter(stream,fieldnames=row)
                    writer.writeheader()
                writer.writerow(row)
                stream.flush()
                print(cycle,policy,row["backlog_ms"],flush=True)

# Run separately from the other benchmarks.
if __name__=="__main__":
    asyncio.run(run())
