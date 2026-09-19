"""document review: reviewed_at, OCR 'stored' status, 'documents_uploaded' alerts

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-19

Enum values live in CHECK constraints (see db/base.str_enum); autogenerate does not
detect new values, so the constraints are rewritten here by hand.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OCR_OLD = ("pending", "processing", "done", "skipped_handwritten", "failed")
OCR_NEW = ("stored", *OCR_OLD)
KIND_OLD = ("zone_red", "zone_yellow", "scoring_failed", "appointment_declined")
KIND_NEW = (*KIND_OLD, "documents_uploaded")


def _check(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _swap(table: str, name: str, column: str, values: tuple[str, ...]) -> None:
    # op.f(): the name is already final; don't run it through the naming convention again.
    op.drop_constraint(op.f(name), table, type_="check")
    op.create_check_constraint(op.f(name), table, _check(column, values))


def upgrade() -> None:
    op.add_column("document", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    _swap("document", "ck_document_ocr_status", "ocr_status", OCR_NEW)
    _swap("alert", "ck_alert_alert_kind", "kind", KIND_NEW)


def downgrade() -> None:
    op.execute("UPDATE document SET ocr_status = 'skipped_handwritten' WHERE ocr_status = 'stored'")
    op.execute("DELETE FROM alert WHERE kind = 'documents_uploaded'")
    _swap("alert", "ck_alert_alert_kind", "kind", KIND_OLD)
    _swap("document", "ck_document_ocr_status", "ocr_status", OCR_OLD)
    op.drop_column("document", "reviewed_at")
