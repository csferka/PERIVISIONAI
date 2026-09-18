from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.engine import CheckupInput, ClinicalValues, Zone, evaluate_checkup
from app.engine.thresholds import weight_gain_per_week

DAY = date(2026, 9, 20)
G, Y, R = Zone.GREEN, Zone.YELLOW, Zone.RED


def _checkup(**values) -> Zone:
    return evaluate_checkup(CheckupInput(ClinicalValues(performed_on=DAY, **values))).zone


# Boundaries straight from the design §7 stage-3 table.
@pytest.mark.parametrize(
    ("metric", "value", "zone"),
    [
        ("bp_systolic", 129, G), ("bp_systolic", 130, Y), ("bp_systolic", 139, Y),
        ("bp_systolic", 140, R),
        ("bp_diastolic", 84, G), ("bp_diastolic", 85, Y), ("bp_diastolic", 89, Y),
        ("bp_diastolic", 90, R),
        ("hemoglobin", 110, G), ("hemoglobin", 109, Y), ("hemoglobin", 90, Y),
        ("hemoglobin", 89, R),
        ("urine_protein", "negative", G), ("urine_protein", "trace", Y),
        ("urine_protein", "1+", R), ("urine_protein", "2+", R), ("urine_protein", "3+", R),
        ("blood_glucose", Decimal("5.0"), G), ("blood_glucose", Decimal("5.1"), Y),
        ("blood_glucose", Decimal("6.9"), Y), ("blood_glucose", Decimal("7.0"), R),
        ("fetal_heart_rate", 109, R), ("fetal_heart_rate", 110, Y), ("fetal_heart_rate", 119, Y),
        ("fetal_heart_rate", 120, G), ("fetal_heart_rate", 160, G), ("fetal_heart_rate", 161, Y),
        ("fetal_heart_rate", 179, Y), ("fetal_heart_rate", 180, R),
    ],
)  # fmt: skip
def test_clinical_threshold_boundaries(metric: str, value, zone: Zone) -> None:
    assert _checkup(**{metric: value}) is zone


def test_missing_measurements_are_skipped_not_treated_as_normal_or_abnormal() -> None:
    result = evaluate_checkup(CheckupInput(ClinicalValues(performed_on=DAY)))
    assert result.zone is G and result.rules == ()


def test_each_crossed_measure_is_recorded_at_its_worst_band() -> None:
    result = evaluate_checkup(
        CheckupInput(ClinicalValues(performed_on=DAY, bp_systolic=150, hemoglobin=100))
    )

    assert result.zone is R
    assert [(r.code, r.zone, r.detail["threshold"]) for r in result.rules] == [
        ("bp_systolic", R, "≥ 140"),
        ("hemoglobin", Y, "90–109"),
    ]


def test_pulse_has_no_threshold() -> None:
    assert _checkup(pulse=140) is G


# --------------------------------------------------------------------------- weight gain


def _weights(prev_kg: str, cur_kg: str, days: int) -> CheckupInput:
    return CheckupInput(
        checkup=ClinicalValues(performed_on=DAY, weight_kg=Decimal(cur_kg)),
        previous_checkup=ClinicalValues(
            performed_on=DAY - timedelta(days=days), weight_kg=Decimal(prev_kg)
        ),
    )


@pytest.mark.parametrize(
    ("prev", "cur", "days", "zone"),
    [
        ("60", "62", 7, G),  # exactly 2 kg/week is not "> 2"
        ("60", "62.1", 7, Y),
        ("60", "63.1", 7, R),
        ("60", "64", 28, G),  # 1 kg/week over a month
        ("60", "69", 28, Y),  # 2.25 kg/week
        ("60", "60.5", 1, G),  # a day apart: measured as 0.5 kg over a week, not 3.5
        ("60", "55", 14, G),  # weight loss is not flagged by this rule
    ],
)
def test_weight_gain_per_week(prev: str, cur: str, days: int, zone: Zone) -> None:
    assert evaluate_checkup(_weights(prev, cur, days)).zone is zone


def test_weight_gain_needs_both_weights() -> None:
    cur = ClinicalValues(performed_on=DAY, weight_kg=Decimal("70"))
    assert weight_gain_per_week(cur, None, 7) is None
    assert weight_gain_per_week(cur, ClinicalValues(performed_on=DAY - timedelta(7)), 7) is None


def test_checkup_can_lower_the_zone() -> None:
    """Unlike a symptom report, a normal checkup yields Green regardless of history."""
    normal = ClinicalValues(performed_on=DAY, bp_systolic=118, bp_diastolic=76, hemoglobin=120)
    assert evaluate_checkup(CheckupInput(normal)).zone is G
