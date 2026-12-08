"""Add complaints, complaint_messages, complaint_history, student_feedbacks, and user_notifications tables

Revision ID: 0003_complaints_and_feedback
Revises: 0002_expand_menu_fields
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_complaints_and_feedback"
down_revision: Union[str, None] = "0002_expand_menu_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())

    if "complaints" not in existing_tables:
        op.create_table(
            "complaints",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("complaint_code", sa.String(length=40), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=True),
            sa.Column("assigned_staff_id", sa.Integer(), nullable=True),
            sa.Column("category", sa.String(length=40), nullable=False),
            sa.Column("subject", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("attachment_url", sa.String(length=500), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="SUBMITTED"),
            sa.Column("admin_response", sa.Text(), nullable=True),
            sa.Column("resolution_notes", sa.Text(), nullable=True),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["assigned_staff_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_complaints_complaint_code", "complaints", ["complaint_code"], unique=True)
        op.create_index("ix_complaints_student_id", "complaints", ["student_id"])
        op.create_index("ix_complaints_order_id", "complaints", ["order_id"])
        op.create_index("ix_complaints_assigned_staff_id", "complaints", ["assigned_staff_id"])
        op.create_index("ix_complaints_category", "complaints", ["category"])
        op.create_index("ix_complaints_status", "complaints", ["status"])
        op.create_index("ix_complaints_created_at", "complaints", ["created_at"])
        op.create_index("ix_complaints_student_created", "complaints", ["student_id", "created_at"])
        op.create_index("ix_complaints_status_category", "complaints", ["status", "category"])
        op.create_index("ix_complaints_assigned_status", "complaints", ["assigned_staff_id", "status"])

    if "complaint_messages" not in existing_tables:
        op.create_table(
            "complaint_messages",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("complaint_id", sa.Integer(), nullable=False),
            sa.Column("sender_id", sa.Integer(), nullable=False),
            sa.Column("sender_role", sa.String(length=20), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_complaint_messages_complaint_id", "complaint_messages", ["complaint_id"])
        op.create_index(
            "ix_complaint_messages_complaint_time", "complaint_messages", ["complaint_id", "created_at"]
        )

    if "complaint_history" not in existing_tables:
        op.create_table(
            "complaint_history",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("complaint_id", sa.Integer(), nullable=False),
            sa.Column("actor_id", sa.Integer(), nullable=True),
            sa.Column("action_type", sa.String(length=50), nullable=False),
            sa.Column("from_status", sa.String(length=40), nullable=True),
            sa.Column("to_status", sa.String(length=40), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_complaint_history_complaint_id", "complaint_history", ["complaint_id"])
        op.create_index(
            "ix_complaint_history_complaint_time", "complaint_history", ["complaint_id", "created_at"]
        )

    if "student_feedbacks" not in existing_tables:
        op.create_table(
            "student_feedbacks",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=True),
            sa.Column("category", sa.String(length=80), nullable=False, server_default="General Experience"),
            sa.Column("overall_rating", sa.Integer(), nullable=False),
            sa.Column("food_quality_rating", sa.Integer(), nullable=False),
            sa.Column("service_speed_rating", sa.Integer(), nullable=False),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("overall_rating >= 1 AND overall_rating <= 5", name="ck_feedback_overall_1_5"),
            sa.CheckConstraint("food_quality_rating >= 1 AND food_quality_rating <= 5", name="ck_feedback_food_1_5"),
            sa.CheckConstraint("service_speed_rating >= 1 AND service_speed_rating <= 5", name="ck_feedback_service_1_5"),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_student_feedbacks_student_id", "student_feedbacks", ["student_id"])
        op.create_index("ix_student_feedbacks_created_at", "student_feedbacks", ["created_at"])
        op.create_index("ix_student_feedbacks_student_created", "student_feedbacks", ["student_id", "created_at"])

    if "user_notifications" not in existing_tables:
        op.create_table(
            "user_notifications",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("complaint_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("link_path", sa.String(length=200), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_user_notifications_user_id", "user_notifications", ["user_id"])
        op.create_index("ix_user_notifications_is_read", "user_notifications", ["is_read"])
        op.create_index("ix_user_notifications_created_at", "user_notifications", ["created_at"])
        op.create_index(
            "ix_user_notifications_user_read_time", "user_notifications", ["user_id", "is_read", "created_at"]
        )


def downgrade() -> None:
    for tbl in (
        "user_notifications",
        "student_feedbacks",
        "complaint_history",
        "complaint_messages",
        "complaints",
    ):
        op.drop_table(tbl)
