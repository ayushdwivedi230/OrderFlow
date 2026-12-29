"""Organization-scoped real-record metrics, explainable operational risk and notifications."""

from collections import Counter
from decimal import Decimal

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session

from backend.app.database import utc_now
from backend.app.models.procurement import ProcurementEvent, ProcurementInvoice, PurchaseOrder
from backend.app.models.procurement_finance import (
    BankRecord,
    FinanceArrangement,
    FinanceOffer,
    FinanceRequest,
    NotificationRead,
    Obligation,
    RiskReview,
)
from backend.app.services.procurement_finance import utc

ZERO = Decimal("0.00")


def visible_orders(scope: str):
    submitted = exists(
        select(ProcurementEvent.id)
        .where(ProcurementEvent.purchase_order_id == PurchaseOrder.id, ProcurementEvent.action == "submit")
        .correlate(PurchaseOrder)
    )
    return or_(PurchaseOrder.buyer_id == scope, and_(PurchaseOrder.supplier_id == scope, submitted))


def obligations(db: Session, scope: str):
    return db.execute(
        select(Obligation, ProcurementInvoice)
        .join(ProcurementInvoice, ProcurementInvoice.id == Obligation.invoice_id)
        .where(or_(Obligation.debtor_id == scope, Obligation.creditor_id == scope))
    ).all()


def risks(db: Session, scope: str) -> list[dict]:
    results: list[dict] = []
    exceptions = db.execute(
        select(ProcurementInvoice, PurchaseOrder)
        .join(PurchaseOrder, PurchaseOrder.id == ProcurementInvoice.purchase_order_id)
        .where(visible_orders(scope), ProcurementInvoice.status == "exception")
    ).all()
    for inv, po in exceptions:
        results.append(
            {
                "key": "invoice:" + inv.id,
                "severity": "high",
                "rule": "THREE_WAY_MISMATCH",
                "score": 80,
                "detail": "Invoice does not match the purchase order and confirmed receipt.",
                "reference": inv.reference,
                "order_id": po.id,
            }
        )
    for obligation, inv in obligations(db, scope):
        if obligation.outstanding > ZERO and utc(inv.due_at) < utc_now():
            results.append(
                {
                    "key": "overdue:" + inv.id,
                    "severity": "high",
                    "rule": "OVERDUE_OBLIGATION",
                    "score": 75,
                    "detail": "Outstanding approved invoice is past due.",
                    "reference": inv.reference,
                    "order_id": None,
                }
            )
    for row in db.scalars(
        select(BankRecord).where(BankRecord.organization_id == scope, BankRecord.status != "matched")
    ):
        results.append(
            {
                "key": "bank:" + row.id,
                "severity": "high" if row.status == "discrepancy" else "medium",
                "rule": "BANK_AMOUNT_MISMATCH" if row.status == "discrepancy" else "UNMATCHED_STATEMENT",
                "score": 80 if row.status == "discrepancy" else 50,
                "detail": "Statement amount differs from recorded payment."
                if row.status == "discrepancy"
                else "No payment matches this statement reference.",
                "reference": row.reference,
                "order_id": None,
            }
        )
    reviews = {row.key: row for row in db.scalars(select(RiskReview).where(RiskReview.organization_id == scope))}
    for result in results:
        review = reviews.get(result["key"])
        result["reviewed"] = bool(review)
        result["comment"] = review.comment if review else None
    return sorted(results, key=lambda r: (-r["score"], r["key"]))


def dashboard(db: Session, scope: str) -> dict:
    orders = db.scalars(select(PurchaseOrder).where(visible_orders(scope))).all()
    invoices = db.scalars(
        select(ProcurementInvoice)
        .join(PurchaseOrder, PurchaseOrder.id == ProcurementInvoice.purchase_order_id)
        .where(visible_orders(scope))
    ).all()
    balances = obligations(db, scope)
    payable = sum((o.outstanding for o, _ in balances if o.debtor_id == scope), ZERO)
    receivable = sum((o.outstanding for o, _ in balances if o.creditor_id == scope), ZERO)
    upcoming = sum((o.outstanding for o, i in balances if utc(i.due_at) >= utc_now()), ZERO)
    overdue = sum((o.outstanding for o, i in balances if utc(i.due_at) < utc_now()), ZERO)
    financings = db.execute(
        select(FinanceRequest, FinanceOffer)
        .join(FinanceArrangement, FinanceArrangement.request_id == FinanceRequest.id)
        .join(FinanceOffer, FinanceOffer.id == FinanceArrangement.offer_id)
        .join(ProcurementInvoice, ProcurementInvoice.id == FinanceRequest.invoice_id)
        .join(PurchaseOrder, PurchaseOrder.id == ProcurementInvoice.purchase_order_id)
        .where(or_(FinanceOffer.financier_id == scope, PurchaseOrder.supplier_id == scope))
    ).all()
    fees = sum((o.charge + o.fee for r, o in financings if r.status in {"funded", "settled"}), ZERO)
    return {
        "orders": len(orders),
        "order_status": dict(Counter(o.status for o in orders)),
        "purchase_volume": str(
            sum((o.total for o in orders if o.status not in {"draft", "cancelled", "rejected"}), ZERO)
        ),
        "invoice_status": dict(Counter(i.status for i in invoices)),
        "payable": str(payable),
        "receivable": str(receivable),
        "upcoming": str(upcoming),
        "overdue": str(overdue),
        "financing_status": dict(Counter(r.status for r, _ in financings)),
        "financing_cost_or_income": str(fees),
        "risk_count": len(risks(db, scope)),
    }


def notifications(db: Session, scope: str, user_id: str, limit: int = 100):
    selected = exists(
        select(FinanceArrangement.request_id)
        .join(FinanceOffer, FinanceOffer.id == FinanceArrangement.offer_id)
        .join(FinanceRequest, FinanceRequest.id == FinanceArrangement.request_id)
        .join(ProcurementInvoice, ProcurementInvoice.id == FinanceRequest.invoice_id)
        .where(ProcurementInvoice.purchase_order_id == PurchaseOrder.id, FinanceOffer.financier_id == scope)
    )
    query = (
        select(ProcurementEvent)
        .join(PurchaseOrder, PurchaseOrder.id == ProcurementEvent.purchase_order_id)
        .where(
            or_(
                visible_orders(scope),
                ProcurementEvent.workspace_id == scope,
                and_(
                    selected,
                    ProcurementEvent.action.in_(["simulated_payment", "simulated_funding", "financing_accepted"]),
                ),
            )
        )
    )
    events = db.scalars(query.order_by(ProcurementEvent.created_at.desc(), ProcurementEvent.id).limit(limit)).all()
    read = set(
        db.scalars(
            select(NotificationRead.event_id).where(
                NotificationRead.organization_id == scope, NotificationRead.user_id == user_id
            )
        )
    )
    return [
        {
            "id": e.id,
            "action": e.action,
            "created_at": e.created_at,
            "order_id": e.purchase_order_id
            if e.workspace_id == scope
            or db.scalar(select(PurchaseOrder.id).where(PurchaseOrder.id == e.purchase_order_id, visible_orders(scope)))
            else None,
            "read": e.id in read,
        }
        for e in events
    ]
