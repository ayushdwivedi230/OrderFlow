# Database design

Additive Alembic revisions 0009–0013 extend the current PostgreSQL schema. Shared B2B tables are excluded from per-workspace schema provisioning. All financial values use Numeric and Decimal INR; foreign keys and unique constraints protect contracts, invoice references, one financing request per invoice, one offer per financier, one arrangement per request, payment references and journal event keys.

```mermaid
erDiagram
 WORKSPACE ||--o{ PROCUREMENT_ORGANIZATION : enrolls
 PROCUREMENT_ORGANIZATION ||--o{ PURCHASE_ORDER : participates
 PURCHASE_ORDER ||--|{ PURCHASE_ORDER_ITEM : contains
 PURCHASE_ORDER_ITEM ||--o| RESERVATION : reserves
 PURCHASE_ORDER ||--o{ SHIPMENT : dispatches
 SHIPMENT ||--|{ SHIPMENT_ITEM : includes
 PURCHASE_ORDER ||--o| INVOICE : bills
 INVOICE ||--|{ INVOICE_ITEM : validates
 INVOICE ||--o| FINANCE_REQUEST : offers
 FINANCE_REQUEST ||--o{ FINANCE_OFFER : compares
 FINANCE_REQUEST ||--o| FINANCE_ARRANGEMENT : selects
 INVOICE ||--o| OBLIGATION : tracks
 INVOICE ||--o{ PAYMENT : settles
 INVOICE ||--o{ JOURNAL : posts
 JOURNAL ||--|{ JOURNAL_LINE : balances
 PAYMENT ||--o{ BANK_RECORD : reconciles
```

All names are conceptual; implemented table names start b2b_. Supplier catalogue product IDs reference the private schema operationally, not via a cross-schema FK. The stock reservation is atomic in the same database transaction. Journal entries are not editable through application APIs. Existing approved invoices are backfilled by migration 0012. Downgrade is blocked when business history exists; restore a checked backup rather than silently remove financial records.
