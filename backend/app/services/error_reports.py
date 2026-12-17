"""Failures report themselves, so nobody has to send a screenshot first.

Comes from three places: the app and the dashboard (POST /client-errors), requests that crashed here, and every
`log.error` of the server. Equal failures are one line with a count.

  error_reports/{hash}   {source, where, kind, stack, version, platform, count, first_at, last_at}

Never about a person: no account, no address, no text anyone typed. What arrives is cut to the kind of the error and
the places in the code it passed through; anything that could be content (quotes, numbers, ids, addresses) is removed
here as well, whatever the sender did.

Read them:  docker exec masark-api python -m app.services.error_reports
"""
from __future__ import annotations

import hashlib
import queue
import re
import threading
import time

from app.services.docstore import now_utc, store

MAX_PER_MINUTE = 60
_queue: queue.Queue = queue.Queue(maxsize=200)
_running = False
_minute: list[float] = []


def clean(text, limit: int) -> str:
    t = str(text or "")
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<mail>", t)
    t = re.sub(r"(['\"`]).*?\1", "<text>", t, flags=re.S)
    t = re.sub(r"[\u0600-\u06FF][\u0600-\u06FF\s\d،؟.]*", "<text>", t)      # Arabic is always somebody's words
    t = re.sub(r"\b(?=\w*\d)(?=\w*[A-Za-z])\w{10,}\b", "<id>", t)              # tokens, uids, document ids
    t = re.sub(r"(?<![:\w.])\d{5,}", "<number>", t)                            # not the line numbers of a stack
    return t[:limit]


def save(*, source: str, where: str, kind: str, stack: str = "", version: str = "", platform: str = "") -> None:
    where, kind, stack = clean(where, 160), clean(kind, 200), clean(stack, 2500)
    top = "\n".join(re.sub(r":\d+(:\d+)?", "", x) for x in stack.splitlines()[:4])
    key = hashlib.sha1(f"{source}|{where}|{kind}|{top}".encode()).hexdigest()[:20]
    path = f"error_reports/{key}"
    first = {} if store.get(path) else {"first_at": now_utc(), "source": source, "where": where, "kind": kind}
    store.increment(path, {"count": 1}, extra={**first, "stack": stack, "version": clean(version, 20), "platform": clean(platform, 40),
                                               "last_at": now_utc()})


def note(**report) -> None:
    """From anywhere, at once: written in the background, dropped when there are too many."""
    if not _running:
        return
    now = time.monotonic()
    _minute[:] = [t for t in _minute if now - t < 60]
    if len(_minute) >= MAX_PER_MINUTE:
        return
    _minute.append(now)
    try:
        _queue.put_nowait(report)
    except queue.Full:
        pass


def _write() -> None:
    while True:
        report = _queue.get()
        try:
            save(**report)
        except Exception:  # noqa: BLE001 - a report about the report would never end
            pass


def start() -> None:
    global _running
    if not _running:
        _running = True
        threading.Thread(target=_write, daemon=True, name="error-reports").start()


def from_log(_logger, _method, event: dict) -> dict:
    """structlog: every log.error is a report. Only its name and the kind of the exception leave the log."""
    if event.get("level") == "error":
        import sys
        import traceback
        kind, _, tb = sys.exc_info()
        frames = "\n".join(f"{f.filename.split('/app/')[-1]}:{f.lineno} {f.name}" for f in traceback.extract_tb(tb)[-12:][::-1]) if tb else ""
        note(source="server", where=str(event.get("event")), kind=kind.__name__ if kind else str(event.get("kind") or "error"), stack=frames)
    return event


if __name__ == "__main__":
    from app.core.firebase import init_firebase
    init_firebase()
    rows = store.list("error_reports", order_by="last_at", descending=True, limit=50)
    for r in rows:
        print(f"\n{r['last_at']:%Y-%m-%d %H:%M}  x{int(r['count'])}  [{r['source']} {r.get('version') or ''} {r.get('platform') or ''}] {r['where']}: {r['kind']}")
        print("\n".join("    " + x for x in (r.get("stack") or "").splitlines()[:6]))
    print(f"\n{len(rows)} kinds of failures")
