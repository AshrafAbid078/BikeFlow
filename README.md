# BikeFlow

### Explainable hourly bike-sharing demand forecasting

BikeFlow is an interactive application for exploring system-wide bicycle rental
demand, reviewing machine-learning forecasts and understanding the factors behind
each prediction. It replays historical Capital Bikeshare observations from
Washington, D.C., using the UCI Bike Sharing dataset.

[Live application](https://bike-flow-one.vercel.app/) ·
[API reference](https://bikeflow-api-jwjm.onrender.com/docs) ·
[Verification workflow](https://github.com/AshrafAbid078/BikeFlow/actions/workflows/verify.yml)

![BikeFlow overview showing historical demand statistics and charts](assets/overview.png)

## Purpose

Understanding when rental demand rises and falls can support bike-sharing
operations and resource planning. BikeFlow demonstrates how time-series
forecasting, model evaluation and explanations can support that analysis.

The application estimates total rentals for the next simulated hour. Its
historical replay lets visitors compare a forecast with the recorded outcome
after inspecting the prediction and its explanation. Results describe the
2011–2012 dataset and the December 2012 replay period.

## Application

| Page | Function |
|---|---|
| Overview | Dataset coverage, rental statistics, demand trends and the selected model's test MAE |
| Forecast | Eligible December hours, saved predictions, previous 48 hours and local explanations |
| Analytics | Date, season and recorded-weather filters, daily trends and weekday–hour demand patterns |
| Model Performance | Six-model comparison, split coverage, residuals and hourly errors |
| Explainability | Global feature importance and contributions for a saved forecast |
| History | Shared forecast records with date and model-version filters |
| About | Data attribution, forecasting assumptions and limitations |

Choose an eligible date and hour on Forecast, select **Run forecast**, then review
the saved prediction and its drivers. **Reveal actual** retrieves the recorded
rental count and absolute error. Reveal choices persist during navigation within
the current tab and reset on reload or in a new tab.

<img src="assets/forecast-mobile.png" alt="A saved BikeFlow forecast on a mobile screen with its actual value hidden" width="360">

## Forecasting methodology

At the start of a dataset-local hour, the model uses known calendar information
and observations from completed hours. Demand inputs include hourly, daily and
weekly lags and rolling statistics. Weather inputs come from the previous hour.
Completed observations are assumed to be available immediately.

Training uses observations through September 2012. Expanding chronological folds
support hyperparameter selection within that period. October–November 2012
validation results determine the champion. December 2012 provides the frozen
final comparison and the application's replay window.

The selected XGBoost model remains fixed throughout replay. Earlier completed
December observations provide history for subsequent predictions. Predictions
are clipped at zero, while SHAP contributions describe the raw model output.
The explanation also records numerical reconciliation and clipping adjustments.
Feature contributions describe the fitted model's behavior and do not establish
causation.

## Evaluation

All six experiments share the same eligible timestamps within each comparison
split. A scored hour requires a recorded target and demand observations exactly
one hour, one day and one week earlier.

| Split | Eligible hours | Calendar hours | XGBoost MAE |
|---|---:|---:|---:|
| Validation, October–November 2012 | 1,361 | 1,464 | 29.05 |
| Test, December 2012 | 737 | 744 | 20.43 |

December test results follow. MAE and RMSE are measured in rentals per hour.
The champion was selected using validation performance.

| Experiment | MAE | RMSE | WAPE |
|---|---:|---:|---:|
| Previous hour | 58.93 | 97.94 | 35.11% |
| Previous day | 60.54 | 102.64 | 36.07% |
| Previous week | 65.71 | 111.85 | 39.15% |
| Ridge regression | 36.57 | 54.63 | 21.79% |
| Random Forest | 21.71 | 33.77 | 12.93% |
| **XGBoost** | **20.43** | **31.20** | **12.17%** |

The repository includes the [evaluation metrics](artifacts/reports/metrics.json),
[saved predictions](artifacts/reports/predictions.csv) and
[model manifest](artifacts/model/manifest.json). These records identify the
model version, dataset checksum, feature specification and artifact hashes.

## System

The Next.js frontend on Vercel communicates with a FastAPI service on Render.
The API loads the verified model and historical dataset, performs inference and
stores forecast snapshots in Neon PostgreSQL. A unique model-version and target-hour
key makes repeated requests return the same saved forecast.

| Component | Technology |
|---|---|
| Interface | Next.js, React, TypeScript, Tailwind CSS, Recharts |
| API and persistence | FastAPI, SQLAlchemy, Alembic, PostgreSQL |
| Forecasting and analysis | XGBoost, scikit-learn, pandas, NumPy, SHAP |
| Automated verification | pytest, Playwright, Ruff, mypy, GitHub Actions |
| Hosting | Vercel, Render, Neon |

## Reliability

Automated checks cover causal features, offline/API parity, report consistency,
database migrations, concurrent requests, persistence and failure recovery.
Browser checks cover forecast creation, explicit actual retrieval, tab-local
reveal behavior and responsive navigation.

The last verified release passed 142 Python/API tests and three automated browser
tests, alongside lint, type checking and a production build. The deployed
application also passed the forecast-and-reveal journey and seven-route checks
at 360 and 1440 CSS pixels.

## Repository

| Directory | Contents |
|---|---|
| `backend/` | API, database models, migrations and integration tests |
| `frontend/` | Application pages, components and typed API client |
| `ml/` | Data validation, causal features, model selection, evaluation and explanations |
| `scripts/` | Data preparation, model verification and integration commands |
| `tests/` | Data, forecasting and artifact checks |
| `notebooks/` | Dataset analysis and forecasting examples |
| `artifacts/model/` | Frozen champion and provenance manifest |
| `artifacts/reports/` | Evaluation records, predictions and diagnostic plots |
| `assets/` | Application screenshots |

## Data and attribution

The UCI Bike Sharing dataset contains 17,379 observed hourly records across
17,544 calendar hours from January 2011 through December 2012. The data audit
identifies 165 missing hours. Missing observations retain their gap status.

Hadi Fanaee-T (2013), *Bike Sharing*, UCI Machine Learning Repository.
[Dataset DOI](https://doi.org/10.24432/C5W894) ·
[CC BY 4.0 data license](https://creativecommons.org/licenses/by/4.0/)

## Limitations

Forecasts concern historical system-wide demand. Current conditions, individual
stations and multi-hour horizons are outside the model's evaluated scope.
Reported accuracy is conditional on eligible hours in one December test period.
The immediate-reporting assumption may differ from operational data availability.

Forecast history is shared publicly. Actual counts are historical public data.
Free hosting may introduce a delay while the API resumes after inactivity.

## Author

[AshrafAbid078](https://github.com/AshrafAbid078)
