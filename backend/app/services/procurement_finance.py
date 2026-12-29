"""Supplier-requested, full-invoice discounting and simulated settlement."""

from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import utc_now
from backend.app.models.procurement import ProcurementInvoice, PurchaseOrder
from backend.app.models.procurement_finance import (
    BankRecord,
    FinanceArrangement,
    FinanceOffer,
    FinanceRequest,
    Obligation,
    Payment,
)
from backend.app.schemas.procurement_finance import OfferInput, PaymentInput
from backend.app.services.procurement import CENT, record_event
from backend.app.services.procurement_fulfillment import require_party
from backend.app.services.procurement_invoice import invoice_for
from backend.app.services.procurement_ledger import ZERO, post, recognize


def utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def approved(db: Session, po: PurchaseOrder) -> ProcurementInvoice:
    invoice = invoice_for(db, po)
    if invoice is None or invoice.status != "approved":
        raise HTTPException(409, "An approved invoice is required.")
    return invoice


def request_for(db: Session, invoice_id: str):
    return db.scalar(select(FinanceRequest).where(FinanceRequest.invoice_id == invoice_id))


def request_finance(db: Session, po: PurchaseOrder, scope: str, actor: str) -> None:
    require_party(po, scope, True)
    invoice = approved(db, po)
    obligation = recognize(db, po, invoice)
    if obligation.outstanding != obligation.amount or utc(invoice.due_at) <= utc_now():
        raise HTTPException(409, "Only a wholly unpaid, future-due invoice is eligible.")
    if request_for(db, invoice.id):
        raise HTTPException(409, "Invoice already has a financing request.")
    db.add(FinanceRequest(id=uuid4().hex, invoice_id=invoice.id, status="open"))
    record_event(db, po, actor, scope, "financing_requested", po.status)


def locate(db: Session, request_id: str, lock: bool = False):
    request = db.get(FinanceRequest, request_id)
    invoice = db.get(ProcurementInvoice, request.invoice_id) if request else None
    if not request or not invoice:
        raise HTTPException(404, "Financing request not found.")
    query = select(PurchaseOrder).where(PurchaseOrder.id == invoice.purchase_order_id)
    po = db.scalar(query.with_for_update() if lock else query)
    if po is None:
        raise HTTPException(404, "Financing request not found.")
    if lock:
        db.refresh(request)
    return request, invoice, po


def offer_view(o: FinanceOffer) -> dict:
    return {
        "id": o.id,
        "financier_id": o.financier_id,
        "rate": str(o.rate),
        "fee": str(o.fee),
        "charge": str(o.charge),
        "payout": str(o.payout),
        "days": o.days,
        "expires_at": o.expires_at,
    }


def offer(db: Session, request_id: str, scope: str, actor: str, data: OfferInput) -> FinanceOffer:
    req, invoice, po = locate(db, request_id, True)
    if req.status != "open" or scope in {po.buyer_id, po.supplier_id}:
        raise HTTPException(409, "Financing request unavailable.")
    existing = db.scalar(
        select(FinanceOffer).where(FinanceOffer.request_id == req.id, FinanceOffer.financier_id == scope)
    )
    if existing:
        raise HTTPException(409, "Only one offer per financier per request.")
    now = utc_now()
    delta = utc(invoice.due_at) - now
    days = delta.days + (1 if delta.seconds or delta.microseconds else 0)
    if days <= 0:
        raise HTTPException(409, "Invoice is overdue.")
    charge = (invoice.total * data.rate / 100 * days / 365).quantize(CENT, rounding=ROUND_HALF_UP)
    payout = invoice.total - charge - data.fee
    if payout <= 0:
        raise HTTPException(422, "Fees and discount must leave positive payout.")
    new = FinanceOffer(
        id=uuid4().hex,
        request_id=req.id,
        financier_id=scope,
        rate=data.rate,
        fee=data.fee,
        charge=charge,
        payout=payout,
        days=days,
        expires_at=min(now + timedelta(hours=24), utc(invoice.due_at)),
    )
    db.add(new)
    record_event(db, po, actor, scope, "financing_offer", po.status)
    return new


def accept(db: Session, po: PurchaseOrder, scope: str, actor: str, offer_id: str) -> None:
    require_party(po, scope, True)
    invoice = approved(db, po)
    req = request_for(db, invoice.id)
    selected = db.get(FinanceOffer, offer_id)
    if not req or not selected or selected.request_id != req.id:
        raise HTTPException(404, "Offer not found.")
    if req.status != "open" or utc(selected.expires_at) <= utc_now():
        raise HTTPException(409, "Offer is no longer available.")
    obligation = recognize(db, po, invoice)
    if obligation.outstanding != invoice.total or utc(invoice.due_at) <= utc_now():
        raise HTTPException(409, "Invoice is no longer eligible.")
    db.add(FinanceArrangement(request_id=req.id, offer_id=selected.id))
    req.status = "accepted"
    record_event(db, po, actor, scope, "financing_accepted", po.status)


def cancel(db: Session, po: PurchaseOrder, scope: str, actor: str) -> None:
    require_party(po, scope, True)
    req = request_for(db, approved(db, po).id)
    if req is None or req.status != "open":
        raise HTTPException(409, "Only an open request may be cancelled.")
    req.status = "cancelled"
    record_event(db, po, actor, scope, "financing_cancelled", po.status)


def fund(db: Session, request_id: str, scope: str, actor: str) -> None:
    req, invoice, po = locate(db, request_id, True)
    arrangement = db.get(FinanceArrangement, req.id)
    selected = db.get(FinanceOffer, arrangement.offer_id) if arrangement else None
    if arrangement is None or selected is None or selected.financier_id != scope:
        raise HTTPException(404, "Arrangement not found.")
    if req.status in {"funded", "settled"}:
        return
    obligation = recognize(db, po, invoice)
    if req.status != "accepted" or obligation.outstanding != invoice.total or utc(invoice.due_at) <= utc_now():
        raise HTTPException(409, "Arrangement is not fundable.")
    amount, cost = invoice.total, selected.charge + selected.fee
    obligation.creditor_id = scope
    arrangement.funded_at = utc_now()
    req.status = "funded"
    post(
        db,
        po.supplier_id,
        invoice.id,
        "funding",
        [("cash", selected.payout, ZERO), ("finance_expense", cost, ZERO), ("trade_receivable", ZERO, amount)],
    )
    post(
        db,
        scope,
        invoice.id,
        "funding",
        [("finance_receivable", amount, ZERO), ("cash", ZERO, selected.payout), ("finance_income", ZERO, cost)],
    )
    post(
        db,
        po.buyer_id,
        invoice.id,
        "assignment",
        [("supplier_payable", amount, ZERO), ("financier_payable", ZERO, amount)],
    )
    record_event(db, po, actor, scope, "simulated_funding", po.status)


def settle(db: Session, po: PurchaseOrder, scope: str, actor: str, data: PaymentInput) -> None:
    require_party(po, scope, False)
    invoice = approved(db, po)
    existing = db.scalar(select(Payment).where(Payment.payer_id == scope, Payment.reference == data.reference))
    if existing:
        if existing.invoice_id == invoice.id and existing.amount == data.amount:
            return
        raise HTTPException(409, "Transaction reference already used.")
    obligation = recognize(db, po, invoice)
    req = request_for(db, invoice.id)
    if req and req.status in {"open", "accepted"} and utc(invoice.due_at) <= utc_now():
        req.status = "cancelled"
        record_event(db, po, actor, scope, "financing_expired", po.status)
    if req and req.status in {"open", "accepted"}:
        raise HTTPException(409, "Cancel open financing or complete funding before payment.")
    if data.amount > obligation.outstanding:
        raise HTTPException(422, "Payment exceeds outstanding obligation.")
    amount = data.amount
    financed = obligation.creditor_id != po.supplier_id
    payment = Payment(
        id=uuid4().hex,
        invoice_id=invoice.id,
        reference=data.reference,
        amount=amount,
        payer_id=scope,
        payee_id=obligation.creditor_id,
    )
    db.add(payment)
    obligation.outstanding -= amount
    post(
        db,
        scope,
        invoice.id,
        "payment:" + payment.id,
        [("financier_payable" if financed else "supplier_payable", amount, ZERO), ("cash", ZERO, amount)],
    )
    post(
        db,
        obligation.creditor_id,
        invoice.id,
        "payment:" + payment.id,
        [("cash", amount, ZERO), ("finance_receivable" if financed else "trade_receivable", ZERO, amount)],
    )
    if req and req.status == "funded" and obligation.outstanding == ZERO:
        req.status = "settled"
    record_event(db, po, actor, scope, "simulated_payment", po.status, data.reference)


def reconcile(db: Session, scope: str, data: PaymentInput) -> BankRecord:
    existing = db.scalar(
        select(BankRecord).where(BankRecord.organization_id == scope, BankRecord.reference == data.reference)
    )
    if existing:
        if existing.amount != data.amount:
            raise HTTPException(409, "Statement reference has conflicting amount.")
        row = existing
    else:
        row = BankRecord(
            id=uuid4().hex, organization_id=scope, reference=data.reference, amount=data.amount, status="unmatched"
        )
        db.add(row)
    payment = db.scalar(select(Payment).where(Payment.payer_id == scope, Payment.reference == data.reference))
    row.payment_id = payment.id if payment else None
    row.status = "unmatched" if not payment else "matched" if payment.amount == row.amount else "discrepancy"
    return row


def bank_view(row: BankRecord) -> dict:
    return {
        "id": row.id,
        "reference": row.reference,
        "amount": str(row.amount),
        "status": row.status,
        "payment_id": row.payment_id,
    }


def finance_view(db: Session, po: PurchaseOrder, scope: str | None = None) -> dict | None:
    invoice = invoice_for(db, po)
    if invoice is None or invoice.status != "approved":
        return None
    req = request_for(db, invoice.id)
    obligation = db.get(Obligation, invoice.id)
    arrangement = db.get(FinanceArrangement, req.id) if req else None
    offers = db.scalars(select(FinanceOffer).where(FinanceOffer.request_id == req.id)).all() if req else []
    payments = db.scalars(select(Payment).where(Payment.invoice_id == invoice.id)).all()
    return {
        "request_id": req.id if req else None,
        "status": req.status if req else None,
        "offers": [offer_view(o) for o in offers if scope == po.supplier_id or scope == o.financier_id],
        "accepted_offer_id": arrangement.offer_id if arrangement else None,
        "funded_at": arrangement.funded_at if arrangement else None,
        "creditor_id": obligation.creditor_id if obligation else po.supplier_id,
        "outstanding": str(obligation.outstanding if obligation else invoice.total),
        "payments": [
            {"reference": p.reference, "amount": str(p.amount), "payee_id": p.payee_id, "created_at": p.created_at}
            for p in payments
        ],
    }
