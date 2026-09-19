"""Deterministic demo data (design §14 "Seed data to prepare now").

Three patients with 6+ weeks of history, positioned relative to `today` so that on demo
day they are at the weeks the script needs:

  Madina  — week 24, green throughout with one yellow blip (the "normal" case)
  Nilufar — week 31, systolic BP 118 → 126 → 134 at weeks 23/27/31; the projection crosses
            140 at week 34 (the "money slide")
  Zulfiya — week 29, green, until she reports "Qon ketishi" live on stage

Every row has a uuid5 id derived from a stable key, so re-running updates in place.

Zones in this file are written by hand; the engine (task 3) gets a test asserting that
it reproduces every one of them from the same inputs.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import prod
from typing import Any
from zoneinfo import ZoneInfo

from app.models.enums import (
    AlertKind,
    AlertStatus,
    AppointmentStatus,
    DoctorActionType,
    FetalPosition,
    HealthConditionKind,
    NotificationKind,
    UrineProtein,
    Zone,
    ZoneSource,
)
from app.seed.symptoms import SYMPTOMS, WEIGHT_BY_CODE

NAMESPACE = uuid.UUID("5d1f0c3a-8e7b-4f2a-9c61-2b7e4a9d0f13")
DEMO_PASSWORD = "Demo1234!"
DEMO_DOCTOR_EMAIL = "doctor@demo.uz"
UNUSED_INVITE_CODES = ("DEMO24", "DEMO25")


def sid(key: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, key)


# --------------------------------------------------------------------------- timeline spec


@dataclass(frozen=True)
class Initial:
    week: int
    day: int


@dataclass(frozen=True)
class Report:
    week: int
    day: int
    symptoms: tuple[str, ...]
    zone: Zone
    alert_status: AlertStatus | None = None
    advice_uz: str | None = None
    action: tuple[DoctorActionType, str] | None = None


@dataclass(frozen=True)
class Visit:
    week: int
    day: int
    zone: Zone
    values: dict[str, Any]
    rules: tuple[dict[str, Any], ...] = ()
    alert_status: AlertStatus | None = None


@dataclass(frozen=True)
class DemoPatient:
    key: str
    full_name: str
    email: str
    phone: str
    birth_date: date
    district: str
    mahalla: str
    address: str
    pregnancy_number: int
    week: int  # gestational age today: `week` weeks + `day` days
    day: int
    invite_code: str
    multipliers: tuple[tuple[str, Decimal], ...]
    timeline: tuple[Initial | Report | Visit, ...]
    appointment: tuple[int, AppointmentStatus]  # (days from today, status)
    conditions: tuple[tuple[HealthConditionKind, str, str | None], ...] = field(default=())


def _vitals(
    bp: tuple[int, int],
    pulse: int,
    weight: str,
    fundal: str,
    fhr: int,
    hb: int,
    glucose: str,
    position: FetalPosition = FetalPosition.CEPHALIC,
    protein: UrineProtein = UrineProtein.NEGATIVE,
    notes: str | None = None,
) -> dict[str, Any]:
    return {
        "bp_systolic": bp[0],
        "bp_diastolic": bp[1],
        "pulse": pulse,
        "weight_kg": Decimal(weight),
        "fundal_height_cm": Decimal(fundal),
        "fetal_heart_rate": fhr,
        "fetal_position": position,
        "hemoglobin": hb,
        "urine_protein": protein,
        "blood_glucose": Decimal(glucose),
        "notes": notes,
    }


FIRST_PREGNANCY = ("first_pregnancy", Decimal("1.1"))
AGE_OVER_35 = ("age_over_35", Decimal("1.2"))

PATIENTS: tuple[DemoPatient, ...] = (
    DemoPatient(
        key="madina",
        full_name="Madina Karimova",
        email="madina@demo.uz",
        phone="+998900000011",
        birth_date=date(1999, 4, 12),
        district="Urganch shahri",
        mahalla="Navbahor",
        address="Navbahor MFY, 14-uy",
        pregnancy_number=2,
        week=24,
        day=3,
        invite_code="PZ4K7M",
        multipliers=(),
        conditions=(
            (HealthConditionKind.PAST_COMPLICATION, "anemia", "Oldingi homiladorlikda kamqonlik"),
        ),
        timeline=(
            Initial(17, 5),
            Visit(
                18,
                0,
                Zone.GREEN,
                _vitals(
                    (110, 70), 80, "58.0", "18.0", 148, 118, "4.5", position=FetalPosition.UNKNOWN
                ),
            ),
            Report(20, 2, ("charchash", "kongil_aynishi"), Zone.GREEN),
            Report(
                21,
                4,
                ("oyoq_shishi", "bosh_ogrigi"),
                Zone.YELLOW,
                alert_status=AlertStatus.HANDLED,
                advice_uz="Oyoqlaringizni balandroq qoʻyib dam oling va tuzni kamaytiring. "
                "Bosh ogʻrigʻi kuchaysa yoki koʻrish buzilsa, darhol shifokoringizga "
                "qoʻngʻiroq qiling.",
                action=(
                    DoctorActionType.COME_IN,
                    "Dushanba kuni ertalab klinikaga keling, qon bosimingizni oʻlchaymiz.",
                ),
            ),
            # The checkup is what lowers her back to green; a symptom report never could.
            Visit(22, 0, Zone.GREEN, _vitals((114, 72), 78, "60.1", "22.0", 144, 116, "4.6")),
            Report(23, 5, ("bel_ogrigi",), Zone.GREEN),
        ),
        appointment=(10, AppointmentStatus.PROPOSED),
    ),
    DemoPatient(
        key="nilufar",
        full_name="Nilufar Yusupova",
        email="nilufar@demo.uz",
        phone="+998900000012",
        birth_date=date(1989, 2, 3),
        district="Urganch shahri",
        mahalla="Guliston",
        address="Guliston MFY, 7-uy",
        pregnancy_number=1,
        week=31,
        day=2,
        invite_code="PZ9QX2",
        multipliers=(AGE_OVER_35, FIRST_PREGNANCY),
        timeline=(
            Initial(22, 5),
            Visit(23, 0, Zone.GREEN, _vitals((118, 76), 82, "63.5", "23.0", 146, 118, "4.7")),
            Report(25, 3, ("charchash", "uyqu_buzilishi"), Zone.GREEN),
            Visit(27, 0, Zone.GREEN, _vitals((126, 80), 84, "65.9", "27.0", 142, 116, "4.8")),
            Report(29, 1, ("bosh_ogrigi",), Zone.GREEN),
            Visit(
                31,
                0,
                Zone.YELLOW,
                _vitals(
                    (134, 84),
                    86,
                    "68.4",
                    "31.0",
                    140,
                    115,
                    "4.9",
                    notes="Sistolik bosim ketma-ket oshmoqda. Uyda kuzatish tavsiya etildi.",
                ),
                rules=(
                    {
                        # Same shape the engine emits (tests/engine/test_seed_consistency).
                        "code": "bp_systolic",
                        "stage": "clinical",
                        "zone": "yellow",
                        "value": 134,
                        "threshold": "130–139",
                        "unit": "mmHg",
                        "label_uz": "Sistolik qon bosimi",
                    },
                ),
                alert_status=AlertStatus.HANDLED,  # calm inbox at demo step 1 (badge 0)
            ),
        ),
        # "Her next appointment is in three weeks. We are telling him now." (demo step 5)
        appointment=(21, AppointmentStatus.CONFIRMED),
    ),
    DemoPatient(
        key="zulfiya",
        full_name="Zulfiya Rashidova",
        email="zulfiya@demo.uz",
        phone="+998900000013",
        birth_date=date(2001, 7, 20),
        district="Xonqa tumani",
        mahalla="Bogʻishamol",
        address="Bogʻishamol MFY, 22-uy",
        pregnancy_number=1,
        week=29,
        day=1,
        invite_code="PZ3HW8",
        multipliers=(FIRST_PREGNANCY,),
        conditions=((HealthConditionKind.ALLERGY, "penicillin", "Penitsillinga allergiya"),),
        timeline=(
            Initial(22, 6),
            Visit(24, 0, Zone.GREEN, _vitals((112, 72), 78, "55.2", "24.0", 150, 120, "4.4")),
            Report(26, 2, ("bel_ogrigi", "uyqu_buzilishi"), Zone.GREEN),
            Visit(28, 0, Zone.GREEN, _vitals((114, 74), 80, "57.6", "28.0", 146, 119, "4.5")),
            Report(28, 5, ("jigildon",), Zone.GREEN),
        ),
        appointment=(14, AppointmentStatus.CONFIRMED),
    ),
)

# --------------------------------------------------------------------------- row building


@dataclass
class SeedRows:
    """Rows per table, in FK-safe insertion order."""

    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    def add(self, table: str, row: dict[str, Any]) -> None:
        self.tables.setdefault(table, []).append(row)


TABLE_ORDER = (
    "clinic",
    "doctor",
    "patient",
    "invite_code",
    "pregnancy",
    "health_condition",
    "symptom",
    "symptom_report",
    "report_symptom",
    "checkup",
    "zone_event",
    "alert",
    "doctor_action",
    "appointment",
    "notification",
    "document",
)

# A previous visit's documents (~a month ago, already reviewed), so the doctor's
# "compare with last visit" page has something on the left when she uploads live.
# (patient key, name, doc_type, days ago, lines printed on the generated image)
DEMO_DOCUMENTS: tuple[tuple[str, str, str, int, tuple[str, ...]], ...] = (
    (
        "zulfiya",
        "lab",
        "lab",
        30,
        (
            "Urganch Oilaviy Klinikasi",
            "Umumiy qon tahlili",
            "Gemoglobin      119 g/L",
            "Leykotsitlar    6.8",
            "Qand (nahorgi)  4.5 mmol/L",
        ),
    ),
    (
        "zulfiya",
        "utt",
        "utt",
        30,
        (
            "UTT xulosasi",
            "Homila: bitta, tirik",
            "Holati: boshi bilan",
            "Yurak urishi: 146",
            "Platsenta: oldingi devorda",
        ),
    ),
    (
        "nilufar",
        "lab",
        "lab",
        29,
        (
            "Urganch Oilaviy Klinikasi",
            "Umumiy qon tahlili",
            "Gemoglobin      116 g/L",
            "Leykotsitlar    7.1",
            "Qand (nahorgi)  4.8 mmol/L",
        ),
    ),
    (
        "nilufar",
        "utt",
        "utt",
        29,
        (
            "UTT xulosasi",
            "Homila: bitta, tirik",
            "Holati: boshi bilan",
            "Yurak urishi: 142",
            "Suv miqdori: meʼyorida",
        ),
    ),
)


def document_key(pregnancy_id: uuid.UUID, name: str) -> str:
    return f"{pregnancy_id}/seed-{name}.jpg"


def _score(symptoms: tuple[str, ...], multipliers: tuple[tuple[str, Decimal], ...]) -> Decimal:
    raw = sum((WEIGHT_BY_CODE[c] for c in symptoms), Decimal(0))
    total = raw * prod((m for _, m in multipliers), start=Decimal(1))
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def build(today: date, now: datetime, password_hash: str, tz: ZoneInfo) -> SeedRows:
    rows = SeedRows()
    doctor_id = sid("doctor:demo")
    clinic_id = sid("clinic:urganch")

    # Emergency lines are fictional demo numbers.
    for key, name, district, share, emergency in (
        ("urganch", "Urganch Oilaviy Klinikasi", "Urganch shahri", "20.00", "+998622240303"),
        ("xiva", "Xiva Ona va Bola Markazi", "Xiva shahri", "15.00", "+998623750202"),
        ("hazorasp", "Hazorasp Tibbiyot Markazi", "Hazorasp tumani", "15.00", "+998625210101"),
    ):
        rows.add(
            "clinic",
            {
                "id": sid(f"clinic:{key}"),
                "name": name,
                "region": "Xorazm viloyati",
                "district": district,
                "address": None,
                "revenue_share_pct": Decimal(share),
                "emergency_phone": emergency,
            },
        )

    rows.add(
        "doctor",
        {
            "id": doctor_id,
            "clinic_id": clinic_id,
            "full_name": "Dilnoza Ahmedova",
            "email": DEMO_DOCTOR_EMAIL,
            "password_hash": password_hash,
            "phone": "+998910000001",
            "specialization": "Akusher-ginekolog",
        },
    )

    for code in UNUSED_INVITE_CODES:
        rows.add(
            "invite_code",
            {
                "id": sid(f"invite:{code}"),
                "code": code,
                "doctor_id": doctor_id,
                "used_by_patient_id": None,
                "expires_at": now + timedelta(days=30),
                "used_at": None,
            },
        )

    symptom_ids = {s["code"]: sid(f"symptom:{s['code']}") for s in SYMPTOMS}
    for order, s in enumerate(SYMPTOMS, start=1):
        rows.add("symptom", {"id": symptom_ids[s["code"]], "sort_order": order, **s})

    for p in PATIENTS:
        _build_patient(rows, p, today, now, tz, doctor_id, password_hash, symptom_ids)
    return rows


def _build_patient(
    rows: SeedRows,
    p: DemoPatient,
    today: date,
    now: datetime,
    tz: ZoneInfo,
    doctor_id: uuid.UUID,
    password_hash: str,
    symptom_ids: dict[str, uuid.UUID],
) -> None:
    lmp = today - timedelta(weeks=p.week, days=p.day)

    def at(week: int, day: int, hour: int = 10) -> datetime:
        moment = datetime.combine(lmp + timedelta(weeks=week, days=day), time(hour), tz)
        if moment > now:
            raise ValueError(f"{p.key}: timeline entry {week}w{day}d is in the future")
        return moment

    patient_id = sid(f"patient:{p.key}")
    pregnancy_id = sid(f"pregnancy:{p.key}")
    first = p.timeline[0]
    assert isinstance(first, Initial), "timeline must start with the baseline"
    joined = at(first.week, first.day, hour=9)

    rows.add(
        "patient",
        {
            "id": patient_id,
            "doctor_id": doctor_id,
            "full_name": p.full_name,
            "email": p.email,
            "password_hash": password_hash,
            "phone": p.phone,
            "birth_date": p.birth_date,
            "region": "Xorazm viloyati",
            "district": p.district,
            "mahalla": p.mahalla,
            "address": p.address,
            "subscription_status": "active",
            "consent_at": joined,
        },
    )
    rows.add(
        "invite_code",
        {
            "id": sid(f"invite:{p.invite_code}"),
            "code": p.invite_code,
            "doctor_id": doctor_id,
            "used_by_patient_id": patient_id,
            "expires_at": joined + timedelta(days=7),
            "used_at": joined,
        },
    )
    for kind, code, note in p.conditions:
        rows.add(
            "health_condition",
            {
                "id": sid(f"condition:{p.key}:{code}"),
                "patient_id": patient_id,
                "kind": kind,
                "code": code,
                "note": note,
            },
        )

    zone: Zone | None = None
    zone_at = joined
    for i, entry in enumerate(p.timeline):
        key = f"{p.key}:{i}"
        moment = at(entry.week, entry.day)
        event_id = sid(f"zone_event:{key}")
        score: Decimal | None = None
        rules: list[dict[str, Any]]

        if isinstance(entry, Initial):
            source, source_id, new_zone, rules = ZoneSource.INITIAL, None, Zone.GREEN, []
        elif isinstance(entry, Report):
            source, source_id = ZoneSource.SYMPTOM_REPORT, sid(f"report:{key}")
            score = _score(entry.symptoms, p.multipliers)
            new_zone = entry.zone
            # Design §7 safety rule: mother's input alone never lowers a zone.
            if zone is not None and new_zone.rank < zone.rank:
                raise ValueError(f"{key}: a symptom report cannot lower {zone} to {new_zone}")
            rules = [
                {
                    "code": "symptom_score",
                    "stage": "score",
                    "zone": new_zone.value,
                    "score": float(score),
                    "symptoms": list(entry.symptoms),
                    "multipliers": [{"code": c, "factor": float(f)} for c, f in p.multipliers],
                }
            ]
            rows.add(
                "symptom_report",
                {
                    "id": source_id,
                    "pregnancy_id": pregnancy_id,
                    "submitted_at": moment,
                    "computed_score": score,
                    "resulting_zone": new_zone,
                    "created_at": moment,
                },
            )
            for code in entry.symptoms:
                rows.add(
                    "report_symptom",
                    {
                        "id": sid(f"report_symptom:{key}:{code}"),
                        "symptom_report_id": source_id,
                        "symptom_id": symptom_ids[code],
                        "created_at": moment,
                    },
                )
            if entry.advice_uz:
                rows.add(
                    "notification",
                    {
                        "id": sid(f"notification:advice:{key}"),
                        "patient_id": patient_id,
                        "kind": NotificationKind.ADVICE,
                        "title_uz": "Maslahat",
                        "body_uz": entry.advice_uz,
                        "ref_id": event_id,
                        "read_at": moment + timedelta(minutes=5),
                        "created_at": moment,
                    },
                )
        else:
            source, source_id, new_zone = ZoneSource.CHECKUP, sid(f"checkup:{key}"), entry.zone
            rules = list(entry.rules)
            rows.add(
                "checkup",
                {
                    "id": source_id,
                    "pregnancy_id": pregnancy_id,
                    "doctor_id": doctor_id,
                    "performed_at": moment,
                    "created_at": moment,
                    **entry.values,
                },
            )

        rows.add(
            "zone_event",
            {
                "id": event_id,
                "pregnancy_id": pregnancy_id,
                "from_zone": zone,
                "to_zone": new_zone,
                "source": source,
                "source_id": source_id,
                "triggered_rules": rules,
                "score": score,
                "explanation_uz": None,
                "created_at": moment,
            },
        )

        alert_status = getattr(entry, "alert_status", None)
        if new_zone in (Zone.YELLOW, Zone.RED) and alert_status is not None:
            alert_id = sid(f"alert:{key}")
            rows.add(
                "alert",
                {
                    "id": alert_id,
                    "kind": AlertKind.ZONE_RED if new_zone is Zone.RED else AlertKind.ZONE_YELLOW,
                    "zone_event_id": event_id,
                    "appointment_id": None,
                    "pregnancy_id": pregnancy_id,
                    "doctor_id": doctor_id,
                    "status": alert_status,
                    "seen_at": moment + timedelta(minutes=40),
                    "handled_at": (
                        moment + timedelta(hours=2) if alert_status is AlertStatus.HANDLED else None
                    ),
                    "reminder_sent_at": None,
                    "created_at": moment,
                },
            )
            action = getattr(entry, "action", None)
            if action is not None:
                action_id = sid(f"doctor_action:{key}")
                acted = moment + timedelta(hours=1)
                rows.add(
                    "doctor_action",
                    {
                        "id": action_id,
                        "alert_id": alert_id,
                        "pregnancy_id": pregnancy_id,
                        "doctor_id": doctor_id,
                        "action_type": action[0],
                        "message_uz": action[1],
                        "created_at": acted,
                    },
                )
                rows.add(
                    "notification",
                    {
                        "id": sid(f"notification:action:{key}"),
                        "patient_id": patient_id,
                        "kind": NotificationKind.DOCTOR_ACTION,
                        "title_uz": "Shifokordan xabar",
                        "body_uz": action[1],
                        "ref_id": action_id,
                        "read_at": acted + timedelta(minutes=10),
                        "created_at": acted,
                    },
                )

        zone, zone_at = new_zone, moment

    rows.add(
        "pregnancy",
        {
            "id": pregnancy_id,
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "pregnancy_number": p.pregnancy_number,
            "lmp_date": lmp,
            "due_date": lmp + timedelta(days=280),
            "current_zone": zone,
            "zone_updated_at": zone_at,
            "status": "active",
            "closed_at": None,
            "created_at": joined,
        },
    )

    for patient_key, name, doc_type, days_ago, _ in DEMO_DOCUMENTS:
        if patient_key != p.key:
            continue
        uploaded = now - timedelta(days=days_ago)
        rows.add("document", {
            "id": sid(f"document:{p.key}:{name}"), "pregnancy_id": pregnancy_id,
            "file_url": document_key(pregnancy_id, name), "doc_type": doc_type,
            "is_handwritten": None, "ocr_status": "stored", "extracted_values": None,
            "uploaded_at": uploaded, "reviewed_at": uploaded + timedelta(hours=5),
            "created_at": uploaded,
        })  # fmt: skip

    days_ahead, status = p.appointment
    appointment_id = sid(f"appointment:{p.key}")
    proposed = now - timedelta(days=1)
    rows.add(
        "appointment",
        {
            "id": appointment_id,
            "pregnancy_id": pregnancy_id,
            "doctor_id": doctor_id,
            "proposed_at": proposed,
            "scheduled_for": datetime.combine(today + timedelta(days=days_ahead), time(10), tz),
            "status": status,
            "responded_at": proposed + timedelta(hours=3)
            if status is not AppointmentStatus.PROPOSED
            else None,
        },
    )
    if status is AppointmentStatus.PROPOSED:
        rows.add(
            "notification",
            {
                "id": sid(f"notification:appointment:{p.key}"),
                "patient_id": patient_id,
                "kind": NotificationKind.APPOINTMENT_PROPOSAL,
                "title_uz": "Qabulga taklif",
                "body_uz": "Shifokoringiz sizni qabulga taklif qildi. Iltimos, tasdiqlang.",
                "ref_id": appointment_id,
                "read_at": None,
                "created_at": proposed,
            },
        )
