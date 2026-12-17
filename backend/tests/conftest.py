import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only")
os.environ.setdefault("GROQ_API_KEY", "test-groq-key-for-pytest-only")
os.environ.setdefault("ENVIRONMENT", "development")


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    from app.core.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

@pytest.fixture(autouse=True)
def _no_real_database(monkeypatch):
    """Tests must never reach the real Firestore, even when the service-account key is on this PC."""
    def blocked(*a, **k):
        raise RuntimeError("a test tried to use the real Firestore")
    from app.core import firebase
    from app.services import firestore_service
    monkeypatch.setattr(firebase, "get_db", blocked)
    monkeypatch.setattr(firestore_service, "get_db", blocked)
    monkeypatch.setattr(firestore_service, "get_user", lambda uid: {})  # tests with a profile override this


@pytest.fixture(autouse=True)
def _memory_store(monkeypatch, tmp_path):
    """The newer features keep their data in an in-memory store and files in a temp folder."""
    from app.services import docstore, points
    mem = docstore.MemoryStore()
    monkeypatch.setattr(docstore.store, "backend", mem)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    points._cache.clear()
    yield mem


@pytest.fixture(autouse=True)
def _one_look(monkeypatch):
    """Papers are read once, as the fakes of the AI expect; the second look has tests of its own."""
    from app.services import ai_budget
    monkeypatch.setattr(ai_budget, "room_for_a_second_look", lambda: False)


@pytest.fixture(autouse=True)
def _checked(monkeypatch):
    """What the fakes of the AI write counts as checked; the checker has tests of its own."""
    from app.services import checker
    monkeypatch.setattr(checker, "check", lambda questions, *, lesson="", **kw: (questions, lesson))


@pytest.fixture(autouse=True)
def _lessons_at_once(monkeypatch):
    """What is written in the background is there when the request comes back."""
    from app.services import lesson_library

    def now(fn, *args):
        try:
            fn(*args)
        except Exception:  # noqa: BLE001 - like the real one: logged, never raised
            pass
    monkeypatch.setattr(lesson_library, "later", now)
    monkeypatch.setattr(lesson_library, "teaches", lambda slug: True)
