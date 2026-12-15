from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator


class AcademicLevel(str, Enum):
    PREP = "prep"          # إعدادي
    SECONDARY = "secondary"  # ثانوي


class AcademicYear(str, Enum):
    YEAR_1 = "year_1"  # أولى
    YEAR_2 = "year_2"  # تانية
    YEAR_3 = "year_3"  # تالتة


class WeeklyAvailability(BaseModel):
    """Hours the student says they can study, per day of week (0=Mon..6=Sun),
    plus which days are completely off. Feeds the Groq study-plan prompt."""
    weekday_hours: float = Field(3, ge=0, le=16)
    weekend_hours: float = Field(5, ge=0, le=16)
    off_days: list[int] = Field(default_factory=list, description="0=Mon .. 6=Sun (same as every weekday in the API)")

    @field_validator("off_days")
    @classmethod
    def _off_days(cls, v: list[int]) -> list[int]:
        days = sorted({int(d) for d in v})
        if any(d < 0 or d > 6 for d in days):
            raise ValueError("off_days must be 0 (Mon) .. 6 (Sun)")
        return days


class OnboardingRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=80)
    age: int = Field(..., ge=8, le=25)
    phone_number: str = Field(..., min_length=8, max_length=20)
    academic_level: AcademicLevel
    academic_year: AcademicYear
    availability: WeeklyAvailability = WeeklyAvailability()

    @field_validator("phone_number")
    @classmethod
    def egyptian_phone(cls, v: str) -> str:
        digits = "".join(ch for ch in v if ch.isdigit() or ch == "+")
        if len(digits) < 8:
            raise ValueError("Phone number looks too short")
        return digits


class UserProfile(BaseModel):
    uid: str
    full_name: str
    email: EmailStr | None = None
    photo_url: str | None = None
    age: int
    phone_number: str
    academic_level: AcademicLevel
    academic_year: AcademicYear
    availability: WeeklyAvailability
    theme: str = "light"        # "light" | "dark"
    language: str = "ar"        # "ar" | "en"
    explain_lang: str = "ar"    # how school work is explained: "ar" | "ar_pure" | "en" (services/explain_style.py)
    fcm_tokens: list[str] = Field(default_factory=list)
    reminder_time: str = "18:00"          # local "HH:MM" the student wants the daily reminder
    timezone: str = "Africa/Cairo"        # IANA name
    notifications_enabled: bool = True
    plan_morning_time: str | None = None  # optional "HH:MM": morning heads-up of today's AI plan (off when null)
    onboarding_completed: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserProfileUpdate(BaseModel):
    """Every field optional — students can edit their profile later."""
    full_name: str | None = Field(None, min_length=2, max_length=80)
    age: int | None = Field(None, ge=8, le=25)
    phone_number: str | None = None
    academic_level: AcademicLevel | None = None
    academic_year: AcademicYear | None = None
    availability: WeeklyAvailability | None = None
    theme: str | None = Field(None, pattern="^(light|dark)$")
    language: str | None = Field(None, pattern="^(ar|en)$")
    explain_lang: str | None = Field(None, pattern="^(ar|ar_pure|en)$")
    reminder_time: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str | None = None
    notifications_enabled: bool | None = None
    plan_morning_time: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")  # null clears it

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v):
        if v is None:
            return v
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(v)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("unknown timezone") from exc
        return v