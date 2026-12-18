from benchmarks.run import manifest, compare, summarize
from app.adapters.hydraulic import events
from app.schemas.event import Measurement
from app.storage.sqlite import initialize, insert

# The expected manifest should come from the source, not a round trip through the engine.
def test_independent_manifest():
    data=events(cycle=3,seconds=2)
    assert manifest(3,2)=={x["event_id"]:Measurement(**x).row() for x in data}

# A database with a plausible row count can still have wrong measurements. Catch that.
def test_missing_and_mismatch(tmp_path):
    db=initialize(tmp_path/"check.db")
    expected=manifest(1,1)
    key=next(iter(expected))
    insert(db,(*expected[key][:-1],-1.0))
    metrics=compare(expected,db,{key},{key})
    assert metrics["mismatch"]==1 and metrics["missing"]==211
    assert metrics["unrecovered"]==1 and metrics["complete"]==0
    db.close()

# Five results go in; one median comes out. No cherry-picking the shiny result.
def test_median():
    rows=[dict(scenario="normal",mode="sync",eps=x) for x in (100,103,220)]
    assert summarize(rows)[0]["eps"]==103
