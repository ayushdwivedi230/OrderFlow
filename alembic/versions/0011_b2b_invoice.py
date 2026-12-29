"""Persist invoices and auditable exact matching results."""

import sqlalchemy as sa

from alembic import op

revision = "0011_b2b_invoice"
down_revision = "0010_b2b_fulfillment"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "b2b_invoices",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "purchase_order_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "supplier_id",
            sa.String(32),
            sa.ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("reference", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("total", sa.Numeric(18, 2), nullable=False),
        sa.Column("created_by", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_by", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_comment", sa.String(500), nullable=False),
        sa.UniqueConstraint("purchase_order_id", name="uq_b2b_invoice_po"),
        sa.UniqueConstraint("supplier_id", "reference", name="uq_b2b_invoice_reference"),
        sa.CheckConstraint(
            "status IN ('pending_approval','exception','approved','rejected') AND total > 0",
            name="ck_b2b_invoice_state",
        ),
    )
    op.create_table(
        "b2b_invoice_items",
        sa.Column("invoice_id", sa.String(32), sa.ForeignKey("b2b_invoices.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column(
            "item_id",
            sa.String(32),
            sa.ForeignKey("b2b_purchase_order_items.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("tax_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("total", sa.Numeric(18, 2), nullable=False),
        sa.Column("validation", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "quantity > 0 AND unit_price > 0 AND tax_percent BETWEEN 0 AND 100 AND discount_percent BETWEEN 0 AND 100 AND total >= 0",
            name="ck_b2b_invoice_line_money",
        ),
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM b2b_invoices LIMIT 1")):
        raise RuntimeError("Invoice records exist; restore a release backup.")
    op.drop_table("b2b_invoice_items")
    op.drop_table("b2b_invoices")
