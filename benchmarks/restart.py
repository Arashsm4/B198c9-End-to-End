"""Supplementary process-loss trial with an externally observed ACK set."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from app.adapters.hydraulic import events
from app.processing.engine import Engine
from benchmarks.run import manifest, compare
from scripts.validate import ROOT

# Here the child earns its ACKs before we deliberately end the process.
def child(path,mode,cycle):
    engine=Engine(path,mode)
    for raw in events(cycle,seconds=1):
        engine.accept(raw,time.perf_counter())
        if raw["event_id"] in engine.acked:
            print(raw["event_id"],flush=True)
    # No worker, graceful close or cleanup. This is a process-exit test, not a power-cut test.
    os._exit(17)

# The parent reopens the same database and checks what survived. No magic recovery promises.
def check(folder,mode,cycle):
    expected=manifest(cycle,1)
    path=folder/"restart.db"
    p=subprocess.run([sys.executable,"-m","benchmarks.restart",str(path),mode,str(cycle)],
                     capture_output=True,text=True,timeout=60)
    if p.returncode!=17:
        raise RuntimeError(p.stderr)
    acks=set(p.stdout.splitlines())
    start=time.perf_counter()
    engine=Engine(path,mode)
    pending=engine.pending
    while engine.pending and time.perf_counter()-start<5:
        engine.drain()
    elapsed=(time.perf_counter()-start)*1000
    keys={r[0] for r in engine.db.execute("SELECT event_id FROM readings")}
    result=compare(expected,engine.db,keys,acks)
    engine.close()
    return dict(cycle=cycle,mode=mode,acks=len(acks),pending_on_open=pending,
                reopen_and_drain_ms=elapsed,**result)

# Ten controlled trials. The restart CSV is rewritten, so keep old evidence separately.
if __name__=="__main__":
    if len(sys.argv)==4:
        child(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
    results=[]
    for cycle in range(1,6):
        for mode in ("sync","async"):
            with tempfile.TemporaryDirectory() as folder:
                results.append(check(Path(folder),mode,cycle))
    with (ROOT/"results/restart.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    print(json.dumps(results,indent=2))
    if any(r["acks"]!=212 or r["correct"]!=212 or r["unrecovered"] for r in results):
        raise SystemExit(1)
