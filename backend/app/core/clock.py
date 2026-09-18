"""Clinic-local time. Pregnancy weeks and "today" are counted in Asia/Tashkent, not UTC:
at 01:00 in Urganch the database's UTC date is still yesterday."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def now() -> datetime:
    return datetime.now(ZoneInfo(get_settings().timezone))


def today() -> date:
    return now().date()


def gestational_age(lmp: date, on: date) -> tuple[int, int]:
    """(completed weeks, extra days) since the last menstrual period."""
    days = (on - lmp).days
    return days // 7, days % 7
