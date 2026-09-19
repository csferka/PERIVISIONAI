"""Stage 4 — the LLM explains; it never decides (design §7).

The model receives the zone the rules ALREADY chose, the fired rules, and minimal
de-identified context (week, pregnancy number, age, condition codes). No name, phone,
email, address or free-text notes are ever sent. Its only job is 2–3 sentences of Uzbek
for the doctor: why this zone, what to look at.
"""

import json
import logging
from dataclasses import dataclass, field
from typing import Any

import openai

from app.core.config import get_settings

logger = logging.getLogger(__name__)

MAX_EXPLANATION_CHARS = 700

SYSTEM_PROMPT = """\
You help obstetrician-gynecologists in Uzbekistan triage pregnant patients between visits.
A deterministic rules engine has ALREADY assigned the patient a risk zone (green, yellow or
red). You receive that zone, the rules that fired, and minimal context.

Write 2–3 sentences in Uzbek (Latin script) for the doctor:
- why the rules put the patient in this zone, naming the findings that fired;
- what the doctor should check or ask the patient next.

Constraints:
- Use only the findings provided. Do not invent symptoms, values, history or diagnoses.
- Do not state a diagnosis and do not prescribe medication or treatment.
- Never propose a different zone and never question the zone; it is final.
- Plain prose only: no greeting, no headings, no lists, no markdown.
"""


@dataclass(frozen=True)
class ExplanationContext:
    zone: str
    source: str  # symptom_report | checkup
    gestational_week: int
    pregnancy_number: int
    age: int | None
    condition_codes: list[str]
    rules: list[dict[str, Any]]
    symptom_labels: list[str] = field(default_factory=list)


def build_user_message(ctx: ExplanationContext) -> str:
    payload = {
        "zone": ctx.zone,
        "source": ctx.source,
        "gestational_week": ctx.gestational_week,
        "pregnancy_number": ctx.pregnancy_number,
        "age": ctx.age,
        "conditions": ctx.condition_codes,
        "reported_symptoms_uz": ctx.symptom_labels,
        "fired_rules": ctx.rules,
    }
    return (
        "Rules-engine result (JSON):\n"
        + json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2)
        + "\n\nWrite the explanation for the doctor."
    )


class ExplanationUnavailable(Exception):
    """The model declined or returned nothing usable; the zone stands without prose."""


def explain(ctx: ExplanationContext, client: openai.OpenAI | None = None) -> str:
    """Return the Uzbek explanation. Raises OpenAI API errors (retryable by the worker) or
    ExplanationUnavailable (not retryable)."""
    settings = get_settings()
    client = client or openai.OpenAI(api_key=settings.openai_api_key, max_retries=2)
    request_options: dict[str, Any] = {}
    if settings.llm_effort:
        request_options["reasoning_effort"] = settings.llm_effort
    response = client.chat.completions.create(
        model=settings.llm_model,
        max_completion_tokens=4000,  # reasoning tokens + a short answer
        messages=[
            {"role": "developer", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_message(ctx)},
        ],
        **request_options,
    )
    message = response.choices[0].message
    if message.refusal:
        raise ExplanationUnavailable("model declined")
    text = (message.content or "").strip()
    if not text:
        raise ExplanationUnavailable(
            f"empty response (finish_reason={response.choices[0].finish_reason})"
        )
    logger.info(
        "llm_explained",
        extra={
            "request_id": response._request_id,
            "model": response.model,
            "output_tokens": response.usage.completion_tokens if response.usage else None,
        },
    )
    return text[:MAX_EXPLANATION_CHARS]
