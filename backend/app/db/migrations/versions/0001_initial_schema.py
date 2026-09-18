"""initial schema: all design §8 tables plus notification and refresh_token

Revision ID: 0001
Revises:
Create Date: 2026-09-19 00:53:05.775946
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clinic",
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("region", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column(
            "revenue_share_pct",
            sa.Numeric(precision=5, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinic")),
    )
    op.create_table(
        "device_token",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column(
            "user_type",
            sa.Enum(
                "patient",
                "doctor",
                name="user_type",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("fcm_token", sa.String(length=512), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_token")),
        sa.UniqueConstraint("fcm_token", name=op.f("uq_device_token_fcm_token")),
    )
    op.create_index(op.f("ix_device_token_user_id"), "device_token", ["user_id"], unique=False)
    op.create_table(
        "refresh_token",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column(
            "user_type",
            sa.Enum(
                "patient",
                "doctor",
                name="user_type",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_token")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_token_token_hash")),
    )
    op.create_index(
        "ix_refresh_token_user_id_user_type",
        "refresh_token",
        ["user_id", "user_type"],
        unique=False,
    )
    op.create_table(
        "symptom",
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("label_uz", sa.String(length=255), nullable=False),
        sa.Column("emoji", sa.String(length=16), nullable=True),
        sa.Column("weight", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("is_red_flag", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("min_week", sa.SmallInteger(), nullable=True),
        sa.Column("max_week", sa.SmallInteger(), nullable=True),
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_symptom")),
        sa.UniqueConstraint("code", name=op.f("uq_symptom_code")),
    )
    op.create_table(
        "week_content",
        sa.Column("week_number", sa.SmallInteger(), nullable=False),
        sa.Column("title_uz", sa.String(length=255), nullable=False),
        sa.Column("body_uz", sa.Text(), nullable=False),
        sa.Column("image_url", sa.String(length=1000), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "week_number BETWEEN 1 AND 42", name=op.f("ck_week_content_week_in_range")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_week_content")),
        sa.UniqueConstraint("week_number", name=op.f("uq_week_content_week_number")),
    )
    op.create_table(
        "doctor",
        sa.Column("clinic_id", sa.UUID(), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("specialization", sa.String(length=120), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinic.id"],
            name=op.f("fk_doctor_clinic_id_clinic"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_doctor")),
        sa.UniqueConstraint("email", name=op.f("uq_doctor_email")),
    )
    op.create_index(op.f("ix_doctor_clinic_id"), "doctor", ["clinic_id"], unique=False)
    op.create_table(
        "patient",
        sa.Column("doctor_id", sa.UUID(), nullable=True),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("region", sa.String(length=120), nullable=True),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("mahalla", sa.String(length=160), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column(
            "subscription_status",
            sa.Enum(
                "trial",
                "active",
                "expired",
                "cancelled",
                name="subscription_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="trial",
            nullable=False,
        ),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.id"],
            name=op.f("fk_patient_doctor_id_doctor"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient")),
        sa.UniqueConstraint("email", name=op.f("uq_patient_email")),
    )
    op.create_index(op.f("ix_patient_doctor_id"), "patient", ["doctor_id"], unique=False)
    op.create_table(
        "health_condition",
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "chronic",
                "past_complication",
                "allergy",
                name="health_condition_kind",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient.id"],
            name=op.f("fk_health_condition_patient_id_patient"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_health_condition")),
        sa.UniqueConstraint(
            "patient_id", "kind", "code", name=op.f("uq_health_condition_patient_id_kind_code")
        ),
    )
    op.create_index(
        op.f("ix_health_condition_patient_id"), "health_condition", ["patient_id"], unique=False
    )
    op.create_table(
        "invite_code",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("used_by_patient_id", sa.UUID(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.id"],
            name=op.f("fk_invite_code_doctor_id_doctor"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["used_by_patient_id"],
            ["patient.id"],
            name=op.f("fk_invite_code_used_by_patient_id_patient"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invite_code")),
        sa.UniqueConstraint("code", name=op.f("uq_invite_code_code")),
        sa.UniqueConstraint("used_by_patient_id", name=op.f("uq_invite_code_used_by_patient_id")),
    )
    op.create_index(op.f("ix_invite_code_doctor_id"), "invite_code", ["doctor_id"], unique=False)
    op.create_table(
        "notification",
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "advice",
                "doctor_action",
                "appointment_proposal",
                name="notification_kind",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("title_uz", sa.String(length=255), nullable=False),
        sa.Column("body_uz", sa.Text(), nullable=False),
        sa.Column("ref_id", sa.UUID(), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient.id"],
            name=op.f("fk_notification_patient_id_patient"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification")),
    )
    op.create_index(
        "ix_notification_patient_id_created_at",
        "notification",
        ["patient_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "pregnancy",
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("pregnancy_number", sa.SmallInteger(), nullable=False),
        sa.Column("lmp_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column(
            "current_zone",
            sa.Enum(
                "green",
                "yellow",
                "red",
                name="zone",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="green",
            nullable=False,
        ),
        sa.Column(
            "zone_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "closed",
                name="pregnancy_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="active",
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("due_date > lmp_date", name=op.f("ck_pregnancy_due_after_lmp")),
        sa.CheckConstraint(
            "pregnancy_number >= 1", name=op.f("ck_pregnancy_pregnancy_number_positive")
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.id"],
            name=op.f("fk_pregnancy_doctor_id_doctor"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient.id"],
            name=op.f("fk_pregnancy_patient_id_patient"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pregnancy")),
    )
    op.create_index(
        "ix_pregnancy_doctor_id_current_zone",
        "pregnancy",
        ["doctor_id", "current_zone"],
        unique=False,
    )
    op.create_index(
        "uq_pregnancy_one_active_per_patient",
        "pregnancy",
        ["patient_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "appointment",
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("proposed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "proposed",
                "confirmed",
                "declined",
                "done",
                name="appointment_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="proposed",
            nullable=False,
        ),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.id"],
            name=op.f("fk_appointment_doctor_id_doctor"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_appointment_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_appointment")),
    )
    op.create_index(op.f("ix_appointment_doctor_id"), "appointment", ["doctor_id"], unique=False)
    op.create_index(
        op.f("ix_appointment_pregnancy_id"), "appointment", ["pregnancy_id"], unique=False
    )
    op.create_table(
        "checkup",
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("bp_systolic", sa.SmallInteger(), nullable=True),
        sa.Column("bp_diastolic", sa.SmallInteger(), nullable=True),
        sa.Column("pulse", sa.SmallInteger(), nullable=True),
        sa.Column("weight_kg", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("fundal_height_cm", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("fetal_heart_rate", sa.SmallInteger(), nullable=True),
        sa.Column(
            "fetal_position",
            sa.Enum(
                "cephalic",
                "breech",
                "transverse",
                "unknown",
                name="fetal_position",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column("hemoglobin", sa.SmallInteger(), nullable=True),
        sa.Column(
            "urine_protein",
            sa.Enum(
                "negative",
                "trace",
                "1+",
                "2+",
                "3+",
                name="urine_protein",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column("blood_glucose", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("performed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.id"],
            name=op.f("fk_checkup_doctor_id_doctor"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_checkup_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checkup")),
    )
    op.create_index(op.f("ix_checkup_doctor_id"), "checkup", ["doctor_id"], unique=False)
    op.create_index(
        "ix_checkup_pregnancy_id_performed_at",
        "checkup",
        ["pregnancy_id", "performed_at"],
        unique=False,
    )
    op.create_table(
        "document",
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column("file_url", sa.String(length=1000), nullable=False),
        sa.Column(
            "doc_type",
            sa.Enum(
                "booklet",
                "lab",
                "utt",
                name="document_type",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("is_handwritten", sa.Boolean(), nullable=True),
        sa.Column(
            "ocr_status",
            sa.Enum(
                "pending",
                "processing",
                "done",
                "skipped_handwritten",
                "failed",
                name="ocr_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("extracted_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_document_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document")),
    )
    op.create_index(op.f("ix_document_pregnancy_id"), "document", ["pregnancy_id"], unique=False)
    op.create_table(
        "symptom_report",
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("computed_score", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column(
            "resulting_zone",
            sa.Enum(
                "green",
                "yellow",
                "red",
                name="zone",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_symptom_report_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_symptom_report")),
    )
    op.create_index(
        "ix_symptom_report_pregnancy_id_submitted_at",
        "symptom_report",
        ["pregnancy_id", "submitted_at"],
        unique=False,
    )
    op.create_table(
        "zone_event",
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column(
            "from_zone",
            sa.Enum(
                "green",
                "yellow",
                "red",
                name="from_zone",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column(
            "to_zone",
            sa.Enum(
                "green",
                "yellow",
                "red",
                name="to_zone",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.Enum(
                "initial",
                "symptom_report",
                "checkup",
                name="zone_source",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("source_id", sa.UUID(), nullable=True),
        sa.Column(
            "triggered_rules",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("score", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("explanation_uz", sa.Text(), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_zone_event_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_zone_event")),
    )
    op.create_index(
        "ix_zone_event_pregnancy_id_created_at",
        "zone_event",
        ["pregnancy_id", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "alert",
        sa.Column(
            "kind",
            sa.Enum(
                "zone_red",
                "zone_yellow",
                "scoring_failed",
                "appointment_declined",
                name="alert_kind",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("zone_event_id", sa.UUID(), nullable=True),
        sa.Column("appointment_id", sa.UUID(), nullable=True),
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "new",
                "seen",
                "handled",
                name="alert_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="new",
            nullable=False,
        ),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminder_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind <> 'appointment_declined' OR appointment_id IS NOT NULL",
            name=op.f("ck_alert_declined_alert_has_appointment"),
        ),
        sa.CheckConstraint(
            "kind NOT IN ('zone_red', 'zone_yellow') OR zone_event_id IS NOT NULL",
            name=op.f("ck_alert_zone_alert_has_event"),
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"],
            ["appointment.id"],
            name=op.f("fk_alert_appointment_id_appointment"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"], ["doctor.id"], name=op.f("fk_alert_doctor_id_doctor"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_alert_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["zone_event_id"],
            ["zone_event.id"],
            name=op.f("fk_alert_zone_event_id_zone_event"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alert")),
        sa.UniqueConstraint("zone_event_id", name=op.f("uq_alert_zone_event_id")),
    )
    op.create_index("ix_alert_doctor_id_status", "alert", ["doctor_id", "status"], unique=False)
    op.create_index(op.f("ix_alert_pregnancy_id"), "alert", ["pregnancy_id"], unique=False)
    op.create_table(
        "report_symptom",
        sa.Column("symptom_report_id", sa.UUID(), nullable=False),
        sa.Column("symptom_id", sa.UUID(), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["symptom_id"],
            ["symptom.id"],
            name=op.f("fk_report_symptom_symptom_id_symptom"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["symptom_report_id"],
            ["symptom_report.id"],
            name=op.f("fk_report_symptom_symptom_report_id_symptom_report"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_symptom")),
        sa.UniqueConstraint(
            "symptom_report_id",
            "symptom_id",
            name=op.f("uq_report_symptom_symptom_report_id_symptom_id"),
        ),
    )
    op.create_index(
        op.f("ix_report_symptom_symptom_id"), "report_symptom", ["symptom_id"], unique=False
    )
    op.create_index(
        op.f("ix_report_symptom_symptom_report_id"),
        "report_symptom",
        ["symptom_report_id"],
        unique=False,
    )
    op.create_table(
        "doctor_action",
        sa.Column("alert_id", sa.UUID(), nullable=True),
        sa.Column("pregnancy_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column(
            "action_type",
            sa.Enum(
                "come_in",
                "repeat_test",
                "rest",
                name="doctor_action_type",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("message_uz", sa.Text(), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["alert_id"],
            ["alert.id"],
            name=op.f("fk_doctor_action_alert_id_alert"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.id"],
            name=op.f("fk_doctor_action_doctor_id_doctor"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancy.id"],
            name=op.f("fk_doctor_action_pregnancy_id_pregnancy"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_doctor_action")),
    )
    op.create_index(op.f("ix_doctor_action_alert_id"), "doctor_action", ["alert_id"], unique=False)
    op.create_index(
        op.f("ix_doctor_action_pregnancy_id"), "doctor_action", ["pregnancy_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_doctor_action_pregnancy_id"), table_name="doctor_action")
    op.drop_index(op.f("ix_doctor_action_alert_id"), table_name="doctor_action")
    op.drop_table("doctor_action")
    op.drop_index(op.f("ix_report_symptom_symptom_report_id"), table_name="report_symptom")
    op.drop_index(op.f("ix_report_symptom_symptom_id"), table_name="report_symptom")
    op.drop_table("report_symptom")
    op.drop_index(op.f("ix_alert_pregnancy_id"), table_name="alert")
    op.drop_index("ix_alert_doctor_id_status", table_name="alert")
    op.drop_table("alert")
    op.drop_index("ix_zone_event_pregnancy_id_created_at", table_name="zone_event")
    op.drop_table("zone_event")
    op.drop_index("ix_symptom_report_pregnancy_id_submitted_at", table_name="symptom_report")
    op.drop_table("symptom_report")
    op.drop_index(op.f("ix_document_pregnancy_id"), table_name="document")
    op.drop_table("document")
    op.drop_index("ix_checkup_pregnancy_id_performed_at", table_name="checkup")
    op.drop_index(op.f("ix_checkup_doctor_id"), table_name="checkup")
    op.drop_table("checkup")
    op.drop_index(op.f("ix_appointment_pregnancy_id"), table_name="appointment")
    op.drop_index(op.f("ix_appointment_doctor_id"), table_name="appointment")
    op.drop_table("appointment")
    op.drop_index(
        "uq_pregnancy_one_active_per_patient",
        table_name="pregnancy",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_index("ix_pregnancy_doctor_id_current_zone", table_name="pregnancy")
    op.drop_table("pregnancy")
    op.drop_index("ix_notification_patient_id_created_at", table_name="notification")
    op.drop_table("notification")
    op.drop_index(op.f("ix_invite_code_doctor_id"), table_name="invite_code")
    op.drop_table("invite_code")
    op.drop_index(op.f("ix_health_condition_patient_id"), table_name="health_condition")
    op.drop_table("health_condition")
    op.drop_index(op.f("ix_patient_doctor_id"), table_name="patient")
    op.drop_table("patient")
    op.drop_index(op.f("ix_doctor_clinic_id"), table_name="doctor")
    op.drop_table("doctor")
    op.drop_table("week_content")
    op.drop_table("symptom")
    op.drop_index("ix_refresh_token_user_id_user_type", table_name="refresh_token")
    op.drop_table("refresh_token")
    op.drop_index(op.f("ix_device_token_user_id"), table_name="device_token")
    op.drop_table("device_token")
    op.drop_table("clinic")
