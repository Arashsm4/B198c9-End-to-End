import asyncio
import json
from app.api.main import create_app

# A tiny ASGI request helper; no full web server needed for these checks.
async def request(app, path, body=None, host="127.0.0.1"):
    sent = []
    done = asyncio.Event()
    first = True
    async def receive():
        nonlocal first
        if first:
            first = False
            return {"type":"http.request","body":json.dumps(body).encode(),"more_body":False}
        await done.wait()
        return {"type":"http.disconnect"}
    async def send(message):
        sent.append(message)
        if message["type"]=="http.response.body" and not message.get("more_body"):
            done.set()
    scope=dict(type="http",asgi={"version":"3.0"},http_version="1.1",
               method="GET" if body is None else "POST",scheme="http",path=path,
               raw_path=path.encode(),query_string=b"",headers=[(b"host",b"127.0.0.1"),
               (b"content-type",b"application/json")],client=(host,5555),server=("127.0.0.1",8000))
    await app(scope,receive,send)
    raw = b"".join(x.get("body",b"") for x in sent)
    return sent[0]["status"], json.loads(raw) if path.startswith("/api") and not path.endswith(".csv") else raw

# Exercise both paths, reject bad requests, then reopen. Trust issues are useful in testing.
def test_api(tmp_path):
    async def check():
        app = create_app(tmp_path)
        async with app.router.lifespan_context(app):
            assert b"Telemetry monitor" in (await request(app,"/"))[1]
            assert len((await request(app,"/api/sensors"))[1]) == 17
            assert (await request(app,"/api/status",host="192.0.2.1"))[0]==403
            assert (await request(app,"/api/replay/start",{"sensors":["bad"]}))[0]==422
            for mode in ("sync","async"):
                status,r = await request(app,"/api/replay/start",{"mode":mode,"seconds":.2})
                assert status==200
                assert (await request(app,"/api/replay/start",{}))[0]==409
                for action in ["duplicate","malformed","reverse"]:
                    assert (await request(app,"/api/fault/"+action,{}))[0]==200
                if mode=="async":
                    for action in ["worker","restart","database","clear"]:
                        assert (await request(app,"/api/fault/"+action,{}))[0]==200
                await app.state.session.task
                for _ in range(100):
                    if not app.state.session.engine.pending:
                        break
                    await asyncio.sleep(.01)
                s=(await request(app,"/api/stats"))[1]
                assert s["stored"]==r["expected"] and s["missing"]==0 and s["rejected"]==1
                assert s["duplicates"]>=2
                assert (await request(app,"/api/latest"))[1]["PS1"]["ms"]==190
                assert len((await request(app,"/api/history/PS1"))[1])==20
                assert (await request(app,"/api/replay/stop",{}))[0]==200
        other=create_app(tmp_path)
        async with other.router.lifespan_context(other):
            assert (await request(other,"/api/status"))[1]["missing"]==0
    asyncio.run(check())

# Check that the three campaign views still contain their own results.
def test_recorded_series(tmp_path):
    async def check():
        app = create_app(tmp_path)
        for series, count in (("", 12), ("/verification", 12), ("/sustained", 2)):
            status, records = await request(app, "/api/benchmarks" + series)
            assert status == 200 and len(records) == count
            assert all(row["n"] == 5 for row in records)
        assert (await request(app, "/api/benchmarks/unknown"))[0] == 422
    asyncio.run(check())
