"""Cross-check published counts and generated summaries without changing any source."""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from app.catalog import ROOT, BASELINE
from app.adapters.hydraulic import ARCHIVE
from benchmarks.run import manifest

RESULTS = ROOT/"results"

# Fail loudly if a published count disagrees. A polite lie is still a lie.
def require(ok, message):
    if not ok:
        raise ValueError(message)

# Independently verify pairing, deadline counts and the saved recovery IDs.
def verify_campaign(folder, expected_count):
    with (folder/"runs.csv").open(newline="",encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == expected_count, f"Unexpected trial count in {folder}")
    groups = defaultdict(list)
    for row in rows:
        number = lambda key: int(row[key])
        scenario = row["scenario"]
        group = (scenario,number("cycle"))
        groups[group].append(row)
        require(number("expected")==number("correct")+number("missing"), "Source mismatch")
        require(number("accepted")==number("committed")+number("pending"), "ACK mismatch")
        require(number("committed")==number("correct"), "Incorrect payload")
        require(all(number(k)==0 for k in ("stored_duplicates","mismatch","unexpected")), "Integrity issue")
        if "unrecovered_after_reopen" in row:
            require(number("pending_after_reopen")==number("unrecovered_after_reopen")==0,
                    "Outstanding after reopening")
            ids = set(filter(None,row["outstanding_ids"].split("|")))
            require(len(ids)==number("unrecovered")==number("pending"), "Outstanding ID count")
    for (scenario,cycle),pair in groups.items():
        require(len(pair)==2 and {r["mode"] for r in pair}=={"sync","async"}, "Unpaired trial")
        require(pair[0]["expected"]==pair[1]["expected"], "Scope changed")
        if "manifest_sha256" in pair[0]:
            seconds = int(pair[0]["expected"])//212
            expected = manifest(cycle,seconds)
            digest = hashlib.sha256(json.dumps(expected,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            for row in pair:
                require(row["manifest_sha256"]==digest, "Source digest mismatch")
                require(set(filter(None,row["outstanding_ids"].split("|"))) <= expected.keys(),
                        "Unknown ID in outstanding set")
    return len(rows)

# Check the archive fingerprint before trusting any of the recorded campaigns.
def main():
    with ARCHIVE.open("rb") as f:
        require(hashlib.file_digest(f,"sha256").hexdigest()==BASELINE,"Different input archive")
    for directory,count in (("",60),("verification",60),("sustained",10)):
        print(directory or "baseline",verify_campaign(RESULTS/directory,count))
    with (RESULTS/"restart.csv").open(newline="") as stream:
        records = list(csv.DictReader(stream))
    require(len(records)==10 and all(r["acks"]==r["correct"]=="212" for r in records),
            "Check restart evidence")
    print("All pairs, declared manifest hashes, outstanding IDs and restart counts checked.")

# This checks existing evidence; it does not rerun timed trials.
if __name__=="__main__":
    main()
