# BikeFlow

BikeFlow is a historical replay of hourly system-wide Capital Bikeshare
demand. Choose an eligible December 2012 hour, inspect a one-hour forecast and
its explanation, then reveal the recorded count and absolute error.

**Local demo available.** The seven-page Next.js app connects to a FastAPI
service backed by native PostgreSQL. [Phase 6 passed](PROJECT_PLAN.md#phase-6-integration-gate).
Deployment is pending.

![Overview with historical rental totals and hourly demand](artifacts/ui/phase5/overview-1440.png)

## Run locally

Use Python 3.12.10, uv, Node.js 24 with npm and PostgreSQL 16. From the
repository root, verify the existing release without training a new model.

```sh
uv sync --locked --python 3.12.10
uv run --locked python -m scripts.prepare_data
uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.final_evaluation verify
```

1. [Create a local database and start the API](docs/SETUP.md#phase-4-api-and-postgresql).
   The backend needs a private database URL and an allowed browser origin.
2. In a separate terminal, [start the frontend](docs/SETUP.md#phase-5-frontend).
   Visit `http://127.0.0.1:3000`, open Forecast, choose an eligible hour and run
   the forecast. Select **Reveal actual** to compare with the recorded count.
3. To verify the app with disposable storage, follow the
   [integration instructions](docs/SETUP.md#phase-6-integration).
   The runner creates its own local credentials.

## How replay works

At the start of each hour, the model uses known calendar facts and observations
from completed hours. It assumes immediate reporting. As the replay advances,
earlier December counts become valid history while the model stays frozen.
XGBoost had the lowest October–November validation MAE among six experiments.
The frozen release uses that selection for the December comparison.

| Split | Eligible hours | XGBoost MAE (rentals/hour) |
|---|---:|---:|
| Validation, Oct–Nov 2012 | 1,361 / 1,464 | 29.05 |
| Test, Dec 2012 | 737 / 744 | 20.43 |

The [saved metrics](artifacts/reports/metrics.json) cover eligible hours only.
A single holiday month and data ending in 2012 limit generalization to current demand.

## Data

[UCI Bike Sharing](https://doi.org/10.24432/C5W894), Fanaee-T (2013),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Use the hourly data. Forecasts are system-wide and do not provide station-level
or live demand. The demo design uses shared public forecast history.

The [data audit](artifacts/reports/data_audit.json) records 17,379 observed hours
and 165 missing hours across the 17,544-hour calendar grid. The
[exploration notebook](notebooks/01_data_audit_eda.ipynb) covers Train only.

## Repository layout

| Directory | Contents |
|---|---|
| [backend/](backend/) | API, database migrations, dependency lock and integration tests |
| [frontend/](frontend/) | Routes, shared components, typed API client and Playwright tests |
| [ml/](ml/) | Data checks, feature construction, fitting, evaluation and explanations |
| [scripts/](scripts/) | Reproducible data, model and native verification commands |
| [tests/](tests/) | Python data, forecasting and release checks |
| [notebooks/](notebooks/) | Data audit and forecasting lab |
| [artifacts/](artifacts/) | Frozen model, reports, UI captures and verification evidence |
| [docs/](docs/) | Setup, architecture, contracts, design and phase prompts |

The setup command creates `data/raw/` locally. Git excludes downloaded data,
private configuration, generated environments, build output and temporary reports.

## Project guide

| Topic | Documents |
|---|---|
| Local setup | [PowerShell and Bash instructions](docs/SETUP.md) · [Environment settings](docs/SETUP.md#environment-settings) |
| Scope and progress | [Requirements](REQUIREMENTS.md) · [Phase plan and evidence](PROJECT_PLAN.md) |
| Forecasting | [ML protocol, selection and artifacts](docs/ML_DESIGN.md) |
| Software | [Architecture](docs/ARCHITECTURE.md) · [API contract](docs/API_CONTRACT.md) |
| User experience | [Application flow](docs/APPLICATION_FLOW.md) · [Page designs](docs/DESIGN.md) |
| Verification | [Testing and CI](TESTING.md) |
| Development | [Agent rules](AGENTS.md) · [Phase prompts](docs/PHASE_PROMPTS.md) |
