from time import perf_counter
import pytest
from app.adapters.hydraulic import events
from app.schemas.event import Measurement
from app.storage.sqlite import initialize, insert
from app.services.replay import produce
from scripts.validate import CHANNELS

# Known source event first. If this is wrong, the rest is very sophisticated nonsense.
def test_decode():
    data = events()
    assert len(data) == 12720
    assert [r["offset_ms"] for r in data[:6]] == [0]*5 + [10]
    assert data[-1]["offset_ms"] == 59990
    assert len(events(sensors=tuple(CHANNELS), seconds=1)) == 728
    assert len(set(x["event_id"] for x in data)) == len(data)

# Try the usual suspects: invalid numbers, wrong units, wrong IDs.
@pytest.mark.parametrize("key,bad", [("value", float("nan")), ("value","1"), ("sensor","XX"),
    ("unit","psi"), ("quantity","Flow"), ("offset_ms",1), ("event_id","id"), ("cycle",0)])
def test_bad_event(key, bad):
    with pytest.raises(ValueError):
        Measurement.model_validate({**events(seconds=.01)[0], key:bad})

# Direct mode needs a final row, not just a promise.
def test_direct(tmp_path):
    db = initialize(tmp_path / "direct.db")
    row = Measurement.model_validate(events(seconds=.01)[0]).row()
    assert insert(db, row) == "new"
    assert insert(db, row) == "duplicate"
    assert insert(db, (*row[:-1], 0.)) == "conflict"
    assert db.execute("PRAGMA synchronous").fetchone()[0] == 2
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    db.close()
    db = initialize(tmp_path / "direct.db")
    assert db.execute("SELECT * FROM readings").fetchall() == [row]
    db.close()

# The little schedule test keeps the release targets honest.
def test_schedule():
    stream = events(seconds=.1)
    times = []
    class Sink:
        def accept(self, raw, due):
            times.append(due)
            return True
    now = perf_counter()
    produce(Sink(), stream, 10, now, now+1)
    assert len(times) == len(stream)
    assert times[-1] - now == pytest.approx(.009)
