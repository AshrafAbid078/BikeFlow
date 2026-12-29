# BikeFlow

BikeFlow is a planned historical replay of hourly system-wide Capital Bikeshare
demand. Choose an eligible December 2012 hour, inspect a one-hour forecast and
its explanation, then reveal the recorded count and absolute error.

**Status** — The frozen December comparison and serving bundle passed Phase 3
verification. The API and frontend are pending.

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
