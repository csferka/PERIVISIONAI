import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import (
    HealthConditionKind,
    PregnancyStatus,
    SubscriptionStatus,
    Zone,
)


class Patient(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "patient"

    # Null until she redeems an invite code.
    doctor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="RESTRICT"), index=True
    )
    full_name: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    birth_date: Mapped[date | None] = mapped_column(Date)
    region: Mapped[str | None] = mapped_column(String(120))
    district: Mapped[str | None] = mapped_column(String(120))
    mahalla: Mapped[str | None] = mapped_column(String(160))
    address: Mapped[str | None] = mapped_column(String(500))
    subscription_status: Mapped[SubscriptionStatus] = mapped_column(
        str_enum(SubscriptionStatus, "subscription_status"),
        server_default=SubscriptionStatus.TRIAL.value,
    )
    # Medical data: record when she agreed (design §5).
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Separate opt-in for sending audio/document content to an external AI provider.
    ai_processing_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ai_processing_revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Pregnancy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "pregnancy"
    __table_args__ = (
        # Many pregnancies over time, but at most one active per patient.
        Index(
            "uq_pregnancy_one_active_per_patient",
            "patient_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        # Design §8: the patient list filters/sorts on this.
        Index("ix_pregnancy_doctor_id_current_zone", "doctor_id", "current_zone"),
        CheckConstraint("pregnancy_number >= 1", name="pregnancy_number_positive"),
        CheckConstraint("due_date > lmp_date", name="due_after_lmp"),
    )

    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id", ondelete="CASCADE")
    )
    # Copied from patient.doctor_id at creation so the zone-sorted list needs no join (design §8).
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="RESTRICT")
    )
    pregnancy_number: Mapped[int] = mapped_column(SmallInteger)
    lmp_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    # Cache of the newest zone_event.to_zone; zone_event is the source of truth.
    current_zone: Mapped[Zone] = mapped_column(
        str_enum(Zone, "zone"), server_default=Zone.GREEN.value
    )
    zone_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    status: Mapped[PregnancyStatus] = mapped_column(
        str_enum(PregnancyStatus, "pregnancy_status"),
        server_default=PregnancyStatus.ACTIVE.value,
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class HealthCondition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "health_condition"
    __table_args__ = (UniqueConstraint("patient_id", "kind", "code"),)

    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[HealthConditionKind] = mapped_column(
        str_enum(HealthConditionKind, "health_condition_kind")
    )
    # Machine code the engine's profile multipliers key on, e.g. "chronic_hypertension".
    code: Mapped[str] = mapped_column(String(80))
    note: Mapped[str | None] = mapped_column(String(500))
