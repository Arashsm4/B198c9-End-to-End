"""Supplementary live API check. Start after a fresh 60 s buffered cycle 1 finishes."""
import json
import sqlite3
import time
from urllib.request import urlopen, Request
from scripts.validate import ROOT
from benchmarks.run import manifest, compare

# Talk to the local API, the same one the dashboard uses.
def api(path, body=None):
    data=None if body is None else json.dumps(body).encode()
    req=Request("http://127.0.0.1:8000/api/"+path,data=data,headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=60) as response:
        return json.load(response)

# Validate a whole cycle against the manifest; eyeballing the trace is not enough.
def verify(s):
    current=json.loads((ROOT/"runtime/current.json").read_text())
    path=ROOT/"runtime"/(current["id"]+".db")
    expected=manifest(1,60)
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    keys={r[0] for r in db.execute("SELECT event_id FROM readings")}
    data=compare(expected,db,keys,set())
    db.close()
    for k in ("unrecovered",):
        data.pop(k)
    assert data["correct"]==12720 and data["unexpected"]==0 and s["accepted"]==12720
    return dict(status=s,source_check=data)

# Start only after the buffered run really finished; otherwise we compare apples and bolts.
if __name__=="__main__":
    first=api("status")
    if first["active"] or first["pending"] or first["config"]["speed"]!=1 or first["mode"]!="async" or first["reopened"]:
        raise SystemExit("Finish a full normal buffered run in this process first")
    results=[verify(first)]
    api("replay/start",dict(mode="sync",speed=1,cycle=1))
    until=time.monotonic()+240
    while time.monotonic()<until:
        time.sleep(2)
        last=api("status")
        if not last["active"]:
            results.append(verify(last))
            break
    assert len(results)==2
    (ROOT/"results/full-cycle.json").write_text(json.dumps(results,indent=2))
    print([(r["status"]["mode"],r["status"]["commit_ms"]) for r in results])
