import pytest

from app.engine import Stage, Zone, evaluate_symptom_report
from tests.engine.helpers import report


@pytest.mark.parametrize("code", ["qon_ketishi", "suv_ketishi"])
@pytest.mark.parametrize("week", [6, 20, 38])
def test_bleeding_and_fluid_leak_are_red_at_any_week(code: str, week: int) -> None:
    result = evaluate_symptom_report(report(code, week=week))

    assert result.zone is Zone.RED
    assert [r.code for r in result.rules] == [f"red_flag_{code}"]


@pytest.mark.parametrize(("week", "red"), [(20, True), (36, True), (37, False), (39, False)])
def test_contractions_are_a_red_flag_only_before_week_37(week: int, red: bool) -> None:
    result = evaluate_symptom_report(report("tolgoq_tutishi", week=week))

    assert result.red_flag is red
    if not red:  # at term it is scored by weight instead of short-circuiting
        assert result.rules[0].code == "symptom_score"


@pytest.mark.parametrize(("week", "red"), [(20, False), (23, False), (24, True), (33, True)])
def test_no_fetal_movement_is_a_red_flag_from_week_24(week: int, red: bool) -> None:
    assert evaluate_symptom_report(report("harakat_yoqligi", week=week)).red_flag is red


def test_headache_with_vision_change_is_the_preeclampsia_red_flag() -> None:
    result = evaluate_symptom_report(report("bosh_ogrigi", "korish_buzilishi"))

    assert result.zone is Zone.RED
    assert [r.code for r in result.rules] == ["red_flag_preeclampsia_pattern"]


@pytest.mark.parametrize("code", ["bosh_ogrigi", "korish_buzilishi"])
def test_headache_or_vision_change_alone_is_not_a_red_flag(code: str) -> None:
    result = evaluate_symptom_report(report(code))

    assert not result.red_flag
    assert result.zone is Zone.GREEN  # weight 2 on its own


def test_red_flag_skips_scoring_entirely() -> None:
    result = evaluate_symptom_report(report("qon_ketishi", "charchash", "terlash"))

    assert result.score is None
    assert all(r.stage is Stage.RED_FLAG for r in result.rules)


def test_every_red_flag_that_fired_is_recorded() -> None:
    result = evaluate_symptom_report(
        report("qon_ketishi", "suv_ketishi", "bosh_ogrigi", "korish_buzilishi")
    )

    assert {r.code for r in result.rules} == {
        "red_flag_qon_ketishi",
        "red_flag_suv_ketishi",
        "red_flag_preeclampsia_pattern",
    }
