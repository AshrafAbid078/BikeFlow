# Local setup and reproduction

Run commands from the repository root unless a step changes directories.
For the app, prepare the data, verify the frozen bundle, then start the API and frontend.
Training and notebook execution are optional.

## Phase 1 setup

From the workspace root, use Python 3.12.10 and uv. The tested uv version is 0.13.9.
Run the same commands in PowerShell or a POSIX shell.

```sh
uv sync --locked --python 3.12.10
uv run --locked python -m scripts.prepare_data
uv run --locked --with-requirements requirements-shap.txt python -m pytest -q
```

The prepare command downloads the original UCI archive, verifies its extracted
`hour.csv` against a pinned SHA-256, validates the CSV, and writes
`data/raw/hour.csv` and `artifacts/reports/data_audit.json`. An unmodified local
copy of `hour.csv` uses the same validation. Replace the example path with yours.

```sh
uv run --locked python -m scripts.prepare_data --local-file path/to/hour.csv
```

To rerun the audit notebook without modifying its checked-in outputs, use

```sh
uv run --locked python -m nbconvert --to notebook --execute --output-dir artifacts/reproduction --ExecutePreprocessor.timeout=120 notebooks/01_data_audit_eda.ipynb
```

## Learn by running the forecasting notebook

Open the [forecasting lab](../notebooks/02_forecasting_lab.ipynb), select the
BikeFlow `.venv` Python kernel, and press Shift+Enter to work through its cells.
The lab builds model inputs, fits Ridge and XGBoost, and compares them with three
baselines on an April-May practice window inside Train. It includes a forecast
chart, a Ridge explanation, and a small experiment that checks for target leakage.

Run the lab from the workspace root after preparing the data.

```sh
uv run --locked python -m nbconvert --to notebook --execute --output-dir artifacts/reproduction --ExecutePreprocessor.timeout=120 notebooks/02_forecasting_lab.ipynb
```

Lab settings and scores belong to the learning exercise. The notebook imports
the shared Python modules and leaves the frozen reports and bundle intact.

## Phase 2 selection

Optional research only. To reproduce the search, choose a fresh output directory.
The default destination already contains the frozen decision and rejects a second run.

```sh
uv run --locked --with-requirements requirements-shap.txt python -m pytest -q -W error::DeprecationWarning
uv run --locked python -m scripts.select_models --reports-dir artifacts/reproduction/selection
```

The command tunes on expanding Train folds and compares all six experiments on the
same October-November hours. It writes the validation predictions, metrics, common
scoring index and selection in the requested directory. The reference run used
one CPU thread. Keep the approved release under `artifacts/reports/` intact.

## Phase 3 final evaluation

Use the same Python 3.12.10 reference environment and the pinned SHAP layer.
Verify the recorded comparison with the read-only command below.

```sh
uv sync --locked --python 3.12.10
uv run --locked --with-requirements requirements-shap.txt python -m pytest -q -W error::DeprecationWarning
uv run --locked --with-requirements requirements-shap.txt python -m scripts.final_evaluation verify
```

The December comparison has already run once. Preserve that result and the
[approved selection digest](../PROJECT_PLAN.md#phase-2-selection).

See the [metrics](../artifacts/reports/metrics.json), [split comparison](../artifacts/reports/plots/split-comparison.png),
and [serving manifest](../artifacts/model/manifest.json). Verification checks the
saved reports, restores the trusted champion, and makes validation-only probes.

## Environment settings

| Setting | Where to set it | Purpose |
|---|---|---|
| `DATABASE_URL` | Backend only | Required for persistent migrations and a ready API |
| `CORS_ORIGINS` | Backend only | Exact comma-separated browser origins without trailing slashes. Empty by default |
| `ARTIFACT_DIR`, `DATA_PATH` | Backend only | Optional overrides for `artifacts/` and `data/raw/hour.csv` |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend only | Public API origin, defaults to `http://127.0.0.1:8000`. Set before building |
| `TEST_DATABASE_URL` | Native test subprocess | The runner generates this value. Leave it out of demo settings |
| `BIKEFLOW_BROWSER_CHANNEL` | Smoke runner | Optional installed browser channel, such as `msedge` |

No root `.env` is required. Keep backend values out of frontend files and
frontend terminals. Never commit a populated environment file. Run tests
from a clean shell without any application database or PostgreSQL overrides.

## Phase 4 API and PostgreSQL

Use Python 3.12.10 and native PostgreSQL. The API uses the frozen root `uv.lock`,
the SHAP layer and a separate [backend dependency lock](../backend/requirements.txt).
Prepare the UCI data and verify the bundle with the Phase 3 commands first.

### Existing portable Windows database

If the private cluster already exists under `%LOCALAPPDATA%\BikeFlow\database-16`,
keep its data directory and the existing `backend/.env`. The database persists
across restarts. This installation has no Windows service. After a reboot,
run the following in PowerShell under the same Windows account.

```powershell
$pgBin = Join-Path $env:LOCALAPPDATA 'BikeFlow/PostgreSQL-16.16/pgsql/bin'
$dbHome = Join-Path $env:LOCALAPPDATA 'BikeFlow/database-16'
& "$pgBin/pg_ctl.exe" -D "$dbHome/data" status
if ($LASTEXITCODE -eq 3) {
    & "$pgBin/pg_ctl.exe" -D "$dbHome/data" -l "$dbHome/server.log" -w start
}
& "$pgBin/pg_isready.exe" -h 127.0.0.1 -p 5432 -U bikeflow_app -d bikeflow
```

When PostgreSQL accepts connections, skip database creation and use the
Option A commands below. Keep the administrator password file
`admin.pgpass` private under the database home. Only the application login
belongs in the backend environment.

### New database

For a persistent local demo, open `psql` as the administrator of your local
PostgreSQL instance. Create a fresh database with its own login. `\password`
prompts without putting the password in the SQL script.

```sql
CREATE ROLE bikeflow_app LOGIN;
\password bikeflow_app
CREATE DATABASE bikeflow OWNER bikeflow_app;
```

Supply the PostgreSQL URL when prompted in the form
`postgresql+psycopg://bikeflow_app:<password>@127.0.0.1:5432/bikeflow`. Use your
instance's port and percent-encode any reserved characters in the password.
Set `CORS_ORIGINS` to a comma-separated list of browser origins when needed.
The defaults for `ARTIFACT_DIR` and `DATA_PATH` are `artifacts/` and
`data/raw/hour.csv` under the project root.

### Option A — private backend file

Copy [backend/.env.example](../backend/.env.example) to `backend/.env` if you
do not already have one. Set the full local `DATABASE_URL` in your editor.
In a fresh backend terminal, run the following from the repository root.
Keep the forward slash in `--env-file backend/.env` even on Windows.
The tested uv version stripped backslashes from this argument.
Existing shell variables take priority over the file. Check the destination
before migrating, then start the server only if migration succeeds.

```sh
uv run --locked --env-file backend/.env --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m backend.app.migrate
uv run --locked --env-file backend/.env --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

### Option B — backend terminal prompts

#### PowerShell

```powershell
$backendArgs = @('--locked', '--with-requirements', 'requirements-shap.txt', '--with-requirements', 'backend/requirements.txt')
$env:DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host -Prompt 'Backend database URL' -AsSecureString)).Password
$env:CORS_ORIGINS = 'http://127.0.0.1:3000,http://localhost:3000'
uv run @backendArgs python -m backend.app.migrate
uv run @backendArgs uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

#### POSIX Bash

```bash
bikeflow_backend() {
  uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt "$@"
}
read -rs -p 'Backend database URL: ' DATABASE_URL
printf '\n'
export DATABASE_URL
export CORS_ORIGINS=http://127.0.0.1:3000,http://localhost:3000
bikeflow_backend python -m backend.app.migrate
bikeflow_backend uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

Open `/docs` on the running server to try the [API contract](API_CONTRACT.md).
Check `/ready`, list eligible hours with `/api/v1/forecast/eligible`, then POST one
of those hours to `/api/v1/forecasts`. Use its ID to fetch the forecast or to
retrieve actuals explicitly at `/api/v1/forecasts/{id}/actual`.

### Guarded integration tests

Run the native suite using the wrapper below. It creates a temporary
loopback-only PostgreSQL cluster, an empty `bikeflow_test_<job_id>` database and
a restricted test login. It sets `TEST_DATABASE_URL` for the test process and
stops the cluster on exit. The demo database is separate from this cluster.

```powershell
$backendArgs = @('--locked', '--with-requirements', 'requirements-shap.txt', '--with-requirements', 'backend/requirements.txt')
$pgBin = Join-Path $env:LOCALAPPDATA 'BikeFlow/PostgreSQL-16.16/pgsql/bin'
uv run @backendArgs python -m scripts.test_backend --pg-bin $pgBin
```

```bash
uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.test_backend --pg-bin /usr/lib/postgresql/16/bin
```

Adjust `--pg-bin` for your installation or omit it if `pg_ctl` is on PATH.
For an already provisioned, empty dedicated test database that meets the guard
in [Testing](../TESTING.md), set `TEST_DATABASE_URL` and run `python -m pytest -q
tests backend/tests` under the same `uv run` environment. The native runner is
required for the test that stops and restarts the database process.

## Phase 5 frontend

Start the [local API](#phase-4-api-and-postgresql) and confirm that `/ready`
returns `ready`. The UI uses its real responses. `NEXT_PUBLIC_API_BASE_URL`
defaults to `http://127.0.0.1:8000`. To use a different backend address, set it
in your shell or copy [the frontend example](../frontend/.env.example) to
`frontend/.env.local`. Use the exact frontend origin in the backend's
`CORS_ORIGINS` allowlist. Set the API URL before building a production bundle.

Install with the checked-in npm lock and start the frontend from the project root.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

```bash
cd frontend
npm ci
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open `http://127.0.0.1:3000`. Use `npm run lint`, `npm run typecheck` and
`npm run build` to check the frontend. After a production build, serve it with
`npm run start -- --hostname 127.0.0.1 --port 3000`. In Windows PowerShell,
`npm.cmd` runs the same commands without requiring a PowerShell shim.

The [browser captures](../artifacts/ui/phase5) cover all seven routes at 360 and
1440 CSS px. [Project evidence](../PROJECT_PLAN.md#phase-5-frontend-gate) records the
real-data browser checks and the items deferred to integration.

## Phase 6 integration

Run from the repository root in a separate shell with ports 3010 and 8010
free. The test build points to the isolated API on port 8010. Rebuild with
your normal API origin before using `npm run start` for a persistent demo.
Adjust the PostgreSQL binary directory to match your installation.

### Windows PowerShell with installed Edge

```powershell
$pgBin = Join-Path $env:LOCALAPPDATA 'BikeFlow/PostgreSQL-16.16/pgsql/bin'
$backendArgs = @('--locked', '--with-requirements', 'requirements-shap.txt', '--with-requirements', 'backend/requirements.txt')
$env:NEXT_PUBLIC_API_BASE_URL = 'http://127.0.0.1:8010'
$env:BIKEFLOW_BROWSER_CHANNEL = 'msedge'
Push-Location frontend
npm.cmd ci
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
Pop-Location
uv run @backendArgs python -m scripts.integration smoke --pg-bin $pgBin
uv run @backendArgs python -m scripts.integration latency --pg-bin $pgBin
```

### Bash with Chromium

```bash
(cd frontend && npm ci && npm run lint && npm run typecheck && NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8010 npm run build && npx playwright install chromium)
uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.integration smoke --pg-bin /usr/lib/postgresql/16/bin
uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.integration latency --pg-bin /usr/lib/postgresql/16/bin
```

Each command creates a private native cluster and removes it after use. The
latency command takes about eight minutes to respect the POST rate limit. It
records the 100 new and 100 repeated requests separately under
`artifacts/integration/`. CI runs the smoke journey on `ubuntu-24.04` with native
PostgreSQL 16, Python 3.12.10 and Node.js 24.19.0. The latency gate is local.
