"""Add multi-lane pickup tokens, pre-packing checklist fields, and pickup lane configuration

Revision ID: 0004_multi_lane_pickup_system
Revises: 0003_complaints_and_feedback
Create Date: 2026-12-03
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_multi_lane_pickup_system"
down_revision: Union[str, None] = "0003_complaints_and_feedback"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "pickup_lane_configs" not in existing_tables:
        op.create_table(
            "pickup_lane_configs",
            sa.Column("lane_code", sa.String(length=5), nullable=False),
            sa.Column("display_name", sa.String(length=40), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("capacity_weight", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("next_sequence_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("rack_count", sa.Integer(), nullable=False, server_default="6"),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("capacity_weight >= 1", name="ck_lane_capacity_positive"),
            sa.CheckConstraint("next_sequence_number >= 1", name="ck_lane_seq_positive"),
            sa.CheckConstraint("rack_count >= 1", name="ck_lane_racks_positive"),
            sa.PrimaryKeyConstraint("lane_code"),
        )

    order_cols = {c["name"] for c in inspector.get_columns("orders")}
    order_indexes = {idx["name"] for idx in inspector.get_indexes("orders")}

    with op.batch_alter_table("orders") as batch_op:
        if "pickup_token" not in order_cols:
            batch_op.add_column(sa.Column("pickup_token", sa.String(length=20), nullable=True))
        if "pickup_lane" not in order_cols:
            batch_op.add_column(sa.Column("pickup_lane", sa.String(length=5), nullable=True))
        if "pickup_rack" not in order_cols:
            batch_op.add_column(sa.Column("pickup_rack", sa.String(length=20), nullable=True))
        if "packing_status" not in order_cols:
            batch_op.add_column(
                sa.Column("packing_status", sa.String(length=20), nullable=False, server_default="PENDING")
            )
        if "prepared_at" not in order_cols:
            batch_op.add_column(sa.Column("prepared_at", sa.DateTime(timezone=True), nullable=True))
        if "packed_at" not in order_cols:
            batch_op.add_column(sa.Column("packed_at", sa.DateTime(timezone=True), nullable=True))
        if "packed_by_staff_id" not in order_cols:
            batch_op.add_column(sa.Column("packed_by_staff_id", sa.Integer(), nullable=True))
        if "collected_at" not in order_cols:
            batch_op.add_column(sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True))
        if "collected_by" not in order_cols:
            batch_op.add_column(sa.Column("collected_by", sa.Integer(), nullable=True))
        if "collection_method" not in order_cols:
            batch_op.add_column(sa.Column("collection_method", sa.String(length=20), nullable=True))

        if "ix_orders_pickup_token" not in order_indexes:
            batch_op.create_index("ix_orders_pickup_token", ["pickup_token"], unique=True)
        if "ix_orders_pickup_lane" not in order_indexes:
            batch_op.create_index("ix_orders_pickup_lane", ["pickup_lane"])
        if "ix_orders_pickup_lane_status" not in order_indexes:
            batch_op.create_index("ix_orders_pickup_lane_status", ["pickup_lane", "status"])

    oi_cols = {c["name"] for c in inspector.get_columns("order_items")}
    with op.batch_alter_table("order_items") as batch_op:
        if "is_prepared" not in oi_cols:
            batch_op.add_column(sa.Column("is_prepared", sa.Boolean(), nullable=False, server_default=sa.text("false")))
        if "is_packed" not in oi_cols:
            batch_op.add_column(sa.Column("is_packed", sa.Boolean(), nullable=False, server_default=sa.text("false")))
        if "storage_temp" not in oi_cols:
            batch_op.add_column(
                sa.Column("storage_temp", sa.String(length=20), nullable=False, server_default="AMBIENT")
            )

    # Seed default 4 lanes (A, B, C, D) if empty
    now = datetime.now(timezone.utc)
    existing_lanes = bind.execute(sa.text("SELECT COUNT(*) FROM pickup_lane_configs")).scalar() or 0
    if existing_lanes == 0:
        for code in ("A", "B", "C", "D"):
            bind.execute(
                sa.text(
                    "INSERT INTO pickup_lane_configs "
                    "(lane_code, display_name, is_active, capacity_weight, next_sequence_number, rack_count, updated_at) "
                    "VALUES (:code, :name, :active, 1, 1, 6, :now)"
                ),
                {"code": code, "name": f"Lane {code}", "active": True, "now": now},
            )

    # Safely backfill pickup tokens for existing active non-sample live orders without touching sample data
    live_rows = bind.execute(
        sa.text(
            "SELECT id, status FROM orders "
            "WHERE is_sample_data = :is_smp AND pickup_token IS NULL "
            "AND status IN ('Confirmed', 'Accepted', 'Preparing', 'Prepared', 'Ready') "
            "ORDER BY id ASC"
        ),
        {"is_smp": False},
    ).fetchall()

    lane_order = ["A", "B", "C", "D"]
    seq_by_lane = {
        row[0]: int(row[1])
        for row in bind.execute(
            sa.text("SELECT lane_code, next_sequence_number FROM pickup_lane_configs")
        ).fetchall()
    }
    for idx, (oid, st) in enumerate(live_rows):
        lane = lane_order[idx % 4]
        seq = seq_by_lane.get(lane, 1)
        token = f"{lane}{seq}"
        seq_by_lane[lane] = seq + 1
        rack = f"{lane}-R{((seq - 1) % 6) + 1}" if st == "Ready" else None
        p_status = "PACKED" if st == "Ready" else "PENDING"
        bind.execute(
            sa.text(
                "UPDATE orders SET pickup_token = :tok, pickup_lane = :lane, pickup_rack = :rack, "
                "packing_status = :ps, packed_at = :pat WHERE id = :oid"
            ),
            {
                "tok": token,
                "lane": lane,
                "rack": rack,
                "ps": p_status,
                "pat": now if st == "Ready" else None,
                "oid": oid,
            },
        )
        if st == "Ready":
            bind.execute(
                sa.text("UPDATE order_items SET is_prepared = :t, is_packed = :t WHERE order_id = :oid"),
                {"t": True, "oid": oid},
            )

    for lane, next_seq in seq_by_lane.items():
        bind.execute(
            sa.text("UPDATE pickup_lane_configs SET next_sequence_number = :seq, updated_at = :now WHERE lane_code = :lane"),
            {"seq": next_seq, "now": now, "lane": lane},
        )


def downgrade() -> None:
    with op.batch_alter_table("order_items") as batch_op:
        batch_op.drop_column("storage_temp")
        batch_op.drop_column("is_packed")
        batch_op.drop_column("is_prepared")

    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_index("ix_orders_pickup_lane_status")
        batch_op.drop_index("ix_orders_pickup_lane")
        batch_op.drop_index("ix_orders_pickup_token")
        for col in (
            "collection_method",
            "collected_by",
            "collected_at",
            "packed_by_staff_id",
            "packed_at",
            "prepared_at",
            "packing_status",
            "pickup_rack",
            "pickup_lane",
            "pickup_token",
        ):
            batch_op.drop_column(col)

    op.drop_table("pickup_lane_configs")
