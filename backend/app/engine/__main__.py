"""python -m app.engine — the two demo moments, with no server or database.

The fallback from design §12: if the app breaks on stage, this still shows the engine.
"""

import json
from datetime import date
from decimal import Decimal

from app.engine import (
    CheckupInput,
    ClinicalValues,
    Profile,
    SymptomInput,
    SymptomReportInput,
    Zone,
    evaluate_checkup,
    evaluate_symptom_report,
)


def _show(title: str, result) -> None:
    print(f"\n=== {title}\nzone:  {result.zone.value.upper()}\nscore: {result.score}")
    print(json.dumps(result.rules_json(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    today = date(2026, 9, 20)

    zulfiya = SymptomReportInput(
        on=today,
        gestational_week=29,
        symptoms=(SymptomInput("qon_ketishi", Decimal(3), is_red_flag=True),),
        profile=Profile(birth_date=date(2001, 7, 20), pregnancy_number=1),
        previous_zone=Zone.GREEN,
    )
    _show("Zulfiya, week 29, taps 'Qon ketishi'", evaluate_symptom_report(zulfiya))

    nilufar = CheckupInput(
        checkup=ClinicalValues(performed_on=today, bp_systolic=142, bp_diastolic=94),
        previous_checkup=ClinicalValues(performed_on=date(2026, 9, 18), bp_systolic=134),
    )
    _show("Nilufar, week 31, checkup BP 142/94", evaluate_checkup(nilufar))

    mild = SymptomReportInput(
        on=today,
        gestational_week=31,
        symptoms=(SymptomInput("charchash", Decimal("0.5")),),
        profile=Profile(birth_date=date(1989, 2, 3), pregnancy_number=1),
        previous_zone=Zone.RED,
    )
    _show(
        "Nilufar (now Red) reports only tiredness — zone must NOT drop",
        evaluate_symptom_report(mild),
    )
