# Security model

- Existing Argon2id password hashing, JWT/session revocation, CSRF browser-request header, CORS and secure production settings are retained.
- Procurement uses authenticated workspace membership from the identity DB. Shared orders are accessible only to buyer or supplier, and drafts are private until submitted. Financier marketplace reveals amount/due date and request ID rather than buyer/supplier records and exposes only the financier's own offer.
- Buyer invoice approval enforces independent checker with owner/admin membership. Finance acceptance, funding, payment, statement imports and risk reviews require owner/admin membership; supplier/buyer roles are independently enforced by domain services.
- Database rows are locked before state mutations; stock updates include minimum-available predicate. Unique keys guard duplicate order, invoice, offer, financing, journal and payment references.
- Pydantic input schemas reject unrecognized fields and bound money/quantities; server recomputes totals. No real lending or payment credentials, real bank data, or secrets are required.
- Journal/audit history can be read but no mutation/deletion APIs exist. Workspace schemas are not destructively reset. Production changes require CI, isolated DB migrations, backups and deployment approval.
- Remaining work: database-enforced posted journal immutability, failed-operation security audit persistence, full authorization fuzzing, external dependency audit in connected CI, and durable payment processor/reversal workflow for a production system.
