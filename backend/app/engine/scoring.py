"""Stage 2 — weighted symptom score with profile multipliers (design §7)."""

from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from math import prod

from app.engine.config import Rules
from app.engine.types import FiredRule, Profile, Stage, SymptomInput, Zone

_CENT = Decimal("0.01")


def age_on(birth_date: date, on: date) -> int:
    return on.year - birth_date.year - ((on.month, on.day) < (birth_date.month, birth_date.day))


def multipliers_for(profile: Profile, on: date, rules: Rules) -> list[tuple[str, Decimal]]:
    """Applicable (code, factor) pairs in a stable order. Factors multiply together."""
    m = rules.multipliers
    applied = [(code, f) for code, f in m.conditions.items() if code in profile.condition_codes]
    if profile.birth_date is not None:
        age = age_on(profile.birth_date, on)
        if age < m.age.under:
            applied.append((f"age_under_{m.age.under}", m.age.factor))
        elif age > m.age.over:
            applied.append((f"age_over_{m.age.over}", m.age.factor))
    if profile.pregnancy_number == 1:
        applied.append(("first_pregnancy", m.pregnancy_number.first))
    elif profile.pregnancy_number >= 3:
        applied.append(("third_or_later_pregnancy", m.pregnancy_number.third_or_later))
    return applied


def band(score: Decimal, rules: Rules) -> Zone:
    if score >= rules.score_bands.red:
        return Zone.RED
    if score >= rules.score_bands.yellow:
        return Zone.YELLOW
    return Zone.GREEN


def score_symptoms(
    symptoms: Sequence[SymptomInput], profile: Profile, on: date, rules: Rules
) -> tuple[Decimal, FiredRule]:
    """Return the exact score and a rule recording its arithmetic for the audit trail."""
    raw = sum((s.weight for s in symptoms), Decimal(0))
    multipliers = multipliers_for(profile, on, rules)
    total = (raw * prod((f for _, f in multipliers), start=Decimal(1))).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
    return total, FiredRule(
        "symptom_score",
        Stage.SCORE,
        band(total, rules),
        {
            "score": float(total),
            "raw_score": float(raw),
            "symptoms": [s.code for s in symptoms],
            "multipliers": [{"code": c, "factor": float(f)} for c, f in multipliers],
        },
    )
