"""Starts the server. Run from the backend folder:
    python -m uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs to see and try every address.
"""
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import db, store
from app.auth import make_staff
from app.errors import ApiError
from app.ingest.tables import FileRejected
from app.routes import accounts, admin, plan, schedule

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@asynccontextmanager
async def lifespan(_):
    db.create()
    store.start()
    make_staff()
    yield


app = FastAPI(title="Registration Advisor", lifespan=lifespan)
for part in (accounts, admin, plan, schedule):
    app.include_router(part.router)


def _error(status, error, params=None, rows=None):
    return JSONResponse({"error": error, "params": params or {}, "rows": rows or []}, status_code=status)


@app.exception_handler(ApiError)
async def api_error(_, e):
    return _error(e.status, e.error, e.params, e.rows)


@app.exception_handler(FileRejected)
async def file_rejected(_, e):
    return _error(400, e.error, e.params, e.rows[:200])


@app.exception_handler(RequestValidationError)
async def bad_request(_, e):
    # Says WHICH field is wrong, never repeats what was typed (it may be a password).
    return _error(422, "BAD_REQUEST", {"fields": [".".join(str(x) for x in err["loc"][1:]) for err in e.errors()]})
