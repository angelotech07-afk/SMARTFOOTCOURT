"""Mark seeded SC-DEMO-* orders as sample data so student accounts open cleanly.

Revision ID: 0006_clean_demo_orders_flag
Revises: 0005_student_collection_confirmation
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa


revision = "0006_clean_demo_orders_flag"
down_revision = "0005_student_collection_confirmation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Preserve order rows and pickup token history while excluding pre-seeded SC-DEMO-* orders
    # from live student active/history views (boolean literal works on both PostgreSQL and SQLite).
    op.execute(
        sa.text(
            "UPDATE orders SET is_sample_data = :flag "
            "WHERE order_number LIKE 'SC-DEMO-%'"
        ).bindparams(flag=True)
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE orders SET is_sample_data = :flag "
            "WHERE order_number LIKE 'SC-DEMO-%'"
        ).bindparams(flag=False)
    )
