# BikeFlow ML design

## Data and clock

Use UCI Bike Sharing, Fanaee-T (2013), [DOI 10.24432/C5W894](https://doi.org/10.24432/C5W894),
CC BY 4.0, file `hour.csv`. Record the source, checksum, schema, row count and observed
bounds from the download. Label temp, atemp, hum and windspeed as normalized unless
converted with the dataset readme formulas.

Validate column types, ranges, unique timestamps, chronological order and
`casual + registered == cnt`. Report gaps before reindexing to a full hourly grid.
Preserve a source-row mask. Missing observations stay missing, never zero. Use naive
dataset-local hourly timestamps with no timezone conversion. Whole-file integrity checks
are allowed. Restrict exploratory analysis for modeling decisions to Train.

Phase 1 pins the upstream `hour.csv` SHA-256 and validates its raw header, source
calendar consistency and ordered rows before building the grid. Reject unordered
sources. The audit records checks on the canonical CSV and reports missing runs
as inclusive dataset-local bounds. The Train notebook parses rows up through
2012-09-30 and leaves missing counts unfilled. See [setup](SETUP.md) and the
[data audit](../artifacts/reports/data_audit.json).

## Prediction and eligibility

At the start of hour `t`, predict `cnt` for `[t, t+1h)`. Assume completed hours are
reported immediately. Use only observations strictly before `t` and calendar facts known
for `t`. Supply calendar inputs separately from observed demand and weather.

Replay one hour at a time. For a December 10 09:00 forecast, the latest available hour
is December 10 08:00, even if no visitor requested that earlier forecast. Earlier realized
counts enter subsequent lags. Never substitute earlier predictions or update the fitted
pipeline. This rule applies to folds, validation, test and out-of-order API requests.

- **Training** requires an observed target and at least 168 elapsed grid hours from
  dataset start. Other missing inputs follow the model-specific policy below.
- **Scoring and replay** require a recorded target hour with a valid count and observed
  counts exactly 1, 24 and 168 hours earlier. The availability mask checks presence only.
  The builder and predictor never receive the target count as an input.
- Build one ordered scoring index per fold or split before comparing candidates. Report
  eligible, observed and total grid hours, plus exclusions for missing target then
  missing required lag, in that order. Coverage is eligible divided by total grid hours.
  An empty scoring index or a missing prediction fails the run. Never drop rows by model.
  Report metrics as conditional on eligibility.

## Shared features

Use one ordered builder in `ml/features.py` for batch and single-hour requests.
Reindex before shifting. No backward fill, centered windows or future interpolation.

| Group | Inputs |
|---|---|
| Known calendar | Hour, weekday, month, season, holiday, working day, weekend, sine and cosine of hour and weekday with periods 24 and 7 |
| Demand | Counts at lags 1, 2, 3, 24, 48 and 168 hours |
| Rolling demand | Mean, sample standard deviation, minimum and maximum over the preceding 3, 24 and 168 grid hours. Shift by one first. Require 3, 18 and 126 observed counts respectively. |
| Previous weather | temp, atemp, hum, windspeed and weathersit at exactly `t-1h` |

Exclude casual, registered, instant, yr, target-hour weather, availability masks and
the target itself. Derive calendar fields from the timestamp and a known calendar
lookup consistent with the dataset. Validate against source calendar fields.
Use Monday = 0 through Sunday = 6 in derived features and UI. Treat the four calendar
categories hour, weekday, month and season plus prior weather class as categorical for
Ridge. Keep binary flags numeric.

The replay calendar in `ml/calendar.py` encodes the UCI season boundaries and holiday
dates separately from observations. The selection loader checks these labels against
the available source calendar through November. The feature builder uses the elapsed
hourly grid and accepts sparse observations. The single-hour entry point supplies the
same builder with up to 168 past hours plus the target's known calendar. Its returned
feature order and float64 types match batch output.

## Splits and freeze

All dates include the full final day. Fold training always starts on 2011-01-01.

| Partition | Dates | Permitted use |
|---|---|---|
| Train | 2011-01-01 through 2012-09-30 | Feature design, fitting and tuning |
| Validation | 2012-10-01 through 2012-11-30 | Choose champion once |
| Test | 2012-12-01 through end of 2012 | Frozen final comparison only |

| Fold | Fit through | Score from | Score through |
|---|---|---|---|
| 1 | 2012-03-31 | 2012-04-01 | 2012-05-31 |
| 2 | 2012-05-31 | 2012-06-01 | 2012-07-31 |
| 3 | 2012-07-31 | 2012-08-01 | 2012-09-30 |

1. Refit preprocessing and estimator inside every fold. Keep earlier history across
   boundaries. Rank settings by pooled out-of-fold MAE, then RMSE, then trial index.
2. Fit the three selected configurations on Train and compare them with the three
   baselines on Validation. Rank by unrounded MAE, then RMSE, then table order below.
   A baseline can win. Save the validation predictions and decision in Phase 2.
3. Freeze data hash, feature specification, splits, eligibility, candidate order,
   parameters, preprocessing, seeds, metrics, peak threshold and champion in
   `artifacts/reports/selection.json`. Record its SHA-256 before Phase 3.
4. Verify the freeze. Refit all three learned pipelines on Train plus Validation.
   Baselines remain unchanged. Score all six on the same December index in **one**
   final evaluation. Preserve validation results separately. Serve only the frozen
   champion, regardless of the December ranking. Never tune, redesign or reselect
   from December outcomes. Serving and CI read saved reports without rerunning selection.

Phase 2 checks the canonical CSV digest and stops parsing observations before
December. A separate scoring index records all eligible timestamps for each tuning
fold and validation. The validation predictions and metrics stay in dedicated files
so Phase 3 can assemble the combined reports while preserving the frozen inputs.

## Experiments and tuning budget

Use CPU, seed 42 for search and stochastic estimators, and one estimator thread for
reference runs. Use squared-error regression for the trees. Persist resolved settings,
trial order, fold scores and dependency versions. No early stopping on validation or test.

| Order and ID | Method | Settings |
|---|---|---|
| 1 `persistence` | Previous hour | lag 1, no tuning |
| 2 `daily_naive` | Previous day | lag 24, no tuning |
| 3 `weekly_naive` | Previous week | lag 168, no tuning |
| 4 `ridge` | Ridge regression | All 20 values of alpha = 10^(-4 + 8i/19), integer i from 0 through 19 |
| 5 `random_forest` | Random Forest | n_estimators [100, 200], max_depth [8, 16, unlimited], min_samples_leaf [1, 3, 8], max_features [0.6, 1.0] |
| 6 `xgboost` | XGBoost | n_estimators [100, 250], max_depth [3, 5, 7], learning_rate [0.03, 0.1], subsample [0.8, 1.0], colsample_bytree [0.8, 1.0] |

For each tree family independently, enumerate the Cartesian product in table order,
last parameter changing fastest. Sample 20 distinct configurations without replacement
with a freshly seeded Python `random.Random(42).sample` on the ordered list. Save
the lists before fitting. Both trees use numeric category codes. XGBoost keeps NaN.
For Ridge and Random Forest, append missingness indicators for nullable inputs and
impute from training medians, using the most frequent training class for a missing
weather category. Fail on entirely missing training columns. Ridge one-hot encodes
categories, ignores unseen levels and standardizes continuous inputs. Fit every learned
transform only on the corresponding fit partition. Break category mode ties with the
smallest code. Resolve all other estimator defaults once in the pinned environment and
store them with the selected configuration.

The frozen settings distinguish search parameters from the fitted configuration.
For XGBoost the fitted record includes the native booster configuration for audit.
Phase 3 refits using the chosen search parameters and the same pinned estimator
construction. Data-dependent quantities, such as the XGBoost base score, are recomputed
inside the refit partition.

## Metrics

Clip raw predictions at zero **before** all scoring and serving. Round only in the UI.
Report MAE, RMSE, R² and WAPE (sum of absolute errors divided by sum of actuals).
Report improvement over weekly naive as (weekly MAE minus model MAE) divided by weekly MAE.
Store ratios as fractions. Undefined metrics are null with a reason. Residual is actual
minus clipped prediction. Absolute error is its magnitude.

Fix the peak cutoff at the 90th percentile of observed Train counts with linear
interpolation. Report MAE for actuals at or above that cutoff. Report counts and MAE
by hour, weekday/weekend, realized weather class and demand bands split at Train
percentiles 25, 50, 75 and 90 using the same observed rows and linear interpolation. Assign equality to the higher band. Realized weather
and target bands are retrospective diagnostics only.

## Explanations

Explain the served champion on the **raw count scale**. Sum contributions over all
transformed columns that belong to the same input, including indicators. Check
`base_value + sum(contributions) + numerical_adjustment = raw_prediction`
within the tolerance in TESTING.md. Save every contribution. If the UI shortens a
list, sum the rest into Other. Show the clipping adjustment
`max(0, raw_prediction) - raw_prediction` separately whenever positive. The
forecast and errors always use the clipped value.

- Trees use signed SHAP TreeExplainer values and expected value for the fitted model.
- XGBoost's raw predictor and its TreeSHAP calculation can differ slightly at
  float32 precision. Preserve the native base and all feature contributions.
  Record their signed numerical difference from the raw prediction separately.
  A difference above 0.002 rentals/hour makes the explanation unavailable.
  Global importance uses feature contributions alone. Other models use zero
  numerical adjustment.
- Ridge uses the mean raw prediction over the fit rows as base. Each transformed
  contribution is coefficient times (value minus its fit-set mean).
- A baseline shows the specific lag and its observed count. Use zero base and one
  contribution equal to that count.
- Global importance is mean absolute grouped contribution over all eligible validation
  hours using the final champion, labeled as a descriptive reference within the refit
  period. For a baseline, use the same validation reference. Never use it for selection. Attribution does not establish causation.

## Artifacts and provenance

| Path under `artifacts/` | Contents |
|---|---|
| `model/model.joblib` | Complete champion pipeline or lag predictor |
| `model/manifest.json` | Bundle identity and compatibility metadata |
| `reports/selection.json`, `reports/trials.json` | Frozen decision and reproducible search history |
| `reports/scoring_index.csv`, `reports/validation_predictions.csv`, `reports/validation_metrics.json` | Phase 2 scoring indexes, frozen validation comparison, coverage and per-model diagnostic segments |
| `reports/metrics.json`, `reports/predictions.csv` | Validation and test comparisons with split, model ID, timestamp, actual, raw and clipped prediction and residual per scored row in the CSV |
| `reports/evaluation_run.json`, `reports/test_scoring_index.csv`, `reports/test_predictions.csv` | One-time holdout audit and scored predictions used to assemble the combined report |
| `reports/global_importance.json`, `reports/local_explanations.json`, `reports/plots/` | Champion importance and three complete validation explanations, plus labeled diagnostics |

Use immutable version `bf-v1-<12 lowercase hex digits>` from the first 12 digits of
SHA-256 over the concatenated full lowercase SHA-256 strings of the data, selection
file and model file, in that order. Store full hashes and reject version collisions.
The manifest includes schema version, champion, parameters, seed, ordered features and
types, preprocessing, split dates, UTC creation time, Python and dependency versions,
source Git commit, data checksum and hashes for every payload file. Exclude the manifest
from its own checksums. Record the source revision before training. Never invent a Git
commit. If working outside Git, record a null revision and an ordered source-file hash
inventory, and flag the provenance limitation. Use only locally generated, trusted
bundles. See [runtime checks](ARCHITECTURE.md) for startup and recovery.

The approved Phase 2 lock remains the base of the reference runtime. The pinned
SHAP layer in `requirements-shap.txt` supplies explanation dependencies. Both
the refit and the bundle verifier check the exact training and loading versions.
The read-only verifier checks the frozen comparison and probes the serialized
champion on validation hours using the past-only feature builder.
