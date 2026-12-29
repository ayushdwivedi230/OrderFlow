"""Authenticated cross-company purchase order API."""

import hashlib
import json
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.auth import browser_request
from backend.app.database import get_db, utc_now
from backend.app.models.procurement import (
    ProcurementEvent,
    ProcurementInvoice,
    ProcurementOrganization,
    PurchaseOrder,
    PurchaseOrderItem,
)
from backend.app.models.procurement_finance import (
    BankRecord,
    FinanceArrangement,
    FinanceOffer,
    FinanceRequest,
    NotificationRead,
    RiskReview,
)
from backend.app.models.user import User
from backend.app.models.workspace import Workspace, WorkspaceMember
from backend.app.schemas.procurement import (
    ApprovalInput,
    InvoiceInput,
    OrganizationInput,
    PurchaseInput,
    ShipmentInput,
    TransitionInput,
)
from backend.app.schemas.procurement_finance import AcceptOfferInput, OfferInput, PaymentInput
from backend.app.security.auth import get_current_user
from backend.app.security.workspaces import get_workspace_member
from backend.app.services import procurement_finance as finance
from backend.app.services import procurement_insights as insights
from backend.app.services.procurement import accessible_order, calculate_line, record_event, transition
from backend.app.services.procurement_fulfillment import dispatch, fulfillment_view, receive, release, reserve
from backend.app.services.procurement_invoice import decide, invoice_view, submit_invoice
from backend.app.services.procurement_ledger import ledger_view

router = APIRouter(prefix="/api/procurement", tags=["Procurement"])
Database = Annotated[Session, Depends(get_db)]
Identity = Annotated[User, Depends(get_current_user)]
Scope = Annotated[str, Header(alias="X-OrderFlow-Workspace")]


def scope_member(db: Session, user: User, scope: str, write: bool = False) -> WorkspaceMember:
    member = get_workspace_member(db, scope, user.id)
    if write and member.role not in {"owner", "admin", "operator"}:
        raise HTTPException(403, "Read-only membership.")
    return member


def org_view(org: ProcurementOrganization, member: WorkspaceMember) -> dict:
    return {"workspace_id": org.workspace_id, "kind": org.kind, "role": member.role}


def require_org(db: Session, scope: str) -> ProcurementOrganization:
    org = db.get(ProcurementOrganization, scope)
    if org is None:
        raise HTTPException(409, "Enroll your workspace in procurement first.")
    return org


def po_view(db: Session, po: PurchaseOrder, detail: bool = True) -> dict:
    result = {
        "id": po.id,
        "buyer_id": po.buyer_id,
        "supplier_id": po.supplier_id,
        "status": po.status,
        "currency": po.currency,
        "total": str(po.total),
        "created_at": po.created_at,
        "delivery_address": po.delivery_address,
        "payment_terms_days": po.payment_terms_days,
    }
    if detail:
        result["fulfillment"] = fulfillment_view(db, po)
        result["invoice"] = invoice_view(db, po)
        items = db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.id)).all()
        events = db.scalars(
            select(ProcurementEvent)
            .where(ProcurementEvent.purchase_order_id == po.id)
            .order_by(ProcurementEvent.created_at, ProcurementEvent.id)
        ).all()
        result["items"] = [
            {
                "id": i.id,
                "sku": i.sku,
                "description": i.description,
                "quantity": i.quantity,
                "unit_price": str(i.unit_price),
                "tax_percent": str(i.tax_percent),
                "discount_percent": str(i.discount_percent),
                "total": str(i.total),
            }
            for i in items
        ]
        result["events"] = [
            {
                "action": e.action,
                "previous_status": e.previous_status,
                "new_status": e.new_status,
                "workspace_id": e.workspace_id,
                "comment": e.comment,
                "created_at": e.created_at,
            }
            for e in events
        ]
    return result


@router.get("/organization")
def my_organization(db: Database, user: Identity, scope: Scope):
    member = scope_member(db, user, scope)
    org = db.get(ProcurementOrganization, scope)
    return org_view(org, member) if org else {"workspace_id": scope, "kind": None, "role": member.role}


@router.post("/organization", dependencies=[Depends(browser_request)])
def enroll(payload: OrganizationInput, db: Database, user: Identity, scope: Scope):
    member = scope_member(db, user, scope, True)
    if member.role != "owner":
        raise HTTPException(403, "Workspace owner access required.")
    db.execute(select(Workspace.id).where(Workspace.id == scope).with_for_update())
    org = db.get(ProcurementOrganization, scope)
    if org is not None:
        if org.kind != payload.kind:
            raise HTTPException(409, "Organization kind is immutable after enrollment.")
        return org_view(org, member)
    org = ProcurementOrganization(workspace_id=scope, kind=payload.kind)
    db.add(org)
    db.commit()
    return org_view(org, member)


@router.get("/suppliers")
def suppliers(
    db: Database, user: Identity, scope: Scope, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=100)
):
    scope_member(db, user, scope)
    require_org(db, scope)
    rows = db.execute(
        select(Workspace.id, Workspace.name)
        .join(ProcurementOrganization, ProcurementOrganization.workspace_id == Workspace.id)
        .where(ProcurementOrganization.kind == "supplier", Workspace.id != scope)
        .order_by(Workspace.name, Workspace.id)
        .offset(offset)
        .limit(limit)
    )
    return [{"id": i, "name": n} for i, n in rows]


@router.get("/purchase-orders")
def list_orders(
    db: Database, user: Identity, scope: Scope, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)
):
    scope_member(db, user, scope)
    require_org(db, scope)
    orders = db.scalars(
        select(PurchaseOrder)
        .where(
            or_(
                PurchaseOrder.buyer_id == scope,
                and_(
                    PurchaseOrder.supplier_id == scope,
                    select(ProcurementEvent.id)
                    .where(ProcurementEvent.purchase_order_id == PurchaseOrder.id, ProcurementEvent.action == "submit")
                    .exists(),
                ),
            )
        )
        .order_by(PurchaseOrder.created_at.desc(), PurchaseOrder.id)
        .offset(offset)
        .limit(limit)
    )
    return [po_view(db, po, False) for po in orders]


@router.post("/purchase-orders", status_code=201, dependencies=[Depends(browser_request)])
def create_order(
    payload: PurchaseInput,
    db: Database,
    user: Identity,
    scope: Scope,
    key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=64)],
):
    scope_member(db, user, scope, True)
    org = require_org(db, scope)
    if org.kind != "buyer":
        raise HTTPException(403, "Only buyer organizations create orders.")
    digest = hashlib.sha256(json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
    db.execute(
        select(ProcurementOrganization.workspace_id)
        .where(ProcurementOrganization.workspace_id == scope)
        .with_for_update()
    )
    existing = db.scalar(select(PurchaseOrder).where(PurchaseOrder.buyer_id == scope, PurchaseOrder.request_key == key))
    if existing:
        if existing.request_digest != digest:
            raise HTTPException(409, "Idempotency key already used with different data.")
        return po_view(db, existing)
    supplier = db.get(ProcurementOrganization, payload.supplier_id)
    if supplier is None or supplier.kind != "supplier" or payload.supplier_id == scope:
        raise HTTPException(422, "Select an enrolled supplier organization.")
    totals = [calculate_line(item) for item in payload.items]
    total = sum(totals)
    if total <= 0 or total >= 10**16:
        raise HTTPException(422, "Purchase order total outside supported range.")
    po = PurchaseOrder(
        id=uuid4().hex,
        buyer_id=scope,
        supplier_id=payload.supplier_id,
        created_by=user.id,
        request_key=key,
        request_digest=digest,
        status="draft",
        currency="INR",
        total=total,
        delivery_address=payload.delivery_address,
        payment_terms_days=payload.payment_terms_days,
    )
    db.add(po)
    try:
        db.flush()
        for line, amount in zip(payload.items, totals, strict=True):
            db.add(PurchaseOrderItem(id=uuid4().hex, purchase_order_id=po.id, **line.model_dump(), total=amount))
        record_event(db, po, user.id, scope, "create", None)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Concurrent order creation conflict; retry with the same key.") from exc
    return po_view(db, po)


@router.get("/purchase-orders/{po_id}")
def order_detail(po_id: str, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope)
    return po_view(db, accessible_order(db, po_id, scope))


@router.post("/purchase-orders/{po_id}/transition", dependencies=[Depends(browser_request)])
def change_state(po_id: str, payload: TransitionInput, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    transition(db, po, scope, user.id, payload.action, payload.comment)
    db.commit()
    return po_view(db, po)


@router.post("/purchase-orders/{po_id}/reserve", dependencies=[Depends(browser_request)])
def reserve_order(po_id: str, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    reserve(db, po, scope, user.id)
    db.commit()
    return po_view(db, po)


@router.post("/purchase-orders/{po_id}/shipments", dependencies=[Depends(browser_request)])
def dispatch_order(po_id: str, payload: ShipmentInput, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    dispatch(db, po, scope, user.id, payload)
    db.commit()
    return po_view(db, po)


@router.post("/purchase-orders/{po_id}/shipments/{shipment_id}/receive", dependencies=[Depends(browser_request)])
def receive_order(po_id: str, shipment_id: str, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    receive(db, po, scope, user.id, shipment_id)
    db.commit()
    return po_view(db, po)


@router.post("/purchase-orders/{po_id}/release", dependencies=[Depends(browser_request)])
def release_order(po_id: str, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    release(db, po, scope, user.id)
    db.commit()
    return po_view(db, po)


@router.post("/purchase-orders/{po_id}/invoice", dependencies=[Depends(browser_request)])
def invoice_order(po_id: str, payload: InvoiceInput, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    submit_invoice(db, po, scope, user.id, payload)
    db.commit()
    return po_view(db, po)


@router.post("/purchase-orders/{po_id}/approval", dependencies=[Depends(browser_request)])
def approve_order(po_id: str, payload: ApprovalInput, db: Database, user: Identity, scope: Scope):
    member = scope_member(db, user, scope, True)
    if member.role not in {"owner", "admin"}:
        raise HTTPException(403, "Buyer checker must have an owner or admin membership.")
    po = accessible_order(db, po_id, scope, lock=True)
    decide(db, po, scope, user.id, payload.action, payload.comment)
    db.commit()
    return po_view(db, po)


# Simulated financing, settlement and accounting. No external payment services.


def finance_member(db: Session, user: User, scope: str, write: bool = False):
    member = scope_member(db, user, scope, write)
    if write and member.role not in {"owner", "admin"}:
        raise HTTPException(403, "Authorized owner/admin required for financing and payments.")
    return require_org(db, scope)


@router.get("/purchase-orders/{po_id}/finance")
def order_finance(po_id: str, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    return finance.finance_view(db, accessible_order(db, po_id, scope), scope)


@router.post("/purchase-orders/{po_id}/finance/request", dependencies=[Depends(browser_request)])
def finance_request(po_id: str, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    finance.request_finance(db, po, scope, user.id)
    db.commit()
    return finance.finance_view(db, po, scope)


@router.post("/purchase-orders/{po_id}/finance/accept", dependencies=[Depends(browser_request)])
def finance_accept(po_id: str, payload: AcceptOfferInput, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    finance.accept(db, po, scope, user.id, payload.offer_id)
    db.commit()
    return finance.finance_view(db, po, scope)


@router.post("/purchase-orders/{po_id}/finance/cancel", dependencies=[Depends(browser_request)])
def finance_cancel(po_id: str, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    finance.cancel(db, po, scope, user.id)
    db.commit()
    return finance.finance_view(db, po, scope)


@router.get("/finance/opportunities")
def financing_opportunities(
    db: Database, user: Identity, scope: Scope, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)
):
    if finance_member(db, user, scope).kind != "financier":
        raise HTTPException(403, "Financier organization required.")
    from sqlalchemy import exists

    own_offer = exists(
        select(FinanceOffer.id).where(FinanceOffer.request_id == FinanceRequest.id, FinanceOffer.financier_id == scope)
    )
    requests = db.scalars(
        select(FinanceRequest)
        .join(ProcurementInvoice, ProcurementInvoice.id == FinanceRequest.invoice_id)
        .where(or_(and_(FinanceRequest.status == "open", ProcurementInvoice.due_at > utc_now()), own_offer))
        .order_by(FinanceRequest.created_at.desc(), FinanceRequest.id)
        .offset(offset)
        .limit(limit)
    ).all()
    rows = []
    for req in requests:
        _, invoice, po = finance.locate(db, req.id)
        selected = db.get(FinanceArrangement, req.id)
        own = db.scalar(
            select(FinanceOffer).where(FinanceOffer.request_id == req.id, FinanceOffer.financier_id == scope)
        )
        chosen = bool(selected and own and selected.offer_id == own.id)
        # Competing financiers do not see other offers or buyer/supplier private data.
        obligation = finance.finance_view(db, po, scope) if chosen else None
        rows.append(
            {
                "id": req.id,
                "status": req.status,
                "amount": str(invoice.total),
                "due_at": invoice.due_at,
                "currency": po.currency,
                "offer": finance.offer_view(own) if own else None,
                "selected": chosen,
                "outstanding": obligation["outstanding"] if obligation else None,
            }
        )
    return rows


@router.post("/finance/opportunities/{request_id}/offer", dependencies=[Depends(browser_request)])
def financing_offer(request_id: str, payload: OfferInput, db: Database, user: Identity, scope: Scope):
    if finance_member(db, user, scope, True).kind != "financier":
        raise HTTPException(403, "Financier organization required.")
    result = finance.offer(db, request_id, scope, user.id, payload)
    db.commit()
    return finance.offer_view(result)


@router.post("/finance/opportunities/{request_id}/fund", dependencies=[Depends(browser_request)])
def financing_fund(request_id: str, db: Database, user: Identity, scope: Scope):
    if finance_member(db, user, scope, True).kind != "financier":
        raise HTTPException(403, "Financier organization required.")
    finance.fund(db, request_id, scope, user.id)
    db.commit()
    return {"status": "simulated_funded"}


@router.post("/purchase-orders/{po_id}/payment", dependencies=[Depends(browser_request)])
def financing_payment(po_id: str, payload: PaymentInput, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    try:
        finance.settle(db, po, scope, user.id, payload)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Conflicting transaction reference. Review and retry.") from exc
    return finance.finance_view(db, po, scope)


@router.get("/ledger")
def procurement_ledger(db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    return ledger_view(db, scope)


@router.get("/reconciliation")
def reconciliation_records(db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    rows = db.scalars(
        select(BankRecord).where(BankRecord.organization_id == scope).order_by(BankRecord.created_at.desc())
    ).all()
    return [finance.bank_view(row) for row in rows]


@router.post("/reconciliation", dependencies=[Depends(browser_request)])
def reconcile_statement(payload: PaymentInput, db: Database, user: Identity, scope: Scope):
    if finance_member(db, user, scope, True).kind != "buyer":
        raise HTTPException(403, "Buyer workspace must import its own simulated statement.")
    db.execute(select(Workspace.id).where(Workspace.id == scope).with_for_update())
    row = finance.reconcile(db, scope, payload)
    db.commit()
    return finance.bank_view(row)


class RiskComment(BaseModel):
    comment: str = Field(min_length=3, max_length=500)


@router.get("/insights")
def procurement_insights(db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    return insights.dashboard(db, scope)


@router.get("/risk")
def risk_alerts(db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    return insights.risks(db, scope)


@router.post("/risk/{key}/review", dependencies=[Depends(browser_request)])
def review_risk(key: str, payload: RiskComment, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope, True)
    db.execute(select(Workspace.id).where(Workspace.id == scope).with_for_update())
    if not any(row["key"] == key for row in insights.risks(db, scope)):
        raise HTTPException(404, "Risk event not found.")
    review = db.get(RiskReview, (scope, key))
    if review is not None:
        raise HTTPException(409, "Risk already reviewed.")
    db.add(RiskReview(organization_id=scope, key=key, reviewed_by=user.id, comment=payload.comment))
    db.commit()
    return {"reviewed": True}


@router.get("/notifications")
def procurement_notifications(db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    return insights.notifications(db, scope, user.id)


@router.post("/notifications/{event_id}/read", dependencies=[Depends(browser_request)])
def mark_notification(event_id: str, db: Database, user: Identity, scope: Scope):
    finance_member(db, user, scope)
    db.execute(select(Workspace.id).where(Workspace.id == scope).with_for_update())
    if not any(event["id"] == event_id for event in insights.notifications(db, scope, user.id)):
        raise HTTPException(404, "Notification not found.")
    if not db.get(NotificationRead, (scope, user.id, event_id)):
        db.add(NotificationRead(organization_id=scope, user_id=user.id, event_id=event_id))
        db.commit()
    return {"read": True}


@router.put("/purchase-orders/{po_id}", dependencies=[Depends(browser_request)])
def edit_draft(po_id: str, payload: PurchaseInput, db: Database, user: Identity, scope: Scope):
    scope_member(db, user, scope, True)
    po = accessible_order(db, po_id, scope, lock=True)
    if po.buyer_id != scope or po.status != "draft":
        raise HTTPException(409, "Only the buyer can edit a draft order.")
    supplier = db.get(ProcurementOrganization, payload.supplier_id)
    if supplier is None or supplier.kind != "supplier" or payload.supplier_id == scope:
        raise HTTPException(422, "Select an enrolled supplier.")
    totals = [calculate_line(item) for item in payload.items]
    old = po.total
    total = sum(totals, Decimal("0"))
    if total <= 0 or total >= 10**16:
        raise HTTPException(422, "Purchase order total outside supported range.")
    for old_item in db.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.id)):
        db.delete(old_item)
    db.flush()
    po.supplier_id = payload.supplier_id
    po.delivery_address = payload.delivery_address
    po.payment_terms_days = payload.payment_terms_days
    po.total = total
    for line, amount in zip(payload.items, totals, strict=True):
        db.add(PurchaseOrderItem(id=uuid4().hex, purchase_order_id=po.id, **line.model_dump(), total=amount))
    record_event(db, po, user.id, scope, "draft_edited", po.status, f"Total INR {old} to {total}")
    db.commit()
    return po_view(db, po)
