"""B2B reservation and receipt operations share one transaction with the supplier catalog."""

from typing import cast
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import MetaData, Table, func, select, update
from sqlalchemy.orm import Session

from backend.app.database import utc_now
from backend.app.models.procurement import (
    ProcurementReservation,
    ProcurementShipment,
    ProcurementShipmentItem,
    PurchaseOrder,
    PurchaseOrderItem,
)
from backend.app.models.product import Product
from backend.app.schemas.procurement import ShipmentInput
from backend.app.security.workspaces import workspace_schema
from backend.app.services.procurement import record_event


def order_lines(db: Session, po: PurchaseOrder):
    return db.scalars(
        select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.id).order_by(PurchaseOrderItem.sku)
    ).all()


def require_party(po: PurchaseOrder, scope: str, supplier: bool) -> None:
    if scope != (po.supplier_id if supplier else po.buyer_id):
        raise HTTPException(403, "Only the responsible organization can perform this action.")
    if po.status != "accepted":
        raise HTTPException(409, "Purchase order must be accepted first.")


def catalog_table(db: Session, supplier_id: str):
    schema = workspace_schema(supplier_id) if db.get_bind().dialect.name == "postgresql" else None
    table = cast(Table, Product.__table__)
    return table.to_metadata(MetaData(), schema=schema) if schema else table


def reserve(db: Session, po: PurchaseOrder, scope: str, actor: str) -> None:
    require_party(po, scope, True)
    lines = order_lines(db, po)
    if all(db.get(ProcurementReservation, line.id) for line in lines):
        return
    table = catalog_table(db, po.supplier_id)
    # Each update atomically claims the same physical stock used by retail orders.
    # Savepoint rolls back every deduction if any SKU is unavailable.
    with db.begin_nested():
        for line in lines:
            product_id = db.execute(
                update(table)
                .where(table.c.sku == line.sku, table.c.is_active.is_(True), table.c.stock_quantity >= line.quantity)
                .values(stock_quantity=table.c.stock_quantity - line.quantity, updated_at=utc_now())
                .returning(table.c.id)
            ).scalar_one_or_none()
            if product_id is None:
                raise HTTPException(409, f"Insufficient active inventory for {line.sku}.")
            db.add(ProcurementReservation(item_id=line.id, product_id=product_id, quantity=line.quantity))
        record_event(db, po, actor, scope, "reserve_inventory", po.status)


def shipments(db: Session, po: PurchaseOrder):
    return db.scalars(
        select(ProcurementShipment)
        .where(ProcurementShipment.purchase_order_id == po.id)
        .order_by(ProcurementShipment.dispatched_at, ProcurementShipment.id)
    ).all()


def shipment_lines(db: Session, shipment: ProcurementShipment):
    return db.scalars(select(ProcurementShipmentItem).where(ProcurementShipmentItem.shipment_id == shipment.id)).all()


def shipped_quantity(db: Session, item_id: str) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.sum(ProcurementShipmentItem.quantity), 0)).where(
                ProcurementShipmentItem.item_id == item_id
            )
        )
        or 0
    )


def dispatch(db: Session, po: PurchaseOrder, scope: str, actor: str, payload: ShipmentInput) -> None:
    require_party(po, scope, True)
    existing = db.scalar(
        select(ProcurementShipment).where(
            ProcurementShipment.purchase_order_id == po.id, ProcurementShipment.reference == payload.reference
        )
    )
    requested = {line.item_id: line.quantity for line in payload.items}
    if existing:
        if {line.item_id: line.quantity for line in shipment_lines(db, existing)} != requested:
            raise HTTPException(409, "Shipment reference is already used with different quantities.")
        return
    lines = {line.id: line for line in order_lines(db, po)}
    for line in payload.items:
        reservation = db.get(ProcurementReservation, line.item_id)
        if line.item_id not in lines or reservation is None:
            raise HTTPException(409, "Each shipment item must belong to this order and be reserved.")
        if shipped_quantity(db, line.item_id) + line.quantity > reservation.quantity:
            raise HTTPException(409, "Shipment exceeds reserved quantity.")
    shipment = ProcurementShipment(id=uuid4().hex, purchase_order_id=po.id, reference=payload.reference)
    db.add(shipment)
    db.flush()
    db.add_all(ProcurementShipmentItem(shipment_id=shipment.id, **item.model_dump()) for item in payload.items)
    record_event(db, po, actor, scope, "dispatch_shipment", po.status, payload.reference)


def receive(db: Session, po: PurchaseOrder, scope: str, actor: str, shipment_id: str) -> None:
    require_party(po, scope, False)
    shipment = db.get(ProcurementShipment, shipment_id)
    if not shipment or shipment.purchase_order_id != po.id:
        raise HTTPException(404, "Shipment not found.")
    if shipment.received_at:
        return
    shipment.received_at = utc_now()
    shipment.received_by = actor
    record_event(db, po, actor, scope, "confirm_receipt", po.status, shipment.reference)


def fulfillment_view(db: Session, po: PurchaseOrder) -> dict:
    lines = order_lines(db, po)
    reserved = sum(r.quantity for line in lines if (r := db.get(ProcurementReservation, line.id)))
    received = 0
    dispatched = 0
    details = []
    for shipment in shipments(db, po):
        rows = [{"item_id": line.item_id, "quantity": line.quantity} for line in shipment_lines(db, shipment)]
        dispatched += sum(row["quantity"] for row in rows)
        if shipment.received_at:
            received += sum(row["quantity"] for row in rows)
        details.append(
            {
                "id": shipment.id,
                "reference": shipment.reference,
                "items": rows,
                "dispatched_at": shipment.dispatched_at,
                "received_at": shipment.received_at,
                "grn_reference": f"GRN-{shipment.id[:12]}" if shipment.received_at else None,
            }
        )
    ordered = sum(line.quantity for line in lines)
    status = (
        "fulfilled"
        if ordered and received == ordered
        else "partially_fulfilled"
        if received
        else "dispatched"
        if dispatched
        else "reserved"
        if reserved
        else "pending"
    )
    return {
        "ordered": ordered,
        "reserved": reserved,
        "dispatched": dispatched,
        "received": received,
        "status": status,
        "shipments": details,
    }


def release(db: Session, po: PurchaseOrder, scope: str, actor: str) -> None:
    require_party(po, scope, True)
    if shipments(db, po):
        raise HTTPException(409, "Cannot release inventory after dispatch.")
    table = catalog_table(db, po.supplier_id)
    reservations = [r for line in order_lines(db, po) if (r := db.get(ProcurementReservation, line.id))]
    if not reservations:
        return
    with db.begin_nested():
        for reservation in reservations:
            restored = db.execute(
                update(table)
                .where(table.c.id == reservation.product_id)
                .values(stock_quantity=table.c.stock_quantity + reservation.quantity, updated_at=utc_now())
                .returning(table.c.id)
            ).scalar_one_or_none()
            if restored is None:
                raise HTTPException(409, "Reserved catalog item is unavailable; manual review required.")
            db.delete(reservation)
        record_event(db, po, actor, scope, "release_inventory", po.status)
