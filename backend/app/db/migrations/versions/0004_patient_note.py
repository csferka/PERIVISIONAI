"""Save patient-confirmed voice transcript with the symptom report.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIND_OLD = (
    "zone_red",
    "zone_yellow",
    "scoring_failed",
    "appointment_declined",
    "documents_uploaded",
)
KIND_NEW = (*KIND_OLD, "report_note")


def _alert_kind_constraint(values: tuple[str, ...]) -> None:
    op.drop_constraint(op.f("ck_alert_alert_kind"), "alert", type_="check")
    allowed = ", ".join(repr(value) for value in values)
    op.create_check_constraint(op.f("ck_alert_alert_kind"), "alert", f"kind IN ({allowed})")


def upgrade() -> None:
    op.add_column("symptom_report", sa.Column("patient_note", sa.Text(), nullable=True))
    op.add_column("patient", sa.Column("ai_processing_consent_at", sa.DateTime(timezone=True)))
    op.add_column("patient", sa.Column("ai_processing_revoked_at", sa.DateTime(timezone=True)))
    _alert_kind_constraint(KIND_NEW)


def downgrade() -> None:
    op.execute("DELETE FROM alert WHERE kind = 'report_note'")
    _alert_kind_constraint(KIND_OLD)
    op.drop_column("patient", "ai_processing_revoked_at")
    op.drop_column("patient", "ai_processing_consent_at")
    op.drop_column("symptom_report", "patient_note")
