---
name: bikeflow-api
description: Use when building or changing BikeFlow's FastAPI endpoints, database models or migrations.
---

1. Follow docs/API_CONTRACT.md for schemas and errors, docs/ARCHITECTURE.md for storage and recovery.
2. Thin routes; logic in services; Pydantic schemas for every response.
3. Load model, manifest and data in the lifespan; fail `/ready` on any mismatch.
4. SQLAlchemy 2 sessions per request, rollback on error, Alembic for schema changes.
5. Omit target actuals and errors from creation, detail and list responses. Only the
   explicit actual endpoint returns them in the forecast flow. Never persist reveal state.
6. Handle duplicate (model, timestamp) writes through the unique constraint.
7. Test success, each error code, idempotency and offline/API parity against
   a guarded TEST_DATABASE_URL as specified in TESTING.md. Never fall back to the app DB.
