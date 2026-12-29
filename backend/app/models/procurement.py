"""Shared B2B records, not private workspace inventory."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base, utc_now


class ProcurementOrganization(Base):
    __tablename__ = "b2b_organizations"
    __table_args__ = (CheckConstraint("kind IN ('buyer','supplier','financier')", name="ck_b2b_org_kind"),)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PurchaseOrder(Base):
    __tablename__ = "b2b_purchase_orders"
    __table_args__ = (
        CheckConstraint("buyer_id <> supplier_id", name="ck_b2b_distinct_orgs"),
        CheckConstraint("status IN ('draft','submitted','accepted','rejected','cancelled')", name="ck_b2b_po_status"),
        CheckConstraint("currency = 'INR' AND total >= 0", name="ck_b2b_po_money"),
        UniqueConstraint("buyer_id", "request_key", name="uq_b2b_po_request"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    buyer_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"), index=True)
    supplier_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"), index=True
    )
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    request_key: Mapped[str] = mapped_column(String(64))
    request_digest: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="draft")
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    delivery_address: Mapped[str] = mapped_column(Text)
    payment_terms_days: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PurchaseOrderItem(Base):
    __tablename__ = "b2b_purchase_order_items"
    __table_args__ = (
        UniqueConstraint("purchase_order_id", "sku", name="uq_b2b_po_sku"),
        CheckConstraint(
            "quantity > 0 AND unit_price > 0 AND tax_percent BETWEEN 0 AND 100 AND discount_percent BETWEEN 0 AND 100 AND total >= 0",
            name="ck_b2b_po_line_money",
        ),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    purchase_order_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"), index=True
    )
    sku: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    tax_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class ProcurementEvent(Base):
    __tablename__ = "b2b_procurement_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    purchase_order_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"), index=True
    )
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    workspace_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(32))
    previous_status: Mapped[str | None] = mapped_column(String(16))
    new_status: Mapped[str] = mapped_column(String(16))
    comment: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ProcurementReservation(Base):
    __tablename__ = "b2b_reservations"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_b2b_reservation_qty"),)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_purchase_order_items.id", ondelete="RESTRICT"), primary_key=True
    )
    product_id: Mapped[str] = mapped_column(String(50))
    quantity: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ProcurementShipment(Base):
    __tablename__ = "b2b_shipments"
    __table_args__ = (UniqueConstraint("purchase_order_id", "reference", name="uq_b2b_shipment_reference"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    purchase_order_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"), index=True
    )
    reference: Mapped[str] = mapped_column(String(64))
    dispatched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class ProcurementShipmentItem(Base):
    __tablename__ = "b2b_shipment_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_b2b_shipment_qty"),)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("b2b_shipments.id", ondelete="RESTRICT"), primary_key=True)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_purchase_order_items.id", ondelete="RESTRICT"), primary_key=True
    )
    quantity: Mapped[int]


class ProcurementInvoice(Base):
    __tablename__ = "b2b_invoices"
    __table_args__ = (
        UniqueConstraint("purchase_order_id", name="uq_b2b_invoice_po"),
        UniqueConstraint("supplier_id", "reference", name="uq_b2b_invoice_reference"),
        CheckConstraint(
            "status IN ('pending_approval','exception','approved','rejected') AND total > 0",
            name="ck_b2b_invoice_state",
        ),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    purchase_order_id: Mapped[str] = mapped_column(ForeignKey("b2b_purchase_orders.id", ondelete="RESTRICT"))
    supplier_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    reference: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24))
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_comment: Mapped[str] = mapped_column(String(500), default="")


class ProcurementInvoiceItem(Base):
    __tablename__ = "b2b_invoice_items"
    __table_args__ = (
        CheckConstraint(
            "quantity > 0 AND unit_price > 0 AND tax_percent BETWEEN 0 AND 100 AND discount_percent BETWEEN 0 AND 100 AND total >= 0",
            name="ck_b2b_invoice_line_money",
        ),
    )
    invoice_id: Mapped[str] = mapped_column(ForeignKey("b2b_invoices.id", ondelete="RESTRICT"), primary_key=True)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_purchase_order_items.id", ondelete="RESTRICT"), primary_key=True
    )
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    tax_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    validation: Mapped[str] = mapped_column(Text)
