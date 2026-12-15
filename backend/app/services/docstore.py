"""
A tiny document API over Firestore for the newer features (points, reviews, weak spots,
catch-up, community). Paths are plain strings ("users/u1/weak_spots/abc").

Everything goes through the module-level `store`, so tests swap in `MemoryStore` (same methods,
plain dicts) and the features run end to end without Firestore. Queries stay index-free:
at most one equality filter and/or one order_by, so no composite index has to be created.
"""
from __future__ import annotations

import copy
import itertools
import secrets
from datetime import datetime, timezone
from typing import Any, Protocol


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return secrets.token_hex(10)


class Store(Protocol):
    def get(self, path: str) -> dict | None: ...
    def set(self, path: str, data: dict, merge: bool = False) -> None: ...
    def create(self, path: str, data: dict) -> bool: ...
    def delete(self, path: str) -> None: ...
    def increment(self, path: str, fields: dict[str, float], extra: dict | None = None) -> None: ...
    def list(self, collection: str, where: tuple[str, Any] | None = None, order_by: str | None = None,
             descending: bool = False, limit: int | None = None) -> list[dict]: ...


class FirestoreStore:
    def _db(self):
        from app.core.firebase import get_db
        return get_db()

    def _doc(self, path: str):
        return self._db().document(path)

    def get(self, path: str) -> dict | None:
        snap = self._doc(path).get()
        if not snap.exists:
            return None
        return {**(snap.to_dict() or {}), "id": snap.id}

    def set(self, path: str, data: dict, merge: bool = False) -> None:
        self._doc(path).set(data, merge=merge)

    def create(self, path: str, data: dict) -> bool:
        try:
            self._doc(path).create(data)
            return True
        except Exception:  # noqa: BLE001 - AlreadyExists
            return False

    def delete(self, path: str) -> None:
        self._doc(path).delete()

    def increment(self, path: str, fields: dict[str, float], extra: dict | None = None) -> None:
        from google.cloud import firestore
        data: dict = {}
        for k, v in fields.items():  # dotted keys = nested map fields
            cur = data
            parts = k.split(".")
            for p in parts[:-1]:
                cur = cur.setdefault(p, {})
            cur[parts[-1]] = firestore.Increment(v)
        if extra:
            data.update(extra)
        self._doc(path).set(data, merge=True)

    def list(self, collection: str, where=None, order_by=None, descending=False, limit=None) -> list[dict]:
        from google.cloud import firestore
        from google.cloud.firestore_v1.base_query import FieldFilter
        q = self._db().collection(collection)
        if where:
            q = q.where(filter=FieldFilter(where[0], "==", where[1]))
        if order_by:
            q = q.order_by(order_by, direction=firestore.Query.DESCENDING if descending else firestore.Query.ASCENDING)
        if limit:
            q = q.limit(limit)
        return [{**(d.to_dict() or {}), "id": d.id} for d in q.stream()]


class MemoryStore:
    """In-memory twin used by the tests (and handy for local experiments)."""

    def __init__(self):
        self.docs: dict[str, dict] = {}
        self._seq = itertools.count()
        self._order: dict[str, int] = {}

    @staticmethod
    def _coll(path: str) -> str:
        return path.rsplit("/", 1)[0]

    def get(self, path):
        d = self.docs.get(path)
        return {**copy.deepcopy(d), "id": path.rsplit("/", 1)[1]} if d is not None else None

    def set(self, path, data, merge=False):
        data = copy.deepcopy(data)
        if merge and path in self.docs:
            _deep_merge(self.docs[path], data)
        else:
            self.docs[path] = data
            self._order.setdefault(path, next(self._seq))

    def create(self, path, data):
        if path in self.docs:
            return False
        self.set(path, data)
        return True

    def delete(self, path):
        self.docs.pop(path, None)

    def increment(self, path, fields, extra=None):
        doc = self.docs.setdefault(path, {})
        self._order.setdefault(path, next(self._seq))
        for k, v in fields.items():
            cur = doc
            parts = k.split(".")
            for p in parts[:-1]:
                cur = cur.setdefault(p, {})
            cur[parts[-1]] = (cur.get(parts[-1]) or 0) + v
        if extra:
            _deep_merge(doc, copy.deepcopy(extra))

    def list(self, collection, where=None, order_by=None, descending=False, limit=None):
        out = []
        for path in sorted(self.docs, key=lambda p: self._order.get(p, 0)):
            if self._coll(path) != collection:
                continue
            d = self.get(path)
            if where and d.get(where[0]) != where[1]:
                continue
            out.append(d)
        if order_by:
            out.sort(key=lambda d: (d.get(order_by) is None, d.get(order_by)), reverse=descending)
        return out[:limit] if limit else out


def _deep_merge(dst: dict, src: dict) -> None:
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            _deep_merge(dst[k], v)
        else:
            dst[k] = v


class StoreProxy:
    """The one `store` every module imports. Tests swap `backend`, so a module can never hold on to
    the real database by accident."""

    def __init__(self, backend: Store):
        self.backend = backend

    def __getattr__(self, name: str):
        return getattr(self.backend, name)


store: Store = StoreProxy(FirestoreStore())  # type: ignore[assignment]
