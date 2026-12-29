# OrderFlow 2.0 architecture audit
Baseline: verified GitHub main commit be5a9d3. Existing FastAPI, SQLAlchemy, PostgreSQL, Alembic 0008, React/Vite, JWT sessions, workspace schema isolation, Celery/Redis, inventory reservation and transactional outbox will be preserved.

Shared procurement contracts span independent workspaces. Use an additive shared B2B domain with explicit participant foreign keys and backend membership checks, excluding these tables from private workspace schema creation. No changes to storefront logic or real payments. Use decimal INR pricing, immutable submitted terms, transactional audit events, and PostgreSQL row locking. SQLite is for isolated tests only.

Roadmap: organization enrollment and procurement contracts; inventory and receipts; invoice matching and approval; financing; settlement and balanced ledger; risk, analytics and notifications; full security, deployment and regression verification. Add additive migrations and block destructive rollback when B2B records exist.
