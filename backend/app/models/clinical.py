import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, SmallInteger, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import FetalPosition, UrineProtein, Zone, ZoneSource


class Checkup(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Doctor-entered measurements — the most trusted data in the system."""

    __tablename__ = "checkup"
    __table_args__ = (
        Index("ix_checkup_pregnancy_id_performed_at", "pregnancy_id", "performed_at"),
    )

    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE")
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="RESTRICT"), index=True
    )
    # Every measurement is optional: a doctor may not take all ten at every visit.
    bp_systolic: Mapped[int | None] = mapped_column(SmallInteger)  # mmHg
    bp_diastolic: Mapped[int | None] = mapped_column(SmallInteger)  # mmHg
    pulse: Mapped[int | None] = mapped_column(SmallInteger)  # bpm
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    fundal_height_cm: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    fetal_heart_rate: Mapped[int | None] = mapped_column(SmallInteger)  # bpm
    fetal_position: Mapped[FetalPosition | None] = mapped_column(
        str_enum(FetalPosition, "fetal_position")
    )
    hemoglobin: Mapped[int | None] = mapped_column(SmallInteger)  # g/L
    urine_protein: Mapped[UrineProtein | None] = mapped_column(
        str_enum(UrineProtein, "urine_protein")
    )
    blood_glucose: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))  # fasting, mmol/L
    notes: Mapped[str | None] = mapped_column(Text)
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ZoneEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only audit of every zone evaluation, including ones that left the zone unchanged.

    Stores the fired rules and raw score so any decision can be audited (design §7).
    """

    __tablename__ = "zone_event"
    __table_args__ = (
        Index(
            "ix_zone_event_pregnancy_id_created_at",
            "pregnancy_id",
            text("created_at DESC"),
        ),
    )

    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE")
    )
    from_zone: Mapped[Zone | None] = mapped_column(str_enum(Zone, "from_zone"))
    to_zone: Mapped[Zone] = mapped_column(str_enum(Zone, "to_zone"))
    source: Mapped[ZoneSource] = mapped_column(str_enum(ZoneSource, "zone_source"))
    # symptom_report.id or checkup.id; null for the initial baseline.
    source_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    triggered_rules: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    # Written later by the LLM worker; never influences the zone.
    explanation_uz: Mapped[str | None] = mapped_column(Text)
