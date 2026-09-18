"""The two entry points. Deterministic: same input and rules always give the same result."""

from collections import Counter

from app.engine import red_flags, scoring, thresholds
from app.engine.config import Rules, load_rules
from app.engine.types import (
    CheckupInput,
    EngineInputError,
    EngineResult,
    FiredRule,
    Stage,
    SymptomReportInput,
    Zone,
    highest,
)


def evaluate_symptom_report(ctx: SymptomReportInput, rules: Rules | None = None) -> EngineResult:
    """Mother's report: red flags → weighted score → latest clinical values → safety hold."""
    rules = rules or load_rules()
    duplicates = [c for c, n in Counter(s.code for s in ctx.symptoms).items() if n > 1]
    if duplicates:
        raise EngineInputError(f"duplicate symptoms: {duplicates}")
    if ctx.gestational_week < 0:
        raise EngineInputError("gestational_week must be >= 0")

    # Stage 1: a red flag is Red, full stop — no scoring.
    flags = red_flags.check(ctx.gestational_week, ctx.symptoms, rules)
    if flags:
        return EngineResult(Zone.RED, None, tuple(flags))

    # Stage 2.
    score, score_rule = scoring.score_symptoms(ctx.symptoms, ctx.profile, ctx.on, rules)
    fired: list[FiredRule] = [score_rule]
    zone = score_rule.zone

    # Stage 3: the latest trusted measurements can only push the zone up.
    if ctx.latest_checkup is not None:
        clinical = thresholds.evaluate(ctx.latest_checkup, ctx.checkup_before_latest, rules)
        fired += clinical
        zone = highest(zone, *(r.zone for r in clinical))

    # Safety: the mother's input alone never lowers a zone (design §7).
    if ctx.previous_zone is not None and ctx.previous_zone.rank > zone.rank:
        fired.append(
            FiredRule(
                "previous_zone_held",
                Stage.SAFETY,
                ctx.previous_zone,
                {"computed_zone": zone.value},
            )
        )
        zone = ctx.previous_zone

    return EngineResult(zone, score, tuple(fired))


def evaluate_checkup(ctx: CheckupInput, rules: Rules | None = None) -> EngineResult:
    """Doctor's checkup — the most trusted source, so its result may lower the zone."""
    rules = rules or load_rules()
    if ctx.previous_checkup and ctx.previous_checkup.performed_on > ctx.checkup.performed_on:
        raise EngineInputError("previous_checkup is later than checkup")
    fired = thresholds.evaluate(ctx.checkup, ctx.previous_checkup, rules)
    return EngineResult(highest(Zone.GREEN, *(r.zone for r in fired)), None, tuple(fired))
