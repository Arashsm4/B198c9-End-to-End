"""A local inspection register. Export only the selected run and its measurements."""
import asyncio
import json
from uuid import UUID
from zipfile import BadZipFile
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, Response

from app.adapters.hydraulic import ARCHIVE
from app.services.inspection import readings_csv, review

# Each inspection belongs to one run identifier; no paperwork swapping.
def routes(session):
    router = APIRouter(prefix="/api/runs")
    # The JSON and database should both exist. One without the other is a sad folder.
    def get_record(key):
        path = session.path / f"{key}.json"
        db = session.path / f"{key}.db"
        if not path.is_file() or not db.is_file():
            raise HTTPException(404, "Run record or database not found.")
        return db, json.loads(path.read_text(encoding="utf-8"))
    # Newest recorded run first. Nobody enjoys searching through yesterday's experiments.
    @router.get("")
    async def runs():
        records = []
        for path in session.path.glob("*.json"):
            if len(path.stem) != 32:
                continue
            try:
                key = UUID(path.stem).hex
            except ValueError:
                continue
            _, record = get_record(key)
            records.append({k:record.get(k) for k in ("id","config","outcome","started_utc")})
        return sorted(records, key=lambda x:x["started_utc"], reverse=True)
    # Finish the active producer and queue before issuing the source-comparison result.
    @router.get("/{run_id}/inspection")
    async def inspection(run_id: UUID):
        key = run_id.hex
        async with session.controls:
            db, record = get_record(key)
            if key == session.key and (session.active() or session.engine.pending):
                raise HTTPException(409, "Wait for the producer and queue to finish.")
            try:
                report = await asyncio.to_thread(review, db, ARCHIVE, record)
            except (BadZipFile, ValueError, KeyError, OSError) as exc:
                raise HTTPException(422, "Unable to verify the source archive.") from exc
        return JSONResponse(report, headers={
            "Content-Disposition": f'attachment; filename="inspection-{key}.json"'
        })
    # Export the selected record, including its row state; the filename carries the run ID.
    @router.get("/{run_id}/readings.csv")
    async def export(run_id: UUID):
        db, _ = get_record(run_id.hex)
        data = await asyncio.to_thread(readings_csv, db)
        return Response(data, media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="readings-{run_id.hex}.csv"'
        })

    return router
