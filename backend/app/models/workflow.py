import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import (
    AlertKind,
    AlertStatus,
    AppointmentStatus,
    DoctorActionType,
    NotificationKind,
)


class Alert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "alert"
    __table_args__ = (
        Index("ix_alert_doctor_id_status", "doctor_id", "status"),  # design §8
        CheckConstraint(
            "kind NOT IN ('zone_red', 'zone_yellow') OR zone_event_id IS NOT NULL",
            name="zone_alert_has_event",
        ),
        CheckConstraint(
            "kind <> 'appointment_declined' OR appointment_id IS NOT NULL",
            name="declined_alert_has_appointment",
        ),
    )

    kind: Mapped[AlertKind] = mapped_column(str_enum(AlertKind, "alert_kind"))
    zone_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("zone_event.id", ondelete="CASCADE"), unique=True
    )
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appointment.id", ondelete="CASCADE")
    )
    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="CASCADE")
    )
    status: Mapped[AlertStatus] = mapped_column(
        str_enum(AlertStatus, "alert_status"), server_default=AlertStatus.NEW.value
    )
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DoctorAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "doctor_action"

    # Optional: "Chora yuborish" on the patient page can act without an alert.
    alert_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("alert.id", ondelete="SET NULL"), index=True
    )
    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="RESTRICT")
    )
    action_type: Mapped[DoctorActionType] = mapped_column(
        str_enum(DoctorActionType, "doctor_action_type")
    )
    message_uz: Mapped[str] = mapped_column(Text)


class Appointment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "appointment"

    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="RESTRICT"), index=True
    )
    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[AppointmentStatus] = mapped_column(
        str_enum(AppointmentStatus, "appointment_status"),
        server_default=AppointmentStatus.PROPOSED.value,
    )
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The mother's inbox (Xabarlar); backs GET /notifications. Not in the ERD."""

    __tablename__ = "notification"
    __table_args__ = (Index("ix_notification_patient_id_created_at", "patient_id", "created_at"),)

    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id", ondelete="CASCADE")
    )
    kind: Mapped[NotificationKind] = mapped_column(str_enum(NotificationKind, "notification_kind"))
    title_uz: Mapped[str] = mapped_column(String(255))
    body_uz: Mapped[str] = mapped_column(Text)
    # The row it points at (doctor_action / appointment / zone_event), if any.
    ref_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
