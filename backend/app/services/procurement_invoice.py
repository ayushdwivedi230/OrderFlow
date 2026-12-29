"""Exact three-way matching for full-delivery, full-invoice procurement."""

import json
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database import utc_now
from backend.app.models.procurement import (
    ProcurementInvoice,
    ProcurementInvoiceItem,
    ProcurementShipment,
    ProcurementShipmentItem,
    PurchaseOrder,
)
from backend.app.schemas.procurement import InvoiceInput
from backend.app.services.procurement import CENT, record_event
from backend.app.services.procurement_fulfillment import order_lines, require_party


def invoice_for(db: Session, po: PurchaseOrder):
    return db.scalar(select(ProcurementInvoice).where(ProcurementInvoice.purchase_order_id == po.id))


def received_qty(db: Session, item_id: str) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.sum(ProcurementShipmentItem.quantity), 0))
            .join(ProcurementShipment, ProcurementShipment.id == ProcurementShipmentItem.shipment_id)
            .where(ProcurementShipmentItem.item_id == item_id, ProcurementShipment.received_at.is_not(None))
        )
        or 0
    )


def submit_invoice(db: Session, po: PurchaseOrder, scope: str, actor: str, payload: InvoiceInput) -> None:
    require_party(po, scope, True)
    if invoice_for(db, po) is not None:
        raise HTTPException(409, "This purchase order already has an invoice.")
    if db.scalar(
        select(ProcurementInvoice.id).where(
            ProcurementInvoice.supplier_id == scope, ProcurementInvoice.reference == payload.reference
        )
    ):
        raise HTTPException(409, "Duplicate supplier invoice reference.")
    expected = {line.id: line for line in order_lines(db, po)}
    # One full invoice per PO; partial invoices and correction revisions are a separate extension.
    if set(expected) != {item.item_id for item in payload.items}:
        raise HTTPException(422, "The invoice must contain every purchase order line exactly once.")
    received = {item_id: received_qty(db, item_id) for item_id in expected}
    if any(received[item_id] != line.quantity for item_id, line in expected.items()):
        raise HTTPException(409, "All ordered goods must be received before full invoicing.")
    invoice_id = uuid4().hex
    records = []
    for item in payload.items:
        line = expected[item.item_id]
        net = (item.unit_price * item.quantity * (1 - item.discount_percent / 100)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        total = net + (net * item.tax_percent / 100).quantize(CENT, rounding=ROUND_HALF_UP)
        discrepancies = []
        for field, actual, wanted in (
            ("quantity", item.quantity, line.quantity),
            ("received_quantity", item.quantity, received[item.item_id]),
            ("unit_price", item.unit_price, line.unit_price),
            ("tax_percent", item.tax_percent, line.tax_percent),
            ("discount_percent", item.discount_percent, line.discount_percent),
            ("line_total", total, line.total),
        ):
            if actual != wanted:
                discrepancies.append({"field": field, "expected": str(wanted), "actual": str(actual)})
        records.append(
            ProcurementInvoiceItem(
                invoice_id=invoice_id, **item.model_dump(), total=total, validation=json.dumps(discrepancies)
            )
        )
    total = sum((row.total for row in records), Decimal("0"))
    if total <= 0 or total >= 10**16:
        raise HTTPException(422, "Invoice total outside supported range.")
    matching = all(row.validation == "[]" for row in records) and total == po.total
    now = utc_now()
    invoice = ProcurementInvoice(
        id=invoice_id,
        purchase_order_id=po.id,
        supplier_id=scope,
        reference=payload.reference,
        status="pending_approval" if matching else "exception",
        total=total,
        created_by=actor,
        created_at=now,
        due_at=now + timedelta(days=po.payment_terms_days),
    )
    db.add(invoice)
    try:
        db.flush()
        db.add_all(records)
        record_event(
            db, po, actor, scope, "invoice_validated" if matching else "invoice_exception", po.status, invoice.reference
        )
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Concurrent duplicate invoice submission.") from exc


def decide(db: Session, po: PurchaseOrder, scope: str, actor: str, action: str, comment: str) -> None:
    require_party(po, scope, False)
    invoice = invoice_for(db, po)
    if invoice is None:
        raise HTTPException(404, "Invoice not found.")
    if action == "approve" and (
        invoice.status != "pending_approval" or invoice.created_by == actor or po.created_by == actor
    ):
        raise HTTPException(409, "Matched invoice and a separate authorized checker are required.")
    if action == "reject" and invoice.status not in {"pending_approval", "exception"}:
        raise HTTPException(409, "Invoice already decided.")
    if action == "reject" and not comment:
        raise HTTPException(422, "Provide a rejection reason.")
    invoice.status = "approved" if action == "approve" else "rejected"
    invoice.decided_by = actor
    invoice.decided_at = utc_now()
    invoice.decision_comment = comment
    if invoice.status == "approved":
        from backend.app.services.procurement_ledger import recognize

        recognize(db, po, invoice)
    record_event(db, po, actor, scope, f"invoice_{invoice.status}", po.status, comment)


def invoice_view(db: Session, po: PurchaseOrder):
    invoice = invoice_for(db, po)
    if not invoice:
        return None
    items = db.scalars(select(ProcurementInvoiceItem).where(ProcurementInvoiceItem.invoice_id == invoice.id)).all()
    return {
        "id": invoice.id,
        "reference": invoice.reference,
        "status": invoice.status,
        "total": str(invoice.total),
        "currency": po.currency,
        "created_at": invoice.created_at,
        "due_at": invoice.due_at,
        "decided_at": invoice.decided_at,
        "decision_comment": invoice.decision_comment,
        "items": [
            {
                "item_id": line.item_id,
                "quantity": line.quantity,
                "unit_price": str(line.unit_price),
                "total": str(line.total),
                "discrepancies": json.loads(line.validation),
            }
            for line in items
        ],
    }
