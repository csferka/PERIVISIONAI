import json
import subprocess
import sys
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.engine import (
    CheckupInput,
    ClinicalValues,
    EngineInputError,
    Stage,
    Zone,
    evaluate_checkup,
    evaluate_symptom_report,
)
from tests.engine.helpers import TODAY, report, sym

G, Y, R = Zone.GREEN, Zone.YELLOW, Zone.RED


# --------------------------------------------------------------------------- safety hold


@pytest.mark.parametrize(
    ("previous", "codes", "expected"),
    [
        (R, ("charchash",), R),
        (R, (), R),
        (R, ("oyoq_shishi", "bosh_ogrigi"), R),  # computed Yellow still held at Red
        (Y, ("charchash",), Y),
        (G, ("oyoq_shishi", "bosh_ogrigi"), Y),  # going up is always allowed
        (None, ("charchash",), G),
    ],
)
def test_symptom_report_never_lowers_the_zone(
    previous: Zone | None, codes: tuple[str, ...], expected: Zone
) -> None:
    result = evaluate_symptom_report(report(*codes, previous=previous))

    assert result.zone is expected
    held = [r for r in result.rules if r.stage is Stage.SAFETY]
    if previous is not None and previous.rank > result.rules[0].zone.rank:
        assert held and held[0].code == "previous_zone_held"
        assert held[0].detail["computed_zone"] == result.rules[0].zone.value
    else:
        assert not held


# --------------------------------------------------------------------------- stage 3 in reports


def test_latest_checkup_raises_a_report_upward() -> None:
    latest = ClinicalValues(performed_on=TODAY - timedelta(days=3), bp_systolic=134)
    result = evaluate_symptom_report(report("charchash", latest=latest))

    assert result.zone is Y
    assert [r.code for r in result.rules] == ["symptom_score", "bp_systolic"]


def test_latest_checkup_never_lowers_a_report() -> None:
    latest = ClinicalValues(performed_on=TODAY, bp_systolic=110, hemoglobin=125)
    result = evaluate_symptom_report(report("oyoq_shishi", "nafas_qisishi", latest=latest))

    assert result.zone is Y  # score 6 stays Yellow despite normal measurements


def test_weight_gain_uses_the_two_latest_checkups() -> None:
    before = ClinicalValues(performed_on=TODAY - timedelta(days=14), weight_kg=Decimal("60"))
    latest = ClinicalValues(performed_on=TODAY - timedelta(days=7), weight_kg=Decimal("63.5"))
    result = evaluate_symptom_report(report(latest=latest, before_latest=before))

    assert result.zone is R
    assert result.rules[-1].code == "weight_gain_per_week"


# --------------------------------------------------------------------------- input and output


def test_duplicate_symptoms_are_rejected() -> None:
    ctx = replace(report("charchash"), symptoms=(sym("charchash"), sym("charchash")))
    with pytest.raises(EngineInputError, match="duplicate"):
        evaluate_symptom_report(ctx)


def test_checkup_order_is_validated() -> None:
    later = ClinicalValues(performed_on=TODAY + timedelta(days=1))
    with pytest.raises(EngineInputError):
        evaluate_checkup(CheckupInput(ClinicalValues(performed_on=TODAY), later))


def test_results_are_deterministic_and_json_ready() -> None:
    ctx = report("oyoq_shishi", "bosh_ogrigi", latest=ClinicalValues(TODAY, hemoglobin=95))
    first, second = evaluate_symptom_report(ctx), evaluate_symptom_report(ctx)

    assert first == second
    stored = json.loads(json.dumps(first.rules_json()))  # what goes into zone_event jsonb
    assert [r["code"] for r in stored] == ["symptom_score", "hemoglobin"]
    assert all({"code", "stage", "zone"} <= set(r) for r in stored)


def test_every_elevated_result_names_a_rule_of_that_zone() -> None:
    """Nothing is a black box: a Yellow/Red zone always has a rule at that level."""
    cases = [
        report("qon_ketishi"),
        report("oyoq_shishi", "bosh_ogrigi"),
        report(latest=ClinicalValues(TODAY, urine_protein="2+")),
        report("charchash", previous=R),
    ]
    for ctx in cases:
        result = evaluate_symptom_report(ctx)
        assert result.zone is not G
        assert any(r.zone is result.zone for r in result.rules)


# --------------------------------------------------------------------------- demo script


def test_demo_zulfiya_bleeding_goes_red() -> None:
    zulfiya = report(
        "qon_ketishi", week=29, previous=G, on=date(2026, 9, 20)
    )  # design §14 demo step 2
    result = evaluate_symptom_report(zulfiya)
    assert result.zone is R and result.red_flag


def test_demo_nilufar_142_over_94_goes_red_with_named_rule() -> None:
    checkup = ClinicalValues(performed_on=TODAY, bp_systolic=142, bp_diastolic=94)
    result = evaluate_checkup(CheckupInput(checkup))  # design §14 demo step 6

    assert result.zone is R
    assert result.rules[0].as_json()["code"] == "bp_systolic"
    assert result.rules[0].detail["threshold"] == "≥ 140"


# --------------------------------------------------------------------------- purity


def test_engine_imports_neither_fastapi_nor_sqlalchemy() -> None:
    code = (
        "import sys, app.engine; "
        "bad = [m for m in ('fastapi', 'sqlalchemy', 'starlette') if m in sys.modules]; "
        "print(','.join(bad))"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == ""


def test_demo_cli_runs() -> None:
    out = subprocess.run(
        [sys.executable, "-m", "app.engine"], capture_output=True, text=True, check=True
    )
    assert out.stdout.count("zone:  RED") == 3
