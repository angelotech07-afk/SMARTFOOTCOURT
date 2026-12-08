"""Expand food_categories and food_items for full catalogue and filtering

Revision ID: 0002_expand_menu_fields
Revises: 0001_initial
Create Date: 2026-11-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_expand_menu_fields"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("food_categories", sa.Column("icon_name", sa.String(length=50), nullable=True))

    op.add_column("food_items", sa.Column("subcategory", sa.String(length=100), nullable=True))
    op.add_column(
        "food_items",
        sa.Column("food_type", sa.String(length=20), nullable=False, server_default="VEG"),
    )
    op.add_column(
        "food_items",
        sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "food_items",
        sa.Column("sample_sales_count", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_index("ix_food_items_food_type", "food_items", ["food_type"])
    op.create_index("ix_food_items_subcategory", "food_items", ["subcategory"])

    # Backfill food_type from legacy is_veg boolean for existing rows
    op.execute(
        "UPDATE food_items SET food_type = CASE WHEN is_veg THEN 'VEG' ELSE 'NON_VEG' END"
    )


def downgrade() -> None:
    op.drop_index("ix_food_items_subcategory", table_name="food_items")
    op.drop_index("ix_food_items_food_type", table_name="food_items")
    op.drop_column("food_items", "sample_sales_count")
    op.drop_column("food_items", "is_featured")
    op.drop_column("food_items", "food_type")
    op.drop_column("food_items", "subcategory")
    op.drop_column("food_categories", "icon_name")
