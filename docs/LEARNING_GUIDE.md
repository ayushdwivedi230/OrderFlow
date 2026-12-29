# Procurement learning guide (checkpoint)

## Architecture
The domain spans multiple existing company workspaces. The public identity database stores procurement contracts and the two participating workspace IDs. Private product catalog rows stay in the supplier schema. Authorization checks use the real workspace membership, not an arbitrary role or organization ID from request bodies.

```mermaid
flowchart LR
  U[JWT identity] --> M[Workspace membership]
  M --> P[Procurement API]
  P --> C[Shared purchase orders]
  P --> I[Supplier catalog inventory]
  C --> S[Shipments and receipts]
  S --> V[Invoice matching]
  V --> A[Independent buyer checker]
```

## Business rules
- `backend/app/services/procurement.py` computes line totals via Decimal and ROUND_HALF_UP, verifies participant scope and defines allowed PO transitions.
- `backend/app/services/procurement_fulfillment.py` reserves supplier inventory in deterministic SKU order, rolls back partial reservations on failure and locks the contract for shipment quantities. The existing retailer catalog stock is shared, preventing a separate arbitrary inventory pool. PostgreSQL row locking remains a release gate.
- `backend/app/services/procurement_invoice.py` calculates full invoice amounts and compares each line to both contract and confirmed receipts; immutable validation evidence is stored. An independent authorized buyer approves a match.
- `backend/app/api/procurement.py` holds request authorization and transaction boundaries. `frontend/src/pages/ProcurementPage.tsx` is the React transaction workspace.
- `backend/tests/test_procurement.py` demonstrates INR 100,000 matching, policy failures and idempotent creation, partial deliveries and invoice exceptions.
- `alembic/versions/0009_b2b_procurement.py`, `0010_b2b_fulfillment.py`, and `0011_b2b_invoice.py` are additive migrations. They refuse downgrade when business records exist.

## Study questions
1. Why store a shared contract instead of copying it across two tenant schemas? Single source of truth and transactional consistency.
2. Why use Decimal? Financial currency requires deterministic cent rounding; binary floating-point may introduce error.
3. Why conditionally update inventory? Concurrent claims must not create negative stock.
4. Why are invoice fields recomputed server-side? A client cannot be trusted to send valid totals.
5. Why is a separate checker required? Separation of duties prevents an order creator or supplier invoice author from approving their own obligation.
6. Why is SQLite testing insufficient for concurrency? PostgreSQL row locking semantics are not reproduced by SQLite.

## Financial operations and reporting
- `backend/app/services/procurement_finance.py`: eligibility, competitive offers, single atomic acceptance, disbursement, assignment, payment allocation, reconciliation.
- `backend/app/services/procurement_ledger.py`: explicit balanced journal posting, independent entity perspectives, account totals and trial balance.
- `backend/app/services/procurement_insights.py`: database-backed metrics, explainable risk rules and notifications. Review/read state is persisted.
- `frontend/src/pages/FinancePanel.tsx` and `ProcurementInsights.tsx`: actual API-backed lending simulation, settlement, reconciliation, journal drill-down, analytics, risk and notifications.
- `scripts/seed_procurement_demo.py`: guarded local demonstration through real domain operations.
- Study in order: business workflows, schema, API authorization, purchase state and inventory locks, invoice validation, financing, obligation and journal model, reconciliation, tests. Independently run the demo and explain the arithmetic before interviews.
