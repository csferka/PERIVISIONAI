"""The hand-written seed history must be exactly what the engine would have produced.

Replays every seeded timeline through the engine in order, with the same safety state the
API will use (previous zone, latest two checkups), and compares zone and score.
"""

from dataclasses import fields
from datetime import date, timedelta

import pytest

from app.engine import (
    CheckupInput,
    ClinicalValues,
    Profile,
    SymptomReportInput,
    Zone,
    evaluate_checkup,
    evaluate_symptom_report,
)
from app.seed.demo import PATIENTS, DemoPatient, Initial, Report, Visit, _score
from tests.engine.helpers import sym

DEMO_DAY = date(2026, 9, 20)
_FIELDS = {f.name for f in fields(ClinicalValues)} - {"performed_on"}


def _clinical(on: date, values: dict) -> ClinicalValues:
    # The seed stores extra checkup fields (fundal height, notes, ...) the engine ignores.
    return ClinicalValues(performed_on=on, **{k: v for k, v in values.items() if k in _FIELDS})


@pytest.mark.parametrize("patient", PATIENTS, ids=lambda p: p.key)
def test_engine_reproduces_seeded_history(patient: DemoPatient) -> None:
    lmp = DEMO_DAY - timedelta(weeks=patient.week, days=patient.day)
    profile = Profile(
        birth_date=patient.birth_date,
        pregnancy_number=patient.pregnancy_number,
        condition_codes=frozenset(code for _, code, _ in patient.conditions),
    )
    zone: Zone | None = None
    checkups: list[ClinicalValues] = []

    for entry in patient.timeline:
        on = lmp + timedelta(weeks=entry.week, days=entry.day)
        if isinstance(entry, Initial):
            zone = Zone.GREEN
            continue
        if isinstance(entry, Report):
            result = evaluate_symptom_report(
                SymptomReportInput(
                    on=on,
                    gestational_week=entry.week,
                    symptoms=tuple(sym(c) for c in entry.symptoms),
                    profile=profile,
                    previous_zone=zone,
                    latest_checkup=checkups[-1] if checkups else None,
                    checkup_before_latest=checkups[-2] if len(checkups) > 1 else None,
                )
            )
            assert result.score == _score(entry.symptoms, patient.multipliers), (entry, result)
        else:
            assert isinstance(entry, Visit)
            values = _clinical(on, entry.values)
            result = evaluate_checkup(CheckupInput(values, checkups[-1] if checkups else None))
            assert result.rules_json() == list(entry.rules)  # identical, not just same codes
            checkups.append(values)

        assert result.zone is entry.zone, (patient.key, entry, result)
        zone = result.zone
