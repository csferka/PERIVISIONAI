import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Clinic(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A record a doctor picks at registration — not an account (design §3)."""

    __tablename__ = "clinic"

    name: Mapped[str] = mapped_column(String(255))
    region: Mapped[str] = mapped_column(String(120))
    district: Mapped[str | None] = mapped_column(String(120))
    address: Mapped[str | None] = mapped_column(String(500))
    # 24/7 line the mother can call any time from her app (her "Shoshilinch aloqa").
    emergency_phone: Mapped[str | None] = mapped_column(String(32))
    revenue_share_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="0")


class Doctor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "doctor"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clinic.id", ondelete="RESTRICT"), index=True
    )
    full_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(32))
    specialization: Mapped[str | None] = mapped_column(String(120))


class InviteCode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Single-use; binds the redeeming patient to `doctor_id` (design §5, flow A)."""

    __tablename__ = "invite_code"

    code: Mapped[str] = mapped_column(String(16), unique=True)
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor.id", ondelete="CASCADE"), index=True
    )
    used_by_patient_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id", ondelete="SET NULL"), unique=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
