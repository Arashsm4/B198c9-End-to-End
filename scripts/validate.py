"""Read the original ZIP without extracting or changing any member. Python 3.11+."""
from __future__ import annotations

import hashlib
import json
import math
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "condition+monitoring+of+hydraulic+systems.zip"
BASELINE = "24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2"
DEFAULT = ("PS1", "EPS1", "FS1", "TS1", "VS1")
CHANNELS = {
    **{f"PS{i}": ("Pressure", "bar", 100) for i in range(1, 7)},
    "EPS1": ("Motor power", "W", 100),
    **{f"FS{i}": ("Volume flow", "L/min", 10) for i in (1, 2)},
    **{f"TS{i}": ("Temperature", "°C", 1) for i in range(1, 5)},
    "VS1": ("Vibration", "mm/s", 1),
    "CE": ("Virtual cooling efficiency", "%", 1),
    "CP": ("Virtual cooling power", "kW", 1),
    "SE": ("Efficiency factor", "%", 1),
}
LABELS = ({3, 20, 100}, {100, 90, 80, 73}, {0, 1, 2},
          {130, 115, 100, 90}, {0, 1})
CYCLES = 2205
EXPECTED = {f"{s}.txt" for s in CHANNELS} | {
    "description.txt", "documentation.txt", "profile.txt"
}

# Inspect every field, including the ugly ones. A blank is not the number zero.
def scan(stream, sensor, expected_rows=CYCLES):
    """Count bad fields separately. Combine within-row and between-row variance."""
    profile = sensor == "profile"
    width = 5 if profile else 60 * CHANNELS[sensor][2]
    digest = hashlib.sha256()
    errors = Counter(missing=0, non_numeric=0, non_finite=0,
                     bad_labels=0, extra_fields=0, wrong_width=0)
    widths = Counter()
    labels = [Counter() for _ in LABELS]
    examples = []
    count = rows = 0
    mean = m2 = 0.0
    low, high = math.inf, -math.inf
    for rows, line in enumerate(stream, 1):  # Hash the raw source before parsing anything.
        digest.update(line)
        fields = line.rstrip(b"\r\n").split(b"\t")
        widths[len(fields)] += 1
        if len(fields) != width:
            errors["wrong_width"] += 1
            errors["missing"] += max(0, width - len(fields))
            errors["extra_fields"] += max(0, len(fields) - width)
        values = []
        for j, field in enumerate(fields):
            problem = None
            try:
                x = float(field)
            except ValueError:
                problem = "non_numeric" if field.strip() else "missing"
            else:
                if not math.isfinite(x):  # NaN and infinity are not meaningful sensor measurements.
                    problem = "non_finite"
                elif profile:
                    if j < 5 and x in LABELS[j]:
                        labels[j][int(x)] += 1
                    else:
                        problem = "bad_labels"
                else:
                    values.append(x)
            if problem:
                errors[problem] += 1
                if len(examples) < 5:
                    examples.append([rows, j + 1, problem])
        if values:
            n = len(values)
            row_mean = math.fsum(values) / n
            delta = row_mean - mean
            m2 += math.fsum((v - row_mean)**2 for v in values)
            m2 += delta * delta * count * n / (count + n)
            count += n
            mean += delta * n / count
            low, high = min(low, min(values)), max(high, max(values))
    record = dict(rows=rows, widths=dict(widths), expected_width=width,
                  sha256=digest.hexdigest(), errors=dict(errors), examples=examples,
                  valid=rows == expected_rows and not any(errors.values()))
    if profile:
        record["label_counts"] = [dict(col) for col in labels]
    else:
        quantity, unit, hz = CHANNELS[sensor]
        record.update(quantity=quantity, unit=unit, hz=hz, observations=count)
        if count:
            record.update(min=low, max=high, mean=mean, sd=math.sqrt(m2 / count))
    return record

# Open the archive in place. All 96 million values stay in their original files.
def audit(path):
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    files = []
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        for item in archive.infolist():
            print("Reading", item.filename, flush=True)
            with archive.open(item) as stream:
                key = item.filename.removesuffix(".txt")
                if key in CHANNELS or key == "profile":
                    result = scan(stream, key)
                else:
                    result = dict(sha256=hashlib.file_digest(stream, "sha256").hexdigest())
            files.append(dict(name=item.filename, bytes=item.file_size, **result))
    observations = sum(r.get("observations", 0) for r in files)
    valid = (Counter(names) == Counter(sorted(EXPECTED))
             and all(r.get("valid", True) for r in files)
             and observations == 96_314_400)
    return dict(archive=path.name, bytes=path.stat().st_size, sha256=sha,
                same_as_baseline=sha == BASELINE, valid=valid, files=files,
                observations=observations, missing_files=sorted(EXPECTED - set(names)),
                extra_files=sorted(set(names) - EXPECTED))

# Turn the audit into readable paperwork rather than asking someone to inspect raw JSON.
def report(a):
    rows = [
        "# Hydraulic dataset validation", "",
        f"Structural and numeric checks passed **{a['valid']}**. "
        f"The archive matches the original local SHA-256 **{a['same_as_baseline']}**.",
        "", f"Archive SHA-256 \u0060{a['sha256']}\u0060. Total finite sensor observations "
        f"**{a['observations']:,}**. The baseline identifies the local copy. "
        "It is not a publisher-signed checksum.", "",
        "Helwig, N., Pignanelli, E. and Schütze, A. (2015) "
        "[Condition monitoring of hydraulic systems](https://doi.org/10.24432/C5CW21). "
        "UCI Machine Learning Repository, donated April 2018. "
        "The ZeMA experimental rig repeated 60-second load cycles while component "
        "conditions varied. The accompanying [I2MTC paper](https://doi.org/10.1109/I2MTC.2015.7151267) "
        "describes the experiment. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) "
        "requires credit, a licence link and identification of changes. "
        "Only derived statistics and replay offsets are generated here.", "",
        "## Sensor matrices", "",
        "TSV rows represent cycles. Widths are observed sample counts per row. "
        "SD is the population standard deviation of finite observations.", "",
        "|ID|Quantity|Unit|Hz|Rows|Widths|N|Min|Mean|SD|Max|",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in a["files"]:
        if "hz" in r:
            stats = "|".join(f"{r[k]:.6g}" if k in r else "—"
                             for k in ("min", "mean", "sd", "max"))
            rows.append("|{}|{}|{}|{}|{}|{}|{:,}|{}|".format(
                r["name"][:-4], r["quantity"], r["unit"], r["hz"], r["rows"],
                ", ".join(map(str, r["widths"])), r["observations"], stats))
    rows += ["", "## File inventory and exceptions", "",
             "|File|Bytes|Rows × expected width|Missing|Non-numeric|Non-finite|Invalid labels|Bad rows|SHA-256|",
             "|---|---:|---|---:|---:|---:|---:|---:|---|"]
    for r in a["files"]:
        shape = f"{r['rows']} × {r['expected_width']}" if "rows" in r else "Prose"
        flags = "|".join(str(r.get("errors", {}).get(k, "—")) for k in
                         ("missing", "non_numeric", "non_finite", "bad_labels", "wrong_width"))
        rows.append(f"|{r['name']}|{r['bytes']}|{shape}|{flags}|{r['sha256']}|")
    rows += ["", "The five profile columns encode cooler, valve, pump, accumulator "
             "and steady-state status. See the JSON for frequencies, observed widths "
             "and the first erroneous positions. The two prose files are hashed only.",
             "", "## Limits of interpretation", "",
             "No historic wall clock or inter-cycle gaps can be recovered. Cycle "
             "offsets are calculated from sample indices and nominal rates. Numeric "
             "validity cannot establish calibration or physical plausibility. "
             "Results from one test rig do not establish deployment reliability. "
             "The selected five channels yield 12,720 events per complete cycle."]
    return "\n".join(rows) + "\n"

# Run the audit from the project root and write its evidence files.
if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / NAME
    result = audit(path)
    for folder in ("docs", "results"):
        (ROOT / folder).mkdir(exist_ok=True)
    (ROOT / "results/dataset.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    (ROOT / "docs/dataset.md").write_text(report(result), encoding="utf-8")
    print("Measurements", result["observations"], "valid", result["valid"])
    sys.exit(0 if result["valid"] and result["same_as_baseline"] else 1)
