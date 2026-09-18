"""The risk engine — the heart of the system (design §7, §12).

Pure Python: no FastAPI, no SQLAlchemy. Dataclasses in, `EngineResult` out, so it can be
unit-tested without a server and demoed from a notebook or `python -m app.engine`.

The engine decides zones with deterministic rules only. The LLM never sees raw data and
never chooses a zone; it later explains `EngineResult.rules` in Uzbek.
"""

from app.engine.config import Rules, load_rules
from app.engine.evaluate import evaluate_checkup, evaluate_symptom_report
from app.engine.types import (
    CheckupInput,
    ClinicalValues,
    EngineInputError,
    EngineResult,
    FiredRule,
    Profile,
    Stage,
    SymptomInput,
    SymptomReportInput,
    Zone,
    highest,
)

__all__ = [
    "CheckupInput",
    "ClinicalValues",
    "EngineInputError",
    "EngineResult",
    "FiredRule",
    "Profile",
    "Rules",
    "Stage",
    "SymptomInput",
    "SymptomReportInput",
    "Zone",
    "evaluate_checkup",
    "evaluate_symptom_report",
    "highest",
    "load_rules",
]
