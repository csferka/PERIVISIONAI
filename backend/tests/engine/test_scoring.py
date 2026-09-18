from datetime import date
from decimal import Decimal

import pytest

from app.engine import Profile, SymptomReportInput, Zone, evaluate_symptom_report, load_rules
from app.engine.scoring import age_on, band, multipliers_for
from tests.engine.helpers import NEUTRAL, TODAY, report, weighted

RULES = load_rules()


def _profile(age: int | None = 27, number: int = 2, *conditions: str) -> Profile:
    birth = None if age is None else date(TODAY.year - age, 1, 1)
    return Profile(birth_date=birth, pregnancy_number=number, condition_codes=frozenset(conditions))


# --------------------------------------------------------------------------- weights


@pytest.mark.parametrize(
    ("codes", "score"),
    [
        ((), "0"),
        (("oyoq_shishi",), "3"),
        (("oyoq_shishi", "nafas_qisishi"), "6"),
        (("bosh_aylanishi", "yurak_urishi"), "4"),
        (("bel_ogrigi", "tez_siyish", "uyqu_buzilishi"), "3"),
        (("kongil_aynishi", "jigildon", "qabziyat", "ishtaha", "terlash", "kokrak_ogrigi",
          "charchash"), "3.5"),
    ],
)  # fmt: skip
def test_symptom_weights_follow_design_table(codes: tuple[str, ...], score: str) -> None:
    assert evaluate_symptom_report(report(*codes)).score == Decimal(score)


# --------------------------------------------------------------------------- multipliers


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        (_profile(27, 2), []),
        (_profile(27, 1), [("first_pregnancy", "1.1")]),
        (_profile(27, 3), [("third_or_later_pregnancy", "1.2")]),
        (_profile(27, 5), [("third_or_later_pregnancy", "1.2")]),
        (_profile(17, 2), [("age_under_18", "1.2")]),
        (_profile(18, 2), []),
        (_profile(35, 2), []),
        (_profile(36, 2), [("age_over_35", "1.2")]),
        (_profile(None, 2), []),
        (_profile(27, 2, "chronic_hypertension"), [("chronic_hypertension", "1.5")]),
        (_profile(27, 2, "diabetes"), [("diabetes", "1.4")]),
        (_profile(27, 2, "previous_preeclampsia"), [("previous_preeclampsia", "1.6")]),
        (_profile(27, 2, "anemia"), []),  # conditions without a multiplier are ignored
    ],
)
def test_each_profile_multiplier(profile: Profile, expected: list[tuple[str, str]]) -> None:
    got = multipliers_for(profile, TODAY, RULES)
    assert got == [(code, Decimal(f)) for code, f in expected]


def test_multipliers_compound() -> None:
    # 5 x 1.5 (hypertension) x 1.2 (age 37) x 1.1 (first) = 9.90 -> Red, though 5 alone is Yellow
    profile = _profile(37, 1, "chronic_hypertension")
    result = evaluate_symptom_report(report("oyoq_shishi", "bosh_ogrigi", profile=profile))

    assert result.score == Decimal("9.90")
    assert result.zone is Zone.RED
    assert result.rules[0].detail["raw_score"] == 5.0


def test_age_is_counted_on_the_report_date() -> None:
    birth = date(1990, 9, 21)
    assert age_on(birth, date(2026, 9, 20)) == 35  # birthday tomorrow
    assert age_on(birth, date(2026, 9, 21)) == 36


# --------------------------------------------------------------------------- bands


@pytest.mark.parametrize(
    ("score", "zone"),
    [("0", Zone.GREEN), ("3.99", Zone.GREEN), ("4", Zone.YELLOW), ("7.99", Zone.YELLOW),
     ("8", Zone.RED), ("20", Zone.RED)],
)  # fmt: skip
def test_score_bands(score: str, zone: Zone) -> None:
    assert band(Decimal(score), RULES) is zone


def test_score_is_rounded_half_up_to_cents_before_banding() -> None:
    # 3.3 x 1.1 x 1.1 = 3.993 -> 3.99 (Green); rounding is explicit, not float luck.
    extra = RULES.multipliers.model_copy(update={"conditions": {"x": Decimal("1.1")}})
    rules = RULES.model_copy(update={"multipliers": extra})
    ctx = SymptomReportInput(
        on=TODAY,
        gestational_week=28,
        symptoms=(weighted("a", "3.3"),),
        profile=_profile(27, 1, "x"),
        previous_zone=None,
    )

    result = evaluate_symptom_report(ctx, rules)

    assert result.score == Decimal("3.99")
    assert result.zone is Zone.GREEN


def test_neutral_profile_has_no_multipliers() -> None:
    assert multipliers_for(NEUTRAL, TODAY, RULES) == []
