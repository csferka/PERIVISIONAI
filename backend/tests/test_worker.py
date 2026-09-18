"""Worker jobs: LLM explanation, push, Red reminder, and the Redis hand-off.

The Anthropic client is faked — tests never call the real API or spend money.
"""

from datetime import timedelta
from types import SimpleNamespace

import pytest
import redis
from fastapi.testclient import TestClient
from rq import Queue
from rq.registry import ScheduledJobRegistry
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.engine import Zone
from app.models import Alert, Notification, Pregnancy, ZoneEvent
from app.models.enums import AlertStatus
from app.services import jobs, llm
from app.workers import tasks
from tests.factories import (
    bearer,
    load_symptom_catalogue,
    make_doctor,
    make_patient,
    make_pregnancy,
)


class FakeClaude:
    """Records calls; returns a canned response shaped like the SDK's."""

    def __init__(
        self,
        *,
        text: str = "Qon ketishi qayd etildi. Bemorga darhol qoʻngʻiroq qiling.",
        stop_reason: str = "end_turn",
        error: Exception | None = None,
    ):
        self.calls: list[dict] = []
        self._text, self._stop, self._error = text, stop_reason, error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        content = [SimpleNamespace(type="text", text=self._text)] if self._text else []
        return SimpleNamespace(
            stop_reason=self._stop,
            content=content,
            model=kwargs["model"],
            usage=SimpleNamespace(output_tokens=42),
            _request_id="req_test",
        )


@pytest.fixture
def red_event(client: TestClient, session: Session, monkeypatch) -> ZoneEvent:
    """Zulfiya-like patient with identifying data, who reports bleeding through the API."""
    monkeypatch.setattr(jobs, "enqueue", lambda *a, **k: None)
    catalogue = load_symptom_catalogue(session)
    patient = make_patient(session, make_doctor(session))
    patient.full_name, patient.phone = "Zulfiya Rashidova", "+998900000013"
    patient.address, patient.birth_date = "Bogʻishamol MFY, 22-uy", clock.today().replace(year=2001)
    pregnancy = make_pregnancy(session, patient, week=29)
    ids = [str(catalogue["qon_ketishi"].id)]
    res = client.post("/api/v1/symptom-reports", headers=bearer(patient), json={"symptom_ids": ids})
    assert res.is_success
    return session.scalars(
        select(ZoneEvent)
        .where(ZoneEvent.pregnancy_id == pregnancy.id)
        .order_by(ZoneEvent.created_at.desc())
    ).first()


# --------------------------------------------------------------------------- LLM explanation


def test_explanation_request_shape_and_no_identity(session: Session, red_event: ZoneEvent) -> None:
    fake = FakeClaude()
    tasks.llm_explain(str(red_event.id), session=session, client=fake)

    [call] = fake.calls
    assert call["model"] == "claude-opus-5"
    assert call["fallbacks"] == "default"
    assert call["betas"] == ["server-side-fallback-2026-07-01"]
    assert call["output_config"] == {"effort": get_settings().llm_effort}
    assert "never propose a different zone" in call["system"].lower()
    sent = call["messages"][0]["content"]
    assert "red_flag_qon_ketishi" in sent and "Qon ketishi" in sent and '"zone": "red"' in sent
    for identifying in ("Zulfiya", "Rashidova", "+998900000013", "Bogʻishamol", "@test.uz"):
        assert identifying not in sent, identifying


def test_explanation_is_stored_once_and_never_moves_the_zone(
    session: Session, red_event: ZoneEvent
) -> None:
    fake = FakeClaude()
    first = tasks.llm_explain(str(red_event.id), session=session, client=fake)
    again = tasks.llm_explain(str(red_event.id), session=session, client=fake)

    session.refresh(red_event)
    assert first == again == red_event.explanation_uz
    assert len(fake.calls) == 1  # idempotent under RQ retries
    assert red_event.to_zone is Zone.RED
    pregnancy = session.get_one(Pregnancy, red_event.pregnancy_id)
    assert pregnancy.current_zone is Zone.RED


def test_no_api_key_skips_quietly(session: Session, red_event: ZoneEvent, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "anthropic_api_key", None)
    assert tasks.llm_explain(str(red_event.id), session=session) is None
    session.refresh(red_event)
    assert red_event.explanation_uz is None


@pytest.mark.parametrize(
    "fake",
    [FakeClaude(stop_reason="refusal", text=""), FakeClaude(text="")],
    ids=["refusal", "empty"],
)
def test_unusable_responses_are_not_stored(
    session: Session, red_event: ZoneEvent, fake: FakeClaude
) -> None:
    assert tasks.llm_explain(str(red_event.id), session=session, client=fake) is None
    session.refresh(red_event)
    assert red_event.explanation_uz is None


def test_api_errors_propagate_so_the_queue_retries(session: Session, red_event: ZoneEvent) -> None:
    fake = FakeClaude(error=ConnectionError("network down"))
    with pytest.raises(ConnectionError):
        tasks.llm_explain(str(red_event.id), session=session, client=fake)


def test_explanation_is_capped() -> None:
    fake = FakeClaude(text="a" * 5000)
    ctx = llm.ExplanationContext("red", "symptom_report", 29, 1, 25, [], [])
    assert len(llm.explain(ctx, client=fake)) == llm.MAX_EXPLANATION_CHARS


# --------------------------------------------------------------------------- push + reminder


def _red_alert(session: Session, red_event: ZoneEvent) -> Alert:
    return session.scalars(select(Alert).where(Alert.zone_event_id == red_event.id)).one()


def test_reminder_fires_only_for_unopened_red_alerts(
    session: Session, red_event: ZoneEvent
) -> None:
    alert = _red_alert(session, red_event)
    assert tasks.red_alert_reminder(str(alert.id), session=session) is True
    assert alert.reminder_sent_at is not None

    alert.reminder_sent_at, alert.status, alert.seen_at = None, AlertStatus.SEEN, clock.now()
    session.flush()
    assert tasks.red_alert_reminder(str(alert.id), session=session) is False
    assert alert.reminder_sent_at is None


def test_push_is_logged_not_sent_without_fcm(session: Session, red_event: ZoneEvent) -> None:
    assert tasks.push_doctor(str(_red_alert(session, red_event).id), session=session) is False


def test_mother_advice_after_checkup_is_idempotent(session: Session, red_event: ZoneEvent) -> None:
    for _ in range(2):
        assert tasks.push_mother_advice(str(red_event.id), session=session)
    patient_id = session.get_one(Pregnancy, red_event.pregnancy_id).patient_id
    advice = session.scalars(
        select(Notification).where(
            Notification.patient_id == patient_id, Notification.ref_id == red_event.id
        )
    ).all()
    assert len(advice) == 1


# --------------------------------------------------------------------------- Redis hand-off


@pytest.fixture
def test_queue(monkeypatch):
    connection = redis.Redis.from_url(get_settings().redis_url)
    q = Queue("perinatal-test", connection=connection)
    monkeypatch.setattr(jobs, "queue", lambda: q)
    yield q
    q.empty()
    registry = ScheduledJobRegistry(queue=q)
    for job_id in registry.get_job_ids():
        registry.remove(job_id, delete_job=True)


def test_jobs_land_on_the_queue(test_queue: Queue) -> None:
    event_id = "11111111-1111-1111-1111-111111111111"
    jobs.enqueue("llm_explain", zone_event_id=event_id)

    [job] = test_queue.get_jobs()
    assert job.func_name == "app.workers.tasks.llm_explain"
    assert job.args == (event_id,)
    assert job.retries_left == 3


def test_red_reminder_is_scheduled_30_minutes_out(test_queue: Queue) -> None:
    jobs.enqueue("red_alert_reminder", alert_id="22222222-2222-2222-2222-222222222222")

    registry = ScheduledJobRegistry(queue=test_queue)
    [job_id] = registry.get_job_ids()
    runs_at = registry.get_scheduled_time(job_id)
    expected = clock.now() + timedelta(minutes=get_settings().red_reminder_minutes)
    assert abs((runs_at - expected).total_seconds()) < 60
    assert test_queue.count == 0  # not runnable yet


def test_redis_outage_never_breaks_the_request(monkeypatch) -> None:
    dead = Queue("x", connection=redis.Redis(port=1, socket_connect_timeout=0.2))
    monkeypatch.setattr(jobs, "queue", lambda: dead)
    jobs.enqueue("llm_explain", zone_event_id="33333333-3333-3333-3333-333333333333")
