"""Convert fixed-rate workshop CSV logs to the same event contract as the test rig."""
import csv
import json
import math
import re
from pathlib import Path
# Different workshop, same event contract. No need to reinvent the hydraulic pump.
from app.schemas.event import Measurement

HEADER = ["cycle", "tag", "sample", "offset_ms", "unit", "value"]

# A tag register is basically the instrument's passport.
def load_tags(path: Path):
    definitions = json.loads(path.read_text(encoding="utf-8-sig"))
    catalog = {}
    for tag, spec in definitions.items():
        rate = spec["hz"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}", tag):
            raise ValueError(f"Invalid tag {tag}")
        if type(rate) is not int or rate < 1 or 1000 % rate:
            raise ValueError(f"{tag} needs a positive integer rate on a millisecond grid")
        if not all(isinstance(spec[field], str) and spec[field].strip() for field in ("unit", "quantity")):
            raise ValueError("Missing engineering unit or quantity")
        catalog[tag] = (spec["quantity"], spec["unit"], rate)
    if not catalog:
        raise ValueError("No tag definitions")
    return catalog

# Read what was actually supplied, not what would look nicer in the report.
def workshop_rows(path, catalog):
    """Treat the supplied offset and unit as evidence. Never correct them silently."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != HEADER:
            raise ValueError(f"Required columns: {HEADER}")
        for line, item in enumerate(reader, 2):
            try:
                if None in item or None in item.values():
                    raise ValueError("Wrong number of fields")
                cycle = int(item["cycle"])
                tag = item["tag"]
                sample = int(item["sample"])
                row = dict(event_id=f"{cycle}:{tag}:{sample}", sensor=tag, cycle=cycle,
                           sample=sample, offset_ms=int(item["offset_ms"]), unit=item["unit"],
                           quantity=catalog[tag][0], value=float(item["value"]))
                Measurement.model_validate(row, context=catalog)  # A wrong unit is a wrong unit. No diplomatic conversion here.
            except (ValueError, KeyError) as exc:
                raise ValueError(f"CSV line {line}: {exc}") from exc
            yield row
