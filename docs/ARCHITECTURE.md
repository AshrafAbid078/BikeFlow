# BikeFlow system architecture

```mermaid
flowchart LR
  CSV[hour.csv] --> ML[Offline ML pipeline]
  ML --> ART[Frozen artifact bundle]
  UI[Next.js on Vercel] -->|HTTPS JSON| API[FastAPI on Render]
  ART --> API
  CSV --> API
  API --> DB[(PostgreSQL on Neon)]
```

## Code boundaries

- `ml/` owns config, data, features, splits, training, evaluation, explanations and
  inference. `ml/features.py` is the only feature builder. Never train at API startup.
- `backend/app/` holds core configuration, routes, schemas, services and database code.
  Use thin FastAPI routes, validated response models, request-scoped SQLAlchemy sessions
  and Alembic migrations in `backend/alembic/`.
- `frontend/` holds the Next.js App Router, components and typed client. Keep persistence,
  artifact loading and secrets on the backend. Keep per-tab reveal state on the client.
- `tests/`, `scripts/`, `artifacts/` and `data/` hold checks, reproducible commands,
  versioned outputs and attributed source data respectively.

[API contract](API_CONTRACT.md) owns routes, schemas, cache identity, errors and bounds.
[Application flow](APPLICATION_FLOW.md) owns user actions and fallback states.
[ML design](ML_DESIGN.md) owns bundle format and prediction semantics.

## Storage and consistency

| Table | Required fields |
|---|---|
| `model_versions` | version text PK, manifest and metrics JSONB, created_at UTC timestamp |
| `forecasts` | id UUID PK, model_version FK, target_timestamp and issued_at local timestamps without timezone, created_at UTC timestamp, raw_prediction and prediction double precision, explanation JSONB, recent_history JSONB, historical_mode boolean |

- Enforce unique (model_version, target_timestamp), nonnegative prediction, issued_at
  equal to target_timestamp and historical_mode true. Index target_timestamp and
  (created_at, id). Compute clip_adjustment from prediction minus raw_prediction.
- Validate the input, resolve the active version and reuse an existing row. For a
  miss, compute the forecast and persist its complete snapshot in one insert.
  Concurrent writers must converge on the unique row. Return 201 only to the writer
  that inserted it, 200 to others. Roll back failed transactions.
- Derive actuals from the matching verified dataset only on the explicit actual route.
  No reveal flag or target actual in forecast rows. Keep the dataset checksum fixed
  across versions sharing a history database. Reject a mismatched dataset at startup.
- Preserve old snapshots. A retired model's diagnostics require its own verified
  reports. A retired release can be archived as `ARTIFACT_DIR/archive/<version>/`
  with the same bundle layout. The archive's manifest and metrics must agree with
  the registered version. Never substitute the active model's reports for historical ones.

## Startup and recovery

1. Load configuration once. Backend variables are `DATABASE_URL`, `CORS_ORIGINS`,
   `ARTIFACT_DIR` and `DATA_PATH`. The frontend receives only `NEXT_PUBLIC_API_BASE_URL`.
   Isolated integration tests use `TEST_DATABASE_URL` as described in [Testing](../TESTING.md).
2. Accept only a trusted locally generated release. Before deserializing any model,
   check manifest format and schema version, recompute payload and dataset checksums,
   verify the version ID, source schema, feature names, order and types, and match
   Python and model-loading dependencies to the pinned training environment.
3. Load the dataset and pipeline once. Validate feature compatibility, champion,
   selection hash, expected splits and report consistency. Check DB connectivity and
   migration revision. Register the version idempotently, rejecting any collision with
   a different payload. Serve requests only after the required checks pass.
4. Keep `/health` alive for a running process. Return 503 from `/ready` and affected
   routes for invalid artifacts or DB failure. Log the failed check without sensitive
   values. Recheck transient DB failures. Never silently refit or select another model.
5. For damaged files, restore the complete known-good bundle and matching data from
   the trusted release, verify integrity offline, restart and check readiness, version
   and forecast parity. If unavailable, keep the service unready and document the
   blocker. Never rerun December scoring to repair a deployment.

## Runtime and deployment

Use an explicit CORS allowlist, bounded requests, per-IP POST limits, structured logs
without secrets, personal identifiers or request bodies, and safe error messages.
The local server uses the connection's peer address. The deployment gate must verify
which proxy addresses are trusted before forwarded client addresses are accepted.
Do not expose database configuration to client bundles. Do not cache forecast or
actual responses in shared caches.

Plan native Python hosting on Render with
`uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --no-access-log`, liveness at `/health`,
and a separate readiness check. Run migrations explicitly before accepting traffic.
Use Vercel root `frontend/` and Neon over SSL. Check current provider documentation,
artifact sizes and plan limits in Phase 7. Obtain approval before cloud changes.
Ship the small trusted bundle and attributed dataset with checksums after verifying
size and provenance. Never commit credentials or private environment files.
