"""
Files students attach to community posts (photos of their notes, PDFs).

Stored on the server's disk (UPLOAD_DIR, a Docker volume) under random, unguessable ids; the
metadata lives in `uploads/{id}`. Only real JPEG / PNG / WebP images and PDFs are accepted: the
type is checked from the file's first bytes, never trusted from the name or the client.
To move to cloud storage later, only this module changes.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import MasarkError
from app.services.docstore import now_utc, store

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PDF_BYTES = 20 * 1024 * 1024
DAILY_UPLOADS = 60

_SIGNATURES = [
    (b"\xff\xd8\xff", "image", "image/jpeg", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "image", "image/png", "png"),
    (b"%PDF-", "pdf", "application/pdf", "pdf"),
]


def _dir() -> Path:
    d = Path(get_settings().UPLOAD_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d


def sniff(data: bytes) -> tuple[str, str, str] | None:
    """-> (kind, mime, extension) for an accepted file, else None."""
    for sig, kind, mime, ext in _SIGNATURES:
        if data.startswith(sig):
            return kind, mime, ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image", "image/webp", "webp"
    return None


def _clean_name(name: str, ext: str) -> str:
    base = os.path.basename(name or "").strip().replace("\x00", "")[:80] or f"file.{ext}"
    return base


def save(uid: str, data: bytes, filename: str, today_iso: str) -> dict:
    found = sniff(data[:16])
    if not found:
        raise MasarkError("Only photos (JPG, PNG, WebP) and PDF files can be uploaded.", status_code=415)
    kind, mime, ext = found
    limit = MAX_IMAGE_BYTES if kind == "image" else MAX_PDF_BYTES
    if len(data) > limit:
        raise MasarkError(f"This file is too big (max {limit // (1024 * 1024)} MB).", status_code=413)
    counter = store.get(f"users/{uid}/upload_days/{today_iso}") or {}
    if int(counter.get("n") or 0) >= DAILY_UPLOADS:
        raise MasarkError("You've uploaded a lot today. Try again tomorrow.", status_code=429)
    fid = secrets.token_hex(16)
    (_dir() / f"{fid}.{ext}").write_bytes(data)
    meta = {"owner": uid, "kind": kind, "mime": mime, "ext": ext, "size": len(data),
            "name": _clean_name(filename, ext), "post_id": None, "created_at": now_utc()}
    store.set(f"uploads/{fid}", meta)
    store.increment(f"users/{uid}/upload_days/{today_iso}", {"n": 1})
    return {"id": fid, **public(fid, meta)}


def public(fid: str, meta: dict) -> dict:
    return {"id": fid, "type": meta.get("kind"), "name": meta.get("name"), "size": meta.get("size"),
            "url": f"{get_settings().API_V1_PREFIX}/community/files/{fid}"}


def meta(fid: str) -> dict | None:
    if not fid or not all(c in "0123456789abcdef" for c in fid) or len(fid) != 32:
        return None
    return store.get(f"uploads/{fid}")


def path_of(fid: str, m: dict) -> Path:
    return _dir() / f"{fid}.{m.get('ext')}"


def attach(fid: str, post_id: str) -> None:
    store.set(f"uploads/{fid}", {"post_id": post_id}, merge=True)


def remove(fid: str) -> None:
    m = meta(fid)
    if m:
        try:
            path_of(fid, m).unlink(missing_ok=True)
        except OSError:
            pass
        store.delete(f"uploads/{fid}")
