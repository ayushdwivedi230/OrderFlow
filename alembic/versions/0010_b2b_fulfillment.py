"""Add B2B reservations and partial shipments."""

import sqlalchemy as sa

from alembic import op

revision = "0010_b2b_fulfillment"
down_revision = "0009_b2b_procurement"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "b2b_reservations",
        sa.Column(
            "item_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_order_items.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("product_id", sa.String(50), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_b2b_reservation_qty"),
    )
    op.create_table(
        "b2b_shipments",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "purchase_order_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("reference", sa.String(64), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True)),
        sa.Column("received_by", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.UniqueConstraint("purchase_order_id", "reference", name="uq_b2b_shipment_reference"),
    )
    op.create_index("ix_b2b_shipments_purchase_order_id", "b2b_shipments", ["purchase_order_id"])
    op.create_table(
        "b2b_shipment_items",
        sa.Column(
            "shipment_id", sa.String(32), sa.ForeignKey("b2b_shipments.id", ondelete="RESTRICT"), primary_key=True
        ),
        sa.Column(
            "item_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_order_items.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_b2b_shipment_qty"),
    )


def downgrade():
    for table in ("b2b_reservations", "b2b_shipments"):
        if op.get_bind().scalar(sa.text(f"SELECT 1 FROM {table} LIMIT 1")):
            raise RuntimeError("Fulfillment records exist; restore a release backup.")
    for table in ("b2b_shipment_items", "b2b_shipments", "b2b_reservations"):
        op.drop_table(table)
