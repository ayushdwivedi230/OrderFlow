"""Fictional demonstration data. Run only on a confirmed local development PostgreSQL DB."""

import os
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from backend.app.api import procurement as api
from backend.app.config import settings
from backend.app.database import engine
from backend.app.models.procurement import ProcurementOrganization
from backend.app.models.user import User
from backend.app.models.workspace import Workspace, WorkspaceMember
from backend.app.schemas.procurement import (
    ApprovalInput,
    InvoiceInput,
    InvoiceLineInput,
    LineInput,
    PurchaseInput,
    ShipmentInput,
    ShipmentLineInput,
    TransitionInput,
)
from backend.app.schemas.procurement_finance import AcceptOfferInput, OfferInput, PaymentInput
from backend.app.security.auth import hash_password
from backend.app.security.workspaces import provision_schema
from backend.app.services.procurement_fulfillment import catalog_table


def run():
    url = make_url(settings.effective_database_url)
    password = os.environ.get("ORDERFLOW_DEMO_PASSWORD", "")
    if (
        settings.APP_ENV.lower() == "production"
        or not settings.is_demo_enabled
        or url.get_backend_name() != "postgresql"
        or url.host not in {"localhost", "127.0.0.1", "::1"}
    ):
        raise SystemExit("Demo seed requires a local non-production PostgreSQL database.")
    if os.environ.get("ORDERFLOW_CONFIRM_DEMO") != "YES" or len(password) < 12:
        raise SystemExit("Set ORDERFLOW_CONFIRM_DEMO=YES and a unique ORDERFLOW_DEMO_PASSWORD (12+ characters).")
    with engine.begin() as conn, Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False) as db:
        if db.scalar(select(Workspace.id).where(Workspace.slug == "demo-kaveri-buyer")):
            print("Demo dataset already exists; no duplicate records created.")
            return

        def user(name):
            account = User(
                id=uuid4().hex,
                email=f"{name}@orderflow.demo.invalid",
                full_name=name.replace("-", " ").title(),
                hashed_password=hash_password(password),
                role="customer",
            )
            db.add(account)
            db.flush()
            return account

        def org(slug, name, kind, owner):
            workspace = Workspace(id=uuid4().hex, slug=slug, name=name, industry="Fictional B2B manufacturing")
            db.add(workspace)
            db.flush()
            db.add_all(
                [
                    WorkspaceMember(workspace_id=workspace.id, user_id=owner.id, role="owner"),
                    ProcurementOrganization(workspace_id=workspace.id, kind=kind),
                ]
            )
            db.flush()
            provision_schema(db, workspace.id)
            return workspace.id

        buyer, supplier, checker, lender, other = [
            user(name) for name in ("demo-buyer", "demo-supplier", "demo-checker", "demo-lender-a", "demo-lender-b")
        ]
        bid = org("demo-kaveri-buyer", "Kaveri Works (fictional)", "buyer", buyer)
        sid = org("demo-aravalli-supplier", "Aravalli Components (fictional)", "supplier", supplier)
        lid = org("demo-narmada-lender", "Narmada Finance (fictional)", "financier", lender)
        cid = org("demo-godavari-lender", "Godavari Capital (fictional)", "financier", other)
        db.add(WorkspaceMember(workspace_id=bid, user_id=checker.id, role="admin"))
        table = catalog_table(db, sid)
        db.execute(
            table.insert().values(
                id=uuid4().hex,
                sku="DEMO-COMPONENT",
                name="Demo assembly",
                price=10000,
                stock_quantity=100,
                is_active=True,
                storefront_visible=True,
            )
        )
        db.commit()

        def scenario(key, price="10000", finish=True):
            po = api.create_order(
                PurchaseInput(
                    supplier_id=sid,
                    delivery_address="Fictional Pune industrial estate",
                    payment_terms_days=30,
                    items=[
                        LineInput(
                            sku="DEMO-COMPONENT",
                            description="Demo industrial assembly",
                            quantity=10,
                            unit_price="10000",
                        )
                    ],
                ),
                db,
                buyer,
                bid,
                key,
            )
            pid, item = po["id"], po["items"][0]["id"]
            api.change_state(pid, TransitionInput(action="submit"), db, buyer, bid)
            api.change_state(pid, TransitionInput(action="accept"), db, supplier, sid)
            api.reserve_order(pid, db, supplier, sid)
            shipment = api.dispatch_order(
                pid,
                ShipmentInput(reference=key + "-SHIP", items=[ShipmentLineInput(item_id=item, quantity=10)]),
                db,
                supplier,
                sid,
            )
            if not finish:
                return pid
            api.receive_order(pid, shipment["fulfillment"]["shipments"][0]["id"], db, buyer, bid)
            api.invoice_order(
                pid,
                InvoiceInput(
                    reference=key + "-INV",
                    items=[
                        InvoiceLineInput(
                            item_id=item, quantity=10, unit_price=price, tax_percent="0", discount_percent="0"
                        )
                    ],
                ),
                db,
                supplier,
                sid,
            )
            if price == "10000":
                api.approve_order(pid, ApprovalInput(action="approve"), db, checker, bid)
            return pid

        pid = scenario("DEMO-FINANCE-001")
        rid = api.finance_request(pid, db, supplier, sid)["request_id"]
        first = api.financing_offer(rid, OfferInput(rate="12", fee="100"), db, lender, lid)
        api.financing_offer(rid, OfferInput(rate="14", fee="0"), db, other, cid)
        api.finance_accept(pid, AcceptOfferInput(offer_id=first["id"]), db, supplier, sid)
        api.financing_fund(rid, db, lender, lid)
        api.financing_payment(pid, PaymentInput(reference="DEMO-PAYMENT-1", amount="40000"), db, buyer, bid)
        api.reconcile_statement(PaymentInput(reference="DEMO-PAYMENT-1", amount="40000"), db, buyer, bid)
        api.reconcile_statement(PaymentInput(reference="DEMO-UNMATCHED", amount="1000"), db, buyer, bid)
        scenario("DEMO-EXCEPTION-002", price="11000")
        scenario("DEMO-DELIVERY-003", finish=False)
        scenario("DEMO-UNPAID-004")
        db.commit()
    print("Demo created: funded partial settlement, invoice exception, pending receipt, approved unpaid invoice.")
    print("Accounts: demo-buyer, demo-supplier, demo-checker, demo-lender-a, demo-lender-b @orderflow.demo.invalid")


if __name__ == "__main__":
    run()
