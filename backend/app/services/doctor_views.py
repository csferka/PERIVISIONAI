"""Read side of the doctor dashboard.

Ownership gate (design §11 rule 2): every query carries `doctor_id = :me` in its WHERE
clause. A patient or alert of another doctor is indistinguishable from a missing one (404).
"""

import uuid
from collections import defaultdict
from datetime import datetime

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import NotFoundError
from app.engine import Zone, load_rules
from app.engine.projection import MeasuredPoint, project
from app.engine.scoring import age_on
from app.models import (
    Alert,
    Appointment,
    Checkup,
    Clinic,
    Doctor,
    DoctorAction,
    Document,
    HealthCondition,
    Patient,
    Pregnancy,
    ReportSymptom,
    Symptom,
    SymptomReport,
    ZoneEvent,
)
from app.models.enums import (
    AlertKind,
    AlertStatus,
    AppointmentStatus,
    PregnancyStatus,
    ZoneSource,
)
from app.schemas.doctor import (
    ActionOut,
    AlertOut,
    AppointmentOut,
    CheckupView,
    CrossingOut,
    DocumentView,
    HealthConditionView,
    MeasuredPointOut,
    PatientDetail,
    PatientRef,
    PatientRow,
    PregnancyView,
    ProjectedPointOut,
    ProjectionOut,
    SeriesProjectionOut,
    ThresholdLineOut,
    TimelineEntry,
    ZonePoint,
)
from app.services import health_catalog

UNHANDLED = (AlertStatus.NEW, AlertStatus.SEEN)
_ZONE_ORDER = case(
    (Pregnancy.current_zone == Zone.RED, 0),
    (Pregnancy.current_zone == Zone.YELLOW, 1),
    (Pregnancy.current_zone == Zone.GREEN, 2),
    else_=3,
)


def _week_at(lmp, at: datetime) -> int:
    return clock.gestational_age(lmp, at.astimezone(clock.now().tzinfo).date())[0]


# --------------------------------------------------------------------------- ownership


def owned_patient(session: Session, doctor: Doctor, patient_id: uuid.UUID) -> Patient:
    patient = session.scalars(
        select(Patient).where(Patient.id == patient_id, Patient.doctor_id == doctor.id)
    ).one_or_none()
    if patient is None:
        raise NotFoundError("Patient not found.", code="patient_not_found")
    return patient


def owned_active_pregnancy(
    session: Session, doctor: Doctor, patient_id: uuid.UUID, *, lock: bool = False
) -> Pregnancy:
    stmt = (
        select(Pregnancy)
        .join(Patient, Patient.id == Pregnancy.patient_id)
        .where(
            Patient.id == patient_id,
            Patient.doctor_id == doctor.id,
            Pregnancy.status == PregnancyStatus.ACTIVE,
        )
    )
    if lock:
        stmt = stmt.with_for_update(of=Pregnancy)
    pregnancy = session.scalars(stmt).one_or_none()
    if pregnancy is None:
        owned_patient(session, doctor, patient_id)  # 404 patient_not_found if not his
        raise NotFoundError("Patient has no active pregnancy.", code="no_active_pregnancy")
    return pregnancy


def owned_alert(session: Session, doctor: Doctor, alert_id: uuid.UUID) -> Alert:
    alert = session.scalars(
        select(Alert).where(Alert.id == alert_id, Alert.doctor_id == doctor.id).with_for_update()
    ).one_or_none()
    if alert is None:
        raise NotFoundError("Alert not found.", code="alert_not_found")
    return alert


# --------------------------------------------------------------------------- alerts


def _report_symptoms(
    session: Session, report_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[tuple[str, str]]]:
    """report id -> [(code, label)] in catalogue order."""
    if not report_ids:
        return {}
    rows = session.execute(
        select(ReportSymptom.symptom_report_id, Symptom.code, Symptom.label_uz)
        .join(Symptom, Symptom.id == ReportSymptom.symptom_id)
        .where(ReportSymptom.symptom_report_id.in_(report_ids))
        .order_by(Symptom.sort_order)
    ).all()
    out: dict[uuid.UUID, list[tuple[str, str]]] = defaultdict(list)
    for report_id, code, label in rows:
        out[report_id].append((code, label))
    return out


def _load_alerts(session: Session, *where, limit: int) -> list[AlertOut]:
    rows = session.execute(
        select(Alert, ZoneEvent, Pregnancy, Patient, Appointment.scheduled_for)
        .join(Pregnancy, Pregnancy.id == Alert.pregnancy_id)
        .join(Patient, Patient.id == Pregnancy.patient_id)
        .outerjoin(ZoneEvent, ZoneEvent.id == Alert.zone_event_id)
        .outerjoin(Appointment, Appointment.id == Alert.appointment_id)
        .where(*where)
        .order_by(Alert.created_at.desc())
        .limit(limit)
    ).all()
    report_ids = [
        e.source_id
        for _, e, _, _, _ in rows
        if e is not None and e.source is ZoneSource.SYMPTOM_REPORT
    ]
    symptoms = _report_symptoms(session, report_ids)
    report_notes = (
        {
            report.id: report.patient_note
            for report in session.scalars(
                select(SymptomReport).where(SymptomReport.id.in_(report_ids))
            )
        }
        if report_ids
        else {}
    )
    doc_counts = _unreviewed_documents(
        session, [p.id for a, _, p, _, _ in rows if a.kind is AlertKind.DOCUMENTS_UPLOADED]
    )
    return [
        AlertOut(
            id=alert.id,
            kind=alert.kind,
            status=alert.status,
            created_at=alert.created_at,
            seen_at=alert.seen_at,
            handled_at=alert.handled_at,
            patient=PatientRef(id=patient.id, full_name=patient.full_name),
            week=_week_at(pregnancy.lmp_date, alert.created_at),
            current_zone=pregnancy.current_zone,
            zone=event.to_zone if event else None,
            symptoms=[label for _, label in symptoms.get(event.source_id, [])] if event else [],
            rules=event.triggered_rules if event else [],
            explanation_uz=event.explanation_uz if event else None,
            patient_note=report_notes.get(event.source_id) if event else None,
            appointment_at=appointment_at,
            new_documents=doc_counts.get(pregnancy.id)
            if alert.kind is AlertKind.DOCUMENTS_UPLOADED
            else None,
        )
        for alert, event, pregnancy, patient, appointment_at in rows
    ]


def _unreviewed_documents(session: Session, pregnancy_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not pregnancy_ids:
        return {}
    rows = session.execute(
        select(Document.pregnancy_id, func.count())
        .where(Document.pregnancy_id.in_(pregnancy_ids), Document.reviewed_at.is_(None))
        .group_by(Document.pregnancy_id)
    ).all()
    return dict(rows)


def list_alerts(
    session: Session, doctor: Doctor, status: AlertStatus | None, limit: int
) -> tuple[list[AlertOut], dict]:
    statuses = (status,) if status else UNHANDLED
    alerts = _load_alerts(
        session, Alert.doctor_id == doctor.id, Alert.status.in_(statuses), limit=limit
    )
    unhandled = session.scalar(
        select(func.count())
        .select_from(Alert)
        .where(Alert.doctor_id == doctor.id, Alert.status.in_(UNHANDLED))
    )
    return alerts, {"unhandled": unhandled, "total": len(alerts)}


def mark_alert(session: Session, doctor: Doctor, alert_id: uuid.UUID, handled: bool) -> AlertOut:
    alert = owned_alert(session, doctor, alert_id)
    now = clock.now()
    if alert.seen_at is None:
        alert.seen_at = now  # also stops the Red reminder (design §9)
    if handled and alert.status is not AlertStatus.HANDLED:
        alert.status, alert.handled_at = AlertStatus.HANDLED, now
    elif not handled and alert.status is AlertStatus.NEW:
        alert.status = AlertStatus.SEEN
    session.commit()
    return _load_alerts(session, Alert.id == alert.id, limit=1)[0]


# --------------------------------------------------------------------------- patient list


def _patients_query(doctor: Doctor) -> Select:
    now = clock.now()
    last_report = (
        select(func.max(SymptomReport.submitted_at))
        .where(SymptomReport.pregnancy_id == Pregnancy.id)
        .scalar_subquery()
    )
    last_checkup = (
        select(func.max(Checkup.performed_at))
        .where(Checkup.pregnancy_id == Pregnancy.id)
        .scalar_subquery()
    )
    next_appointment = (
        select(func.min(Appointment.scheduled_for))
        .where(
            Appointment.pregnancy_id == Pregnancy.id,
            Appointment.status.in_((AppointmentStatus.PROPOSED, AppointmentStatus.CONFIRMED)),
            Appointment.scheduled_for >= now,
        )
        .scalar_subquery()
    )
    return (
        select(Patient, Pregnancy, last_report, last_checkup, next_appointment)
        .outerjoin(
            Pregnancy,
            (Pregnancy.patient_id == Patient.id) & (Pregnancy.status == PregnancyStatus.ACTIVE),
        )
        .where(Patient.doctor_id == doctor.id)
    )


def list_patients(
    session: Session, doctor: Doctor, zone: Zone | None
) -> tuple[list[PatientRow], dict]:
    stmt = _patients_query(doctor)
    if zone is not None:
        stmt = stmt.where(Pregnancy.current_zone == zone)
    stmt = stmt.order_by(_ZONE_ORDER, Pregnancy.zone_updated_at.desc().nulls_last(), Patient.id)
    today = clock.today()
    rows = []
    for patient, pregnancy, last_report, last_checkup, next_appt in session.execute(stmt):
        week, day = clock.gestational_age(pregnancy.lmp_date, today) if pregnancy else (None, None)
        rows.append(
            PatientRow(
                id=patient.id,
                full_name=patient.full_name,
                phone=patient.phone,
                week=week,
                day=day,
                zone=pregnancy.current_zone if pregnancy else None,
                zone_updated_at=pregnancy.zone_updated_at if pregnancy else None,
                last_report_at=last_report,
                last_checkup_at=last_checkup,
                next_appointment_at=next_appt,
            )
        )
    counts = dict(
        session.execute(
            select(Pregnancy.current_zone, func.count())
            .where(Pregnancy.doctor_id == doctor.id, Pregnancy.status == PregnancyStatus.ACTIVE)
            .group_by(Pregnancy.current_zone)
        ).all()
    )
    return rows, {"counts": {z.value: counts.get(z, 0) for z in Zone}, "total": len(rows)}


# --------------------------------------------------------------------------- patient page


def checkup_view(checkup: Checkup, lmp) -> CheckupView:
    return CheckupView(
        id=checkup.id,
        performed_at=checkup.performed_at,
        week=_week_at(lmp, checkup.performed_at),
        bp_systolic=checkup.bp_systolic,
        bp_diastolic=checkup.bp_diastolic,
        pulse=checkup.pulse,
        weight_kg=float(checkup.weight_kg) if checkup.weight_kg is not None else None,
        fundal_height_cm=(
            float(checkup.fundal_height_cm) if checkup.fundal_height_cm is not None else None
        ),
        fetal_heart_rate=checkup.fetal_heart_rate,
        fetal_position=checkup.fetal_position,
        hemoglobin=checkup.hemoglobin,
        urine_protein=checkup.urine_protein,
        blood_glucose=float(checkup.blood_glucose) if checkup.blood_glucose is not None else None,
        notes=checkup.notes,
    )


def patient_detail(session: Session, doctor: Doctor, patient_id: uuid.UUID) -> PatientDetail:
    patient = owned_patient(session, doctor, patient_id)
    pregnancy = session.scalars(
        select(Pregnancy).where(
            Pregnancy.patient_id == patient.id, Pregnancy.status == PregnancyStatus.ACTIVE
        )
    ).one_or_none()
    today = clock.today()
    conditions = session.scalars(
        select(HealthCondition)
        .where(HealthCondition.patient_id == patient.id)
        .order_by(HealthCondition.kind, HealthCondition.code)
    )

    pregnancy_view = latest = next_appt = None
    open_alerts, documents, appointments, actions = 0, [], [], []
    if pregnancy is not None:
        week, day = clock.gestational_age(pregnancy.lmp_date, today)
        pregnancy_view = PregnancyView(
            id=pregnancy.id,
            pregnancy_number=pregnancy.pregnancy_number,
            lmp_date=pregnancy.lmp_date,
            due_date=pregnancy.due_date,
            week=week,
            day=day,
            zone=pregnancy.current_zone,
            zone_updated_at=pregnancy.zone_updated_at,
        )
        checkup = session.scalars(
            select(Checkup)
            .where(Checkup.pregnancy_id == pregnancy.id)
            .order_by(Checkup.performed_at.desc())
            .limit(1)
        ).first()
        latest = checkup_view(checkup, pregnancy.lmp_date) if checkup else None
        next_appt = session.scalar(
            select(func.min(Appointment.scheduled_for)).where(
                Appointment.pregnancy_id == pregnancy.id,
                Appointment.status.in_((AppointmentStatus.PROPOSED, AppointmentStatus.CONFIRMED)),
                Appointment.scheduled_for >= clock.now(),
            )
        )
        open_alerts = session.scalar(
            select(func.count())
            .select_from(Alert)
            .where(Alert.pregnancy_id == pregnancy.id, Alert.status.in_(UNHANDLED))
        )
        documents = [
            DocumentView(
                id=d.id,
                doc_type=d.doc_type.value,
                uploaded_at=d.uploaded_at,
                reviewed_at=d.reviewed_at,
                is_handwritten=d.is_handwritten,
                ocr_status=d.ocr_status.value,
                extracted_values=d.extracted_values,
            )
            for d in session.scalars(
                select(Document)
                .where(Document.pregnancy_id == pregnancy.id)
                .order_by(Document.uploaded_at.desc())
            )
        ]
        appointments, actions = patient_followups(session, pregnancy.id)

    return PatientDetail(
        id=patient.id,
        full_name=patient.full_name,
        email=patient.email,
        phone=patient.phone,
        birth_date=patient.birth_date,
        age=age_on(patient.birth_date, today) if patient.birth_date else None,
        region=patient.region,
        district=patient.district,
        mahalla=patient.mahalla,
        address=patient.address,
        consent_at=patient.consent_at,
        ai_processing_allowed=(
            patient.ai_processing_consent_at is not None
            and patient.ai_processing_revoked_at is None
        ),
        clinic_name=session.get_one(Clinic, doctor.clinic_id).name,
        health_conditions=[
            HealthConditionView(
                kind=c.kind,
                code=c.code,
                note=c.note,
                label_uz=health_catalog.CATALOG[c.kind].get(c.code, c.code),
            )
            for c in conditions
        ],
        pregnancy=pregnancy_view,
        latest_checkup=latest,
        next_appointment_at=next_appt,
        open_alerts=open_alerts,
        documents=documents,
        appointments=appointments,
        recent_actions=actions,
    )


def timeline(
    session: Session, doctor: Doctor, patient_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[TimelineEntry], dict]:
    pregnancy = owned_active_pregnancy(session, doctor, patient_id)
    base = select(SymptomReport).where(SymptomReport.pregnancy_id == pregnancy.id)
    reports = session.scalars(
        base.order_by(SymptomReport.submitted_at.desc()).limit(limit).offset(offset)
    ).all()
    total = session.scalar(select(func.count()).select_from(base.subquery()))
    symptoms = _report_symptoms(session, [r.id for r in reports])
    red_flag_reports = set(
        session.scalars(
            select(ZoneEvent.source_id).where(
                ZoneEvent.pregnancy_id == pregnancy.id,
                ZoneEvent.source == ZoneSource.SYMPTOM_REPORT,
                ZoneEvent.source_id.in_([r.id for r in reports]),
                ZoneEvent.triggered_rules.contains([{"stage": "red_flag"}]),
            )
        )
    )
    entries = [
        TimelineEntry(
            id=r.id,
            submitted_at=r.submitted_at,
            week=_week_at(pregnancy.lmp_date, r.submitted_at),
            symptoms=[label for _, label in symptoms.get(r.id, [])],
            symptom_codes=[code for code, _ in symptoms.get(r.id, [])],
            zone=r.resulting_zone,
            score=float(r.computed_score) if r.computed_score is not None else None,
            red_flag=r.id in red_flag_reports,
            patient_note=r.patient_note,
        )
        for r in reports
    ]
    return entries, {"total": total, "limit": limit, "offset": offset}


def zone_history(session: Session, doctor: Doctor, patient_id: uuid.UUID) -> list[ZonePoint]:
    pregnancy = owned_active_pregnancy(session, doctor, patient_id)
    events = session.scalars(
        select(ZoneEvent)
        .where(ZoneEvent.pregnancy_id == pregnancy.id)
        .order_by(ZoneEvent.created_at)
    )
    tz = clock.now().tzinfo
    return [
        ZonePoint(
            at=e.created_at,
            week=round((e.created_at.astimezone(tz).date() - pregnancy.lmp_date).days / 7, 2),
            zone=e.to_zone,
            from_zone=e.from_zone,
            source=e.source,
            score=float(e.score) if e.score is not None else None,
            rules=[r["code"] for r in e.triggered_rules],
            explanation_uz=e.explanation_uz,
        )
        for e in events
    ]


def projection(session: Session, doctor: Doctor, patient_id: uuid.UUID) -> ProjectionOut:
    pregnancy = owned_active_pregnancy(session, doctor, patient_id)
    rules = load_rules()
    tz = clock.now().tzinfo
    checkups = session.scalars(
        select(Checkup).where(Checkup.pregnancy_id == pregnancy.id).order_by(Checkup.performed_at)
    ).all()
    series: dict[str, list[MeasuredPoint]] = defaultdict(list)
    for c in checkups:
        week = (c.performed_at.astimezone(tz).date() - pregnancy.lmp_date).days / 7
        for metric in rules.projection.metrics:
            value = getattr(c, metric)
            if value is not None:
                series[metric].append(MeasuredPoint(round(week, 2), float(value)))

    current_week = round((clock.today() - pregnancy.lmp_date).days / 7, 2)
    results = project(series, current_week, rules)
    red = [(x.week, r.metric, x) for r in results for x in r.crossings if x.zone is Zone.RED]
    first_red = min(red, key=lambda t: t[0]) if red else None
    return ProjectionOut(
        current_week=current_week,
        horizon_weeks=rules.projection.horizon_weeks,
        series=[
            SeriesProjectionOut(
                metric=r.metric,
                label_uz=r.label_uz,
                unit=r.unit,
                measured=[MeasuredPointOut(week=p.week, value=p.value) for p in r.measured],
                projectable=r.projectable,
                reason=r.reason,
                slope_per_week=r.slope_per_week,
                projection=[ProjectedPointOut(**vars(p)) for p in r.projection],
                crossings=[CrossingOut(**vars(x)) for x in r.crossings],
                thresholds=[ThresholdLineOut(**vars(t)) for t in r.thresholds],
            )
            for r in results
        ],
        headline=CrossingOut(**vars(first_red[2])) if first_red else None,
        headline_metric=first_red[1] if first_red else None,
    )


# --------------------------------------------------------------------------- follow-ups


def action_out(a: DoctorAction) -> ActionOut:
    return ActionOut(
        id=a.id,
        action_type=a.action_type,
        message_uz=a.message_uz,
        alert_id=a.alert_id,
        created_at=a.created_at,
    )


def appointment_out(a: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=a.id,
        scheduled_for=a.scheduled_for,
        status=a.status,
        proposed_at=a.proposed_at,
        responded_at=a.responded_at,
    )


def patient_followups(
    session: Session, pregnancy_id: uuid.UUID
) -> tuple[list[AppointmentOut], list[ActionOut]]:
    appointments = session.scalars(
        select(Appointment)
        .where(Appointment.pregnancy_id == pregnancy_id)
        .order_by(Appointment.scheduled_for.desc())
        .limit(5)
    )
    actions = session.scalars(
        select(DoctorAction)
        .where(DoctorAction.pregnancy_id == pregnancy_id)
        .order_by(DoctorAction.created_at.desc())
        .limit(5)
    )
    return [appointment_out(a) for a in appointments], [action_out(a) for a in actions]
