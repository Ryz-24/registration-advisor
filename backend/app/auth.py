"""Accounts, login, and "who is asking?". The check runs here, on the server."""
import hashlib
import hmac
import os
import secrets
import time

from fastapi import Cookie, Depends

from app.db import connect
from app.errors import ApiError

COOKIE, WEEK = "session", 7 * 24 * 3600
_failed = {}  # username -> times of wrong passwords


def hash_password(password, salt=None):
    """The password itself is never saved, only this one-way result."""
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def password_matches(password, saved):
    return hmac.compare_digest(hash_password(password, saved.split("$")[0]), saved)


def _token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def new_user(con, role, username, name, password):
    """alias: a random number shown instead of the name, e.g. "Student 4821"."""
    while True:
        alias = str(secrets.randbelow(9000) + 1000)
        if not con.execute("SELECT 1 FROM users WHERE alias = ?", (alias,)).fetchone():
            break
    return con.execute("INSERT INTO users (role, username, name, password, alias) VALUES (?,?,?,?,?)",
                       (role, username, name, hash_password(password), alias)).lastrowid


def start_session(con, user_id):
    raw = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))
    con.execute("INSERT INTO sessions VALUES (?,?,?)", (_token(raw), user_id, time.time() + WEEK))
    return raw


def check_login(con, username, password):
    recent = [t for t in _failed.get(username, []) if t > time.time() - 300]
    if len(recent) >= 10:
        raise ApiError(429, "TOO_MANY_TRIES", {"minutes": 5})
    user = con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    # Do the same work for an unknown name, so the answer time reveals nothing.
    if not password_matches(password, user["password"] if user else hash_password("x")) or not user:
        _failed[username] = recent + [time.time()]
        raise ApiError(401, "WRONG_LOGIN")
    _failed.pop(username, None)
    return user


def current_user(session: str | None = Cookie(default=None)):
    if session:
        with connect() as con:
            user = con.execute("SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
                               "WHERE s.token = ? AND s.expires > ?", (_token(session), time.time())).fetchone()
        if user:
            return dict(user)
    raise ApiError(401, "LOGIN_NEEDED")


def end_session(con, raw):
    con.execute("DELETE FROM sessions WHERE token = ?", (_token(raw),))


def only(role):
    def check(user=Depends(current_user)):
        if user["role"] != role:
            raise ApiError(403, "NOT_YOUR_PAGE")
        return user
    return Depends(check)


def make_staff():
    """Creates the admin and advisor. Passwords come from .env; without one, a
    random password is made and printed once in the terminal."""
    with connect() as con:
        for role in ("admin", "advisor"):
            wanted = os.environ.get(role.upper() + "_PASSWORD", "").strip()
            user = con.execute("SELECT * FROM users WHERE username = ?", (role,)).fetchone()
            if not user:
                password = wanted or secrets.token_urlsafe(9)
                new_user(con, role, role, role, password)
                if not wanted:
                    print(f"\n  New {role} account. Username: {role}  Password: {password}\n")
            elif wanted and not password_matches(wanted, user["password"]):
                con.execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(wanted), user["id"]))
