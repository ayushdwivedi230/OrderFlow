"""Add shared B2B procurement tables; never alter private storefront schemas."""

import sqlalchemy as sa

from alembic import op

revision = "0009_b2b_procurement"
down_revision = "0008_storefront"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "b2b_organizations",
        sa.Column("workspace_id", sa.String(32), sa.ForeignKey("workspaces.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('buyer','supplier','financier')", name="ck_b2b_org_kind"),
    )
    op.create_table(
        "b2b_purchase_orders",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "buyer_id",
            sa.String(32),
            sa.ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "supplier_id",
            sa.String(32),
            sa.ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("request_key", sa.String(64), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("total", sa.Numeric(18, 2), nullable=False),
        sa.Column("delivery_address", sa.Text(), nullable=False),
        sa.Column("payment_terms_days", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("buyer_id <> supplier_id", name="ck_b2b_distinct_orgs"),
        sa.CheckConstraint(
            "status IN ('draft','submitted','accepted','rejected','cancelled')", name="ck_b2b_po_status"
        ),
        sa.CheckConstraint("currency = 'INR' AND total >= 0", name="ck_b2b_po_money"),
        sa.UniqueConstraint("buyer_id", "request_key", name="uq_b2b_po_request"),
    )
    op.create_index("ix_b2b_purchase_orders_buyer_id", "b2b_purchase_orders", ["buyer_id"])
    op.create_index("ix_b2b_purchase_orders_supplier_id", "b2b_purchase_orders", ["supplier_id"])
    op.create_table(
        "b2b_purchase_order_items",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "purchase_order_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("sku", sa.String(50), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("tax_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("total", sa.Numeric(18, 2), nullable=False),
        sa.UniqueConstraint("purchase_order_id", "sku", name="uq_b2b_po_sku"),
        sa.CheckConstraint(
            "quantity > 0 AND unit_price > 0 AND tax_percent BETWEEN 0 AND 100 AND discount_percent BETWEEN 0 AND 100 AND total >= 0",
            name="ck_b2b_po_line_money",
        ),
    )
    op.create_index("ix_b2b_purchase_order_items_purchase_order_id", "b2b_purchase_order_items", ["purchase_order_id"])
    op.create_table(
        "b2b_procurement_events",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "purchase_order_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column(
            "workspace_id",
            sa.String(32),
            sa.ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("previous_status", sa.String(16), nullable=True),
        sa.Column("new_status", sa.String(16), nullable=False),
        sa.Column("comment", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_b2b_procurement_events_purchase_order_id", "b2b_procurement_events", ["purchase_order_id"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM b2b_organizations LIMIT 1")):
        raise RuntimeError("Procurement records exist; restore a release backup rather than deleting records.")
    for table in ("b2b_procurement_events", "b2b_purchase_order_items", "b2b_purchase_orders", "b2b_organizations"):
        op.drop_table(table)
