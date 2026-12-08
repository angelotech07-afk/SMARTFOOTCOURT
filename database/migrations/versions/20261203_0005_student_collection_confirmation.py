"""Add student-side collection confirmation audit columns to orders.

Revision ID: 0005_student_collection_confirmation
Revises: 0004_multi_lane_pickup_system
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0005_student_collection_confirmation"
down_revision = "0004_multi_lane_pickup_system"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("orders")}

    if "collection_confirmed_by" not in existing_cols:
        op.add_column("orders", sa.Column("collection_confirmed_by", sa.Integer(), nullable=True))
    if "collection_confirmation_source" not in existing_cols:
        op.add_column("orders", sa.Column("collection_confirmation_source", sa.String(length=20), nullable=True))

    # Preserve existing completed orders cleanly by backfilling staff attribution where present
    op.execute(
        sa.text(
            "UPDATE orders "
            "SET collection_confirmed_by = COALESCE(collection_confirmed_by, collected_by), "
            "    collection_confirmation_source = COALESCE(collection_confirmation_source, CASE WHEN collected_by IS NOT NULL THEN 'STAFF' ELSE NULL END) "
            "WHERE status = 'Completed' AND collected_at IS NOT NULL"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("orders")}
    if "collection_confirmation_source" in existing_cols:
        op.drop_column("orders", "collection_confirmation_source")
    if "collection_confirmed_by" in existing_cols:
        op.drop_column("orders", "collection_confirmed_by")
