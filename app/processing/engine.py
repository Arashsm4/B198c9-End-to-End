"""The lock orders commit timestamps and protects the shared SQLite connection."""
import asyncio
import json
import logging
import math
import sqlite3
import threading
from statistics import fmean, median
from time import perf_counter as clock
from app.schemas.event import Measurement
from app.storage.sqlite import initialize, insert, write, VALUES
# Logging is for the times when the system decides to exercise our patience.
log = logging.getLogger("b198")

# Tail latency matters; an average can be very good at hiding a bad day.
def distribution(samples):
    ordered = sorted(samples)
    n = len(ordered)
    return dict(mean=fmean(ordered), median=median(ordered),
                p95=ordered[math.ceil(.95*n)-1], p99=ordered[math.ceil(.99*n)-1]) if n else {}

# The whole machine room, minus the actual hydraulic machinery.
class Engine:
    def __init__(self, path, mode="sync", batch=64, *, catalog=None):
        if mode not in ("sync", "async") or batch < 1:
            raise ValueError("invalid mode or batch")
        self.catalog = catalog
        self.db = initialize(path)
        self.lock = threading.Lock()
        self.mode, self.batch = mode, batch
        self.pending = self.db.execute("SELECT COUNT(*) FROM pending").fetchone()[0]
        self.initial = self.db.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
        self.peak = self.pending
        self.acked, self.commits, self.release = {}, {}, {}
        self.duplicates = self.rejected = self.retries = self.attempts = 0
        self.producer_retries = self.worker_retries = 0
        self.fault, self.start_fault, self.end_fault = "", 0., 0.
        self.started = clock()
        self.running = False
    # Faults are deliberately injected here, not by abusing the real storage device.
    def blocked(self, kind):
        return self.fault == kind and self.start_fault <= clock() < self.end_fault
    # Separate retries at admission from retries in the worker. They are not the same headache.
    def retry(self, exc, *, worker=False):
        if worker:
            self.worker_retries += 1
        else:
            self.producer_retries += 1
        self.retries += 1
        if self.retries in (1, 10, 100) or self.retries % 1000 == 0:
            log.warning(json.dumps(dict(event="retry", mode=self.mode,
                                        reason=str(exc), count=self.retries)))
        return False
    # ACK means it actually committed somewhere durable. Optimism is not a write strategy.
    def accept(self, raw, due):
        """True means terminal disposition. Only acked records received durable ACKs."""
        with self.lock:
            self.attempts += 1
            try:
                event = Measurement.model_validate(raw, context=self.catalog)
            except ValueError:
                self.rejected += 1
                return True
            if self.mode == "sync" and self.blocked("database"):
                return self.retry("simulated primary write outage")
            try:
                status = insert(self.db, event.row(), self.mode == "async")
            except sqlite3.OperationalError as exc:
                return self.retry(exc)
            finished = clock()  # Take the timestamp AFTER the storage call returned. Not before; nice try.
            key = event.event_id
            if status == "conflict":
                self.rejected += 1
                return True
            if status == "duplicate":
                self.duplicates += 1
                return True
            self.release[key] = due
            self.acked[key] = finished
            if self.mode == "sync":
                self.commits[key] = finished
            else:
                self.pending += 1
                self.peak = max(self.peak, self.pending)
        return True
    # Move a batch as one transaction. If it fails, leave the original pending rows alone.
    def drain(self):
        with self.lock:
            if not self.pending or self.blocked("worker"):
                return 0
            if self.blocked("database"):
                self.retry("simulated primary write outage", worker=True)
                return 0
            try:
                with write(self.db):
                    rows = self.db.execute("SELECT * FROM pending ORDER BY rowid LIMIT ?",
                                           (self.batch,)).fetchall()
                    self.db.executemany(f"INSERT INTO readings VALUES {VALUES}", rows)
                    self.db.executemany("DELETE FROM pending WHERE event_id=?",
                                        [(row[0],) for row in rows])
            except sqlite3.OperationalError as exc:
                self.retry(exc, worker=True)
                return 0
            end = clock()
            self.commits.update((r[0], end) for r in rows)
            self.pending -= len(rows)
            return len(rows)
    # Let the worker sleep briefly; spinning a CPU for fun is not part of the project.
    async def worker(self, stop, deadline=math.inf):
        self.running = True
        try:
            while not stop.is_set() and clock() < deadline:
                n = await asyncio.to_thread(self.drain) if self.pending else 0
                await asyncio.sleep(.001 if n == self.batch else .01)
        finally:
            self.running = False
    # Pending, ACK and final commit each tell a different part of the story.
    def stats(self):
        with self.lock:
            end = clock()
            elapsed = max(.001, end-self.started)
            delay = lambda times: distribution([(v-self.release[k])*1000
                for k,v in times.items() if k in self.release])
            return dict(mode=self.mode, attempts=self.attempts, accepted=len(self.acked),
                        received=self.attempts-self.producer_retries,
                        producer_retries=self.producer_retries, worker_retries=self.worker_retries,
                        stored=self.initial+len(self.commits), rejected=self.rejected,
                        retries=self.retries, duplicates=self.duplicates, pending=self.pending,
                        peak=self.peak, worker=self.running, batch=self.batch,
                        fault=self.fault if self.blocked(self.fault) else "",
                        eps=sum(v >= end-min(1,elapsed) for v in self.commits.values()) / min(1,elapsed),
                        ack_ms=delay(self.acked), commit_ms=delay(self.commits))
    # Close under the same lock. No farewell handshake in the middle of a write.
    def close(self):
        with self.lock:
            self.db.close()
