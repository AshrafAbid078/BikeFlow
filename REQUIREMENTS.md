# BikeFlow requirements

## Problem and goal

A bike-share operations analyst wants the expected system-wide rental count for the hour
that is about to start. BikeFlow is a reproducible, explainable historical replay of
2011-2012 data for an internship portfolio. It makes no live forecasts.

At the start of dataset-local hour `t`, predict rentals in `[t, t+1h)`. Assume zero
reporting delay for completed hours, including demand and weather at `t-1h`. Actual
systems may have delays. During December replay, each completed hour becomes available
as history for later forecasts. The fitted model and preprocessing stay frozen.
[ML design](docs/ML_DESIGN.md) defines the information boundary, eligibility and evaluation.

## Users

- Operations analysts choose an hour and inspect demand and recent history.
- Data analysts explore daily, weekly, seasonal and weather patterns.
- ML reviewers compare models and inspect errors and explanations.
- Portfolio reviewers can reproduce the pipeline and assess its limitations.

## Functional requirements

| ID | Requirement |
|---|---|
| F1 | Overview shows the data period, rental KPIs, daily trend, hourly profile, peak hour, champion and December test MAE. |
| F2 | Forecast lists eligible December 2012 hours and shows a saved prediction, the previous 48 hours and the main contributions or baseline lag. |
| F3 | In Forecast and History, show the selected target's actual and absolute error only after a forecast exists and the visitor chooses Reveal actual. Remember that choice in the current tab only. |
| F4 | Analytics filters trends, weekday by hour heatmap, season and weather summaries by date, season and weather. |
| F5 | Model Performance compares six experiments on validation and test separately, with coverage, split timeline, actual vs predicted, residuals and hourly errors. |
| F6 | Explainability shows global importance and a saved forecast's local explanation with the matching model version or an explicit unavailable state. |
| F7 | History lists shared persisted forecasts with filters and pagination. Browser reveal choices are private to that tab. |
| F8 | About explains attribution, replay timing, splits, missing hours, coverage, leakage controls, limitations and shared history. |

F3 controls the forecast interaction. Historical data is public. Analytics, aggregate KPIs,
evaluation plots and the prior observations of a later forecast can include realized
demand. They do not reveal a forecast in History or change the model. See
[application flow](docs/APPLICATION_FLOW.md) for reload and retry behavior.

## Constraints and scope

- Solo, part-time student. Budget 3-5 weeks at 3-4 hours per working day, revisited after Phase 1.
- CPU only. No Docker, containers or orchestration in development, CI or deployment.
- No accounts or personal profiles. Shared public demo history. Hosting limits can change.
- Exclude live ingestion, station-level or multi-hour forecasts, auth, payments, deep learning,
  scheduled retraining, MLflow, Redis and prediction intervals from v1.

## Acceptance criteria

[Testing](TESTING.md) maps each criterion to checks and required evidence.

| ID | Pass condition |
|---|---|
| A1 | With time, known calendar, fitted pipeline and past fixed, changing observations at or after `t` leaves features and prediction for `t` unchanged. Test row availability and eligibility separately. |
| A2 | Offline and API feature names, order, values, missingness and predictions agree for the same timestamp and version. |
| A3 | All six experiments have identical scored timestamps within each evaluation split, reported coverage and a validation decision recorded before final scoring. |
| A4 | All displayed data, metrics and explanations trace to the dataset, database or saved artifacts. No invented results. |
| A5 | All seven routes work at 360 and 1440 px with keyboard navigation, accessible chart summaries and relevant loading, empty and error states. |
| A6 | Tests, lint, type checks, migrations, browser smoke test and production build pass. |
| A7 | Warm local forecast creation has end-to-end p95 below 1,000 ms under the protocol in TESTING.md. |
| A8 | Verified PowerShell and POSIX instructions reproduce setup from a fresh checkout, including artifact verification and a forecast round trip. |
| A9 | Forecasts persist once per version and timestamp. Actuals are fetched explicitly, and reveal choices stay tab-local. |
