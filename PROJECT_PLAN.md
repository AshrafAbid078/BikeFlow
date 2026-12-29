# BikeFlow project plan

The estimate is **69-101 hours**, about 3-5 weeks part-time at 3-4 hours per working
day with a near-daily schedule. This replaces the original 2-3 week estimate to allow
time for browser accessibility, ML audit and integration checks. Re-estimate after
Phase 1 using actual progress. Estimates are planning ranges, not measured effort.

## Gates

Each phase depends on approval of the preceding gate. Report evidence and stop.
[Phase prompts](build-prompt.md) describe the work. [Testing](TESTING.md) defines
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

Phases 0-2 were approved by the instructions to start and continue. Phase 3
passed its gate and awaits approval. Phases 4-7 are pending.

## Phase 0 decisions and open risks

- Freeze selection at the end of Phase 2. Score all six once in Phase 3. A forecast
  assumes the previous hour was reported immediately. [ML design](ML_DESIGN.md)
  specifies the common scoring index and eligibility checks.
- Keep Reveal local to a tab and reset it on reload. Shared history holds snapshots.
  The [API contract](API_CONTRACT.md) and [flow](APPLICATION_FLOW.md) define retries.
- Measure warm p95 for new inserts separately from repeat requests. Run integration
  checks with isolated native PostgreSQL. No cloud test database.
- The workspace has no Git metadata. Source revision tracking and remote CI need a
  repository before release. No repository or remote was created during review.
- PostgreSQL is installed outside PATH. A dedicated test database, connection and
  migrations remain unverified. Confirm isolation in Phase 4.
- Phase 1 validated data and gap coverage. Phase 3 measured the bundle size.
  Verify current hosting limits in Phase 7.

## Open questions for the phase gate

The serving bundle is ready for Phase 4 review. A dedicated database and API
feature parity remain to be verified there. The source repository is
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
  notebook are review artifacts. See the [setup commands](README.md).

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
  hashed payload files total 3,336,138 bytes. The workspace lacks Git metadata,
  so the manifest records a null revision and source file checksums.
- TreeSHAP checked all 1,361 eligible validation hours for the refitted model.
  The maximum numerical adjustment was 0.0006949008 rentals/hour. The new
  [explanation field](API_CONTRACT.md) keeps that difference separate from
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
matched their recorded checksums. Phase 4 remains pending.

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

The workspace is at the Phase 3 approval gate. This pass restored the local
development environment and checked the saved release. Phase 4 is pending.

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
