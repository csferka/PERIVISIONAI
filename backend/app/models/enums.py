from enum import StrEnum

# Zone has a single definition in the engine (which must not import models); re-exported here.
from app.engine.types import Zone  # noqa: F401


class PregnancyStatus(StrEnum):
    ACTIVE = "active"
    CLOSED = "closed"


class SubscriptionStatus(StrEnum):
    # No payment gateway is built (design §1); the field exists so the model is demonstrable.
    TRIAL = "trial"
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class HealthConditionKind(StrEnum):
    CHRONIC = "chronic"
    PAST_COMPLICATION = "past_complication"
    ALLERGY = "allergy"  # M4 lists allergies; the ERD's kind column only had the first two.


class ZoneSource(StrEnum):
    INITIAL = "initial"  # baseline written when a pregnancy is created, so no zone is unexplained
    SYMPTOM_REPORT = "symptom_report"
    CHECKUP = "checkup"


class AlertKind(StrEnum):
    ZONE_RED = "zone_red"
    ZONE_YELLOW = "zone_yellow"
    SCORING_FAILED = "scoring_failed"
    APPOINTMENT_DECLINED = "appointment_declined"
    DOCUMENTS_UPLOADED = "documents_uploaded"  # review + compare with the previous visit
    REPORT_NOTE = "report_note"  # free-text symptom context requires a doctor's review


class AlertStatus(StrEnum):
    NEW = "new"
    SEEN = "seen"
    HANDLED = "handled"


class DoctorActionType(StrEnum):
    COME_IN = "come_in"
    REPEAT_TEST = "repeat_test"
    REST = "rest"


class AppointmentStatus(StrEnum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    DECLINED = "declined"
    DONE = "done"


class DocumentType(StrEnum):
    BOOKLET = "booklet"
    LAB = "lab"
    UTT = "utt"


class OcrStatus(StrEnum):
    STORED = "stored"  # OCR switched off: kept for the doctor to read and compare
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    SKIPPED_HANDWRITTEN = "skipped_handwritten"
    FAILED = "failed"


class UrineProtein(StrEnum):
    NEGATIVE = "negative"
    TRACE = "trace"
    PLUS_1 = "1+"
    PLUS_2 = "2+"
    PLUS_3 = "3+"


class FetalPosition(StrEnum):
    CEPHALIC = "cephalic"
    BREECH = "breech"
    TRANSVERSE = "transverse"
    UNKNOWN = "unknown"


class UserType(StrEnum):
    PATIENT = "patient"
    DOCTOR = "doctor"


class NotificationKind(StrEnum):
    ADVICE = "advice"
    DOCTOR_ACTION = "doctor_action"
    APPOINTMENT_PROPOSAL = "appointment_proposal"
