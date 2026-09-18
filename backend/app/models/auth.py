import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import UserType


class RefreshToken(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stored hashed so a database leak does not hand over sessions (design §11)."""

    __tablename__ = "refresh_token"
    __table_args__ = (Index("ix_refresh_token_user_id_user_type", "user_id", "user_type"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    user_type: Mapped[UserType] = mapped_column(str_enum(UserType, "user_type"))
    token_hash: Mapped[str] = mapped_column(String(128), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
