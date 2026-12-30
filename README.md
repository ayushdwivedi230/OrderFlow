# OrderFlow

**Order fulfillment, B2B procurement and simulated invoice financing in one platform.**

[![CI](https://github.com/ayushdwivedi230/OrderFlow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ayushdwivedi230/OrderFlow/actions/workflows/ci.yml)
[![CodeQL](https://github.com/ayushdwivedi230/OrderFlow/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/ayushdwivedi230/OrderFlow/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Explore the live application](https://ecommerce-frontend-jv3b.onrender.com/) · [Public catalog](https://ecommerce-frontend-jv3b.onrender.com/#/catalog) · [Company sign-in](https://ecommerce-frontend-jv3b.onrender.com/#/sign-in/company) · [Interactive API documentation](https://ecommerce-backend-2hjr.onrender.com/docs)

![OrderFlow illustration of a connected company, warehouse and logistics operation](frontend/public/workspace-3d.webp)

## Overview

OrderFlow brings the operations behind a commerce transaction into a single application. A conventional storefront focuses on product discovery and checkout. OrderFlow also handles the work that follows: validating orders, reserving stock, reviewing risk, coordinating fulfillment, recording shipment events and making those decisions visible to authorized users.

The B2B workspace extends the same idea to the purchase-to-pay lifecycle. Buyers, suppliers and simulated financiers can coordinate purchase orders, goods receipts, invoice approval, funding offers, settlement and reconciliation, while the backend enforces business rules and maintains an auditable record of financial events.

> **Scope:** This is a working software project and educational financial simulation. It does not move real money, originate loans, connect to banks or carriers, or claim regulatory compliance.

## Try it live

1. Open the [live application](https://ecommerce-frontend-jv3b.onrender.com/). The public walkthrough explains the retail fulfillment pipeline and a fictional B2B transaction without requiring an account.
2. Open the [public catalog](https://ecommerce-frontend-jv3b.onrender.com/#/catalog) to browse products. Sign in as a customer to use checkout and track your own orders.
3. Use [company sign-in](https://ecommerce-frontend-jv3b.onrender.com/#/sign-in/company) to create a company workspace or join one through an invitation. Create products and customers in the workspace before submitting a new order.

The public deployment uses free hosting; the first API request may take longer after inactivity. The walkthrough itself is read-only and uses illustrative data.

## Product capabilities

| Area | Capabilities |
| --- | --- |
| Customer storefront | Product browsing, cart management, checkout, order history and recorded shipment tracking. |
| Company workspaces | Company onboarding, tenant switching, team invitations, role-based permissions and separate inventory, customer and order data. |
| Merchant storefront | Publish a workspace storefront, manage product visibility and pricing, configure branding and review customer purchases. |
| Fulfillment operations | Order validation, atomic stock reservation, pricing, dispatch coordination, fraud review and exception handling. |
| Agent Studio | Inspect persisted agent events, execution stages, decision context and fulfillment history. |
| B2B procurement | Purchase orders, supplier acceptance, inventory reservation, partial shipments, goods receipts and invoice matching. |
| Simulated invoice financing | Compare competing discount offers, accept one offer, record funding and assign the buyer's payment obligation. |
| Settlement and accounting | Partial and full payments, independent statement reconciliation, balanced double-entry journal entries and organization-scoped financial views. |
| Operations and risk | Inventory and order analytics, rules-based risk reviews, notifications and audit history. |

### Application previews

| Fulfillment operations | Customer order tracking |
| --- | --- |
| ![Operations dashboard with fulfillment metrics and exceptions](docs/screenshots/release-operations.webp) | ![Customer order timeline and recorded shipment milestones](docs/screenshots/release-tracking.webp) |

*Reference screenshots use local demonstration data; the live application includes newer visual styling and workspace controls.*

## Retail order lifecycle

```mermaid
flowchart LR
    A["Checkout"] --> B["Validation"]
    B --> C["Stock reservation"]
    C --> D{"Risk check"}
    D -->|Pass| E["Pricing"]
    E --> F["Dispatch"]
    D -->|Hold| G["Release stock"]
    G --> H["Authorized fraud review"]
    E --> I["Order history"]
    F --> I
    H --> I
```

- **Validation:** Verify the customer, catalog items and requested quantities.
- **Inventory:** Reserve stock atomically and prevent partial reservations when one item cannot be fulfilled.
- **Risk:** Compute a deterministic risk score; held orders release reservations and enter a human review workflow.
- **Pricing:** Calculate amounts using decimal arithmetic and backend-controlled rules.
- **Dispatch:** Commit reservations and record shipment information.
- **Notification and audit:** Persist business events and notification outbox records; authorized users can inspect the order timeline.

## B2B purchase-to-pay workflow

```mermaid
flowchart TD
    PO["Buyer submits purchase order"] --> SA["Supplier accepts"]
    SA --> RS["Reserve inventory"]
    RS --> SH["Dispatch shipments"]
    SH --> GR["Buyer confirms goods receipts"]
    GR --> INV["Supplier submits full invoice"]
    INV --> MATCH{"PO / receipt / invoice match?"}
    MATCH -->|Mismatch| EX["Exception review"]
    MATCH -->|Match| APPROVE["Independent buyer approval"]
    APPROVE --> DIRECT["Direct simulated settlement"]
    APPROVE --> FIN["Request simulated financing"]
    FIN --> OFF["Compare financier offers"]
    OFF --> FUND["Accept one offer and record funding"]
    FUND --> PAY["Buyer settles financier obligation"]
    DIRECT --> JOURNAL["Balanced journals"]
    PAY --> JOURNAL
    JOURNAL --> REC["Statement reconciliation"]
```

### Example: a fictional ₹1,00,000 invoice

A buyer approves a fully received, correctly matched invoice. The supplier may request invoice discounting, compare offers and accept one. With an example annual rate of 12%, 30 days remaining and a ₹100 fee:

| Item | Simulated amount |
| --- | ---: |
| Invoice principal | ₹1,00,000.00 |
| Discount charge | ₹986.30 |
| Fee | ₹100.00 |
| Supplier payout | ₹98,913.70 |
| Buyer obligation | ₹1,00,000.00 |

The winning financier records funding; the buyer's obligation is reassigned to that financier. Payment allocation and journal posting are atomic, and separate statement matching detects discrepancies. See [financial model](docs/FINANCIAL_MODEL.md) for calculation assumptions and journal examples. This scenario is illustrative, not a lending offer.

## System architecture

```mermaid
flowchart TB
    CLIENT["React / TypeScript application"] <-->|HTTPS / WebSocket| API["FastAPI · Auth · Workspace authorization"]
    API --> CORE["Retail fulfillment"]
    API --> B2B["Procurement · Invoice · Finance · Settlement"]
    API -.->|Optional queued mode| REDIS[("Redis")]
    REDIS -.-> WORKER["Celery worker"]
    WORKER --> CORE
    CORE --> DB[("PostgreSQL · Transactions · Tenant schemas")]
    B2B --> DB
    CORE --> OUTBOX["Transactional outbox"]
    OUTBOX --> DB
    OPTIONAL["Optional LLM explanations"] -.->|Non-decision copy only| CORE
    API --> METRICS["Prometheus / Grafana"]
```

The API is the authority for authorization, business rules and state changes. The frontend presents operational workflows using React Query and visual dashboards. A relational PostgreSQL model records the state of orders and organizations, while Redis and Celery support asynchronous processing in the worker-enabled environment.

The project uses a modular backend with specialized fulfillment agents rather than independent network microservices. Optional language models can draft explanations and notification text, but cannot decide fraud outcomes, alter inventory, approve invoices or calculate financial amounts.

### Engineering decisions

| Problem | Implementation |
| --- | --- |
| Concurrent stock purchases | PostgreSQL row locks, canonical SKU lock ordering, conditional stock updates and database constraints. |
| Duplicate API submissions | Idempotency keys and request fingerprints, with persisted results where applicable. |
| Invalid lifecycle transitions | Explicit state-machine checks, transaction boundaries and recorded order events. |
| Inventory after a fraud hold | Compensating release of previously reserved stock. |
| Reliable event delivery | Transactional outbox and idempotent notification relay in the worker-enabled configuration. |
| Multi-tenant data access | PostgreSQL workspace schemas, authenticated membership checks and organization-scoped procurement access. |
| Invoice and funding integrity | Exact three-way matching, independent checker approval, exclusive offer acceptance and guarded settlement. |
| Accurate money handling | Decimal arithmetic, server-computed totals and balanced debit/credit journal posting. |

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts, React Flow |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Database | PostgreSQL, Neon |
| Background processing | Celery, Redis |
| Authentication | Argon2id, JWT access tokens, revocable sessions, role-based access control |
| Testing | Pytest, Vitest, Playwright, Ruff, Mypy, Oxlint |
| Infrastructure | Docker Compose, GitHub Actions, Render |
| Observability | Structured logs, Prometheus, Grafana |

## Security and reliability

- Server-side authorization checks for customers, workspace members and organization-specific financial records.
- Workspace invitations with expiry and single-use redemption.
- Rotating refresh credentials, revocable sessions, browser request protections and short-lived WebSocket tickets.
- Input validation, bounded monetary values, CORS allowlists and rate limiting.
- Independent invoice maker/checker separation and organization-scoped financial records.
- CI configuration for dependency auditing, CodeQL analysis and secret scanning.

These are implemented controls, not a security certification. See the [security model](docs/SECURITY_MODEL.md) and [architecture documentation](docs/ARCHITECTURE.md) for details and remaining gaps.

## Run locally

**Prerequisites:** Git and Docker with Docker Compose.

```bash
git clone https://github.com/ayushdwivedi230/OrderFlow.git
cd OrderFlow
docker compose up --build -d
```

| Service | Local address |
| --- | --- |
| Web application | http://localhost:5173 |
| API documentation | http://localhost:8000/docs |
| API liveness | http://localhost:8000/health |
| API readiness | http://localhost:8000/ready |

Compose starts PostgreSQL, Redis, the API, a Celery worker and the frontend. The API applies Alembic migrations on startup. For a new local operator account, use the interactive password prompt:

```bash
docker compose exec api python -m scripts.create_operator --email operator@example.test --name "Local Operator" --role admin
```

Use development-only settings locally. Keep production credentials in environment secrets; refer to [`.env.example`](.env.example) and the [deployment guide](docs/DEPLOYMENT.md).

Optional monitoring services:

```bash
docker compose --profile monitoring up -d
```

Stop the local stack with `docker compose down`.

## API reference

The live [OpenAPI documentation](https://ecommerce-backend-2hjr.onrender.com/docs) contains the full route definitions and schemas.

| Method and route | Purpose |
| --- | --- |
| `GET /api/products` | Browse the public product catalog. |
| `POST /api/orders/process` | Process an immediate order with an idempotency key. |
| `POST /api/orders` | Submit a queued order in worker-enabled deployments. |
| `GET /api/orders/{order_id}` | Retrieve authorized order details and timeline. |
| `GET /api/fraud-review/queue` | Review flagged orders with appropriate authorization. |
| `GET /health` | API process liveness. |
| `GET /ready` | Database and broker readiness. |

See the [API guide](docs/API.md) and [B2B business workflows](docs/BUSINESS_WORKFLOWS.md) for further context.

## Repository structure

```text
OrderFlow/
├── backend/        FastAPI application, domain services, workers and tests
├── frontend/       React application, visual assets and frontend tests
├── alembic/        Database migrations
├── docs/           Architecture, business workflows and deployment guides
├── ops/            Monitoring configuration
├── scripts/        Setup, migration and development utilities
├── tests/          Browser integration tests
├── .github/        CI/CD and security workflows
├── docker-compose.yml
└── render.yaml
```

## Testing and deployment

```bash
# Backend
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Frontend
cd frontend
npm ci
npm run lint
npm test
npm run build
```

For PostgreSQL-specific concurrency and workspace tests, configure a dedicated disposable `TEST_DATABASE_URL`. SQLite alone does not verify PostgreSQL locking or schema isolation.

The [CI workflow](.github/workflows/ci.yml) defines Python 3.11/3.12 PostgreSQL test jobs, an 80% backend coverage threshold, frontend checks, Docker and browser integration testing. The [implementation report](docs/IMPLEMENTATION_REPORT.md) records a prior B2B checkpoint of 409 passing SQLite backend tests (11 PostgreSQL-specific skips), 82.95% backend coverage and 21 passing targeted PostgreSQL procurement/workspace tests. These are historical verification results; the workflow badges above reflect the connected repository's current checks.

The public deployment uses a Render static frontend and FastAPI web service with Neon PostgreSQL and Redis. Immediate checkout is enabled, but background submissions, scheduled retries and live LLM reasoning are disabled in the existing free-tier configuration. Docker Compose supports the worker-enabled mode. See [deployment and release guide](docs/DEPLOYMENT.md).

## Known limitations

- Invoice financing, payment entry and carrier tracking are simulations or internal records, not external financial or logistics integrations.
- The B2B flow supports one full invoice per fully received purchase order; partial invoicing and complex disputes are not implemented.
- Reconciliation uses separately entered statement records rather than a live bank feed.
- Journal mutation is blocked through the application API, but database-level immutability and accounting reversal workflows remain future work.
- Full production load testing, external security assessment and financial regulatory compliance are outside the current scope.

## Further documentation

| Topic | Guide |
| --- | --- |
| Retail architecture | [Architecture and design decisions](docs/ARCHITECTURE.md) |
| B2B design | [System design](docs/SYSTEM_DESIGN.md) · [Business workflows](docs/BUSINESS_WORKFLOWS.md) |
| Financial correctness | [Financial model](docs/FINANCIAL_MODEL.md) |
| Multi-tenancy | [Company workspaces](docs/WORKSPACES.md) · [Storefront handbook](docs/STOREFRONT.md) |
| Security | [Security model](docs/SECURITY_MODEL.md) |
| Operations | [Runbook](docs/RUNBOOK.md) · [Deployment guide](docs/DEPLOYMENT.md) |
| Project roadmap | [Commercial readiness](docs/COMMERCIAL_ROADMAP.md) · [Implementation report](docs/IMPLEMENTATION_REPORT.md) |

## License

Released under the [MIT License](LICENSE). Contributions and issue reports are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
