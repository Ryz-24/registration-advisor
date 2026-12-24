"""The database: one SQLite file. No installation needed.

It lives in your user folder (ra-data), NOT in the project: OneDrive would copy
students' grades to the cloud, and git could upload them by mistake.
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

TABLES = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, role TEXT NOT NULL, username TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL, password TEXT NOT NULL, alias TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS datasets (
  kind TEXT PRIMARY KEY, filename TEXT NOT NULL, content BLOB NOT NULL, uploaded TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plans (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  confirmed INTEGER NOT NULL DEFAULT 0, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS schedules (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  term TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY, schedule_id INTEGER NOT NULL UNIQUE REFERENCES schedules(id) ON DELETE CASCADE,
  message TEXT NOT NULL, share_plan INTEGER NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY, schedule_id INTEGER NOT NULL REFERENCES schedules(id) ON DELETE CASCADE,
  reasons TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_log (
  id INTEGER PRIMARY KEY, created TEXT NOT NULL, purpose TEXT NOT NULL, model TEXT NOT NULL,
  sent TEXT NOT NULL, received TEXT NOT NULL, ok INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS ai_cache (key TEXT PRIMARY KEY, answer TEXT NOT NULL);
"""


def path():
    return Path(os.environ.get("RA_DATABASE") or Path.home() / "ra-data" / "advisor.db")


@contextmanager
def connect():
    """Everything inside one "with" is saved together, or not at all."""
    con = sqlite3.connect(path(), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        with con:
            yield con
    finally:
        con.close()


def create():
    path().parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.executescript(TABLES)


def dump(value):
    return json.dumps(value, ensure_ascii=False)
