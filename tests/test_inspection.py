import asyncio
import csv
import io
import sqlite3

from app.api.main import create_app
from app.processing.engine import Engine
from app.adapters.hydraulic import events
from test_api import request

# Retry attempts must not eat existing measurements. This would be a terrible snack.
def test_retries_do_not_erase_readings(tmp_path):
    e = Engine(tmp_path/"events.db", "async")
    e.accept(events(seconds=.01)[0], 0)
    e.fault, e.end_fault = "database", float("inf")
    for _ in range(3):
        e.drain()
    stats = e.stats()
    assert stats["received"] == 1
    assert stats["worker_retries"] == 3 and stats["producer_retries"] == 0
    e.close()

# First a matched run, then a deliberate payload change in the disposable DB.
def test_source_check_and_mismatch(tmp_path):
    async def run():
        app = create_app(tmp_path)
        async with app.router.lifespan_context(app):
            _, result = await request(app, "/api/replay/start", {"seconds":.25})
            key = result["run"]
            route = "/api/runs/" + key + "/inspection"
            assert (await request(app, route))[0] == 409
            await app.state.session.task
            status, check = await request(app, route)
            assert status == 200 and check["disposition"] == "Matched"
            assert check["matched"] == 55 and check["profile"]["unstable_flag"] == 1
            assert check["run"]["snapshot"]["stored"] == 55
            _, raw = await request(app, "/api/runs/" + key + "/readings.csv")
            assert len(list(csv.DictReader(io.StringIO(raw.decode())))) == 55
            _, entries = await request(app, "/api/runs")
            assert entries[0]["id"] == key
            # Only tamper with this temporary test database. Real evidence stays as it is.
            app.state.session.engine.db.execute(
                "UPDATE readings SET value=0 WHERE event_id='1:PS1:0'"
            )
            _, check = await request(app, route)
            assert check["matched"] == 54 and check["disposition"] == "Review"
            assert check["exceptions"][0]["issue"] == "payload_mismatch"
            assert check["exceptions"][0]["expected"][-1] == 151.47
    asyncio.run(run())

# Stopping early should leave an explainable incomplete scope, even after reopening.
def test_stop_persists_scope(tmp_path):
    async def run():
        app = create_app(tmp_path)
        async with app.router.lifespan_context(app):
            _, r = await request(app,"/api/replay/start",{"mode":"sync","seconds":5})
            await request(app,"/api/replay/stop",{})
            await app.state.session.task
        other = create_app(tmp_path)
        async with other.router.lifespan_context(other):
            _, report = await request(other,"/api/runs/"+r["run"]+"/inspection")
            assert report["missing"] > 0
            assert report["run"]["control_log"][0]["action"] == "stop_requested"
            assert report["disposition"] == "Review"
    asyncio.run(run())
