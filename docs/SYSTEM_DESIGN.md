# System design — OrderFlow 2.0

OrderFlow preserves the original storefront, private merchant operations, inventory engine, authentication, Celery/outbox and observability. A shared procurement domain links independently enrolled buyer, supplier and financier workspaces.

```mermaid
flowchart LR
  U[React authenticated workspace] --> API[FastAPI procurement API]
  API --> IAM[JWT and workspace membership]
  API --> PO[Shared purchase orders and invoices]
  PO --> W[Supplier private inventory schema]
  PO --> F[Simulated finance and receipts]
  F --> L[Organization journals]
  F --> R[Payment / bank reconciliation]
  R --> D[Metrics, risk, notification center]
  PO --> A[Append-only business events]
```

FastAPI dependencies enforce identity and per-workspace authorization. Cross-tenant contracts live in shared tables; no private operational schema is exposed. Procurement services run synchronously in one SQL transaction, lock the purchase order before mutations, and use conditional stock updates. Legacy order processing keeps its existing worker pipeline. The finance module never calls a bank or payment provider. The educational ledger records accrual-style simplified entries, excluding GST split, cash funding capital, provisioning and regulatory accounting. Release requires PostgreSQL concurrency checks and frontend build. SQLite is a test convenience only.
