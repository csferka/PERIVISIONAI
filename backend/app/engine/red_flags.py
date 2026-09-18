"""Stage 1 — red flags. Any hit is instant Red and skips scoring (design §7)."""

from collections.abc import Iterable

from app.engine.config import Rules
from app.engine.types import FiredRule, Stage, SymptomInput, Zone


def check(week: int, symptoms: Iterable[SymptomInput], rules: Rules) -> list[FiredRule]:
    symptoms = list(symptoms)
    fired = [
        FiredRule(f"red_flag_{s.code}", Stage.RED_FLAG, Zone.RED, {"symptom": s.code, "week": week})
        for s in symptoms
        if s.red_flag_applies(week)
    ]
    reported = {s.code for s in symptoms}
    fired += [
        FiredRule(
            f"red_flag_{combo.code}",
            Stage.RED_FLAG,
            Zone.RED,
            {"symptoms": list(combo.all_of), "label_uz": combo.label_uz},
        )
        for combo in rules.red_flag_combinations
        if set(combo.all_of) <= reported
    ]
    return fired
