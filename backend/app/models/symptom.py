import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import Zone


class Symptom(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A table, not an enum, so weights can be retuned without a deploy (design §8)."""

    __tablename__ = "symptom"

    code: Mapped[str] = mapped_column(String(80), unique=True)
    label_uz: Mapped[str] = mapped_column(String(255))
    emoji: Mapped[str | None] = mapped_column(String(16))
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    is_red_flag: Mapped[bool] = mapped_column(server_default="false")
    # Gestational-week window (inclusive) in which a red-flag symptom fires instant Red.
    # Outside the window it only contributes `weight` to the score.
    min_week: Mapped[int | None] = mapped_column(SmallInteger)
    max_week: Mapped[int | None] = mapped_column(SmallInteger)
    sort_order: Mapped[int] = mapped_column(SmallInteger)


class SymptomReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "symptom_report"
    __table_args__ = (
        Index("ix_symptom_report_pregnancy_id_submitted_at", "pregnancy_id", "submitted_at"),
    )

    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE")
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # computed_score is null when a red flag short-circuited scoring (zone is then red).
    # resulting_zone is null only when scoring failed: previous zone kept, doctor alerted.
    computed_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    resulting_zone: Mapped[Zone | None] = mapped_column(str_enum(Zone, "zone"))
    # Patient-confirmed speech transcript/note. Rules use only selected symptom IDs.
    patient_note: Mapped[str | None] = mapped_column(Text)


class ReportSymptom(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "report_symptom"
    __table_args__ = (UniqueConstraint("symptom_report_id", "symptom_id"),)

    symptom_report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("symptom_report.id", ondelete="CASCADE"), index=True
    )
    symptom_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("symptom.id", ondelete="RESTRICT"), index=True
    )
