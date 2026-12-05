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
def _memory_store(monkeypatch, tmp_path):
    """New features keep their data in an in-memory store and files in a temp folder."""
    from app.services import docstore, points
    mem = docstore.MemoryStore()
    for mod in ("points", "reviews", "weak_spots", "catch_up", "community", "file_store", "moderation"):
        m = __import__(f"app.services.{mod}", fromlist=["store"])
        if hasattr(m, "store"):
            monkeypatch.setattr(m, "store", mem)
    monkeypatch.setattr(docstore, "store", mem)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    points._cache.clear()
    yield mem
