"""Decode selected TSV rows. Cycle numbers start at 1, sample indices at 0."""
from itertools import islice
from zipfile import ZipFile
from app.catalog import CHANNELS, DEFAULT, ROOT, NAME, CYCLES
# The big ZIP stays zipped. Everybody's disk can take a deep breath.
ARCHIVE = ROOT / NAME

# Rebuild the time grid from sample numbers. The dataset did not bring a wall clock.
def events(cycle=1, sensors=DEFAULT, seconds=60, path=ARCHIVE):
    if not 1 <= cycle <= CYCLES or not 0 < seconds <= 60:
        raise ValueError("cycle or interval outside source")
    if not sensors or len(set(sensors)) != len(sensors) or set(sensors) - CHANNELS.keys():
        raise ValueError("invalid selection")
    result = []
    with ZipFile(path) as z:
        for sensor in sensors:
            quantity, unit, hz = CHANNELS[sensor]
            with z.open(sensor + ".txt") as f:
                fields = next(islice(f, cycle - 1, cycle)).rstrip(b"\r\n").split(b"\t")
            if len(fields) != hz * 60:
                raise ValueError("source width")
            for i, raw in enumerate(fields):
                ms = i * 1000 // hz  # At 100 Hz, samples are 10 ms apart. Time travel is not a feature.
                if ms >= seconds * 1000:
                    break
                result.append(dict(event_id=f"{cycle}:{sensor}:{i}", sensor=sensor,
                                   cycle=cycle, sample=i, offset_ms=ms, unit=unit,
                                   quantity=quantity, value=float(raw)))
    return sorted(result, key=lambda x: x["offset_ms"])  # Multiple tags, one timeline; no sensor gets its own universe.
