import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import DocumentType, OcrStatus, UserType


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Supporting evidence only. OCR values are reference data and never move a zone."""

    __tablename__ = "document"

    pregnancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pregnancy.id", ondelete="CASCADE"), index=True
    )
    file_url: Mapped[str] = mapped_column(String(1000))  # object key in MinIO/S3
    doc_type: Mapped[DocumentType] = mapped_column(str_enum(DocumentType, "document_type"))
    is_handwritten: Mapped[bool | None] = mapped_column(Boolean)  # null until the worker decides
    ocr_status: Mapped[OcrStatus] = mapped_column(
        str_enum(OcrStatus, "ocr_status"), server_default=OcrStatus.PENDING.value
    )
    extracted_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Set when the doctor presses "Koʻrib chiqdim" on the comparison page.
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WeekContent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "week_content"
    __table_args__ = (CheckConstraint("week_number BETWEEN 1 AND 42", name="week_in_range"),)

    week_number: Mapped[int] = mapped_column(SmallInteger, unique=True)
    title_uz: Mapped[str] = mapped_column(String(255))
    body_uz: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(1000))


class DeviceToken(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "device_token"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    user_type: Mapped[UserType] = mapped_column(str_enum(UserType, "user_type"))
    fcm_token: Mapped[str] = mapped_column(String(512), unique=True)
    platform: Mapped[str] = mapped_column(String(16))
