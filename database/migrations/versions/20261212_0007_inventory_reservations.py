"""Add inventory reservation, stock movement audit trail, and order idempotency.

Revision ID: 0007_inventory_reservations
Revises: 0006_clean_demo_orders_flag
Create Date: 2026-12-12
"""

from datetime import datetime, timezone
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0007_inventory_reservations"
down_revision = "0006_clean_demo_orders_flag"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    inv_cols = {c["name"] for c in inspector.get_columns("inventory")}
    if "reserved_stock" not in inv_cols:
        op.add_column(
            "inventory",
            sa.Column("reserved_stock", sa.Integer(), nullable=False, server_default="0"),
        )

    order_cols = {c["name"] for c in inspector.get_columns("orders")}
    if "idempotency_key" not in order_cols:
        op.add_column("orders", sa.Column("idempotency_key", sa.String(length=100), nullable=True))

    order_indexes = {idx["name"] for idx in inspector.get_indexes("orders")}
    if "ix_orders_idempotency_key" not in order_indexes:
        op.create_index("ix_orders_idempotency_key", "orders", ["idempotency_key"], unique=True)

    existing_tables = set(inspector.get_table_names())

    if "stock_reservations" not in existing_tables:
        op.create_table(
            "stock_reservations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=False),
            sa.Column("food_item_id", sa.Integer(), nullable=False),
            sa.Column("inventory_id", sa.Integer(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="RESERVED"),
            sa.Column("reserved_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("restored_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("quantity >= 1", name="ck_stock_res_qty_positive"),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["food_item_id"], ["food_items.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["inventory_id"], ["inventory.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("order_id", "food_item_id", name="uq_stock_res_order_item"),
        )
        op.create_index("ix_stock_reservations_order_id", "stock_reservations", ["order_id"])
        op.create_index("ix_stock_reservations_food_item_id", "stock_reservations", ["food_item_id"])
        op.create_index("ix_stock_reservations_inventory_id", "stock_reservations", ["inventory_id"])
        op.create_index("ix_stock_reservations_status", "stock_reservations", ["status"])
        op.create_index("ix_stock_res_order_status", "stock_reservations", ["order_id", "status"])

    if "stock_movements" not in existing_tables:
        op.create_table(
            "stock_movements",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("food_item_id", sa.Integer(), nullable=False),
            sa.Column("inventory_id", sa.Integer(), nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=True),
            sa.Column("performed_by_user_id", sa.Integer(), nullable=True),
            sa.Column("movement_type", sa.String(length=40), nullable=False),
            sa.Column("previous_qty", sa.Integer(), nullable=False),
            sa.Column("change_qty", sa.Integer(), nullable=False),
            sa.Column("new_qty", sa.Integer(), nullable=False),
            sa.Column("reason", sa.String(length=120), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["food_item_id"], ["food_items.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["inventory_id"], ["inventory.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["performed_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_stock_movements_food_item_id", "stock_movements", ["food_item_id"])
        op.create_index("ix_stock_movements_inventory_id", "stock_movements", ["inventory_id"])
        op.create_index("ix_stock_movements_order_id", "stock_movements", ["order_id"])
        op.create_index("ix_stock_movements_performed_by_user_id", "stock_movements", ["performed_by_user_id"])
        op.create_index("ix_stock_movements_movement_type", "stock_movements", ["movement_type"])
        op.create_index("ix_stock_movements_created_at", "stock_movements", ["created_at"])
        op.create_index("ix_stock_movements_item_time", "stock_movements", ["food_item_id", "created_at"])

    # Backfill default inventory records only for food items that lack one, preserving existing rows
    now = datetime.now(timezone.utc)
    op.execute(
        sa.text(
            "INSERT INTO inventory (food_item_id, current_stock, reserved_stock, daily_prepared_qty, "
            "low_stock_threshold, unit, last_restocked_at, updated_at) "
            "SELECT fi.id, 50, 0, 50, 10, 'plates', :now_ts, :now_ts "
            "FROM food_items fi "
            "WHERE NOT EXISTS (SELECT 1 FROM inventory inv WHERE inv.food_item_id = fi.id)"
        ).bindparams(now_ts=now)
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "stock_movements" in existing_tables:
        op.drop_table("stock_movements")
    if "stock_reservations" in existing_tables:
        op.drop_table("stock_reservations")

    order_indexes = {idx["name"] for idx in inspector.get_indexes("orders")}
    if "ix_orders_idempotency_key" in order_indexes:
        op.drop_index("ix_orders_idempotency_key", table_name="orders")

    order_cols = {c["name"] for c in inspector.get_columns("orders")}
    if "idempotency_key" in order_cols:
        op.drop_column("orders", "idempotency_key")

    inv_cols = {c["name"] for c in inspector.get_columns("inventory")}
    if "reserved_stock" in inv_cols:
        op.drop_column("inventory", "reserved_stock")
