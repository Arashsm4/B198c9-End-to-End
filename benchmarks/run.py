"""Paired, fixed-window comparison. Run from the repository root."""
import argparse
import asyncio
import csv
import ctypes
import hashlib
import json
import os
import platform
import sqlite3
import sys
import tempfile
import threading
import time
from importlib.metadata import version
from itertools import islice
from pathlib import Path
from statistics import median
from time import perf_counter as clock
from zipfile import ZipFile

from app.adapters.hydraulic import ARCHIVE, events
from app.processing.engine import Engine, distribution
from app.services.replay import produce
from app.catalog import ROOT, BASELINE
# Two seconds of work, two seconds to catch up. Same stopwatch for both paths.
LOAD, RECOVERY = 2., 2.
FAULT_START, FAULT_END = .5, 1.25
CASES = {"normal":1,"5x":5,"10x":10,"database":5,"worker":5,"duplicate":5}
# Independent transcription of UCI's five channel definitions.
SPEC = {"PS1":(100,"bar","Pressure"),"EPS1":(100,"W","Motor power"),  # Independent transcription of UCI's five channel definitions. No marking our own homework.
        "FS1":(10,"L/min","Volume flow"),"TS1":(1,"°C","Temperature"),
        "VS1":(1,"mm/s","Vibration")}

# Build the reference independently from the original archive. Trust, but verify.
def manifest(cycle, seconds):
    expected = {}
    with ZipFile(ARCHIVE) as z:
        for sensor,(rate,unit,quantity) in SPEC.items():
            with z.open(sensor+".txt") as stream:
                row = next(islice(stream, cycle-1,cycle)).decode("ascii").split()
            for index in range(int(seconds*rate)):
                key = ":".join(map(str,[cycle,sensor,index]))
                expected[key] = (key,sensor,cycle,index,index*(1000//rate),unit,quantity,float(row[index]))
    return expected

# Read process memory from the host; not a magic per-row memory meter.
def rss():
    if os.name == "nt":
        from ctypes import wintypes as w
        class Memory(ctypes.Structure):
            _fields_ = [("cb",w.DWORD),("faults",w.DWORD),("peak",ctypes.c_size_t),
                        ("working",ctypes.c_size_t),("other",ctypes.c_size_t*6)]
        mem = Memory()
        size = ctypes.sizeof(mem)
        mem.cb = size
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(mem),size)
        if not ok:
            raise ctypes.WinError()
        return mem.working/(1024**2)
    if Path("/proc/self/statm").exists():
        return int(Path("/proc/self/statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")/2**20
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform=="darwin" else 1024)

# Count the exact tuples by the deadline; the number of rows alone is not the answer.
def compare(expected, db, commits, acked):
    raw = db.execute("SELECT * FROM readings").fetchall()
    rows = {r[0]:r for r in raw if r[0] in commits}
    good = {key for key, row in rows.items() if expected.get(key)==row}
    return dict(correct=len(good), missing=len(expected.keys()-rows.keys()),
                mismatch=len(expected.keys() & rows.keys() - good),
                unexpected=len(rows.keys()-expected.keys()), stored_duplicates=len(raw)-len({r[0] for r in raw}),
                unrecovered=len(acked-good), complete=100*len(good)/len(expected))

# One fresh database per trial. Yesterday's backlog is not invited to today's benchmark.
async def trial(folder, case, mode, rep, sequence, expected, cycle):
    e=Engine(folder/"trial.db",mode,64)
    stop=threading.Event()
    start=clock()+.03
    e.started=start
    e.fault=case if case in ("database","worker") else ""
    e.start_fault,e.end_fault=start+FAULT_START,start+FAULT_END
    cutoff=start+LOAD+RECOVERY  # Fixed deadline. We do not give a slow run a bonus round.
    await asyncio.sleep(max(0,start-clock()))
    cpu=time.process_time()
    worker=asyncio.create_task(e.worker(stop,cutoff)) if mode=="async" else None
    producer=asyncio.create_task(asyncio.to_thread(produce,e,sequence,CASES[case],start,cutoff))
    memory=[rss()]
    while clock()<cutoff:
        await asyncio.sleep(min(.05,max(0,cutoff-clock())))
        memory.append(rss())
    cpu_used=time.process_time()-cpu
    stop.set()
    await producer
    if worker:
        await worker
    ack={k:v for k,v in e.acked.items() if v<=cutoff}
    final={k:v for k,v in e.commits.items() if v<=cutoff}
    active=sum(t<=start+LOAD for t in final.values())
    result=dict(scenario=case,mode=mode,rep=rep,cycle=cycle,speed=CASES[case],
        offered=len(sequence),expected=len(expected),attempts=e.attempts,accepted=len(ack),
        committed=len(final),committed_load=active,eps=active/LOAD,
        window_eps=len(final)/(LOAD+RECOVERY),peak=e.peak,pending=len(ack)-len(final),
        rejected=e.rejected,duplicates=e.duplicates,retries=e.retries,
        late_commits=len(e.commits)-len(final),cpu_percent=cpu_used*100/(LOAD+RECOVERY),
        rss_mib=max(memory),recovery_ms=None,backlog_at_restore=None)
    if case=="database" or (case=="worker" and mode=="async"):
        due=[x["event_id"] for x in sequence if x["offset_ms"]/1000/CASES[case]<FAULT_END]
        outstanding=[k for k in due if final.get(k,float('inf'))>e.end_fault]
        result["backlog_at_restore"]=len(outstanding)
        if all(k in final for k in outstanding):
            result["recovery_ms"]=1000*(max((final[k] for k in outstanding),default=e.end_fault)-e.end_fault)
    for name,times in (("ack",ack),("commit",final)):
        desc=distribution([(v-e.release[k])*1000 for k,v in times.items()])
        for q in ("mean","median","p95","p99"):
            result[name+"_"+q]=desc.get(q)
    result.update(compare(expected,e.db,final,set(ack)))
    assert e.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    # Freeze deadline measurements before investigating the same acknowledged IDs.
    result["producer_retries"] = e.producer_retries
    result["worker_retries"] = e.worker_retries
    result["pending_at_close"] = e.pending
    outstanding = sorted(ack.keys() - final.keys())  # Keep the precise outstanding IDs. 'Approximately recovered' is not a useful inspection result.
    e.close()
    reopen_start = clock()
    recovered = Engine(folder / "trial.db", mode, 64)
    try:
        while recovered.pending and clock() - reopen_start < 5:
            if not recovered.drain():
                await asyncio.sleep(.005)
        result["reopen_ms"] = 1000 * (clock() - reopen_start)
        result["pending_after_reopen"] = recovered.pending
        durable = {r[0]:r for r in recovered.db.execute("SELECT * FROM readings")}
        lost = sorted(k for k in ack if durable.get(k) != expected.get(k))
        result["unrecovered_after_reopen"] = len(lost)
        result["matched_after_reopen"] = sum(expected.get(k) == v for k,v in durable.items())
        result["outstanding_ids"] = "|".join(outstanding)
        result["unrecovered_ids"] = "|".join(lost)
        result["manifest_sha256"] = hashlib.sha256(
            json.dumps(expected, sort_keys=True, separators=(",",":")).encode()
        ).hexdigest()
    finally:
        recovered.close()
    return result

# Summarise the five trials, not one conveniently excellent result.
def summarize(rows):
    summaries=[]
    for case in CASES:
        for mode in ("sync","async"):
            group=[r for r in rows if r["scenario"]==case and r["mode"]==mode]
            if not group:
                continue
            item=dict(scenario=case,mode=mode,n=len(group))
            for k in group[0]:
                if k in ("scenario","mode","rep","cycle","manifest_sha256","outstanding_ids","unrecovered_ids"):
                    continue
                values=[r[k] for r in group if r[k] is not None]
                item[k]=median(values) if values else None
            summaries.append(item)
    return summaries

# A fresh output folder protects the existing evidence from experimental enthusiasm.
async def run(reps,out):
    out.mkdir(exist_ok=True,parents=True)
    if (out/"runs.csv").exists():
        raise FileExistsError("Use a fresh --out folder to preserve the measured campaign")
    with ARCHIVE.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=BASELINE:
            raise ValueError("Validate this archive before benchmarking")
    env=dict(os=platform.platform(),cpu=platform.processor(),logical_cpu=os.cpu_count(),
             python=sys.version,sqlite=sqlite3.sqlite_version,source_sha256=BASELINE,
             packages={x:version(x) for x in ("fastapi","pydantic","uvicorn","starlette")},
             load_s=LOAD,recovery_s=RECOVERY,fault_s=[FAULT_START,FAULT_END],batch=64,
             repeats=reps,case_speeds=CASES,producer_retry_ms=5,worker_poll_ms=10,
             timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
    (out/"environment.json").write_text(json.dumps(env,indent=2))
    rows=[]
    with (out/"runs.csv").open("w",newline="",encoding="utf-8") as log:
        for rep in range(1,reps+1):
            for i,case in enumerate(CASES):
                cycle=rep
                seconds=LOAD*CASES[case]
                sequence=events(cycle,seconds=seconds)
                expected=manifest(cycle,seconds)
                if case=="duplicate":
                    sequence=[x for j,r in enumerate(sequence) for x in ([r,r] if j%10==0 else [r])]
                assert {r["event_id"] for r in sequence}==expected.keys()
                order=("sync","async") if (rep+i)%2 else ("async","sync")
                for mode in order:
                    with tempfile.TemporaryDirectory(dir=out) as folder:
                        row=await trial(Path(folder),case,mode,rep,sequence,expected,cycle)
                    if not rows:
                        writer=csv.DictWriter(log,fieldnames=row)
                        writer.writeheader()
                    rows.append(row)
                    writer.writerow(row)
                    log.flush()
                    print(rep,case,mode,row["committed"],row["unrecovered"],row["eps"],flush=True)
    (out/"summary.json").write_text(json.dumps(summarize(rows),indent=2))

# CLI entry point. Please keep different campaigns in different directories.
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--reps",type=int,default=5,choices=range(1,2206),metavar="N")
    parser.add_argument("--out",type=Path,default=ROOT/"results"/"replication")
    parser.add_argument("--full", action="store_true", help="Replay complete cycles at 5x")
    args=parser.parse_args()
    if args.full:
        # A matched five-channel cycle. Keep the four-second baseline separate.
        LOAD, RECOVERY = 12., 10.
        CASES = {"full-5x": 5}
    asyncio.run(run(args.reps,args.out))
