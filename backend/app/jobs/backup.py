"""A copy of every uploaded photo and file, once a day, on the other disk of this computer.

The uploads live in a Docker volume (disk C:); the copies go to BACKUP_DIR, which docker-compose.yml puts on E:.
The last KEEP copies stay. So a file a student deleted is gone from the copies too after KEEP days (the privacy page
says so).

Bring one back:  docker cp backups/uploads-<day>.tar.gz masark-api:/tmp/u.tgz
                 docker exec masark-api tar -xzf /tmp/u.tgz -C /app/uploads
"""
from __future__ import annotations

import os
import tarfile
from datetime import datetime, timedelta
from pathlib import Path

import structlog

from app.core.config import get_settings

log = structlog.get_logger(__name__)
KEEP = 14


def copies() -> list[Path]:
    folder = Path(get_settings().BACKUP_DIR)
    return sorted(folder.glob("uploads-*.tar.gz")) if folder.is_dir() else []


def run(now: datetime | None = None, every: timedelta = timedelta(hours=20)) -> Path | None:
    """Skips quietly when there is a fresh copy, or no backup folder (tests, another machine)."""
    cfg, now = get_settings(), now or datetime.now()
    folder, source = Path(cfg.BACKUP_DIR), Path(cfg.UPLOAD_DIR)
    if not folder.is_dir() or not source.is_dir():
        return None
    done = copies()
    if done and now - datetime.fromtimestamp(done[-1].stat().st_mtime) < every:
        return None
    target = folder / f"uploads-{now:%Y-%m-%d}.tar.gz"
    part = target.with_suffix(".part")
    try:
        with tarfile.open(part, "w:gz", compresslevel=1) as tar:     # photos do not get smaller
            tar.add(source, arcname=".")
        with tarfile.open(part) as tar:                               # a copy that cannot be read is no copy
            files = sum(1 for m in tar if m.isfile())
        os.replace(part, target)
    except (OSError, tarfile.TarError):
        log.error("backup.failed", exc_info=True)
        part.unlink(missing_ok=True)
        return None
    for old in copies()[:-KEEP]:
        old.unlink(missing_ok=True)
    log.info("backup.done", files=files, bytes=target.stat().st_size)
    return target
