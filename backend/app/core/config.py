"""
Central application configuration.

Everything that differs between environments (dev/staging/prod) or that is
secret lives here and is loaded from environment variables / a local .env
file. NOTHING secret is ever hardcoded in source. See backend/.env.example
for the full list of variables you need to set.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- General ---
    APP_NAME: str = "Masark API"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = Field(..., description="Used for signing internal tokens/cookies")

    # --- CORS ---
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # --- Mobile app (served by GET /app/config so old app versions can be told to update) ---
    APP_NAME: str = "Masark"
    APP_NAME_AR: str = "مسارك"
    APP_BUNDLE_ID: str = "com.masark.app"
    MIN_APP_VERSION_ANDROID: str = "1.0.0"   # raise when the API changes in a way old apps cannot handle
    MIN_APP_VERSION_IOS: str = "1.0.0"
    LATEST_APP_VERSION_ANDROID: str = "1.0.0"
    LATEST_APP_VERSION_IOS: str = "1.0.0"
    PLAY_STORE_URL: str = ""                 # fill in after publishing
    APP_STORE_URL: str = ""
    SUPPORT_EMAIL: str = ""                  # shown on /privacy and /delete-account (required by the stores)
    OWNER_EMAILS: str = ""                   # who approves schools on the dashboard (comma separated, verified e-mails)
    MAINTENANCE_MODE: bool = False           # true: apps show "back soon" instead of failing
    MAINTENANCE_MESSAGE: str = ""

    # Hosts the API answers to in production (comma separated; "*" disables the check).
    # Mobile apps don't need CORS at all, but Cloud Run/Render hostnames must be listed here.
    ALLOWED_HOSTS: str = "*"

    @property
    def allowed_hosts(self) -> list[str]:
        return [h.strip() for h in self.ALLOWED_HOSTS.split(",") if h.strip()] or ["*"]

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    # --- Firebase ---
    # Path to the service-account JSON (mounted as a secret file in prod,
    # local file in dev). Never commit this file.
    FIREBASE_CREDENTIALS_PATH: str = "./secrets/firebase-service-account.json"
    FIREBASE_PROJECT_ID: str = "masark-38cee"
    FIREBASE_WEB_API_KEY: str = ""  # used only for email/password REST auth calls

    # --- Groq AI ---
    # All three AI features (study plan, تراكم chat, subject Q&A) run on
    # Groq's OpenAI-compatible chat.completions endpoint. GROQ_MODEL_PRO is
    # reserved for a heavier model if one feature ever needs more headroom
    # than gpt-oss-20b gives it — both currently point at the same model.
    # If Groq deprecates a model line, list what your key currently has
    # access to with:
    #   from groq import Groq; c = Groq(api_key=...)
    #   for m in c.models.list().data: print(m.id)
    GROQ_API_KEY: str = Field(..., description="Rotate immediately if ever exposed")
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GROQ_MODEL_PRO: str = "openai/gpt-oss-120b"

    # Reading photos of marked papers, and turning speech into text (both on the same Groq key).
    # The free Groq plan reads about 100 pages a day in total and 1 page every few seconds.
    GROQ_VISION_MODEL: str = "qwen/qwen3.8-27b"
    VISION_TOKENS_PER_DAY: int = 200_000       # the free plan of that model; 0 = paid plan, no daily limit
    VISION_ASKS_PER_DAY: int = 100  # and so many questions a day (the free plan, seen on 2026-12-29)
    EXPLANATIONS_SHARE: float = 0.35           # explanations may use it until this much is spent, the rest is for photos
    SECOND_LOOK_SHARE: float = 0.6             # papers are read a second time, in close-ups, until this much is spent
    GROQ_SPEECH_MODEL: str = "whisper-large-v3"
    PAPERS_PER_DAY: int = 10                   # per student; a deleted one does not count
    PAPER_READS_PER_DAY: int = 20              # per student, deleted ones too: the AI plan is shared by everyone
    PAPER_MAX_PAGES: int = 4

    # --- Rate limiting ---
    RATE_LIMIT_STORAGE_URI: str = "memory://"  # use redis://host:6379 in production
    RATE_LIMIT_DEFAULT: str = "60/minute"
    RATE_LIMIT_AI: str = "10/minute"
    RATE_LIMIT_AUTH: str = "10/minute"

    # --- Timezone ---
    # Default for users who have not chosen a timezone/reminder time yet.
    APP_TIMEZONE: str = "Africa/Cairo"
    UPLOAD_DIR: str = "./uploads"  # community photos / PDFs (a Docker volume in production)
    # Subjects (slugs, comma separated, or "all") whose sessions teach a lesson from zero, part by part (services/lesson.py).
    # A subject is added after real lessons of it were read and found right.
    BOOKS_DIR: str = "/app/books"               # what scripts/read_books.py prepared (books.py); not there = only the contents pages are known
    BOOKS_SHARE: float = 0.55                  # pages of books are read until this much of the photo model is spent; at night until half of it
    LESSONS_FROM_ZERO: str = ""
    # Partners that may send results (services/partners.py). Empty = the connection does not exist. At least 32 characters,
    # made with `python scripts/sahahly.py key`. _OLD keeps the previous one valid while the partner changes to the new one.
    PARTNER_SAHAHLY_SECRET: str = ""
    PARTNER_SAHAHLY_SECRET_OLD: str = ""
    # What teachers can order from it on the dashboard (services/partner_orders.py): "materials", "assistants" or both, comma
    # separated. Empty = corrected papers arrive, but nothing can be ordered.
    PARTNER_SAHAHLY_SERVICES: str = ""
    ERROR_REPORTS: bool = True
    BACKUP_DIR: str = "/app/backups"           # daily copies of the uploads (jobs/backup.py); no such folder = no copies
    SCHEDULER_ENABLED: bool = True  # in-process reminder job (turn off if Cloud Scheduler drives it)

    @field_validator("SECRET_KEY", "GROQ_API_KEY")
    @classmethod
    def not_placeholder(cls, v: str) -> str:
        if not v or v.startswith("REPLACE_"):
            raise ValueError(
                "A required secret is missing or still a placeholder. "
                "Set it in backend/.env (see .env.example)."
            )
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()