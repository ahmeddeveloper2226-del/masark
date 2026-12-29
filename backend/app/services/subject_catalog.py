"""
The built-in subjects of the Egyptian curriculum: single source of truth for the apps
(names in both languages, colour, icon key, and the optional interactive tool).
Ported from the website's subject-meta.js. Students may also add CUSTOM subjects.
`tool` marks the subjects that get an extra tab in the app (3D skeleton / world map / calculator).
"""
from __future__ import annotations

import hashlib
import re
import secrets

CATALOG: list[dict] = [
    {"slug": "arabic",     "ar": "لغة عربية",       "en": "Arabic",                 "color": "#14B8A2", "icon": "arabic",     "tool": None},
    {"slug": "english",    "ar": "لغة إنجليزية",    "en": "English",                "color": "#6366F1", "icon": "english",    "tool": None},
    {"slug": "french",     "ar": "لغة فرنسية",      "en": "French",                 "color": "#EC4899", "icon": "french",     "tool": None},
    {"slug": "math",       "ar": "رياضيات",         "en": "Math",                   "color": "#F59E0B", "icon": "math",       "tool": "calculator"},
    {"slug": "physics",    "ar": "فيزياء",          "en": "Physics",                "color": "#0EA5E9", "icon": "physics",    "tool": None},
    {"slug": "chemistry",  "ar": "كيمياء",          "en": "Chemistry",              "color": "#A855F7", "icon": "chemistry",  "tool": None},
    {"slug": "biology",    "ar": "أحياء",           "en": "Biology",                "color": "#2DD4BF", "icon": "biology",    "tool": "skeleton"},
    {"slug": "geology",    "ar": "جيولوجيا",        "en": "Geology",                "color": "#F97316", "icon": "geology",    "tool": None},
    {"slug": "history",    "ar": "تاريخ",           "en": "History",                "color": "#65A30D", "icon": "history",    "tool": None},
    {"slug": "geography",  "ar": "جغرافيا",         "en": "Geography",              "color": "#3B82F6", "icon": "geography",  "tool": "geomap"},
    {"slug": "philosophy", "ar": "فلسفة ومنطق",     "en": "Philosophy & Logic",     "color": "#D946EF", "icon": "philosophy", "tool": None},
    {"slug": "psychology", "ar": "علم نفس واجتماع", "en": "Psychology & Sociology", "color": "#8B5CF6", "icon": "psychology", "tool": None},
    {"slug": "economics",  "ar": "اقتصاد وإحصاء",   "en": "Economics & Statistics", "color": "#0D9488", "icon": "economics",  "tool": None},
    {"slug": "science",    "ar": "علوم",            "en": "Science",                "color": "#22C55E", "icon": "chemistry",  "tool": None},
    {"slug": "integrated_science", "ar": "علوم متكاملة", "en": "Integrated Science", "color": "#0EA5E9", "icon": "physics",  "tool": None},
    {"slug": "social_studies", "ar": "دراسات اجتماعية", "en": "Social Studies",       "color": "#CA8A04", "icon": "geography",  "tool": "geomap"},
    {"slug": "statistics", "ar": "إحصاء",           "en": "Statistics",             "color": "#7C3AED", "icon": "economics",  "tool": "calculator"},
    {"slug": "english_plus", "ar": "إنجليزي مستوى رفيع", "en": "Advanced English",     "color": "#4F46E5", "icon": "english",    "tool": None},
    {"slug": "religion",   "ar": "تربية دينية",     "en": "Religion",               "color": "#06B6D4", "icon": "religion",   "tool": None},
]
_BY_SLUG = {c["slug"]: c for c in CATALOG}
FALLBACK_COLORS = ["#14B8A2", "#6366F1", "#F59E0B", "#0EA5E9", "#A855F7", "#F97316"]


def get(slug: str | None) -> dict | None:
    return _BY_SLUG.get(slug or "")


def color_for(slug: str) -> str:
    """Catalog colour, or a stable colour derived from the slug (same slug -> same colour)."""
    entry = get(slug)
    if entry:
        return entry["color"]
    h = int(hashlib.sha256(slug.encode()).hexdigest()[:8], 16)
    return FALLBACK_COLORS[h % len(FALLBACK_COLORS)]


def unique_custom_slug(name: str, taken: set[str]) -> str:
    """A slug for a custom subject. Latin names become 'my-subject'; Arabic names (no ASCII letters)
    become 'custom-<random>'. Never collides with the catalog or the student's existing subjects."""
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30]
    if not base or base in _BY_SLUG:
        base = "custom-" + secrets.token_hex(3)
    slug, n = base, 2
    while slug in taken or (slug in _BY_SLUG and slug != base):
        slug, n = f"{base}-{n}", n + 1
    return slug
