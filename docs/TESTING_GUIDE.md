# Testing guide

Use an isolated PostgreSQL database, never a production DB. The existing pytest fixture drops and recreates tables; point TEST_DATABASE_URL exclusively to a disposable database.

```sh
python -m pytest backend/tests/test_procurement.py -q
python -m pytest backend/tests -q
python -m ruff check .
python -m ruff format --check .
python -m mypy backend/app
cd frontend && npm test && npm run lint && npm run build
```

New tests cover money, scope isolation, idempotency keys, partial shipment and receipt, stock release, three-way match, checker separation, full procurement-to-financing, competing offers, partial payments, duplicate references, overpayments, statement mismatches, balanced journals and PostgreSQL finance races. The concurrency test skips SQLite by design. Run existing workspace and inventory concurrency tests on PostgreSQL. Workflows in the demo seed are fictional and separate from the tests.
