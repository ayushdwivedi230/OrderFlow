# Business workflows

```mermaid
flowchart TD
    D[Draft PO] --> S[Submitted]
    S --> A[Supplier accepted]
    A --> R[Reserved inventory]
    R --> G[Dispatch one or more shipments]
    G --> GR[Buyer confirms goods receipts]
    GR --> I[Supplier full invoice]
    I --> V{Exact three-way match?}
    V -->|No| E[Exception / reject]
    V -->|Yes| C[Independent buyer checker]
    C -->|Approve| O[Approved obligation]
    O -->|No financing| P[Simulated buyer payment]
    O -->|Supplier requests| F[Financier offer competition]
    F --> X[Supplier accepts one unexpired offer]
    X --> Y[Selected financier records funding]
    Y --> P
    P --> Q[Payment allocation and balanced journals]
    Q --> B[Separate statement reconciliation]
```

The buyer creates and may edit drafts only. Supplier acceptance locks contractual terms. Multiple shipments and confirmed receipts are supported. The invoice implementation deliberately requires full delivery and a single full invoice per purchase order. The line-by-line engine checks SKU linkage, quantity, received quantity, unit price, discount, tax, and total. Explicit discrepancies prevent approval. An authorized checker must be distinct from the maker and supplier invoice author.

Financing: only an approved wholly unpaid future-due invoice can enter the marketplace. Each enrolled financier can submit one offer. Supplier can compare charge, fees, payout and expiry. Acceptance is transactionally exclusive; only the winning financier can fund. The supplier may cancel an open request. A financed invoice assigns the buyer's payment obligation to the selected financier. Buyer payments support partial settlement and unique references. Statement matching compares separate imported reference and amount against payment records; duplicates are detected by organization/reference.

Risk rules: invoice mismatch, overdue obligations, unmatched statement and amount discrepancy. Reviews are logged; risk labels are educational operational flags, not real credit scores. Notifications are derived from durable business events, with per-user scoped read states.
