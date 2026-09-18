import copy
from decimal import Decimal

import pytest
import yaml
from pydantic import ValidationError

from app.engine.config import DEFAULT_RULES_PATH, load_rules, parse_rules
from app.seed.symptoms import SYMPTOMS

RAW = yaml.safe_load(DEFAULT_RULES_PATH.read_text(encoding="utf-8"))


def _mutated(mutate) -> dict:
    raw = copy.deepcopy(RAW)
    mutate(raw)
    return raw


def test_default_rules_load() -> None:
    rules = load_rules()
    assert rules.score_bands.red == Decimal("8")
    assert rules.multipliers.pregnancy_number.first == Decimal("1.1")  # exact, not float noise


def test_rules_mirror_design_section_7() -> None:
    """Spot-check that the YAML says what the design table says."""
    r = load_rules()
    m = r.multipliers
    assert m.conditions == {
        "chronic_hypertension": Decimal("1.5"),
        "diabetes": Decimal("1.4"),
        "previous_preeclampsia": Decimal("1.6"),
    }
    assert (m.age.under, m.age.over, m.age.factor) == (18, 35, Decimal("1.2"))
    assert m.pregnancy_number.third_or_later == Decimal("1.2")
    assert r.score_bands.yellow == Decimal("4")
    assert set(r.clinical_thresholds) == {
        "bp_systolic", "bp_diastolic", "hemoglobin", "urine_protein",
        "blood_glucose", "fetal_heart_rate", "weight_gain_per_week",
    }  # fmt: skip


def test_combination_red_flags_reference_real_symptoms() -> None:
    catalogue = {s["code"] for s in SYMPTOMS}
    for combo in load_rules().red_flag_combinations:
        assert set(combo.all_of) <= catalogue, combo.code


def _set(*path_and_value):
    """Mutator that sets raw[path...] = value."""
    *path, key, value = path_and_value

    def mutate(raw: dict) -> None:
        node = raw
        for part in path:
            node = node[part]
        node[key] = value

    return mutate


def _rename_metric(raw: dict) -> None:
    thresholds = raw["clinical_thresholds"]
    thresholds["bp_sytolic"] = thresholds.pop("bp_systolic")


BP_RED = ("clinical_thresholds", "bp_systolic", "red")


@pytest.mark.parametrize(
    ("desc", "mutate"),
    [
        ("misspelled metric is not silently ignored", _rename_metric),
        ("unknown top-level key", _set("thresholds_v2", {})),
        ("unknown key inside a band", _set(*BP_RED, "colour", "x")),
        ("two operators in one condition", _set(*BP_RED, "any_of", [{"gte": 140, "lt": 200}])),
        ("empty condition list", _set(*BP_RED, "any_of", [])),
        ("yellow band above red band", _set("score_bands", "yellow", 9)),
        ("multiplier that lowers risk", _set("multipliers", "conditions", "diabetes", 0.5)),
        ("single-symptom combination", _set("red_flag_combinations", 0, "all_of", ["bosh_ogrigi"])),
    ],
)
def test_invalid_rules_are_rejected(desc: str, mutate) -> None:
    with pytest.raises(ValidationError):
        parse_rules(_mutated(mutate))
