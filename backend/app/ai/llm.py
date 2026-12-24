"""The ONLY file that talks to an AI. Everything sent is written to ai_log, so
we can open it and prove that no name or number went out."""
import hashlib
import json
import os
import time

import httpx

from app import store
from app.db import connect

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
# Tried in this order: if one is busy, over its limit or retired, the next is used.
MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]
SECONDS = 20  # in total; after that the site continues without AI
_resting = {}  # a model that just failed is skipped for a minute, so nobody waits for it twice


class NoAI(Exception):
    """The AI gave no usable answer. Callers then use their own simple version."""


def _models():
    chosen = os.environ.get("GEMINI_MODEL", "").strip()
    return ([chosen] if chosen else []) + [m for m in MODELS if m != chosen]


def _send(url, headers, body, timeout):
    return httpx.post(url, headers=headers, json=body, timeout=timeout)


def _log(purpose, model, sent, received, ok):
    with connect() as con:
        con.execute("INSERT INTO ai_log (created, purpose, model, sent, received, ok) VALUES (?,?,?,?,?,?)",
                    (store.now(), purpose, model, sent, received[:5000], ok))


def ask_json(purpose, instructions, text, schema):
    """Returns the AI's answer as a dict. The same question gets the same saved
    answer, which keeps results equal and saves the daily limit.

    `text` must already be cleaned by redact()."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise NoAI("NO_KEY")
    # The text is packed as JSON: a value to read, not part of the instructions.
    message = json.dumps({"student_text": text}, ensure_ascii=False)
    fingerprint = hashlib.sha256(json.dumps([purpose, instructions, schema, message]).encode()).hexdigest()
    with connect() as con:
        saved = con.execute("SELECT answer FROM ai_cache WHERE key = ?", (fingerprint,)).fetchone()
    if saved:
        return json.loads(saved["answer"])

    body = {"systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": message}]}]}
    strict = {"temperature": 0, "responseFormat": {"text": {"mimeType": "application/json", "schema": schema}}}
    simple = {"responseMimeType": "application/json"}  # the older way to ask for JSON
    end, why = time.monotonic() + SECONDS, "NO_ANSWER"
    models = _models()
    awake = [m for m in models if _resting.get(m, 0) < time.monotonic()] or models
    for model in awake:
        for config in (strict, simple):
            left = end - time.monotonic()
            if left < 2:
                raise NoAI("TOO_SLOW")
            try:
                r = _send(URL.format(model), {"x-goog-api-key": key}, {**body, "generationConfig": config}, min(left, 8))
            except httpx.HTTPError as e:
                why = type(e).__name__
                _log(purpose, model, message, why, 0)
                _resting[model] = time.monotonic() + 60
                break  # network trouble: try the next model
            if r.status_code == 400 and config is strict:
                why = "HTTP 400"
                continue  # this model does not know the strict form
            if r.status_code != 200:
                why = f"HTTP {r.status_code}"
                _resting[model] = time.monotonic() + 60
                _log(purpose, model, message, why, 0)
                break
            try:
                parts = r.json()["candidates"][0]["content"]["parts"]
                raw = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                answer = json.loads(raw)
                if not isinstance(answer, dict):
                    raise ValueError
            except (KeyError, IndexError, TypeError, ValueError):
                why = "BAD_JSON"
                _log(purpose, model, message, why, 0)
                break
            _log(purpose, model, message, raw, 1)
            with connect() as con:
                con.execute("INSERT OR REPLACE INTO ai_cache VALUES (?,?)", (fingerprint, json.dumps(answer, ensure_ascii=False)))
            return answer
    raise NoAI(why)
