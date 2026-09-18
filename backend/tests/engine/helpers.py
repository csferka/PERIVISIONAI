from datetime import date
from decimal import Decimal

from app.engine import ClinicalValues, Profile, SymptomInput, SymptomReportInput, Zone
from app.seed.symptoms import SYMPTOMS

TODAY = date(2026, 9, 20)
_CATALOGUE = {s["code"]: s for s in SYMPTOMS}

# Neutral profile: age 27, second pregnancy, no conditions -> no multipliers.
NEUTRAL = Profile(birth_date=date(1999, 4, 12), pregnancy_number=2)


def sym(code: str) -> SymptomInput:
    """A symptom exactly as the seeded catalogue defines it."""
    row = _CATALOGUE[code]
    return SymptomInput(
        code=code,
        weight=row["weight"],
        is_red_flag=row["is_red_flag"],
        min_week=row["min_week"],
        max_week=row["max_week"],
    )


def report(
    *codes: str,
    week: int = 28,
    profile: Profile = NEUTRAL,
    previous: Zone | None = Zone.GREEN,
    latest: ClinicalValues | None = None,
    before_latest: ClinicalValues | None = None,
    on: date = TODAY,
) -> SymptomReportInput:
    return SymptomReportInput(
        on=on,
        gestational_week=week,
        symptoms=tuple(sym(c) for c in codes),
        profile=profile,
        previous_zone=previous,
        latest_checkup=latest,
        checkup_before_latest=before_latest,
    )


def weighted(code: str, weight: str) -> SymptomInput:
    return SymptomInput(code=code, weight=Decimal(weight))
