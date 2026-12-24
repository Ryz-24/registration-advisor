from typing import Literal

from fastapi import APIRouter, UploadFile

from app import store
from app.auth import only
from app.db import connect
from app.errors import ApiError

router = APIRouter(prefix="/api/admin")
BIGGEST = 10 * 1024 * 1024


def read_upload(file: UploadFile):
    content = file.file.read(BIGGEST + 1)
    if len(content) > BIGGEST:
        raise ApiError(413, "FILE_TOO_BIG", {"max_mb": 10})
    if not content:
        raise ApiError(400, "EMPTY_FILE")
    return content


@router.post("/upload/{kind}")
def upload(kind: Literal["catalog", "timetable", "guide"], file: UploadFile, user=only("admin")):
    warnings, outdated = store.replace(kind, (file.filename or kind)[:200], read_upload(file))
    return {"ok": True, "warnings": warnings, "schedules_outdated": outdated, "status": status(user)}


@router.get("/ai-log")
def ai_log(user=only("admin")):
    """Exactly what was sent to the AI, newest first."""
    with connect() as con:
        return {"requests": [dict(r) for r in con.execute(
            "SELECT created, purpose, model, sent, received, ok FROM ai_log ORDER BY id DESC LIMIT 50")]}


@router.get("/status")
def status(user=only("admin")):
    d = store.data()
    with connect() as con:
        files = {r["kind"]: {"filename": r["filename"], "uploaded": r["uploaded"]}
                 for r in con.execute("SELECT kind, filename, uploaded FROM datasets")}
    offered = {s["code"] for s in d["sections"]}
    files["catalog"]["count"] = len(d["courses"])
    files["timetable"].update(count=len(d["sections"]), term=d["term"])
    files["guide"].update(count=len(d["guide"]), pages=max((a["page"] or 0 for a in d["guide"].values()), default=0))
    return {**files, "courses_without_section": sorted(set(d["courses"]) - offered)}
