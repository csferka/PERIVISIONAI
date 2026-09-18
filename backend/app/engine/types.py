"""Engine inputs and outputs. Plain frozen dataclasses: no ORM, no web framework."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Zone(StrEnum):
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"

    @property
    def rank(self) -> int:
        return _RANK[self]


_RANK = {Zone.GREEN: 0, Zone.YELLOW: 1, Zone.RED: 2}


def highest(*zones: Zone) -> Zone:
    return max(zones, key=lambda z: z.rank)


class Stage(StrEnum):
    RED_FLAG = "red_flag"
    SCORE = "score"
    CLINICAL = "clinical"
    SAFETY = "safety"


class EngineInputError(ValueError):
    """The caller passed inconsistent input; nothing was evaluated."""


# --------------------------------------------------------------------------- inputs


@dataclass(frozen=True)
class SymptomInput:
    """One reported symptom, with its catalogue row's weight and red-flag window."""

    code: str
    weight: Decimal
    is_red_flag: bool = False
    min_week: int | None = None  # inclusive
    max_week: int | None = None  # inclusive

    def red_flag_applies(self, week: int) -> bool:
        if not self.is_red_flag:
            return False
        if self.min_week is not None and week < self.min_week:
            return False
        return self.max_week is None or week <= self.max_week


@dataclass(frozen=True)
class Profile:
    birth_date: date | None
    pregnancy_number: int
    condition_codes: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ClinicalValues:
    """One checkup's measurements. Missing measurements are simply not evaluated."""

    performed_on: date
    bp_systolic: int | None = None
    bp_diastolic: int | None = None
    pulse: int | None = None
    weight_kg: Decimal | None = None
    fetal_heart_rate: int | None = None
    hemoglobin: int | None = None  # g/L
    urine_protein: str | None = None  # negative | trace | 1+ | 2+ | 3+
    blood_glucose: Decimal | None = None  # fasting, mmol/L


@dataclass(frozen=True)
class SymptomReportInput:
    on: date
    gestational_week: int  # completed weeks
    symptoms: tuple[SymptomInput, ...]
    profile: Profile
    previous_zone: Zone | None
    latest_checkup: ClinicalValues | None = None
    checkup_before_latest: ClinicalValues | None = None  # for weight gain


@dataclass(frozen=True)
class CheckupInput:
    checkup: ClinicalValues
    previous_checkup: ClinicalValues | None = None


# --------------------------------------------------------------------------- outputs


@dataclass(frozen=True)
class FiredRule:
    code: str
    stage: Stage
    zone: Zone
    detail: Mapping[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        """The shape stored in zone_event.triggered_rules."""
        return {
            "code": self.code,
            "stage": self.stage.value,
            "zone": self.zone.value,
            **self.detail,
        }


@dataclass(frozen=True)
class EngineResult:
    zone: Zone
    score: Decimal | None  # None when a red flag short-circuited scoring, or for checkups
    rules: tuple[FiredRule, ...]

    @property
    def red_flag(self) -> bool:
        return any(r.stage is Stage.RED_FLAG for r in self.rules)

    def rules_json(self) -> list[dict[str, Any]]:
        return [r.as_json() for r in self.rules]
