# Interview preparation — Ayush Dwivedi

## 30-second introduction
OrderFlow is my full-stack order orchestration project that I extended into a simulated B2B procurement and invoice financing platform. React and FastAPI connect buyer, supplier and financier workspaces over PostgreSQL. The real engineering focus is tenant isolation, transactional stock reservation, invoice matching, exclusive financing acceptance, partial payment allocation, reconciliation and balanced entity-specific journals. It is an educational simulation, not a regulated lending product.

## Two-minute walkthrough
Explain conventional e-commerce first: customers browse a merchant catalog, checkout and track a fulfillment pipeline. B2B procurement differs because buyer and supplier are independent organizations, the contract exists before fulfillment, the buyer confirms the goods, and a supplier invoice becomes a payable only after independent approval. OrderFlow stores cross-company contracts in shared tables while retaining the existing private merchant catalog schema. A supplier reserves and dispatches inventory; buyer receipt establishes the evidence for exact three-way matching. A supplier can request financing for a wholly unpaid approved invoice. Financiers compare transparent simulated discount terms; one offer is accepted under a database lock. Funding assigns the buyer payment obligation to that financier, and separate balanced journals record every recognition, funding and settlement event. Buyer payments reduce the outstanding amount and imported statement records compare by reference and amount. The dashboard summarizes real records and explains operational risk flags. Discuss the trade-offs: the current implementation uses one full invoice, full-principal finance, INR and a simplified ledger; no real payments or regulation claims.

## Demonstration sequence
Open company workspaces with separate buyer, supplier, checker and financiers. Use the local fictional seed or manually create SKU stock. Create INR 100,000 PO (10 × 10,000), submit, accept, reserve, dispatch and confirm goods. Submit matched invoice. Switch to separate checker and approve. Supplier requests financing. Both financiers create offers; supplier accepts one; winning financier records simulated funding. Buyer records two partial payments, imports matched and mismatched statement rows. Open each entity ledger independently and verify total debit=credit. Show an exception invoice and attempted unauthorized approval. Never present demo funds as real.

## 48 project-specific interview questions

| # | Question | Answer |
|---|---|---|
| 1 | What business problem does OrderFlow solve? | Connect procurement and fulfillment evidence to invoice approval and simulated receivables financing, rather than unrelated CRUD screens. |
| 2 | Why extend e-commerce instead of rebuild? | Existing inventory, auth, workspace schemas, storefront and CI are working components worth preserving. |
| 3 | What is B2B procurement? | Buyer issues a purchase contract to an independent supplier, receives goods and approves its invoice. |
| 4 | What is invoice discounting? | Supplier receives earlier net simulated payout against an approved receivable; buyer settles principal later. |
| 5 | Explain the system architecture. | React calls FastAPI APIs using bearer sessions, SQLAlchemy transactions and PostgreSQL; legacy Celery remains separate. |
| 6 | Why PostgreSQL? | Transactions, referential constraints, row locks, isolation and precise numeric columns. |
| 7 | Why SQLite only for quick tests? | Its concurrency model does not validate PostgreSQL row-lock behavior. |
| 8 | How is multi-tenancy implemented? | Private operational catalog schemas plus shared contracts scoped by authenticated membership and participant IDs. |
| 9 | Why is the B2B contract shared? | A single contract avoids duplicating terms and disagreement across two tenant databases. |
| 10 | How is IDOR prevented? | Every detail and mutation derives scope from a validated workspace membership and checks buyer/supplier linkage. |
| 11 | Why are drafts private? | Suppliers should not see unsubmitted buyer intentions; the submit event gates visibility. |
| 12 | How does authentication differ from authorization? | Token identifies user; role plus membership plus object ownership decides allowed actions. |
| 13 | How do you prevent self-approval? | Buyer checker must be owner/admin and distinct from both PO creator and invoice author. |
| 14 | What is a state machine? | Central allowed transition rules reject invalid movements, e.g., accepting an already cancelled contract. |
| 15 | Why Decimal? | Binary floating-point is unsuitable for deterministic cent rounding; server performs monetary arithmetic using Decimal. |
| 16 | How are tax and discount applied? | Discount on gross line, round net, apply tax, round tax, sum totals. |
| 17 | How does idempotency work? | PO key and request digest distinguish identical retry from conflicting payload; payment reference is unique per payer. |
| 18 | What happens when two sessions reserve the same stock? | Conditional SQL update requires enough stock, with row lock ordering and transactional rollback. |
| 19 | What is a savepoint? | Inner transactional rollback boundary ensures a shortage on one SKU undoes earlier SKU deductions. |
| 20 | How do partial shipments work? | Shipment items track amounts and the service refuses cumulative dispatch beyond reserved ordered quantity. |
| 21 | What is a GRN? | Goods receipt note; buyer confirmation of a shipment creates a deterministic GRN reference. |
| 22 | How does three-way match work? | Compare PO quantity, prices, discount/tax, receipt quantity and invoice lines; persist discrepancies. |
| 23 | Does invoice validation trust the client amount? | No. Server recomputes line totals and validates against contracted terms. |
| 24 | Why full invoice only initially? | Partial invoice allocation and corrections introduce additional invariants; full receipt and single invoice provide a reliable baseline. |
| 25 | How do you prevent duplicate invoice references? | Unique supplier/reference and unique purchase-order invoice constraints. |
| 26 | When is financing eligible? | Approved, wholly unpaid, future-due invoice, no existing financing request. |
| 27 | How is rate expressed? | Annual percentage; discount principal × rate/100 × days/365 and cents rounding. |
| 28 | What is financier payout? | Principal less charge and fee. Buyer principal remains unchanged. |
| 29 | Can competing lenders see each other's offers? | No, the lender marketplace returns only own offer and redacted opportunity metadata. |
| 30 | How do you prevent duplicate funding? | PO row locking, unique arrangement per request, selected lender validation, and idempotent funded state. |
| 31 | Why lock the PO rather than every related table? | All financial commands share a root aggregate lock on the same contract, then validate current state. |
| 32 | What happens when two different offers are accepted concurrently? | One locks and commits; second sees accepted state and receives conflict. |
| 33 | What happens if buyer pays two 60k requests for a 100k obligation? | Row lock serializes them; second exceeds remaining balance and is rejected. |
| 34 | Difference between payment and reconciliation? | Payment changes obligation and ledger; statement matching independently checks external-record reference and amount. |
| 35 | What is double-entry accounting? | Each journal has equal debit and credit within an accounting entity; lines and business operation commit together. |
| 36 | Why separate entity journals? | Buyer payable, supplier receivable and financier assets are different entities; mixing them hides economic ownership. |
| 37 | What entries are posted when funding occurs? | Supplier cash/cost vs receivable; financier receivable vs cash/income; buyer liability reclassification. |
| 38 | What is a trial balance? | Sum ledger debit/credit and per-account net balances; equality verifies arithmetical posting balance, not correctness of all accounting. |
| 39 | Can journal lines be edited? | There are no update or delete APIs; future production-grade corrections should post linked reversals. |
| 40 | How do you handle bank mismatches? | Match by scoped transaction reference, compare exact amount, classify unmatched or discrepancy, expose risk. |
| 41 | What risk rules exist? | Three-way mismatch, overdue approved obligation, unknown payment reference, statement amount mismatch. |
| 42 | Is the risk score creditworthiness? | No. It's a transparent educational operational priority indicator, not a predictive credit score. |
| 43 | Why avoid AI approval decisions? | Financial authority belongs to deterministic validation and authorized humans; LLM explanations may be advisory only. |
| 44 | What notification delivery exists? | Durable event-derived in-app notifications with user/workspace read state. No paid email dependency. |
| 45 | How do migrations preserve data? | Additive revisions, explicit FK and unique constraints, backfill existing approved obligations, downgrade guard for business data. |
| 46 | How are tests isolated? | Disposable databases; SQLite for inexpensive logic and PostgreSQL for private schemas and real row locking. |
| 47 | What's the security risk of demo accounts? | Demo seed refuses production/nonlocal DB and uses an operator-supplied password, never fixed live credentials. |
| 48 | How would you improve production readiness? | Partial invoicing, configurable approvals/disputes, reversals, bank statement batch workflow, immutability constraints, audit-hardening, deployment smoke tests and regulated accounting review. |

## Resume points (use only features you can demonstrate)
- Extended a React/FastAPI/PostgreSQL order orchestration platform with organization-scoped purchase contracts, atomic stock allocation and exact three-way invoice validation.
- Developed a simulated invoice-financing workflow with exclusive offer acceptance, partial payment allocation and transactionally balanced organization-level accounting journals.
- Built scoped reconciliation, risk review and analytics screens; tested business invariants, cross-tenant access and concurrent financial operations. Quote only verified test counts from the final report.

## Negotiation
Do not claim production lending experience or guaranteed compensation. Discuss the project clearly, connect these engineering patterns to the role, and ask what the company's junior/associate compensation band is. If asked your expectation, state your target honestly and stay flexible based on scope, learning, and complete offer.
