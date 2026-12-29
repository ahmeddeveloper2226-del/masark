"""Prepares the school books for the AI, on the Windows PC that holds them (no AI and no internet: Windows reads the English pages).

    python -X utf8 scripts/read_books.py E:/masark-books            everything that is not prepared yet
    python -X utf8 scripts/read_books.py E:/masark-books science.p1 only the topics that start like this, again

It writes {books}/_ready/text/{topic}.txt (English editions) and {books}/_ready/pages/{topic}/01.jpg (the others); docker-compose.yml
gives that folder to the server, read-only. After a new PDF: add its contents to app/data/books/{year}.txt, then run this again.
Needs: pip install pymupdf
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services import books  # noqa: E402

root, only = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else ""
ready = root / "_ready"
files = {p.stem.lower(): p for p in root.rglob("*.pdf")}
opened: dict = {}


def pages(edition: tuple, most: int):
    name, first, last = edition
    if name not in opened:
        opened.clear()
        opened[name] = pymupdf.open(files[name.lower()])
    d = opened[name]
    return [d[p - 1] for p in range(max(1, first), min(last, first + most - 1, len(d)) + 1)]


def shoot(page, side: int, gray: bool):
    z = side / max(page.rect.width, page.rect.height)
    return page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY if gray else pymupdf.csRGB, alpha=False)


jobs, pictures = [], 0
for t in books.catalogue().values():
    if not t["id"].startswith(only):
        continue
    if "en" in t["editions"]:
        if only or not (ready / "text" / f"{t['id']}.txt").exists():
            jobs.append(t)
    elif only or not (ready / "pages" / t["id"]).exists():
        out = ready / "pages" / t["id"]
        out.mkdir(parents=True, exist_ok=True)
        for n, page in enumerate(pages(t["editions"]["ar"], books.PAGES["pages"]), 1):
            shoot(page, 1500, True).save(out / f"{n:02}.jpg", jpg_quality=70)
            pictures += 1
print(f"{pictures} pictures of pages; {len(jobs)} lessons to read", flush=True)

(ready / "text").mkdir(parents=True, exist_ok=True)
for i in range(0, len(jobs), 12):
    with tempfile.TemporaryDirectory() as tmp:
        for t in jobs[i:i + 12]:
            for n, page in enumerate(pages(t["editions"]["en"], books.PAGES["text"]), 1):
                shoot(page, 2200, False).save(Path(tmp) / f"{t['id']}~{n:02}.png")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("read_books.ps1")), tmp],
                           capture_output=True, text=True)
        if "FAIL" in r.stdout or r.returncode:
            print(r.stdout[-400:], r.stderr[-400:])
        for t in jobs[i:i + 12]:
            read = [p.read_text(encoding="utf-8", errors="replace") for p in sorted(Path(tmp).glob(f"{t['id']}~*.txt"))]
            if read:
                (ready / "text" / f"{t['id']}.txt").write_text("\f".join(read), encoding="utf-8")
    print(f"{min(i + 12, len(jobs))}/{len(jobs)}", flush=True)
