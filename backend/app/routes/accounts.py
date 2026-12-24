import re

from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel, Field

from app.ai.redact import DIGITS
from app.auth import COOKIE, WEEK, check_login, current_user, end_session, new_user, start_session
from app.db import connect
from app.errors import ApiError

router = APIRouter(prefix="/api/auth")


class Register(BaseModel):
    username: str = Field(max_length=100)
    name: str = Field(max_length=100)
    password: str = Field(max_length=200)


class Login(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


NUMBER_OR_EMAIL = re.compile(r"[0-9][0-9\-]{2,19}|[\w.+\-]+@[\w\-]+(\.[\w\-]+)+")
STAFF = ("admin", "advisor")


def _clean(username):
    """A student number or an email, nothing else. Emails ignore upper and lower
    case, and numbers may be typed with Arabic digits."""
    username = username.strip().translate(DIGITS)
    if not NUMBER_OR_EMAIL.fullmatch(username):
        raise ApiError(400, "BAD_USERNAME")
    return username.lower()


def _public(user):
    return {"role": user["role"], "username": user["username"], "name": user["name"], "alias": user["alias"]}


def _cookie(response, raw):
    # httponly: JavaScript cannot read it. samesite: other websites cannot use it.
    response.set_cookie(COOKIE, raw, max_age=WEEK, httponly=True, samesite="lax", path="/")


@router.post("/register")
def register(body: Register, response: Response):
    username = _clean(body.username)
    if not body.name.strip():
        raise ApiError(400, "NAME_NEEDED")
    if len(body.password) < 8:
        raise ApiError(400, "PASSWORD_TOO_SHORT", {"min": 8})
    with connect() as con:
        if con.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise ApiError(409, "USERNAME_TAKEN")
        user_id = new_user(con, "student", username, body.name.strip(), body.password)
        raw = start_session(con, user_id)
        user = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    _cookie(response, raw)
    return _public(user)


@router.post("/login")
def login(body: Login, response: Response):
    # Two steps on purpose: a wrong password must not undo anything saved.
    typed = body.username.strip().lower()
    username = typed if typed in STAFF else _clean(typed)
    with connect() as con:
        user = check_login(con, username, body.password)
        raw = start_session(con, user["id"])
    _cookie(response, raw)
    return _public(user)


@router.post("/logout")
def logout(response: Response, session: str | None = Cookie(default=None)):
    if session:
        with connect() as con:
            end_session(con, session)
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user=Depends(current_user)):
    return _public(user)
