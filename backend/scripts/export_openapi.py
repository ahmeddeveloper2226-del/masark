"""Write the API contract to docs/openapi.json (the Flutter app is built against it).
    python -m scripts.export_openapi
Re-run it whenever a route or model changes."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "x" * 32)
os.environ.setdefault("GROQ_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402

out = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"
out.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=1), encoding="utf-8")
print(f"wrote {out} ({len(app.openapi()['paths'])} paths)")
