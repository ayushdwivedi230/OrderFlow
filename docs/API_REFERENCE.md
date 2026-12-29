# API reference
OpenAPI: /docs. All endpoints below are prefixed /api/procurement. Use the existing bearer authentication, X-OrderFlow-Workspace header and trusted browser session header for mutations. Idempotency-Key is required for PO creation.

| Method | Path | Purpose |
|---|---|---|
| GET/POST | /organization | Read / enroll organization |
| GET | /suppliers | Enrolled supplier directory |
| GET/POST | /purchase-orders | List / create draft |
| GET/PUT | /purchase-orders/{id} | Detail / edit draft |
| POST | /purchase-orders/{id}/transition | Submit/accept/reject/cancel |
| POST | /purchase-orders/{id}/reserve or /release | Reserve/release stock |
| POST | /purchase-orders/{id}/shipments | Dispatch partial or full shipment |
| POST | /purchase-orders/{id}/shipments/{shipment_id}/receive | Confirm receipt |
| POST | /purchase-orders/{id}/invoice | Submit full invoice |
| POST | /purchase-orders/{id}/approval | Approve/reject |
| GET | /purchase-orders/{id}/finance | Finance status and obligations |
| POST | /purchase-orders/{id}/finance/request or /cancel | Request/cancel financing |
| POST | /purchase-orders/{id}/finance/accept | Accept one offer |
| GET | /finance/opportunities | Redacted financier opportunities |
| POST | /finance/opportunities/{id}/offer or /fund | Create offer/record funding |
| POST | /purchase-orders/{id}/payment | Simulated payment |
| GET | /ledger | Entity journal lines, trial balance |
| GET/POST | /reconciliation | List/import statement records |
| GET | /insights | Database-derived metrics |
| GET | /risk | Active operational rule alerts |
| POST | /risk/{key}/review | Record an immutable review comment |
| GET | /notifications | Scoped activity |
| POST | /notifications/{id}/read | Mark read |

Scope mismatch generally returns 404 to avoid existence disclosure; role denial 403; invalid state/conflict 409; invalid inputs 422. JSON monetary amounts are strings to preserve precision. The OpenAPI schema is authoritative for inputs.
