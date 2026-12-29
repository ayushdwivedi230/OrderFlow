from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.app.api.procurement import change_state, create_order, enroll, list_orders, order_detail
from backend.app.models.user import User
from backend.app.models.workspace import Workspace, WorkspaceMember
from backend.app.schemas.procurement import LineInput, OrganizationInput, PurchaseInput, TransitionInput
from backend.app.services.procurement import calculate_line


def company(db, kind, role="owner"):
    uid, wid = uuid4().hex, uuid4().hex
    user = User(
        id=uid, email=uid + "@example.test", full_name="Test User", hashed_password="not-a-password", role="customer"
    )
    db.add(user)
    db.add(Workspace(id=wid, slug=wid, name=kind, industry="Manufacturing"))
    db.flush()
    db.add(WorkspaceMember(workspace_id=wid, user_id=uid, role=role))
    if db.get_bind().dialect.name == "postgresql":
        from backend.app.security.workspaces import provision_schema

        provision_schema(db, wid)
    db.commit()
    if role == "owner":
        enroll(OrganizationInput(kind=kind), db, user, wid)
    return user, wid


@pytest.fixture(autouse=True)
def drop_test_private_schemas(request):
    if "db_session" not in request.fixturenames:
        yield
        return
    db = request.getfixturevalue("db_session")
    yield
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import select
        from sqlalchemy.schema import DropSchema

        from backend.app.security.workspaces import workspace_schema

        db.rollback()
        for wid in db.scalars(select(Workspace.id)).all():
            db.execute(DropSchema(workspace_schema(wid), cascade=True, if_exists=True))
        db.commit()


def add_catalog_product(db, scope, product):
    from backend.app.services.procurement_fulfillment import catalog_table

    table = catalog_table(db, scope)
    db.execute(
        table.insert().values(
            id=product.id,
            sku=product.sku,
            name=product.name,
            price=product.price,
            stock_quantity=product.stock_quantity,
            is_active=True,
            storefront_visible=True,
        )
    )


def catalog_stock(db, scope, sku):
    from sqlalchemy import select

    from backend.app.services.procurement_fulfillment import catalog_table

    table = catalog_table(db, scope)
    return db.scalar(select(table.c.stock_quantity).where(table.c.sku == sku))


def test_decimal_pricing():
    line = LineInput(
        sku="X", description="Item", quantity=2, unit_price="99.99", tax_percent="18", discount_percent="10"
    )
    assert calculate_line(line) == Decimal("212.38")


def test_purchase_lifecycle_and_isolation(db_session):
    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    outsider, oid = company(db, "buyer")
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial district",
        payment_terms_days=30,
        items=[LineInput(sku="A", description="Equipment", quantity=10, unit_price="10000")],
    )
    po = create_order(payload, db, buyer, bid, "request-1234")
    assert po["total"] == "100000.00"
    assert create_order(payload, db, buyer, bid, "request-1234")["id"] == po["id"]
    with pytest.raises(HTTPException) as error:
        order_detail(po["id"], db, supplier, sid)
    assert error.value.status_code == 404
    with pytest.raises(HTTPException) as error:
        order_detail(po["id"], db, outsider, oid)
    assert error.value.status_code == 404
    submitted = change_state(po["id"], TransitionInput(action="submit"), db, buyer, bid)
    assert submitted["status"] == "submitted"
    assert list_orders(db, supplier, sid, 0, 50)[0]["id"] == po["id"]
    with pytest.raises(HTTPException) as error:
        change_state(po["id"], TransitionInput(action="accept"), db, buyer, bid)
    assert error.value.status_code == 409
    accepted = change_state(po["id"], TransitionInput(action="accept"), db, supplier, sid)
    assert accepted["status"] == "accepted"
    assert [event["action"] for event in accepted["events"]] == ["create", "submit", "accept"]
    with pytest.raises(HTTPException):
        change_state(po["id"], TransitionInput(action="cancel"), db, buyer, bid)


def test_non_member_and_conflicting_idempotency(db_session):
    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    with pytest.raises(HTTPException) as error:
        list_orders(db, buyer, sid, 0, 50)
    assert error.value.status_code == 404
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial district",
        payment_terms_days=30,
        items=[LineInput(sku="A", description="Equipment", quantity=1, unit_price="100")],
    )
    create_order(payload, db, buyer, bid, "request-5678")
    with pytest.raises(HTTPException) as error:
        create_order(payload.model_copy(update={"payment_terms_days": 40}), db, buyer, bid, "request-5678")
    assert error.value.status_code == 409


def test_cancelled_unsubmitted_draft_stays_private(db_session):
    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial district",
        payment_terms_days=30,
        items=[LineInput(sku="A", description="Equipment", quantity=1, unit_price="100")],
    )
    po = create_order(payload, db, buyer, bid, "request-9999")
    change_state(po["id"], TransitionInput(action="cancel"), db, buyer, bid)
    assert not list_orders(db, supplier, sid, 0, 50)
    with pytest.raises(HTTPException) as error:
        order_detail(po["id"], db, supplier, sid)
    assert error.value.status_code == 404


def test_http_validation_and_scope(db_session):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.app.api.procurement import router
    from backend.app.database import get_db
    from backend.app.security.auth import get_current_user

    db = db_session
    buyer, bid = company(db, "buyer")
    _, sid = company(db, "supplier")
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: buyer
    client = TestClient(app)
    assert client.get("/api/procurement/organization", headers={"X-OrderFlow-Workspace": sid}).status_code == 404
    headers = {"X-OrderFlow-Workspace": bid, "X-OrderFlow-Session": "1", "Idempotency-Key": "test-http-key"}
    payload = {
        "supplier_id": sid,
        "delivery_address": "Industrial district",
        "payment_terms_days": 30,
        "items": [{"sku": "X", "description": "Equipment", "quantity": 10, "unit_price": "10000"}],
    }
    response = client.post("/api/procurement/purchase-orders", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    assert response.json()["total"] == "100000.00"
    assert (
        client.post("/api/procurement/purchase-orders", headers=headers, json={**payload, "total": "1"}).status_code
        == 422
    )


def test_reservation_partial_shipments_and_receipts(db_session):
    from backend.app.api.procurement import dispatch_order, receive_order, release_order, reserve_order
    from backend.app.models.product import Product
    from backend.app.schemas.procurement import ShipmentInput, ShipmentLineInput

    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    product = Product(id=uuid4().hex, sku="B2B-100", name="Equipment", price=Decimal("10000"), stock_quantity=10)
    add_catalog_product(db, sid, product)
    db.commit()
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial district",
        payment_terms_days=30,
        items=[LineInput(sku=product.sku, description="Equipment", quantity=10, unit_price="10000")],
    )
    po = create_order(payload, db, buyer, bid, "fulfill-1234")
    po_id = po["id"]
    change_state(po_id, TransitionInput(action="submit"), db, buyer, bid)
    change_state(po_id, TransitionInput(action="accept"), db, supplier, sid)
    reserved = reserve_order(po_id, db, supplier, sid)
    assert reserved["fulfillment"]["reserved"] == 10
    assert catalog_stock(db, sid, product.sku) == 0
    release_order(po_id, db, supplier, sid)
    assert catalog_stock(db, sid, product.sku) == 10
    reserve_order(po_id, db, supplier, sid)
    reserve_order(po_id, db, supplier, sid)
    assert catalog_stock(db, sid, product.sku) == 0
    item_id = reserved["items"][0]["id"]
    shipment = ShipmentInput(reference="SHIP-1", items=[ShipmentLineInput(item_id=item_id, quantity=4)])
    dispatched = dispatch_order(po_id, shipment, db, supplier, sid)
    assert dispatched["fulfillment"]["dispatched"] == 4
    assert dispatch_order(po_id, shipment, db, supplier, sid)["fulfillment"]["dispatched"] == 4
    with pytest.raises(HTTPException):
        release_order(po_id, db, supplier, sid)
    with pytest.raises(HTTPException):
        dispatch_order(
            po_id,
            ShipmentInput(reference="SHIP-2", items=[ShipmentLineInput(item_id=item_id, quantity=7)]),
            db,
            supplier,
            sid,
        )
    received = receive_order(po_id, dispatched["fulfillment"]["shipments"][0]["id"], db, buyer, bid)
    assert received["fulfillment"]["status"] == "partially_fulfilled"
    final = dispatch_order(
        po_id,
        ShipmentInput(reference="SHIP-2", items=[ShipmentLineInput(item_id=item_id, quantity=6)]),
        db,
        supplier,
        sid,
    )
    final = receive_order(po_id, final["fulfillment"]["shipments"][1]["id"], db, buyer, bid)
    assert final["fulfillment"]["status"] == "fulfilled"
    assert final["fulfillment"]["received"] == 10
    assert all(s["grn_reference"] for s in final["fulfillment"]["shipments"])


@pytest.mark.parametrize("matched", [True, False])
def test_full_invoice_matching_and_segregation(db_session, matched):
    from backend.app.api.procurement import approve_order, dispatch_order, invoice_order, receive_order, reserve_order
    from backend.app.models.product import Product
    from backend.app.schemas.procurement import (
        ApprovalInput,
        InvoiceInput,
        InvoiceLineInput,
        ShipmentInput,
        ShipmentLineInput,
    )

    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    checker, _ = company(db, "buyer")
    db.add(WorkspaceMember(workspace_id=bid, user_id=checker.id, role="admin"))
    product = Product(id=uuid4().hex, sku="INV-100", name="Equipment", price=Decimal("10000"), stock_quantity=10)
    add_catalog_product(db, sid, product)
    db.commit()
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial district",
        payment_terms_days=30,
        items=[LineInput(sku=product.sku, description="Equipment", quantity=10, unit_price="10000")],
    )
    po = create_order(payload, db, buyer, bid, "invoice-1234")
    po_id = po["id"]
    item_id = po["items"][0]["id"]
    change_state(po_id, TransitionInput(action="submit"), db, buyer, bid)
    change_state(po_id, TransitionInput(action="accept"), db, supplier, sid)
    reserve_order(po_id, db, supplier, sid)
    invoice = InvoiceInput(
        reference="INV-123",
        items=[
            InvoiceLineInput(
                item_id=item_id,
                quantity=10,
                unit_price="10000" if matched else "11000",
                tax_percent="0",
                discount_percent="0",
            )
        ],
    )
    with pytest.raises(HTTPException):
        invoice_order(po_id, invoice, db, supplier, sid)
    shipped = dispatch_order(
        po_id,
        ShipmentInput(reference="SHIP-1", items=[ShipmentLineInput(item_id=item_id, quantity=10)]),
        db,
        supplier,
        sid,
    )
    receive_order(po_id, shipped["fulfillment"]["shipments"][0]["id"], db, buyer, bid)
    invoiced = invoice_order(po_id, invoice, db, supplier, sid)["invoice"]
    with pytest.raises(HTTPException):
        invoice_order(po_id, invoice, db, supplier, sid)
    with pytest.raises(HTTPException):
        approve_order(po_id, ApprovalInput(action="approve"), db, buyer, bid)
    if matched:
        assert invoiced["total"] == "100000.00"
        assert invoiced["status"] == "pending_approval"
        assert not invoiced["items"][0]["discrepancies"]
        assert (
            approve_order(po_id, ApprovalInput(action="approve"), db, checker, bid)["invoice"]["status"] == "approved"
        )
    else:
        assert invoiced["status"] == "exception"
        assert {x["field"] for x in invoiced["items"][0]["discrepancies"]} == {"unit_price", "line_total"}
        with pytest.raises(HTTPException):
            approve_order(po_id, ApprovalInput(action="approve"), db, checker, bid)
        assert (
            approve_order(po_id, ApprovalInput(action="reject", comment="Incorrect price"), db, checker, bid)[
                "invoice"
            ]["status"]
            == "rejected"
        )


def test_full_finance_settlement_and_reconciliation(db_session):

    from backend.app.api.procurement import (
        finance_accept,
        finance_request,
        financing_fund,
        financing_offer,
        financing_opportunities,
        financing_payment,
        order_finance,
        procurement_ledger,
        reconcile_statement,
    )
    from backend.app.models.procurement import PurchaseOrder
    from backend.app.schemas.procurement_finance import AcceptOfferInput, OfferInput, PaymentInput

    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    lender, lid = company(db, "financier")
    competitor, cid = company(db, "financier")
    outsider, oid = company(db, "buyer")
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial estate",
        payment_terms_days=30,
        items=[LineInput(sku="EQ", description="Equipment", quantity=10, unit_price="10000")],
    )
    view = create_order(payload, db, buyer, bid, "finance-e2e")
    from backend.app.api.procurement import approve_order, dispatch_order, invoice_order, receive_order, reserve_order
    from backend.app.models.product import Product
    from backend.app.schemas.procurement import (
        ApprovalInput,
        InvoiceInput,
        InvoiceLineInput,
        ShipmentInput,
        ShipmentLineInput,
    )

    checker, _ = company(db, "buyer")
    db.add(WorkspaceMember(workspace_id=bid, user_id=checker.id, role="admin"))
    add_catalog_product(
        db, sid, Product(id=uuid4().hex, sku="EQ", name="Equipment", price=Decimal("10000"), stock_quantity=10)
    )
    db.commit()
    po = db.get(PurchaseOrder, view["id"])
    line_id = view["items"][0]["id"]
    change_state(po.id, TransitionInput(action="submit"), db, buyer, bid)
    change_state(po.id, TransitionInput(action="accept"), db, supplier, sid)
    reserve_order(po.id, db, supplier, sid)
    sent = dispatch_order(
        po.id,
        ShipmentInput(reference="FIN-SHIP", items=[ShipmentLineInput(item_id=line_id, quantity=10)]),
        db,
        supplier,
        sid,
    )
    receive_order(po.id, sent["fulfillment"]["shipments"][0]["id"], db, buyer, bid)
    invoice_order(
        po.id,
        InvoiceInput(
            reference="FIN-INV-1",
            items=[
                InvoiceLineInput(
                    item_id=line_id, quantity=10, unit_price="10000", tax_percent="0", discount_percent="0"
                )
            ],
        ),
        db,
        supplier,
        sid,
    )
    approve_order(po.id, ApprovalInput(action="approve"), db, checker, bid)
    assert procurement_ledger(db, buyer, bid)["balanced"]
    with pytest.raises(HTTPException):
        finance_request(po.id, db, outsider, oid)
    result = finance_request(po.id, db, supplier, sid)
    rid = result["request_id"]
    with pytest.raises(HTTPException):
        finance_request(po.id, db, supplier, sid)
    assert financing_opportunities(db, lender, lid, 0, 50)[0]["id"] == rid
    first = financing_offer(rid, OfferInput(rate="12", fee="100"), db, lender, lid)
    second = financing_offer(rid, OfferInput(rate="14", fee="0"), db, competitor, cid)
    assert Decimal(first["payout"]) + Decimal(first["charge"]) + Decimal(first["fee"]) == Decimal("100000")
    assert len(order_finance(po.id, db, supplier, sid)["offers"]) == 2
    assert order_finance(po.id, db, buyer, bid)["offers"] == []
    accepted = finance_accept(po.id, AcceptOfferInput(offer_id=first["id"]), db, supplier, sid)
    assert accepted["status"] == "accepted"
    with pytest.raises(HTTPException):
        finance_accept(po.id, AcceptOfferInput(offer_id=second["id"]), db, supplier, sid)
    with pytest.raises(HTTPException):
        financing_fund(rid, db, competitor, cid)
    with pytest.raises(HTTPException):
        financing_payment(po.id, PaymentInput(reference="blocked-001", amount="1000"), db, buyer, bid)
    financing_fund(rid, db, lender, lid)
    financing_fund(rid, db, lender, lid)
    funded = order_finance(po.id, db, buyer, bid)
    assert funded["status"] == "funded" and funded["creditor_id"] == lid
    first_payment = PaymentInput(reference="sim-payment-1", amount="40000")
    assert financing_payment(po.id, first_payment, db, buyer, bid)["outstanding"] == "60000.00"
    assert financing_payment(po.id, first_payment, db, buyer, bid)["outstanding"] == "60000.00"
    with pytest.raises(HTTPException):
        financing_payment(po.id, PaymentInput(reference="overpay-001", amount="70000"), db, buyer, bid)
    assert reconcile_statement(first_payment, db, buyer, bid)["status"] == "matched"
    assert (
        reconcile_statement(PaymentInput(reference="unknown-001", amount="1000"), db, buyer, bid)["status"]
        == "unmatched"
    )
    second_payment = PaymentInput(reference="sim-payment-2", amount="60000")
    assert (
        reconcile_statement(PaymentInput(reference=second_payment.reference, amount="59999"), db, buyer, bid)["status"]
        == "unmatched"
    )
    done = financing_payment(po.id, second_payment, db, buyer, bid)
    assert done["status"] == "settled" and done["outstanding"] == "0.00"
    assert (
        reconcile_statement(PaymentInput(reference=second_payment.reference, amount="59999"), db, buyer, bid)["status"]
        == "discrepancy"
    )
    for user, scope in [(buyer, bid), (supplier, sid), (lender, lid)]:
        ledger = procurement_ledger(db, user, scope)
        assert ledger["balanced"] and ledger["journals"]
        for entry in ledger["journals"]:
            assert sum(Decimal(line["debit"]) for line in entry["lines"]) == sum(
                Decimal(line["credit"]) for line in entry["lines"]
            )
    assert not procurement_ledger(db, competitor, cid)["journals"]


def test_unbalanced_ledger_rejected(db_session):
    from backend.app.services.procurement_ledger import post

    with pytest.raises(ValueError):
        post(db_session, "missing", "missing", "invalid", [("cash", Decimal("5"), Decimal("0"))])


def test_concurrent_finance_accept_and_payment_postgres(db_session):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import timedelta
    from threading import Barrier

    from sqlalchemy.orm import Session

    from backend.app.api.procurement import (
        finance_accept,
        finance_request,
        financing_fund,
        financing_offer,
        financing_payment,
        order_finance,
    )
    from backend.app.database import utc_now
    from backend.app.models.procurement import ProcurementInvoice, PurchaseOrder
    from backend.app.schemas.procurement_finance import AcceptOfferInput, OfferInput, PaymentInput
    from backend.app.services.procurement_ledger import recognize

    db = db_session
    if db.get_bind().dialect.name != "postgresql":
        pytest.skip("PostgreSQL row-locking concurrency required")
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    lender, lid = company(db, "financier")
    competitor, cid = company(db, "financier")
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial estate",
        payment_terms_days=30,
        items=[LineInput(sku="RACE", description="Equipment", quantity=10, unit_price="10000")],
    )
    pid = create_order(payload, db, buyer, bid, "finance-race")["id"]
    change_state(pid, TransitionInput(action="submit"), db, buyer, bid)
    change_state(pid, TransitionInput(action="accept"), db, supplier, sid)
    po = db.get(PurchaseOrder, pid)
    invoice = ProcurementInvoice(
        id=uuid4().hex,
        purchase_order_id=pid,
        supplier_id=sid,
        reference="RACE-1",
        status="approved",
        total=Decimal("100000"),
        created_by=supplier.id,
        due_at=utc_now() + timedelta(days=30),
    )
    db.add(invoice)
    db.flush()
    recognize(db, po, invoice)
    db.commit()
    rid = finance_request(pid, db, supplier, sid)["request_id"]
    first = financing_offer(rid, OfferInput(rate="12"), db, lender, lid)["id"]
    second = financing_offer(rid, OfferInput(rate="13"), db, competitor, cid)["id"]
    supplier_id = supplier.id
    buyer_id = buyer.id
    bind = db.get_bind()
    barrier = Barrier(2)

    def race_accept(offer_id):
        with Session(bind) as tx:
            actor = tx.get(User, supplier_id)
            barrier.wait(timeout=10)
            try:
                finance_accept(pid, AcceptOfferInput(offer_id=offer_id), tx, actor, sid)
                return 200
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(race_accept, [first, second])) == [200, 409]
    db.expire_all()
    winning = order_finance(pid, db, supplier, sid)["accepted_offer_id"]
    if winning == first:
        financing_fund(rid, db, lender, lid)
    else:
        financing_fund(rid, db, competitor, cid)
    barrier = Barrier(2)

    def race_pay(reference):
        with Session(bind) as tx:
            actor = tx.get(User, buyer_id)
            barrier.wait(timeout=10)
            try:
                financing_payment(pid, PaymentInput(reference=reference, amount="60000"), tx, actor, bid)
                return 200
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(race_pay, ["payment-race-1", "payment-race-2"])) == [200, 422]
    db.expire_all()
    assert order_finance(pid, db, buyer, bid)["outstanding"] == "40000.00"


def test_draft_edit_and_insights_read_scope(db_session):
    from backend.app.api.procurement import (
        RiskComment,
        edit_draft,
        mark_notification,
        procurement_insights,
        procurement_notifications,
        reconcile_statement,
        review_risk,
        risk_alerts,
    )
    from backend.app.schemas.procurement_finance import PaymentInput

    db = db_session
    buyer, bid = company(db, "buyer")
    supplier, sid = company(db, "supplier")
    outsider, oid = company(db, "buyer")
    payload = PurchaseInput(
        supplier_id=sid,
        delivery_address="Industrial estate",
        payment_terms_days=30,
        items=[LineInput(sku="A", description="Equipment", quantity=10, unit_price="10000")],
    )
    po = create_order(payload, db, buyer, bid, "edit-123456")
    revised = payload.model_copy(
        update={"items": [LineInput(sku="B", description="Component", quantity=5, unit_price="1000")]}
    )
    edited = edit_draft(po["id"], revised, db, buyer, bid)
    assert edited["total"] == "5000.00"
    assert procurement_insights(db, supplier, sid)["orders"] == 0
    change_state(po["id"], TransitionInput(action="submit"), db, buyer, bid)
    assert procurement_insights(db, supplier, sid)["orders"] == 1
    with pytest.raises(HTTPException):
        edit_draft(po["id"], payload, db, buyer, bid)
    events = procurement_notifications(db, supplier, sid)
    assert events and not events[0]["read"]
    mark_notification(events[0]["id"], db, supplier, sid)
    assert procurement_notifications(db, supplier, sid)[0]["read"]
    with pytest.raises(HTTPException):
        mark_notification(events[0]["id"], db, outsider, oid)
    reconcile_statement(PaymentInput(reference="unmatched-1", amount="500"), db, buyer, bid)
    alert = risk_alerts(db, buyer, bid)[0]
    assert alert["rule"] == "UNMATCHED_STATEMENT" and not alert["reviewed"]
    review_risk(alert["key"], RiskComment(comment="Verify statement reference"), db, buyer, bid)
    assert risk_alerts(db, buyer, bid)[0]["reviewed"]
    assert risk_alerts(db, outsider, oid) == []
