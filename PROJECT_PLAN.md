# BikeFlow project plan

The estimate is **69-101 hours**, about 3-5 weeks part-time at 3-4 hours per working
day with a near-daily schedule. This replaces the original 2-3 week estimate to allow
time for browser accessibility, ML audit and integration checks. Re-estimate after
Phase 1 using actual progress. Estimates are planning ranges, not measured effort.

## Gates

Each phase depends on approval of the preceding gate. Report evidence and stop.
[Phase prompts](docs/PHASE_PROMPTS.md) describe the work. [Testing](TESTING.md) defines
the checks. A blocker report does not count as a passing check.

| Phase | Hours | Gate evidence |
|---|---:|---|
| 0 — Review | 3-5 | Consistent docs and skills, available tool versions, decisions and open risks recorded |
| 1 — Data | 8-12 | Pinned setup, reproducible download, schema tests, saved gap audit, Train EDA and revised estimate |
| 2 — Selection | 12-18 | Leakage checks, tuning log, common validation index and six-row comparison, frozen selection file and checksum |
| 3 — Final evaluation | 6-10 | Freeze verified, six test rows, split-specific predictions, explanation checks, plots and verified bundle |
| 4 — API and DB | 12-16 | Contract, migration, guarded database, concurrency, recovery and parity tests pass |
| 5 — Frontend | 18-25 | Seven real-data routes, states, keyboard checks, screenshots at both widths, lint, types and build |
| 6 — Integration | 6-9 | Acceptance matrix, local p95, clean setups, browser smoke and verified native CI results |
| 7 — Handoff | 4-6 | Verified deployment and README, or an explicit deployment blocker with remaining work |

## Status

Phases 0-5 were approved by the instructions to continue through Phase 6.
Phase 6 passed its integration gate on 2026-12-30. Phase 7 awaits approval.
The [local repository review](#local-repository-review) covers the subsequent
organization, configuration and regression checks. The reviewed changes
are now [on main](#publication-to-main).

## Phase 0 decisions and open risks

- Freeze selection at the end of Phase 2. Score all six once in Phase 3. A forecast
  assumes the previous hour was reported immediately. [ML design](docs/ML_DESIGN.md)
  specifies the common scoring index and eligibility checks.
- Keep Reveal local to a tab and reset it on reload. Shared history holds snapshots.
  The [API contract](docs/API_CONTRACT.md) and [flow](docs/APPLICATION_FLOW.md) define retries.
- Measure warm p95 for new inserts separately from repeat requests. Run integration
  checks with isolated native PostgreSQL. No cloud test database.
- The workspace had no Git metadata during Phase 0. GitHub now holds the source
  baseline. Remote CI verification belongs to Phase 6.
- PostgreSQL was installed outside PATH during Phase 0. The Phase 4 evidence
  records the dedicated test database, connection and migration checks.
- Phase 1 validated data and gap coverage. Phase 3 measured the bundle size.
  Verify current hosting limits in Phase 7.

## Open questions for the phase gate

The source repository is
[AshrafAbid078/BikeFlow on GitHub](https://github.com/AshrafAbid078/BikeFlow).
Confirm which deployment resources are authorized before publishing the demo.

## Phase 1 findings and remaining estimate

- The canonical UCI CSV contains 17,379 observations between 2011-01-01 00:00
  and 2012-12-31 23:00 on a naive local clock. The fixed grid has 17,544 hours
  and 165 missing hours across 75 runs. The [audit](artifacts/reports/data_audit.json)
  records the source, digest, schema, observed bounds and inclusive gap bounds.
- The [notebook](notebooks/01_data_audit_eda.ipynb) parses observations only
  through September 2012. Train has 15,211 observed of 15,336 grid hours
  (99.18%). These are source-row counts. Forecast eligibility is a Phase 2 check.
- Estimated remaining work is 58-84 hours across Phases 2-7. Clean setup
  on both platforms and the identical audit retire the Phase 1 reproducibility
  risk. Retain the Phase 2 range of 12-18 hours until the first fold measures
  feature build time and search throughput.
- uv created the project virtual environment from a shared lock. The raw file
  is generated under `data/raw/`, which is ignored. The saved audit and executed
  notebook are review artifacts. See the [setup commands](docs/SETUP.md).

## Phase 2 selection

The reference comparison selected **XGBoost** on 1,361 common eligible
October-November hours out of 1,464 grid hours (92.96%). There were 38 missing
targets and 65 recorded targets without all required lags. The table rounds
values for display. The champion rank uses full precision.

| Experiment | MAE | RMSE | R² | WAPE |
|---|---:|---:|---:|---:|
| Previous hour | 86.79 | 130.31 | 0.6299 | 34.65% |
| Previous day | 83.72 | 136.93 | 0.5914 | 33.43% |
| Previous week | 71.65 | 116.45 | 0.7045 | 28.61% |
| Ridge | 46.55 | 68.02 | 0.8992 | 18.59% |
| Random Forest | 31.69 | 51.19 | 0.9429 | 12.65% |
| **XGBoost** | **29.05** | **45.40** | **0.9551** | **11.60%** |

- Review the [scoring index](artifacts/reports/scoring_index.csv),
  [trials](artifacts/reports/trials.json), [validation metrics](artifacts/reports/validation_metrics.json)
  and [validation predictions](artifacts/reports/validation_predictions.csv).
- The [frozen selection](artifacts/reports/selection.json) has SHA-256
  `1e49735bfbfc19b38ca4b9158a0222872849401337feec64868d3c0473170991`.
  Phase 3 checks this value before refit and final scoring.
- The reference run took 651.5 seconds on one estimator thread on Windows with
  an AMD Ryzen 7 7700. Estimated remaining work for Phases 3-7 is 46-66 hours.
  The workspace has no Git revision. The selection records checksums for the
  training source files and the dependency lock.

## Phase 3 evaluation and serving bundle

XGBoost remains the validation-selected champion. The December comparison used
737 of 744 grid hours (99.06%) for every model. Two hours had no recorded target,
and five lacked required lag history. The refit used 16,476 observed hours
through 2012-11-30 23:00 after the 168-hour warm-up. Metrics describe eligible
hours in one holiday month.

| Experiment | Validation MAE | December MAE | December RMSE | December WAPE |
|---|---:|---:|---:|---:|
| Previous hour | 86.79 | 58.93 | 97.94 | 35.11% |
| Previous day | 83.72 | 60.54 | 102.64 | 36.07% |
| Previous week | 71.65 | 65.71 | 111.85 | 39.15% |
| Ridge | 46.55 | 36.57 | 54.63 | 21.79% |
| Random Forest | 31.69 | 21.71 | 33.77 | 12.93% |
| **XGBoost** | **29.05** | **20.43** | **31.20** | **12.17%** |

- Review the [combined metrics](artifacts/reports/metrics.json), the
  [December scoring index](artifacts/reports/test_scoring_index.csv) and the
  [split comparison](artifacts/reports/plots/split-comparison.png).
- The [manifest](artifacts/model/manifest.json) identifies bundle
  `bf-v1-7919e7570637`. The compressed champion is 683,548 bytes and the 18
  hashed payload files total 3,336,138 bytes. The workspace lacked Git metadata
  when the manifest recorded a null revision and source file checksums.
- TreeSHAP checked all 1,361 eligible validation hours for the refitted model.
  The maximum numerical adjustment was 0.0006949008 rentals/hour. The new
  [explanation field](docs/API_CONTRACT.md) keeps that difference separate from
  SHAP feature values and clipping. The global summary and three local examples
  are saved with the model version.
- Estimated remaining implementation effort is 40-56 hours for Phases 4-7.

## Learning notebook

The [forecasting lab](notebooks/02_forecasting_lab.ipynb) is a learning exercise
inside Train. It fits Ridge and XGBoost through March 2012, compares them with
three lag baselines on 1,456 shared April-May hours, and demonstrates an
explanation and a target leakage check.

On 2026-12-29, `uv run --locked python -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=120 notebooks/02_forecasting_lab.ipynb`
executed all seven code cells on Windows. The chart rendered and the leakage
check passed. A second notebook run in a temporary directory verified that
changing the Ridge alpha and plotted model updates the score table and chart.
The original notebook, frozen selection, manifest and all 18 bundle payloads
matched their recorded checksums.

## Evidence log

| Date | Phase | Command or check | Observed result |
|---|---|---|---|
| 2026-12-29 | 0 | `Get-ChildItem -Force`, `rg --files --hidden`, `Get-Content` | Reviewed all nine original root documents and six local skills. No app, data or tests present. |
| 2026-12-29 | 0 | `git status --short`, `Test-Path .git` | Git status unavailable. No .git in workspace or drive root. |
| 2026-12-29 | 0 | `python --version`, `pip --version`, `uv --version`, `git --version` | Python 3.12.10, pip 25.0.1, uv 0.13.9, Git 2.53.0.windows.1 |
| 2026-12-29 | 0 | `node --version`, `npm.cmd --version`, `rg --version`, `$PSVersionTable.PSVersion` | Node 22.22.2, npm 12.0.1, ripgrep 15.2.0, Windows PowerShell 5.1.26100.10248 |
| 2026-12-29 | 0 | `Get-Service -Name 'postgres*'`, `& 'C:\Program Files\PostgreSQL\16\bin\psql.exe' --version` | Local PostgreSQL 16 service running, client 16.16. No database connection attempted. |
| 2026-12-29 | 0 | A1-A9 | Not run. These checks require Phase 1-7 implementations and run artifacts. |
| 2026-12-29 | 0 | Inline Python document checks via PowerShell, `rg -n --hidden` review | Passed. 17 Markdown files, 30 local links, 3 JSON examples, tables, code fences, F1-F8, A1-A9, 7 UI routes, 10 distinct API paths and 8 phases checked. Estimates total 69-101 hours. |
| 2026-12-29 | 0 | Inline Python grid enumeration and seed 42 sampling | 20 distinct configurations sampled from each space (36 Random Forest, 48 XGBoost). No training or scoring. |
| 2026-12-29 | 0 | Workspace filename and text pattern scan, manual review | No credential patterns, container files, mock production data or unfinished template markers found. |
| 2026-12-29 | 1 | UCI source page and official archive. Python `urlopen` and `ZipFile` read `hour.csv`. | Verified source provenance and pinned the extracted SHA-256 `e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f`. |
| 2026-12-29 | 1 | `uv lock`, `uv lock --check`, `uv sync --locked`, `uv run --locked python --version` | Passed. uv 0.13.9 resolved 67 lock entries. Verified fresh directories with PowerShell and Python 3.12.10 on Windows and POSIX bash and Python 3.12.3 on Ubuntu 24.04 under WSL. |
| 2026-12-29 | 1 | `uv run --locked python -m scripts.prepare_data` and `uv run --locked python -m scripts.prepare_data --local-file data/raw/hour.csv --output offline/hour.csv --report offline/audit.json` | Passed in both clean directories. Online and local CSV and audit bytes matched using `Get-FileHash` and `cmp`. The audit matched across platforms with SHA-256 `f3cca157c82fdabc2495801ca5a818ad2685a0f073a6f2a09a64ea0df3968785`. |
| 2026-12-29 | 1 | `uv run --locked python -m pytest -q` | 23 passed on each platform. Covered checksum, date bounds, schema, order, duplicates, ranges, count identity, gap reconstruction on fixture rows, observed zero, Train cutoff and local import. |
| 2026-12-29 | 1 | `uv run --locked python -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=120 notebooks/01_data_audit_eda.ipynb` | Passed on both platforms. Verified four executed cells, no error outputs and two rendered charts. Windows emitted a nonfatal PyZMQ selector warning. |
| 2026-12-29 | 1 | Inline Python CSV, JSON and Markdown checks and `rg --files --hidden` | Independently reconstructed every missing hour from source timestamps, confirmed notebook summary against the Train slice, reviewed both charts and checked local links in 11 root docs. No secrets, container files or unfinished markers appeared in the authored source scan. Synthetic fixtures are confined to tests. |
| 2026-12-29 | 1 | WSL bootstrap via `sh -lc`, then `ls -ld /tmp /tmp/bikeflow-verify-lmzD7y` | Initial `curl -o "$tmp/uv.tar.gz"` returned code 23. A later shell could not find the separate temporary directory. One bash session kept the fresh directory available for the full successful verification. |
| 2026-12-29 | 1 | A1-A9 | Phase 1 data checks passed. A1 and A3 await features and evaluation. A2 and A9 await the API. A4 and A5 await artifacts and pages. A6 has passing data tests, with app lint, types, migrations, browser smoke and builds pending. A7 awaits the API. A8 has clean data setup on both platforms, with artifact verification and a forecast round trip pending. |
| 2026-12-29 | 2 | `uv lock`, `uv sync --locked`, `uv lock --check` | Passed. The lock resolves 75 entries, including scikit-learn 1.7.1 and the CPU XGBoost 3.1.3 wheel on Windows and Ubuntu x86-64. |
| 2026-12-29 | 2 | `uv run --locked python -m pytest -q tests/test_features.py` and an isolated timedelta warning probe | The first 18 feature tests passed with 69 deprecation warnings. The probe reproduced the warning from pandas timedelta construction with NumPy 2.6. Replacing that construction with standard-library timedelta removed the warning. The same 18 passed with `-W error::DeprecationWarning`. |
| 2026-12-29 | 2 | `uv run --locked python -m pytest -q -W error::DeprecationWarning` | 56 passed on Windows PowerShell with Python 3.12.10 and 56 passed in a fresh Ubuntu 24.04 WSL workspace with Python 3.12.3. Included causal prediction checks for all six experiments, chronology, gap eligibility, fit-only preprocessing, search order, baseline-win ties, metrics and the December parsing cutoff. |
| 2026-12-29 | 2 | Inline Python calendar projection and `rg` source scan | Calendar-only comparison matched 17,379 source rows across 731 dates. Python source parsed successfully. The scan found no credential patterns, container files or template markers. Synthetic data is confined to regression tests. |
| 2026-12-29 | 2 | `uv run --locked python -m scripts.select_models` | Passed. One Windows reference run in 651.5 seconds completed all 60 trials and 180 fold fits. Common eligible counts were 1,456, 1,464 and 1,464 for folds 1-3. All six used the same 1,361 validation hours. |
| 2026-12-29 | 2 | Inline standard-library Python artifact audit and `Get-FileHash -Algorithm SHA256 artifacts/reports/selection.json` | Independently reconstructed all scoring indexes and checked fold aggregation and chosen trials. Recomputed all six validation metrics from 8,166 saved predictions, verified the three lag baselines against source counts and matched the champion rank, Train cutoff of 441 and all frozen payload and source hashes. |
| 2026-12-29 | 2 | A1-A9 | A1 passed. A3 passed for tuning and validation, with final test comparison deferred to Phase 3. A2 and A9 await the API. A4 and A5 await bundle outputs and UI. A6 data and ML tests passed, with later app checks pending. A7 awaits the API. A8 has clean Windows and POSIX setup evidence with end-to-end handoff pending. |
| 2026-12-29 | 2 | Deferred work | December outcomes and full POSIX retuning were not run. The December comparison, final refit, explanations and serving bundle belong to Phase 3. Windows produced the one reference selection and POSIX covered installation and tests. |
| 2026-12-29 | 3 | `Get-FileHash -Algorithm SHA256 artifacts/reports/selection.json`, `uv lock --check` and freeze verifier | The approved selection SHA-256, original Phase 2 artifacts, source files, data hash and locked reference versions matched. Added the separate SHAP 0.54.1 dependency layer. |
| 2026-12-29 | 3 | Inline XGBoost and SHAP check on validation only | Reproduced XGBoost float32 differences on 204 of 1,361 path-dependent explanations at the original tolerance, and 85 with interventional explanations. The reference fix preserves each path-dependent SHAP value and records the bounded numerical adjustment separately. All 1,361 reconciled at the original tolerance and all three example explanations survived serialization. December remained unopened for this check. |
| 2026-12-29 | 3 | `uv run --locked --with-requirements requirements-shap.txt python -m pytest -q -W error::DeprecationWarning` | 67 passed on Windows and 67 passed in a fresh Ubuntu 24.04 WSL workspace using Python 3.12.10 on each. Covered each explanation method, numerical bounds, clipping, failed explanations, and the one-time scoring claim. |
| 2026-12-29 | 3 | `uv run --locked --with-requirements requirements-shap.txt python -m scripts.final_evaluation run --selection-sha256 1e49735bfbfc19b38ca4b9158a0222872849401337feec64868d3c0473170991` | Passed in 27.6 s on Windows. Refit and validation probes completed first, then one December scoring pass wrote 4,422 predictions. The run record is complete and validation files stayed byte-identical. |
| 2026-12-29 | 3 | `uv run --locked --with-requirements requirements-shap.txt python -m scripts.final_evaluation verify` | Passed on Windows and Ubuntu 24.04 WSL. Verified 18 payload hashes, checked saved comparison records, loaded the trusted champion and reproduced three validation probes. Neither verification invocation rescored December. |
| 2026-12-29 | 3 | Inline standard-library metric audit, past-only feature comparison, and temporary corruption recovery | Independently recomputed all six December metric rows and their common index. Four December feature rows, including one near a gap, matched past-only construction with exact order, types and missingness. Tampered model and metrics copies were rejected before deserialization. The restored copy loaded. |
| 2026-12-29 | 3 | Visual inspection, Markdown link check, Python syntax check and `rg` workspace scan | Reviewed all four diagnostic PNGs. Links and source syntax passed. Found no credential patterns, container files or unfinished markers in authored source. Synthetic inputs are confined to test checks. |
| 2026-12-29 | 3 | A1-A9 | A1 and A3 passed. A2 has offline parity evidence and awaits the API. A4 has audited data and explanations and awaits UI tracing. A5, A7 and A9 await the frontend or API. A6 ML tests passed and application checks are pending. A8 has Windows and POSIX setup and artifact verification with the forecast round trip pending. |
| 2026-12-29 | 3 | Deferred work | API, database migrations, browser, warm latency and cloud checks are outside this phase. The POSIX checks replayed validation probes and audited saved outputs without a second refit or December scoring run. |

## 2026-12-30 Windows workstation verification

At the Phase 3 approval gate, this pass restored the local development
environment and checked the saved release before Phase 4 began.

| Check | Observed result |
|---|---|
| `uv sync --locked --python 3.12.10` and `uv lock --check` | Installed 67 packages from the 75-entry lock. The copied `.venv` referenced the prior Windows account and is preserved under the ignored `.venv-previous-machine/` directory. |
| `python -m scripts.prepare_data` under `.venv`, with temporary output paths | The freshly downloaded UCI CSV and generated audit matched the saved copies byte for byte. |
| `uv run --locked --with-requirements requirements-shap.txt python -m pytest -q -W error::DeprecationWarning` | 67 passed with Python 3.12.10 and SHAP 0.54.1. |
| `uv run --locked --with-requirements requirements-shap.txt python -m scripts.final_evaluation verify` | Verified `bf-v1-7919e7570637` and reproduced its saved validation probes. A separate check matched all 18 payload hashes and 17 recorded source hashes. December predictions were read from the frozen reports. |
| `python -m nbconvert --to notebook --execute` under `.venv`, with a temporary output directory | The Train audit ran four code cells and rendered two plots. The learning lab ran seven code cells and rendered one plot. The saved notebooks were preserved. |
| PostgreSQL 16.16, `initdb`, `pg_ctl` and `psql` | Verified the publisher checksum and installed native binaries under `%LOCALAPPDATA%/BikeFlow/PostgreSQL-16.16/pgsql/bin/`. A temporary loopback-only cluster accepted a restricted role on `bikeflow_test` and denied that role access to `postgres`. The first `pg_ctl` probe timed out while capturing output through a pipe. Redirecting startup output to a file resolved it. The probe cluster was stopped and its temporary files were removed. Phase 4 still needs guarded migrations and API integration tests. |
| User-wide tools and source checks | Verified uv 0.13.9, GitHub CLI 2.108.0 and Ruff 0.17.8. Git, Node.js, npm, VS Code and its Python and Jupyter extensions were already available. All 54 local links across 17 Markdown files resolved. The `F,E4,E7,E9` Ruff rules passed. Its wider default check reported 16 existing findings, 12 for import ordering. |

The workstation verification preceded Git initialization. The frozen bundle
retains its original source-file checksums and null Git revision. The Phase 4
priority is an end-to-end forecast against a guarded native database using the
verified bundle. The full API gate also covers every route, migrations,
concurrent duplicate writes, recovery, explicit actual lookup and offline/API
parity. This workstation has no WSL installation. The pass covered Windows, with POSIX setup,
browser checks, latency, CI and deployment verification due in later phases.

## Phase 4 API and database gate

The API serves the verified `bf-v1-7919e7570637` release through the ten contract
paths. Alembic revision `0001_replay` creates the model and forecast tables. One
unique key enforces a single forecast per model version and target hour. Actuals
are returned by explicit lookup against the verified dataset. The backend lock
is separate from `uv.lock` so the frozen training source and dependency hashes
remain reproducible.

### Evidence on 2026-12-30

| Command or check | Observed result |
|---|---|
| `uv pip compile backend/requirements.in --python-version 3.12 --universal --generate-hashes -o backend/requirements.txt` | Locked the backend dependencies separately. Verified FastAPI 0.170.3, SQLAlchemy 2.0.59, Alembic 1.20.1, Psycopg 3.3.11, Pydantic 2.14.4 and Uvicorn 0.58.0 under Python 3.12.10. |
| `uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m scripts.test_backend --pg-bin $pgBin -- --tb=short` | **139 passed** in 29.64 s on Windows and native PostgreSQL 16.16. The runner created and removed a dedicated loopback cluster. The suite checked migration from empty, repeat upgrade, schema constraints, all endpoint paths and documented error codes, history filters and ordering, concurrent creation, retries, cross-version snapshots, rollback, explicit actuals, archived diagnostics, CORS, the rolling rate limit and unexpected-error envelopes. |
| Offline/API parity in `backend/tests/test_api.py` | Saved the offline batch vectors to a temporary JSON reference and compared them with the actual pre-transform inputs for first, middle, last and near-gap eligible hours. Feature order, dtypes, categorical values and missingness agreed. Finite inputs, explanations and API predictions matched within the specified tolerances. The predicted quantities were checked against the existing December report. |
| Recovery in `backend/tests/test_api.py` and `backend/tests/test_recovery.py` | Tested eight temporary bundle and data faults before deserialization, model version and dataset mismatches, stale migration revision, a failed local explanation, and native PostgreSQL stop/start while the API was live. Liveness remained up and the affected requests recovered after restoration. |
| `uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m backend.app.migrate --test` with `TEST_DATABASE_URL` unset | Exited with code 1 before connecting. The suite rejected nonlocal, malformed and ambiguous URLs and equivalent application database aliases. The integration fixture checked that the connected role had no elevated privileges or access to other databases before applying migrations. |
| Clean Windows source snapshot, `uv sync --locked --python 3.12.10`, `python -m scripts.prepare_data`, `python -m scripts.final_evaluation verify`, and the native runner filtered to `uvicorn_loopback_forecast_round_trip` | Started without `.venv` or `data/raw/hour.csv`. The new download reproduced the saved audit, the bundle verified, and a live loopback API completed a create, detail, explicit actual and history round trip. |
| `uv lock --check`, bundle verification with both dependency layers, and independent SHA-256 and source scan | The root lock verified. All 18 payload and 17 recorded source hashes matched. Verified link targets and scanned authored files for credential patterns, container files and unfinished backend placeholders. Test data alterations are confined to disposable fixtures. |
| `ruff check --isolated --no-cache backend scripts/test_backend.py`, `ruff format --isolated --no-cache --check backend scripts/test_backend.py`, `ruff check --isolated --no-cache --select F,E4,E7,E9 ml scripts tests backend`, and `git diff --check` | All passed. The backend format check covered 18 Python files. The broader legacy Ruff findings are recorded in the workstation verification. |

The first integration run exposed a `VARCHAR` binding in the test-only forecast
row counter. A focused `-k 'concurrent_creation or failed_snapshot'` run reproduced
it. Binding a Python `datetime` fixed the counter without changing the API or
weakening the assertions. Starlette's test client emitted an `httpx` deprecation
warning, which was resolved by locking `httpx2` in the backend layer.
The focused `-k native_database_outage` run reproduced a Windows launcher parent
PID mismatch. The runner now verifies a private marker in its temporary cluster
directory before the outage test stops PostgreSQL. During final review,
`-k runtime_readiness_failure` reproduced an API request succeeding after a probe
detected a version collision. A failed readiness check now clears registration
state. The final suite passed all three regression checks.

### Acceptance and deferred work

- A1 and A3 retained their passing evidence through the full ML suite and bundle
  verification. A2 passed through HTTP and native persistence for the same version.
- A4 API values were traced to observed data, persisted snapshots and saved
  reports. Page-level tracing remains in Phase 5.
- A6 backend tests, lint, formatting and migrations passed. Application type
  checks, browser smoke, frontend build and remote CI await the frontend and
  integration phases.
- A8 Windows clean setup and forecast round trip passed. POSIX backend setup
  remains for Phase 6. This workstation did not have a native Linux environment.
- A9 passed for uniqueness, persisted history and explicit actual lookup. The
  tab-local reveal, navigation and reload checks require the Phase 5 frontend.
- A5 browser layout and accessibility, A7 warm p95, and deployment were outside
  the Phase 4 gate. No hosted services or remote CI jobs were used for this gate.

## Phase 5 frontend gate

The Next.js App Router frontend implements Overview, Forecast, Analytics,
Model Performance, Explainability, History and About. All seven render real
data from the typed API client. The saved forecast ID supports direct links and
reloads. Actual responses enter tab memory only after an explicit Reveal action.
History and Forecast share that state during client navigation.

### Evidence on 2026-12-30

| Command or check | Observed result |
|---|---|
| `npm.cmd ci` and `npm.cmd run typecheck` in a clean frontend directory | The checked-in lock installed with Node.js 24.19.0 and npm 12.0.2. npm reported zero vulnerabilities in its audit and warned that the pinned ESLint 9 release is no longer supported. Strict TypeScript passed. Frontend versions are Next.js 16.5.3, React 19.3.1, Tailwind CSS 4.3.5, Recharts 3.11.3 and TypeScript 5.9.3. |
| `npm.cmd run lint`, `npm.cmd run typecheck`, and `npm.cmd run build` from `frontend/` with the test API URL | All passed. Next prerendered all seven app routes. The production bundle used the local API on port 8010 and was served with `node.exe node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3010`. |
| `NativePostgres.prepare`, guarded `upgrade(..., test=True)` and `uvicorn backend.app.main:app --host 127.0.0.1 --port 8010 --no-access-log --no-proxy-headers` | The API reported ready on native PostgreSQL 16.16 in a disposable loopback cluster. Browser interaction used that cluster and the verified frozen release. |
| Playwright MCP browser launch and browser cases | The configured Chrome channel failed because Chrome was absent. `npx.cmd --yes playwright install chrome` then failed when its Windows installer could not remove a path written with the short account name. The same `@playwright/mcp` 0.0.88 package ran over stdio with `--browser msedge --headless --isolated`, using the already installed Edge. The temporary harness ran `node.exe mcp.mjs layouts.js`, `keyboard-routes.js`, `journey-new.js` and `interactions.js` against the same production frontend. |
| Layout captures and scroll measurements | Saved [14 named PNGs](artifacts/ui/phase5), one per route at 360 and 1440 CSS px. The document never exceeded these widths. Resizing across 767, 768, 1023 and 1024 px kept page overflow at zero after chart containment was added. The intended table and heatmap scroll regions remained usable. |
| Keyboard, touch and contrast checks | Keyboard navigation reached each route at both widths and moved focus to its single heading. Verified skip link, drawer focus wrapping and Escape restoration, chart and heatmap arrow keys, Escape dismissal, keyboard data tables and reduced motion. A touch-capable 360 px context exposed the same heatmap value and sample count. Axe 4.14.1 flagged no A/AA violations on the final 14 route-width checks. Manual computed contrast checks covered its inconclusive chart labels and offscreen table cells. Minimum ratios were 7.58:1 for chart labels and heatmap headers and 16.48:1 for benchmark cells. |
| Forecast, history and recovery | A real POST returned 201 for Dec 16, 2012 at 08:00. Its saved prediction `86.35304260253906` appeared as `86.35`, and the actual `88` appeared only after Reveal. The first actual request was deliberately aborted, then retry used the real API. Reveal survived client navigation to History and reset on reload and in a new tab. No actual request preceded Reveal. A Los Angeles browser timezone still showed the dataset-local `08:00`. Also exercised empty History and Analytics states, delayed loading and retry, stale eligible responses, `Retry-After`, and unavailable archived diagnostics with the local explanation preserved. |
| UI value trace | Overview matched the API's 3,292,679 total rentals and 17,379 observed hours. Monday at 00:00 used 105 observations and mean `34.00952380952381` rentals/hour, displayed as `34.01`. XGBoost remained the validation champion on both model tabs, and the December MAE `20.43203589593135` displayed as `20.43`. Saved forecast values matched the POST and explicit actual endpoints. |
| Backend regression and repository scan | The Phase 4 native runner passed all 139 ML and API tests again. The frontend sources were scanned for credential patterns, generated files and unfinished placeholders. All 18 frozen artifact payload hashes and 17 recorded source hashes matched, and all 14 PNGs decoded at the recorded CSS widths. |

Initial lint rejected an unnamed Recharts marker callback. Type checking
required binding the nullable benchmark value before formatting it. The first
browser audit found invalid definition-list markup and an unnamed-role legend.
An isolated keyboard probe reproduced Edge moving focus to the document body
after the final drawer link. The fix wraps focus within the dialog. A resize
probe reproduced a one-frame delay between the sidebar breakpoint and Recharts
resizing. The chart container now clips that intermediate width. Final lint,
build and browser checks passed after these corrections.

### Acceptance and deferred work

- A4 passed for the displayed dataset KPIs, chart values, champion, benchmark
  score and saved forecast checked against their API and artifact sources.
- A5 passed for all seven routes in Playwright MCP on Edge at 360 and 1440 px.
  Chrome itself was unavailable on this workstation. No separate screen reader
  session was run. Chart access was checked with keyboard, touch and data tables.
- A6 lint, strict typing, frontend build and backend regression passed locally.
  The repeatable CI browser smoke workflow and remote run remain in Phase 6.
- A9 passed for explicit actual requests, tab-local reveal during navigation,
  reload and separate tabs, and persisted forecast lookup.
- Warm local latency, POSIX setup verification and remote CI were outside the
  Phase 5 gate and remain in Phase 6. Hosting and deployment remain in Phase 7.

## Phase 6 integration gate

The checked-in Playwright smoke journey runs against the production frontend,
the verified model and a fresh native PostgreSQL cluster. The integration
wrapper runs migrations under the dedicated database guard, starts the services
and stops them and PostgreSQL on completion. The native GitHub Actions workflow
uses Ubuntu 24.04, Python 3.12.10, Node.js 24.19.0 and PostgreSQL 16. It installs
from locks, masks generated database credentials and uploads test reports and
failure screenshots. Its cluster directories are within the runner workspace.

### Evidence on 2026-12-30

| Check | Observed result |
|---|---|
| `python -m scripts.integration latency --pg-bin <native PostgreSQL bin>` under the locked backend and SHAP environment | Passed on the Windows workstation with native PostgreSQL 16.16. All 210 requests succeeded with available explanations. Ten warm-up inserts preceded 100 new inserts and 100 identical retries. The minimum start spacing was 2.10008 s. The [saved report](artifacts/verification/phase6-latency-local.json) includes every duration, response status, explanation status, environment and version. |
| New forecast latency | Median 55.55 ms, nearest-rank p95 86.06 ms, maximum 136.72 ms. The p95 is below 1,000 ms. |
| Repeated forecast latency | Median 13.38 ms, nearest-rank p95 24.60 ms, maximum 56.55 ms. Each response matched its saved insert snapshot. |
| `python -m scripts.integration smoke --pg-bin <native PostgreSQL bin>` with `BIKEFLOW_BROWSER_CHANNEL=msedge` | Passed locally. Verified a real 201 response, persisted forecast, a failed actual lookup then retry, no actual request before Reveal, same-tab History reveal, saved Explainability, hidden actual after reload and in a new tab, and stale eligibility cancellation. |
| `python -m scripts.test_backend --pg-bin <native PostgreSQL bin> -- --tb=short --junitxml=artifacts/integration/tests.xml` | 139 ML and API tests passed locally after the typing changes, in 58.69 s. |
| `python -m mypy --explicit-package-bases --ignore-missing-imports --follow-imports=silent backend/app scripts/integration.py` with mypy 2.5.0 | Passed for all 12 targeted backend and integration modules. Missing third-party type stubs and imported ML implementation bodies are outside this check. |
| `ruff check --isolated --select F,E4,E7,E9 ml scripts tests backend`, `npm run lint`, `npm run typecheck`, `npm run build` | Passed locally. These checks also run in CI. |
| Fresh Windows clone of the integration branch | `uv sync --locked --python 3.12.10`, data preparation, bundle verification, `npm ci`, frontend build and the real browser smoke passed from a clean directory. |
| Native Linux CI | [Run 52764737785](https://github.com/AshrafAbid078/BikeFlow/actions/runs/52764737785) passed the clean checkout, dependency setup, original UCI download, frozen bundle verification, all 139 tests, Python lint and typing, frontend lint, typing and production build, Chromium smoke, and evidence upload. The [saved CI record](artifacts/verification/phase6-ci.json) identifies verified revision `81deeca`. This provides POSIX setup and an API/browser round trip on the hosted native runner. |
| Integrity and source scan | All 18 frozen payload hashes and 17 original source hashes matched. Reviewed tracked source for credential patterns, container files and broken local document links. Generated environments and integration scratch output remain ignored. |

The first latency invocation exposed `HTTPConnection` lacking a context manager.
A minimal standard-library probe confirmed it, and `contextlib.closing` now owns
the connection. The first frontend smoke type check found that an option locator
could include generic elements. It now reads their `value` attributes. Mypy first
reported duplicate namespace paths, resolved with explicit package bases, then
reported eight response-construction annotation errors. Explicit Pydantic
validation and the optional explainer annotation resolved those while preserving
the validated API output.

The first Linux CI attempt failed during PostgreSQL startup. Explicitly placing
Unix sockets in the temporary cluster resolved that run. Startup diagnostics now
include the native command and server log tail while excluding password lines.
The original failed [run 52764298204](https://github.com/AshrafAbid078/BikeFlow/actions/runs/52764298204)
remains available alongside the successful rerun.

### Acceptance matrix

| Criterion | Phase 6 evidence and status |
|---|---|
| A1 | Passed through the full causal feature and prediction-invariance tests. |
| A2 | Passed API input and prediction parity tests against the frozen reference. |
| A3 | Passed saved common-index and six-model report verification without refitting or rescoring December. |
| A4 | Passed artifact checks and the Phase 5 real-data value traces, retained by the smoke journey. |
| A5 | Phase 5 seven-route, keyboard and 360/1440 px browser evidence retained. |
| A6 | Passed ML/API tests, migrations, lint, backend and frontend type checks, production build and browser smoke locally and on native Linux CI. |
| A7 | Passed local new-forecast p95 at 86.06 ms under the complete pacing protocol. |
| A8 | Passed clean Windows and POSIX setup with data download, artifact verification and forecast round trip. |
| A9 | Passed persistence, concurrent duplicates, explicit actual lookup, failed reveal/retry, tab navigation, reload and separate-tab checks. |

Deployment, hosted service checks and the trusted proxy configuration belong to
Phase 7. WSL was absent locally. The POSIX evidence comes from the verified
Ubuntu GitHub Actions run. Phases 4–6 were reviewed on `codex/phase6-integration`.

## Local repository review

On 2026-12-30 the requested scope covered the local project through Phase 6.
Designs, contracts, prompts and setup instructions now live in `docs/`.
The requirements, plan, testing guide and agent entry point remain at the root.
The README links the [setup guide](docs/SETUP.md), including the separate backend
and frontend templates. Training code, the frozen lock and the model bundle
remain at their recorded paths. Only documentation paths changed in the agent rules and skills.

### Changed files

- Moved `API_CONTRACT.md`, `APPLICATION_FLOW.md`, `DESIGN.md` and `ML_DESIGN.md`
  to `docs/`. Moved `system-arch.md` and `build-prompt.md` to
  `docs/ARCHITECTURE.md` and `docs/PHASE_PROMPTS.md`.
- Separated `docs/SETUP.md` from `README.md`. Updated `AGENTS.md`,
  `REQUIREMENTS.md`, `TESTING.md`, `PROJECT_PLAN.md` and the API, frontend,
  causal features and model evaluation skill files under `.agents/skills/`.
- Added `.editorconfig` and `backend/.env.example`. Updated `.gitignore` and
  `frontend/.env.example`.
- Updated `scripts/integration.py`, `scripts/prepare_data.py` and
  `frontend/smoke/replay.spec.ts`. Added `backend/tests/test_integration_runner.py`
  and `artifacts/verification/local-review-latency.json`.
- Sorted imports in `tests/test_explain.py`, `tests/test_features.py`,
  `tests/test_prepare_data.py` and `tests/test_selection.py`.

### Checks on Windows

Python commands below used `uv run --locked --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt`
unless a different environment is specified. The native runners used
`--pg-bin $pgBin` with PostgreSQL 16.16. Python was 3.12.10, uv 0.13.9,
Node.js 24.19.0 and npm 12.0.2.

| Check | Observed evidence |
|---|---|
| `git ls-files -co --exclude-standard`, `git fsck --no-dangling`, `git diff --check` and inline Python file checks | Inspected the original 135-file inventory and checked all 140 final project files. Parsed Python, JSON, TOML, notebooks and CSV structure, decoded all 18 PNGs and checked 85 local Markdown links and anchors. Repository integrity and whitespace checks passed. |
| `git check-ignore --no-index` and `git ls-files -ci --exclude-standard` | Confirmed 22 private or generated paths ignored and 12 templates, locks, release and project paths retained. No tracked file matched the ignore rules. The first PowerShell pipeline sent carriage returns in file names. Passing the paths as arguments resolved the probe. |
| Local working file and Git object pattern scan, `rg` on production source and browser output | The database URL pattern matched the runtime-generated temporary test URL in `scripts/test_backend.py`. No embedded credential found in the scanned patterns, no backend URL markers in static client assets, no mock production data, unfinished markers or container definitions found. |
| `uv lock --check`, `uv pip check`, `python -m scripts.final_evaluation verify`, SHA-256 comparison | The base environment's 67 packages were compatible. Verified release `bf-v1-7919e7570637`, all 18 payloads, all 17 recorded source files and the dataset. |
| `uv run --locked python -m scripts.prepare_data --output artifacts/reproduction/hour.csv --report artifacts/reproduction/audit.json`, `Get-FileHash` | Fresh UCI download and regenerated audit matched both local references byte for byte. |
| `uv run --locked python -m nbconvert --to notebook --execute --output-dir artifacts/reproduction --ExecutePreprocessor.timeout=120 notebooks/01_data_audit_eda.ipynb notebooks/02_forecasting_lab.ipynb` | Both notebooks ran in full, four and seven code cells respectively. PyZMQ used its additional Windows selector thread and issued a nonfatal warning. Original notebooks stayed unchanged. |
| `uv run --env-file backend/.env.example` with locked dependencies, then a temporary populated copy and guarded `upgrade(..., test=True)` | Blank URL and local CORS settings checked. A disposable cluster passed migration with the populated file. A backslash path produced “No environment file found” in uv. The forward slash form passed and is documented. |
| `python -m pytest -q backend/tests/test_integration_runner.py` and `python -m scripts.test_backend --pg-bin $pgBin -- --tb=short --junitxml=artifacts/integration/review-tests.xml` | Three focused tests and **142 total tests passed** in the full run (31.67 s). Includes isolated native migrations, causality, parity, report checks, concurrency and recovery. The added regressions cover frontend environment filtering, occupied ports and failed cleanup invalidating a pass. |
| `ruff check --isolated --select F,E4,E7,E9 ml scripts tests backend`, `ruff format --isolated --check backend scripts/integration.py scripts/test_backend.py`, `python -m mypy --explicit-package-bases --ignore-missing-imports --follow-imports=silent backend/app scripts/integration.py` | CI lint passed, 20 files passed the format check and mypy 2.5.0 passed all 12 targeted modules. The broader Ruff scan dropped from 17 findings to 10, all in checksum-pinned sources. |
| `npm.cmd audit`, `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd run build` in `frontend/` | No npm advisories reported. Lint, strict types and the production build passed for all seven pages. |
| `python -m scripts.integration smoke --pg-bin $pgBin` with `BIKEFLOW_BROWSER_CHANNEL=msedge` | Three Playwright tests passed on Edge using the isolated API and production build. Covered the saved forecast journey, reveal and retry, stale requests, keyboard navigation, heading focus and document width across all seven routes at 360 and 1440 px. |
| Fresh Windows snapshot using current project files without ignored output | `uv sync --locked --python 3.12.10`, `scripts.prepare_data --local-file` with the verified CSV, `scripts.final_evaluation verify`, `npm.cmd ci --no-fund`, typecheck, build and all three browser tests passed. The temporary workspace was removed. |
| `python -m scripts.integration latency --pg-bin $pgBin --report artifacts/integration/review-latency.json` | All 210 requests succeeded with explanations. New forecasts had median 27.50 ms, p95 47.44 ms and maximum 85.23 ms. Repeats had median 10.91 ms, p95 16.13 ms and maximum 21.46 ms. Minimum spacing was 2.10007 s. An independent Python check verified group sizes, statuses, timestamps, summary statistics and the 1,000 ms threshold against the [saved request log](artifacts/verification/local-review-latency.json). |

The latency run used the updated measurement logic before the launcher was
extracted into a function. Other local checks ran during that measurement.
The final launcher was exercised by both smoke runs. The prior Phase 6 timing
remains the original gate evidence. The review did not change inference.

### Findings and limits

The browser runner inherited backend settings through npm and filtered only
one variable for Next.js. Both now receive the same filtered environment.
The smoke runner rejects occupied ports and Playwright blocks other origins.
The first expanded smoke run reported “Route is already handled” on the
deliberately delayed request and counted the Next.js route announcer as an
application alert. The request filter now intercepts only disallowed destinations
and the alert check covers the application main region. All three tests then passed.

Broader Ruff findings remain in the frozen inputs (seven import-order findings,
one exception boundary, one adjacent-pair iteration and one UTC alias).
Changing those sources would break their provenance checks. npm warned that
ESLint 9.39.5 is unsupported. A dependency upgrade was deferred to a separate
compatibility review. The source revision at training remains unknown as
recorded in the manifest.

No model selection, refit or December benchmark was repeated. The Phase 5
visual and contrast evidence remains in place. No separate screen reader or
new axe audit ran during this review, which changed no production UI.
No cloud resources, persistent demo database, remote CI run, merge or deployment
were requested for this local review. The Ubuntu evidence above applies to
the earlier tested revision. This workstation has no WSL.

## Persistent local database — 2026-12-30

After the local review, the user authorized a persistent database. Native
PostgreSQL 16.16 now stores it outside the checkout. See the
[Windows restart instructions](docs/SETUP.md#existing-portable-windows-database).

- Ran `initdb --auth=scram-sha-256` with a temporary password file, then
  `pg_ctl -w start` and `psql -X -w -v ON_ERROR_STOP=1`. Created `bikeflow`
  owned by `bikeflow_app`. The application login has no superuser, role
  creation or database creation rights and cannot connect to `postgres`.
- `git check-ignore -v backend/.env` confirmed the private configuration is
  ignored and `git ls-files backend/.env` returned no tracked path. `Get-Acl`
  verified private access rules on the settings, administrator file and cluster home.
- Ran `uv run --locked --env-file backend/.env --with-requirements requirements-shap.txt --with-requirements backend/requirements.txt python -m backend.app.migrate`
  twice. SQL checks confirmed revision `0001_replay` and tables
  `alembic_version`, `model_versions` and `forecasts`.
- `pg_isready`, `pg_ctl status` and `Get-NetTCPConnection` confirmed a running
  server listening only on 127.0.0.1 port 5432. FastAPI TestClient returned
  HTTP 200 for health, readiness, history and eligibility with the expected
  local CORS origin. Startup registered `bf-v1-7919e7570637`.
- Left history empty. No forecast insert, outage simulation or test suite
  ran against the persistent database. Those checks use disposable clusters.
  No automatic startup, operating system reboot or cloud deployment was performed.

## GitHub verification after local review — 2026-12-30

Published the reviewed changes to `codex/phase6-integration` at
[f2526b2](https://github.com/AshrafAbid078/BikeFlow/commit/f2526b29131c76c118f7898bd44bbc7665818c5e).
[Native integration run 52770251197](https://github.com/AshrafAbid078/BikeFlow/actions/runs/52770251197)
completed successfully on Ubuntu 24.04. The GitHub Actions job logs confirmed
the following results for that revision.

| Command or check | Result |
|---|---|
| `git diff --cached --check`, `git check-ignore -v backend/.env`, staged file scan and SHA-256 comparison | No whitespace problems or private credentials detected in the 29 changes. Both public templates were included. All 18 bundle payloads and 17 original source hashes matched. |
| `git push origin HEAD:refs/heads/codex/phase6-integration`, `git ls-remote --heads origin` and GitHub Actions run metadata | Remote branch and tested SHA matched. A case-sensitive check of the committed tree resolved 86 local links across 18 Markdown files. |
| Locked environment setup, `scripts.prepare_data` and `scripts.final_evaluation verify` | Downloaded the source and verified the frozen XGBoost bundle `bf-v1-7919e7570637`. |
| `python -m scripts.test_backend --pg-bin /usr/lib/postgresql/16/bin -- --junitxml=artifacts/integration/tests.xml` | 142 tests passed in 20.25 seconds with disposable PostgreSQL. |
| Workflow Ruff rules and mypy, `npm ci`, `npm run lint`, `npm run typecheck`, `npm run build` | Passed. Mypy covered 12 source files. npm reported zero vulnerabilities. |
| `python -m scripts.integration smoke --pg-bin /usr/lib/postgresql/16/bin` | Three Chromium tests passed in 4.6 seconds. The workflow uploaded the `native-integration-evidence` artifact. |

The local latency evidence above still applies. CI does not rerun the local timing
protocol or the frozen December benchmark.

## Publication to main

On 2026-12-30, [integration run 52770844766](https://github.com/AshrafAbid078/BikeFlow/actions/runs/52770844766)
passed for `bb509d3`, including 142 Python and API tests and three Chromium tests.
`git fetch origin main codex/phase6-integration` and `git rev-list --left-right --count`
confirmed six incoming commits and no divergence. After `git diff --check`,
`git merge --ff-only bb509d3` and `git push origin main:main` advanced `main`
from `e591711` to `bb509d3` without rewriting history. `git ls-remote` confirmed
the published revision and [the main workflow](https://github.com/AshrafAbid078/BikeFlow/actions/runs/52771539971)
ran on that same revision. Only environment templates were tracked.
Deployment and hosted verification remain outside this update.
