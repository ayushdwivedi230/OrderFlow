"""Balanced, append-only journals, scoped to the economic entity."""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.procurement import ProcurementInvoice, PurchaseOrder
from backend.app.models.procurement_finance import Journal, JournalLine, Obligation

ZERO = Decimal("0.00")
ACCOUNTS = {
    "purchases",
    "supplier_payable",
    "trade_receivable",
    "sales",
    "cash",
    "finance_expense",
    "finance_receivable",
    "finance_income",
    "financier_payable",
}


def post(db: Session, org: str, invoice: str, event: str, lines: list[tuple[str, Decimal, Decimal]]) -> None:
    rows = [(a, d, c) for a, d, c in lines if d or c]
    debits = sum((d for _, d, _ in rows), ZERO)
    credits = sum((c for _, _, c in rows), ZERO)
    if debits <= ZERO or debits != credits or any(a not in ACCOUNTS or d < 0 or c < 0 or (d and c) for a, d, c in rows):
        raise ValueError("Unbalanced or invalid journal.")
    journal = Journal(id=uuid4().hex, organization_id=org, invoice_id=invoice, event_key=event, currency="INR")
    db.add(journal)
    db.flush()
    db.add_all(JournalLine(id=uuid4().hex, journal_id=journal.id, account=a, debit=d, credit=c) for a, d, c in rows)


def recognize(db: Session, po: PurchaseOrder, invoice: ProcurementInvoice) -> Obligation:
    obligation = db.get(Obligation, invoice.id)
    if obligation:
        return obligation
    amount = invoice.total
    obligation = Obligation(
        invoice_id=invoice.id, debtor_id=po.buyer_id, creditor_id=po.supplier_id, amount=amount, outstanding=amount
    )
    db.add(obligation)
    post(
        db,
        po.buyer_id,
        invoice.id,
        "invoice_recognition",
        [("purchases", amount, ZERO), ("supplier_payable", ZERO, amount)],
    )
    post(
        db,
        po.supplier_id,
        invoice.id,
        "invoice_recognition",
        [("trade_receivable", amount, ZERO), ("sales", ZERO, amount)],
    )
    db.flush()
    return obligation


def ledger_view(db: Session, scope: str) -> dict:
    journals = db.scalars(
        select(Journal).where(Journal.organization_id == scope).order_by(Journal.created_at.desc(), Journal.id)
    ).all()
    accounts: dict[str, list[Decimal]] = {}
    records = []
    for journal in journals:
        rows = db.scalars(select(JournalLine).where(JournalLine.journal_id == journal.id)).all()
        for row in rows:
            sums = accounts.setdefault(row.account, [ZERO, ZERO])
            sums[0] += row.debit
            sums[1] += row.credit
        records.append(
            {
                "id": journal.id,
                "invoice_id": journal.invoice_id,
                "event": journal.event_key,
                "created_at": journal.created_at,
                "lines": [{"account": r.account, "debit": str(r.debit), "credit": str(r.credit)} for r in rows],
            }
        )
    debit = sum((v[0] for v in accounts.values()), ZERO)
    credit = sum((v[1] for v in accounts.values()), ZERO)
    return {
        "currency": "INR",
        "total_debit": str(debit),
        "total_credit": str(credit),
        "balanced": debit == credit,
        "accounts": [
            {"account": k, "debit": str(v[0]), "credit": str(v[1]), "balance": str(v[0] - v[1])}
            for k, v in sorted(accounts.items())
        ],
        "journals": records,
    }
