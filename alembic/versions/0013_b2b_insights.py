"""Persistent risk review and read-state records."""

import sqlalchemy as sa

from alembic import op

revision = "0013_b2b_insights"
down_revision = "0012_b2b_financing"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "b2b_risk_reviews",
        sa.Column(
            "organization_id",
            sa.String(32),
            sa.ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("reviewed_by", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("comment", sa.String(500), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "b2b_notification_reads",
        sa.Column(
            "organization_id",
            sa.String(32),
            sa.ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column(
            "event_id", sa.String(32), sa.ForeignKey("b2b_procurement_events.id", ondelete="RESTRICT"), primary_key=True
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    for name in ("b2b_notification_reads", "b2b_risk_reviews"):
        if op.get_bind().scalar(sa.text(f"SELECT 1 FROM {name} LIMIT 1")):
            raise RuntimeError("Audit/read records exist; restore backup rather than delete them.")
        op.drop_table(name)
