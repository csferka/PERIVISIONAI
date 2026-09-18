"""Stage 3 — clinical thresholds on doctor-entered values (design §7)."""

from decimal import ROUND_HALF_UP, Decimal

from app.engine.config import WEIGHT_GAIN_METRIC, Rules
from app.engine.types import ClinicalValues, FiredRule, Stage, Zone


def weight_gain_per_week(
    current: ClinicalValues, previous: ClinicalValues | None, min_interval_days: int
) -> Decimal | None:
    if previous is None or current.weight_kg is None or previous.weight_kg is None:
        return None
    days = (current.performed_on - previous.performed_on).days
    if days <= 0:
        return None
    gain = current.weight_kg - previous.weight_kg
    per_week = gain * 7 / max(days, min_interval_days)
    return per_week.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _json_value(value: Decimal | int | str) -> float | int | str:
    return float(value) if isinstance(value, Decimal) else value


def evaluate(
    current: ClinicalValues, previous: ClinicalValues | None, rules: Rules
) -> list[FiredRule]:
    """Every measure that crossed a band, at its worst band. Missing values are skipped."""
    fired: list[FiredRule] = []
    for metric, measure in rules.clinical_thresholds.items():
        if metric == WEIGHT_GAIN_METRIC:
            value = weight_gain_per_week(current, previous, rules.weight_gain.min_interval_days)
        else:
            value = getattr(current, metric)
        if value is None:
            continue
        for zone, band in ((Zone.RED, measure.red), (Zone.YELLOW, measure.yellow)):
            if band is not None and band.matches(value):
                fired.append(
                    FiredRule(
                        metric,
                        Stage.CLINICAL,
                        zone,
                        {
                            "value": _json_value(value),
                            "threshold": band.label,
                            "unit": measure.unit,
                            "label_uz": measure.label_uz,
                        },
                    )
                )
                break
    return fired
