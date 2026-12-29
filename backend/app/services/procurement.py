from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.procurement import ProcurementEvent, PurchaseOrder
from backend.app.schemas.procurement import LineInput

CENT = Decimal("0.01")
TRANSITIONS = {
    ("draft", "submit", "buyer"): "submitted",
    ("draft", "cancel", "buyer"): "cancelled",
    ("submitted", "cancel", "buyer"): "cancelled",
    ("submitted", "accept", "supplier"): "accepted",
    ("submitted", "reject", "supplier"): "rejected",
}


def calculate_line(line: LineInput) -> Decimal:
    gross = line.unit_price * line.quantity
    net = (gross * (1 - line.discount_percent / 100)).quantize(CENT, rounding=ROUND_HALF_UP)
    tax = (net * line.tax_percent / 100).quantize(CENT, rounding=ROUND_HALF_UP)
    return net + tax


def record_event(
    db: Session,
    po: PurchaseOrder,
    actor_id: str,
    workspace_id: str,
    action: str,
    previous: str | None,
    comment: str = "",
) -> None:
    db.add(
        ProcurementEvent(
            id=uuid4().hex,
            purchase_order_id=po.id,
            actor_id=actor_id,
            workspace_id=workspace_id,
            action=action,
            previous_status=previous,
            new_status=po.status,
            comment=comment,
        )
    )


def accessible_order(db: Session, po_id: str, workspace_id: str, *, lock: bool = False) -> PurchaseOrder:
    query = (
        select(PurchaseOrder)
        .where(PurchaseOrder.id == po_id)
        .where((PurchaseOrder.buyer_id == workspace_id) | (PurchaseOrder.supplier_id == workspace_id))
    )
    if lock:
        query = query.with_for_update()
    po = db.scalar(query)
    if po is None or (
        po.buyer_id != workspace_id
        and not db.scalar(
            select(ProcurementEvent.id)
            .where(ProcurementEvent.purchase_order_id == po.id, ProcurementEvent.action == "submit")
            .limit(1)
        )
    ):
        raise HTTPException(404, "Purchase order not found.")
    return po


def transition(db: Session, po: PurchaseOrder, workspace_id: str, actor_id: str, action: str, comment: str) -> None:
    side = "buyer" if po.buyer_id == workspace_id else "supplier" if po.supplier_id == workspace_id else ""
    new_status = TRANSITIONS.get((po.status, action, side))
    if new_status is None:
        raise HTTPException(409, "This action is not allowed in the current purchase order state.")
    old_status = po.status
    po.status = new_status
    record_event(db, po, actor_id, workspace_id, action, old_status, comment)
