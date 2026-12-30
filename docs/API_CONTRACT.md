# BikeFlow API contract

This is the v1 design. Examples use request inputs and response shapes, with no claimed
dataset results. [Architecture](ARCHITECTURE.md) defines persistence and startup.
[ML design](ML_DESIGN.md) defines scoring and explanations.

## Conventions

- HTTPS JSON in deployment. Paths below include their full prefix. Success is HTTP 200
  unless specified. Keys are required unless marked optional. `T?` means nullable,
  `T[]` an array and `int` an integer. Reject unknown or repeated parameters and
  unknown body fields. Use JSON numbers for numeric fields. Never emit NaN or Infinity.
- Forecast creation requires a UTF-8 `application/json` object with no repeated keys.
  Query strings and forecast request bodies have a 4 KiB limit. Malformed or oversized
  requests receive `INVALID_REQUEST`.
- `Date` is a valid YYYY-MM-DD. `Hour` is exactly YYYY-MM-DDTHH:00:00 with no offset.
  Preserve the dataset-local clock. `Instant` is an ISO 8601 UTC timestamp ending in Z.
  `issued_at` is the simulated local time at the start of the target hour, equal to
  `target_timestamp`. `created_at` is the real database creation time.
- `Version` matches `^bf-v1-[0-9a-f]{12}$`. `Model` is one of the six experiment IDs
  in ML_DESIGN.md. `Split` is validation or test. `Range` is
  `{start: Date, end: Date}`, inclusive. `units` is always `"rentals/hour"`.
- Paginated routes take optional `page` (integer >= 1, default 1) and `page_size`
  (1-100, default 25). Return `Page<T> = {items: T[], page: int, page_size: int, total: int}`.
  Total counts filtered rows before paging. An empty or past-end page has empty items.
- Dates must fall inside the advertised bounds. Require start <= end. Forecast dates
  span 2012-12-01 through 2012-12-31. Analytics spans at most the 731 dataset days.
  Return unrounded values. Undefined aggregates are null with a count of zero.
- The public demo has no accounts. Only POST creates records. Rate limit POST to 30
  attempts per client IP per rolling 60 seconds on the single demo instance. Include
  `Retry-After` in seconds on 429. Do not persist client IPs.

## Probes and dataset

| GET path | Response |
|---|---|
| `/health` | `{"status":"ok"}` when the process is alive, independent of data and DB |
| `/ready` | `{"status":"ready"}` when bundle, schema and DB checks pass, else a 503 error |
| `/api/v1/dataset/info` | `{source: string, source_url: string, license: string, historical_mode: true, period: Range, replay: Range, observed_hours: int, grid_hours: int, missing_hours: int, total_rentals: int, mean_hourly_rentals: number, peak_hour: int, units: string}` |

Dataset KPIs use observed hours only. Peak hour is the hour of day with highest mean
demand, earliest on ties. The Overview trend and hourly profile come from unfiltered
analytics. Model KPIs come from the test rows for the selected champion.

## Eligibility and forecasts

`GET /api/v1/forecast/eligible?date=2012-12-15&page=1&page_size=24` requires one
replay date. Return `Page<Hour>` for eligible hours in ascending order. A date with
none returns an empty page. Eligibility exposes no target counts.

`POST /api/v1/forecasts` accepts exactly this body shape.

```json
{"target_timestamp":"2012-12-15T08:00:00"}
```

Validate the timestamp and check eligibility before inference. Resolve the active
version on the server. Return `Forecast` with 201 on insert or 200 with the original
persisted forecast on a retry, including concurrent duplicates. A retry must preserve
ID, creation time, prediction and explanation. Never write a partial result.

```text
Summary     = {forecast_id: UUID, target_timestamp: Hour, issued_at: Hour,
               created_at: Instant, prediction: number, units: string,
               model_version: Version, historical_mode: true}
Observation = {timestamp: Hour, count: int?}
Contribution = {feature: string, value: number}
Explanation = {status: "available" | "unavailable", method: "shap" | "ridge" | "lag",
               base_value: number?, numerical_adjustment: number?, contributions: Contribution[]}
Forecast    = Summary plus {raw_prediction: number, clip_adjustment: number,
               explanation: Explanation, recent_history: Observation[]}
Actual      = {forecast_id: UUID, target_timestamp: Hour, actual: int,
               absolute_error: number, units: string}
```

History in a Forecast contains exactly the 48 grid hours immediately before the target
in ascending order, with null count for gaps. Contributions are signed, sorted by
descending magnitude then feature name. The signed numerical adjustment reconciles
XGBoost's float32 explanation and raw forecast, with a bound of 0.002 rentals/hour.
Ridge, Random Forest and lag explanations return zero for that adjustment.
Unavailable explanations return null base and numerical adjustment with empty
contributions. The raw prediction and nonnegative clipping adjustment remain
available. Summary and Forecast omit the target actual and error.

| GET path | Response and filters |
|---|---|
| `/api/v1/forecasts` | `Page<Summary>` sorted by created_at then forecast_id, both descending. Optional inclusive target dates `start`, `end` default to replay bounds. Optional `model_version` filters by exact version. |
| `/api/v1/forecasts/{id}` | `Forecast` for a saved UUID. Never recompute with a newer model. |
| `/api/v1/forecasts/{id}/actual` | `Actual` for an existing UUID. Absolute error uses the unrounded clipped prediction. No reveal flag is written. |

For example, `GET /api/v1/forecasts?start=2012-12-01&end=2012-12-07&page_size=10`
lists up to ten matching forecasts. Follow the returned UUID when fetching details
or actuals. For example, a first page with no matches has this complete response.

```json
{"items":[],"page":1,"page_size":10,"total":0}
```

## Analytics

`GET /api/v1/analytics` accepts optional `start` and `end` (default dataset bounds),
`season` and `weather` (single source category codes 1-4). Intersect all filters before
aggregation. For example, `GET /api/v1/analytics?start=2012-10-01&end=2012-10-31&weather=1`.
Use observed rows only. Return all days in range and all category bins in ascending key
order, including empty bins. Missing or filtered-out hours do not count as zero rentals.

```text
Aggregate = {observed_hours: int, total_rentals: int?, mean_hourly_rentals: number?}
Analytics = {period: Range, season: int?, weather: int?, observed_hours: int,
             daily: (Aggregate plus {date: Date})[],
             hourly: (Aggregate plus {hour: int})[],
             heatmap: (Aggregate plus {weekday: int, hour: int})[],
             by_season: (Aggregate plus {season: int})[],
             by_weather: (Aggregate plus {weather: int})[]}
```

Hours run 0-23 and weekdays Monday 0 through Sunday 6. Use the source codebook for
season and weather labels. Heatmap order is weekday then hour.

## Models and diagnostics

`GET /api/v1/models` returns the active comparison plus a list of persisted versions for
History. Each split has one common coverage summary and six benchmark rows in experiment
order. The champion field always reflects the saved validation choice.

```text
Coverage  = {split: Split, grid_hours: int, observed_hours: int, eligible_hours: int,
             excluded_target: int, excluded_lag: int, coverage: number}
Benchmark = {split: Split, model: Model, mae: number, rmse: number, r2: number?,
             wape: number?, improvement_vs_weekly: number?, peak_mae: number?,
             undefined_reasons: object<string,string>}
Models    = {active_version: Version, versions: Version[], champion: Model,
             train: Range, validation: Range, test: Range, peak_cutoff: number,
             coverage: Coverage[], benchmarks: Benchmark[]}
```

`GET /api/v1/models/{version}/evaluation` takes optional `split` (default test) and
`model` (default the version's champion). Return all points for that split and experiment,
ordered by target time. Derive the residual histogram from these points. Segments are
ordered by group then bin. Include the version's global explanation only for its
champion. A known retired version without archived diagnostics returns 404. Its saved
forecasts and local explanations remain accessible.

```text
Point      = {target_timestamp: Hour, actual: int, prediction: number, residual: number}
Segment    = {group: "hour" | "day_type" | "weather" | "demand_band",
              bin: string, count: int, mae: number?}
Importance = {feature: string, mean_abs_contribution: number}
Global     = {model: Model, reference: Range, method: "shap" | "ridge" | "lag",
              importance: Importance[]}
Evaluation = {version: Version, split: Split, model: Model, points: Point[],
              segments: Segment[], global_importance: Global?}
```

Use decimal hour strings for hour bins, `weekday` and `weekend` for day type, source
code strings for weather, and `below_p25`, `p25_p50`, `p50_p75`, `p75_p90`, `p90_plus`
for demand. Sort hours and weather numerically and demand from low to high. Include
empty bins with zero count and null MAE.

Global importance describes the final refit, regardless of the selected diagnostic
split. Label it separately from validation performance. Use fractions for coverage,
WAPE and improvement. Undefined reasons map each null metric name to a short explanation.

## Errors

Return a single JSON envelope, including validation failures. Example for an offset
or a non-hour timestamp, HTTP 422.

```json
{"error":{"code":"INVALID_TIMESTAMP","message":"Choose a dataset-local hour without a timezone offset."}}
```

| HTTP | Code | Condition |
|---|---|---|
| 422 | INVALID_TIMESTAMP | Malformed target, offset, minutes or seconds outside the hour boundary |
| 422 | INVALID_REQUEST | Invalid JSON, field, date format, ID, filter, page or reversed range |
| 422 | OUT_OF_RANGE | Otherwise valid date or time outside the route's bounds |
| 422 | TARGET_UNAVAILABLE | No observed target row or count for an in-range hour |
| 422 | INSUFFICIENT_HISTORY | Required lag missing for a recorded target |
| 404 | NOT_FOUND | Unknown forecast UUID or unavailable version diagnostics |
| 429 | RATE_LIMITED | POST limit exceeded |
| 503 | MODEL_UNAVAILABLE | Missing, incompatible or corrupt required data, model or reports |
| 503 | DATABASE_UNAVAILABLE | Required database or schema unavailable |
| 500 | INTERNAL_ERROR | Unexpected failure, with a generic message |

Check availability before required lags. Return no secrets, stack traces, SQL or
filesystem paths. Explanation failure alone returns a successful forecast with
`status="unavailable"`. Clients branch on codes, never message text.
