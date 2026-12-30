# BikeFlow

BikeFlow is a historical replay of hourly system-wide Capital Bikeshare
demand. Choose an eligible December 2012 hour, inspect a one-hour forecast and
its explanation, then reveal the recorded count and absolute error.

**Status** — The seven-route historical replay uses the native PostgreSQL API
and verified frozen model bundle. See the [phase gates](PROJECT_PLAN.md#gates)
for verification and deployment status.

## How replay works

At the start of each hour, the model uses known calendar facts and observations
from completed hours. It assumes immediate reporting. As the replay advances,
earlier December counts become valid history while the model stays frozen.
Select the champion on October-November validation MAE before the final December
comparison. Results cover eligible hours only. A single holiday month and data
ending in 2012 limit generalization to current demand.

## Data

[UCI Bike Sharing](https://doi.org/10.24432/C5W894), Fanaee-T (2013),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Use the hourly data. Forecasts are system-wide and do not provide station-level
or live demand. The demo design uses shared public forecast history.

The [data audit](artifacts/reports/data_audit.json) records 17,379 observed hours
and 165 missing hours across the 17,544-hour calendar grid. The
[exploration notebook](notebooks/01_data_audit_eda.ipynb) covers Train only.

## Project guide

| Topic | Documents |
|---|---|
| Scope and progress | [Requirements](REQUIREMENTS.md) · [Phase plan and evidence](PROJECT_PLAN.md) |
| Forecasting | [ML protocol, selection and artifacts](ML_DESIGN.md) |
| Software | [Architecture](system-arch.md) · [API contract](API_CONTRACT.md) |
| User experience | [Application flow](APPLICATION_FLOW.md) · [Page designs](DESIGN.md) |
| Verification | [Testing and CI](TESTING.md) |
| Development | [Agent rules](AGENTS.md) · [Phase prompts](build-prompt.md) |

## Phase 1 setup

From the workspace root, use Python 3.12 and uv. The tested uv version is 0.13.9.
Run the same commands in PowerShell or a POSIX shell.

```sh
uv sync --locked
uv run --locked python -m scripts.prepare_data
uv run --locked python -m pytest -q
uv run --locked python -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=120 notebooks/01_data_audit_eda.ipynb
```

The prepare command downloads the original UCI archive, verifies its extracted
`hour.csv` against a pinned SHA-256, validates the CSV, and writes
`data/raw/hour.csv` and `artifacts/reports/data_audit.json`. An unmodified local
copy of `hour.csv` uses the same validation. Replace the example path with yours.

```sh
uv run --locked python -m scripts.prepare_data --local-file path/to/hour.csv
```

The notebook executes in the locked environment and refreshes its displayed tables
and figures. The [phase log](PROJECT_PLAN.md) records the checks and their results.

## Learn by running the forecasting notebook

Open the [forecasting lab](notebooks/02_forecasting_lab.ipynb), select the
BikeFlow `.venv` Python kernel, and press Shift+Enter to work through its cells.
The lab builds model inputs, fits Ridge and XGBoost, and compares them with three
baselines on an April-May practice window inside Train. It includes a forecast
chart, a Ridge explanation, and a small experiment that checks for target leakage.

Run the lab from the workspace root after preparing the data.

```sh
uv run --locked python -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=120 notebooks/02_forecasting_lab.ipynb
```

Lab settings and scores belong to the learning exercise. The notebook imports
the shared Python modules and leaves the frozen reports and bundle intact.

## Phase 2 selection

After preparing the data, run the locked search from the workspace root.

```sh
uv sync --locked
uv run --locked python -m pytest -q -W error::DeprecationWarning
uv run --locked python -m scripts.select_models
```

The command tunes on expanding Train folds and compares all six experiments on the
same October-November hours. It writes the validation predictions, metrics, common
scoring index and frozen selection under `artifacts/reports/`. The reference run
uses one CPU thread. To repeat it while preserving the reference files, pass a
separate output directory such as `--reports-dir artifacts/reproduction`.

## Phase 3 final evaluation

Use the same Python 3.12.10 reference environment and the pinned SHAP layer.
Run tests and verify the original Phase 2 digest before opening a fresh
holdout. The recorded comparison in this workspace can be verified with the
read-only command below.

```sh
uv sync --locked --python 3.12.10
uv run --locked --with-requirements requirements-shap.txt python -m pytest -q -W error::DeprecationWarning
uv run --locked --with-requirements requirements-shap.txt python -m scripts.final_evaluation verify
```

The one-time command for a fresh evaluation used the digest approved in the
[phase log](PROJECT_PLAN.md).

```sh
uv run --locked --with-requirements requirements-shap.txt python -m scripts.final_evaluation run --selection-sha256 1e49735bfbfc19b38ca4b9158a0222872849401337feec64868d3c0473170991
```

See the [metrics](artifacts/reports/metrics.json), [split comparison](artifacts/reports/plots/split-comparison.png),
and [serving manifest](artifacts/model/manifest.json). Verification checks the
saved reports, restores the trusted champion, and makes validation-only probes.

## Phase 4 API and PostgreSQL

Use Python 3.12.10 and native PostgreSQL. The API uses the frozen root `uv.lock`,
the SHAP layer and a separate [backend dependency lock](backend/requirements.txt).
Prepare the UCI data and verify the bundle with the Phase 3 commands first.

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
in [Testing](TESTING.md), set `TEST_DATABASE_URL` and run `python -m pytest -q
tests backend/tests` under the same `uv run` environment. The native runner is
required for the test that stops and restarts the database process.

## Phase 5 frontend

Start the [local API](#phase-4-api-and-postgresql) and confirm that `/ready`
returns `ready`. The UI uses its real responses. `NEXT_PUBLIC_API_BASE_URL`
defaults to `http://127.0.0.1:8000`. To use a different backend address, set it
in your shell or copy [the frontend example](frontend/.env.example) to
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

The [browser captures](artifacts/ui/phase5) cover all seven routes at 360 and
1440 CSS px. [Project evidence](PROJECT_PLAN.md#phase-5-frontend-gate) records the
real-data browser checks and the items deferred to integration.

## Phase 6 integration

Install the frontend with `npm ci` and build with
`NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8010`. In PowerShell set
`$env:NEXT_PUBLIC_API_BASE_URL` before `npm.cmd run build`.
Install Playwright Chromium using `npx playwright install chromium` from `frontend/`.
On Windows with Edge already installed, set `$env:BIKEFLOW_BROWSER_CHANNEL='msedge'`.

Run the following from the project root in the same backend dependency environment.
Replace the PostgreSQL binary directory with your native installation path.

```sh
uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.integration smoke --pg-bin /usr/lib/postgresql/16/bin
uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.integration latency --pg-bin /usr/lib/postgresql/16/bin
```

Each command creates a private native cluster and removes it after use. The
latency command takes about eight minutes to respect the POST rate limit. It
records the 100 new and 100 repeated requests separately under
`artifacts/integration/`. CI runs the smoke journey on `ubuntu-24.04` with native
PostgreSQL 16, Python 3.12.10 and Node.js 24.19.0. The latency gate is local.
