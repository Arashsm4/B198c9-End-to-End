"""Single-process, loopback-only experiment console."""
import asyncio
import json
import threading
import uuid
from contextlib import asynccontextmanager
from time import perf_counter as clock
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from zipfile import BadZipFile
from app.api.records import routes
from app.services.inspection import publish, register, utc
from app.adapters.hydraulic import events
from app.processing.engine import Engine
from app.services.replay import produce
from app.catalog import CHANNELS, DEFAULT, ROOT

# Replay settings get checked before the engine is allowed to have any fun.
class Replay(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    mode: Literal["sync","async"] = "async"
    cycle: int = Field(1, ge=1, le=2205)
    seconds: float = Field(60, gt=0, le=60)
    speed: float = Field(1, ge=.1, le=100)
    batch: int = Field(64, ge=1, le=1024)
    sensors: list[str] = list(DEFAULT)

# Keep one local session. This lab is not a cloud of mystery services.
class Session:
    def __init__(self, path):
        self.path = path
        path.mkdir(exist_ok=True, parents=True)
        self.engine = self.task = self.worker = None
        self.stop, self.halt = threading.Event(), threading.Event()
        self.controls = asyncio.Lock()
        self.cfg = Replay()
        self.data = []
        self.failure = ""
        self.planned = 0
        self.key = None
        self.record = None
        self.reopened = False

    def active(self):
        return bool(self.task and not self.task.done())
    # Remember operator actions; otherwise 'what happened?' becomes a guessing game.
    def record_change(self, action):
        if self.record:
            self.record["control_log"].append({"utc":utc(), "action":action})
            self.save()

    def save(self):
        if self.record:
            publish(self.path / f"{self.key}.json", self.record)
    # Open real storage first, then start the worker if this mode needs one.
    async def open(self, file, cfg):
        self.cfg = cfg
        self.failure = ""
        self.stop.clear()
        self.halt.clear()
        self.engine = Engine(file, cfg.mode, cfg.batch)
        if cfg.mode == "async":
            self.worker = asyncio.create_task(self.supervise())
    # If the worker trips, surface the problem. A quiet failure is still a failure.
    async def supervise(self):
        try:
            await self.engine.worker(self.halt)
        except Exception as exc:
            self.failure = f"Worker stopped: {exc}"
            self.stop.set()
            self.record_change("worker_error")
    # Stop production and wait before closing the database. Do not pull the plug mid-write.
    async def shutdown(self):
        self.stop.set()
        if self.task:
            await self.task
        self.halt.set()
        if self.worker:
            await self.worker
        if self.engine:
            self.engine.close()
    # The producer runs in a thread so the API can continue answering the operator.
    async def play(self):
        e = self.engine
        try:
            await asyncio.to_thread(produce,e,self.data,self.cfg.speed,e.started,
                                    float("inf"),self.stop.is_set)
        except Exception as exc:
            self.failure = str(exc)
        finally:
            while self.engine.pending and not self.failure and not self.stop.is_set():
                await asyncio.sleep(.02)
            if self.record:
                snapshot = self.engine.stats()
                self.record.update(
                    outcome="error" if self.failure else (
                        "finished" if snapshot["stored"] == self.planned else "stopped"
                    ),
                    producer_end_utc=utc(), snapshot=snapshot,
                )
                self.save()
    # Distinguish final, pending and planned. Three numbers, not three names for one thing.
    def status(self):
        e = self.engine
        stats = e.stats() if e else dict(mode=self.cfg.mode,stored=0,pending=0,accepted=0,received=0)
        if self.worker and self.worker.done() and not self.halt.is_set():
            self.failure = str(self.worker.exception() or "worker stopped")
        count = stats["stored"] + stats["pending"]
        return dict(**stats, active=self.active(), failure=self.failure, run_id=self.key,
                    reopened=self.reopened, expected=self.planned, 
                    missing=max(0,self.planned-count) if not self.active() else None,
                    remaining=max(0,self.planned-count), config=self.cfg.model_dump())
    # Show final readings in time order; arrival order is not always measurement order.
    def history(self, sensor, limit):
        if not self.engine:
            return []
        with self.engine.lock:
            rows = self.engine.db.execute(
                "SELECT offset_ms,value,event_id FROM readings WHERE sensor=? "
                "ORDER BY offset_ms DESC LIMIT ?",(sensor,limit)).fetchall()
        return [dict(ms=t,value=x,event_id=k) for t,x,k in reversed(rows)]

# Keep the module usable with a disposable test directory, not just the normal runtime.
def create_app(directory=ROOT/"runtime"):
    session = Session(directory)
    state = directory/"current.json"
    # Reopen the most recent run. Pending rows survive; the future schedule does not magically resume.
    @asynccontextmanager
    async def lifespan(app):
        if state.exists():
            last = json.loads(state.read_text())
            session.planned = last["expected"]
            session.reopened = True
            session.key = uuid.UUID(last["id"]).hex
            db_path = directory / (session.key + ".db")
            if not db_path.is_file():
                raise RuntimeError("The previous run database is missing. Restore it before reopening.")
            await session.open(db_path, Replay(**last["config"]))
            ledger = directory / f"{session.key}.json"
            if ledger.exists():
                session.record = json.loads(ledger.read_text(encoding="utf-8"))
                if session.record["outcome"] == "running":
                    session.record["outcome"] = "interrupted"
                session.record_change("application_reopened")
            else:
                session.record = dict(last, started_utc="", outcome="legacy", control_log=[])
                session.save()
        yield
        await session.shutdown()

    api = FastAPI(title="B198 hydraulic telemetry",lifespan=lifespan)
    api.state.session = session
    api.include_router(routes(session))
    # Loopback only. This experiment is staying in its own little workshop.
    @api.middleware("http")
    async def local(request:Request, call_next):
        host = request.headers.get("host","")
        origin = request.headers.get("origin")
        if (not request.client or request.client.host not in ("127.0.0.1","::1")
                or host.split(":")[0] not in ("127.0.0.1","localhost")
                or (origin and origin != "http://"+host)):
            return JSONResponse({"detail":"loopback only"},403)
        return await call_next(request)

    @api.get("/api/sensors")
    async def sensors():
        return {s:dict(quantity=q,unit=u,hz=h,default=s in DEFAULT)
                for s,(q,u,h) in CHANNELS.items()}

    @api.get("/api/status")
    @api.get("/api/stats")
    async def status():
        return session.status()

    @api.get("/api/history/{sensor}")
    async def history(sensor:str, limit:int=300):
        if sensor not in CHANNELS or not 1<=limit<=6000:
            raise HTTPException(422,"Invalid channel or limit")
        return session.history(sensor,limit)

    @api.get("/api/latest")
    async def latest():
        return {s:(session.history(s,1) or [None])[0] for s in session.cfg.sensors}
    # No new job while the existing queue still has unfinished business.
    @api.post("/api/replay/start")
    async def start(cfg:Replay):
        async with session.controls:
            if session.active() or (session.engine and session.engine.pending):
                raise HTTPException(409,"Stop the producer and let pending writes drain first.")
            try:
                data = await asyncio.to_thread(events,cfg.cycle,cfg.sensors,cfg.seconds)
            except (ValueError, OSError, BadZipFile, KeyError) as exc:
                raise HTTPException(422,str(exc)) from exc
            await session.shutdown()
            key = uuid.uuid4().hex
            session.task = session.worker = None
            session.reopened = False
            session.data,session.planned = data,len(data)
            await session.open(directory/(key+".db"),cfg)
            session.key = key
            session.record = register(directory, key, cfg, len(data))
            publish(state, dict(id=key, expected=len(data), config=cfg.model_dump()))
            session.engine.started = clock()
            session.task = asyncio.create_task(session.play())
            return dict(run=key,expected=len(data))
    # Stop the producer; let the worker finish what was already accepted.
    @api.post("/api/replay/stop")
    async def stop():
        async with session.controls:
            session.stop.set()
            session.record_change("stop_requested")
        return {"stopping":True}
    # Controlled fault buttons: break the demonstration, not the computer.
    @api.post("/api/fault/{kind}")
    async def fault(kind:Literal["database","worker","restart","duplicate","malformed","reverse","clear"]):
        async with session.controls:
            e = session.engine
            if not e:
                raise HTTPException(409,"Start a replay first.")
            if kind in ("worker","restart") and e.mode!="async":
                raise HTTPException(409,"Only buffered mode has a worker.")
            if kind=="restart":
                session.halt.set()
                await session.worker
                session.halt.clear()
                e.fault = ""
                session.failure = ""
                session.worker = asyncio.create_task(session.supervise())
            elif kind in ("duplicate","malformed","reverse"):
                if not session.data:
                    raise HTTPException(409,"Start a fresh replay for injection.")
                if kind=="reverse":
                    idx = min(len(session.data)-1,len(e.acked)+100)
                    rows = session.data[max(0,idx-1):idx+1][::-1]
                elif kind=="duplicate":
                    rows = [session.data[0]]*2
                else:
                    rows = [{**session.data[0],"unit":"invalid"}]
                for raw in rows:
                    if not await asyncio.to_thread(e.accept,raw,clock()):
                        raise HTTPException(503,"Write unavailable")
            else:
                e.start_fault = clock()
                e.end_fault = e.start_fault + 3
                e.fault = "" if kind=="clear" else kind
            session.record_change(kind)
            return session.status()
    # Keep the baseline, repeat and sustained campaigns separate. Mixing tea and engine oil is a bad idea.
    @api.get("/api/benchmarks")
    @api.get("/api/benchmarks/{series}")
    async def benchmarks(series: Literal["baseline", "verification", "sustained"] = "baseline"):
        folder = ROOT / "results"
        if series != "baseline":
            folder = folder / series
        path = folder / "summary.json"
        return json.loads(path.read_text()) if path.exists() else []
    # Serve the dashboard locally. The browser does not need to call home.
    api.mount("/",StaticFiles(directory=ROOT/"frontend",html=True),name="dashboard")
    return api


app = create_app()
