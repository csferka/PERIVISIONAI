"""Load and validate rules.yaml into typed objects."""

from dataclasses import fields
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Annotated, Any, Self

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.engine.types import ClinicalValues

DEFAULT_RULES_PATH = Path(__file__).with_name("rules.yaml")

# Metrics a threshold may target: numeric/ordinal checkup fields plus derived weight gain.
_CHECKUP_METRICS = {f.name for f in fields(ClinicalValues)} - {"performed_on", "weight_kg"}
WEIGHT_GAIN_METRIC = "weight_gain_per_week"
ALLOWED_METRICS = frozenset(_CHECKUP_METRICS | {WEIGHT_GAIN_METRIC})


def _decimal(value: Any) -> Any:
    # YAML gives floats; str() first so 1.1 becomes Decimal("1.1"), not 1.100000000000000088.
    return Decimal(str(value)) if isinstance(value, float | int) else value


Dec = Annotated[Decimal, BeforeValidator(_decimal)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Condition(_Strict):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    gte: Dec | None = None
    gt: Dec | None = None
    lte: Dec | None = None
    lt: Dec | None = None
    in_: tuple[str, ...] | None = Field(default=None, alias="in")

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        set_ = [k for k in ("gte", "gt", "lte", "lt", "in_") if getattr(self, k) is not None]
        if len(set_) != 1:
            raise ValueError(f"a condition needs exactly one operator, got {set_ or 'none'}")
        return self

    def matches(self, value: Decimal | int | str) -> bool:
        if self.in_ is not None:
            return str(value) in self.in_
        if isinstance(value, str):
            return False
        v = Decimal(str(value))
        if self.gte is not None:
            return v >= self.gte
        if self.gt is not None:
            return v > self.gt
        if self.lte is not None:
            return v <= self.lte
        assert self.lt is not None
        return v < self.lt


class Band(_Strict):
    label: str
    any_of: tuple[Condition, ...] = Field(min_length=1)

    def matches(self, value: Decimal | int | str) -> bool:
        return any(c.matches(value) for c in self.any_of)


class Measure(_Strict):
    label_uz: str
    unit: str
    red: Band | None = None
    yellow: Band | None = None


class Combination(_Strict):
    code: str
    label_uz: str
    all_of: tuple[str, ...] = Field(min_length=2)


class ScoreBands(_Strict):
    red: Dec
    yellow: Dec

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not Decimal(0) < self.yellow < self.red:
            raise ValueError("score bands must satisfy 0 < yellow < red")
        return self


class AgeMultiplier(_Strict):
    under: int
    over: int
    factor: Dec


class PregnancyNumberMultiplier(_Strict):
    first: Dec
    third_or_later: Dec


class Multipliers(_Strict):
    conditions: dict[str, Dec]
    age: AgeMultiplier
    pregnancy_number: PregnancyNumberMultiplier

    @model_validator(mode="after")
    def _amplify_only(self) -> Self:
        factors = [
            *self.conditions.values(),
            self.age.factor,
            *self.pregnancy_number.__dict__.values(),
        ]
        if any(f < 1 for f in factors):
            raise ValueError("multipliers may only raise risk (all factors must be >= 1)")
        return self


class WeightGain(_Strict):
    min_interval_days: int = Field(ge=1)


class ProjectionMetric(_Strict):
    label_uz: str
    unit: str
    min_sigma: Dec = Field(gt=0)


class Projection(_Strict):
    horizon_weeks: int = Field(ge=1, le=12)
    confidence_z: Dec = Field(gt=0)
    min_points: int = Field(ge=2)
    min_span_weeks: Dec = Field(ge=0)
    metrics: dict[str, ProjectionMetric]


class Rules(_Strict):
    version: int
    red_flag_combinations: tuple[Combination, ...]
    score_bands: ScoreBands
    multipliers: Multipliers
    clinical_thresholds: dict[str, Measure]
    weight_gain: WeightGain
    projection: Projection

    @model_validator(mode="after")
    def _known_metrics(self) -> Self:
        unknown = set(self.clinical_thresholds) - ALLOWED_METRICS
        if unknown:
            raise ValueError(
                f"unknown clinical metric(s) {sorted(unknown)}; allowed: {sorted(ALLOWED_METRICS)}"
            )
        numeric = _CHECKUP_METRICS - {"urine_protein"} | {"weight_kg"}
        unknown = set(self.projection.metrics) - numeric
        if unknown:
            raise ValueError(f"cannot project non-numeric/unknown metric(s) {sorted(unknown)}")
        return self


def parse_rules(raw: dict[str, Any]) -> Rules:
    return Rules.model_validate(raw)


def load_rules(path: Path | None = None) -> Rules:
    if path is None:
        return _default_rules()
    return parse_rules(yaml.safe_load(path.read_text(encoding="utf-8")))


@cache
def _default_rules() -> Rules:
    return parse_rules(yaml.safe_load(DEFAULT_RULES_PATH.read_text(encoding="utf-8")))
