# BikeFlow application flow

Overview → Forecast → choose eligible hour → Run forecast → inspect reasons →
Reveal actual → History → Explainability or Model Performance.

## Forecast lifecycle

```mermaid
sequenceDiagram
  participant U as Visitor
  participant W as Browser tab
  participant A as API
  participant M as Frozen pipeline
  participant D as PostgreSQL
  U->>W: Choose December date
  W->>A: GET /api/v1/forecast/eligible?date=...
  A-->>W: Eligible hours only
  U->>W: Select hour and run
  W->>A: POST /api/v1/forecasts
  A->>A: Validate time, observed target presence and required lags
  A->>D: Look up active version and target
  alt Missing
    A->>M: Past observations and known calendar
    M-->>A: Prediction and explanation status
    A->>D: Insert or read concurrent winner
  end
  A-->>W: Saved result without target actual
  U->>W: Reveal actual
  W->>A: GET /api/v1/forecasts/{id}/actual
  A-->>W: Actual and absolute error
  W->>W: Remember revealed ID in this tab
```

## Interaction rules

- Fetch eligibility on date change. Clear stale selections, prediction and error.
  Ignore late responses for previous selections. Never select an unavailable hour.
- Disable Run while pending. Retries for the same version and hour return the same
  forecast ID. A model version change creates a distinct result. The saved ID in
  `/forecast?forecast_id={id}` lets the page reopen the persisted forecast on reload.
- In Forecast and History, reveal is an explicit visitor action on a saved ID. Keep a
  set of successfully revealed IDs in tab memory across client-side navigation.
  Do not persist it in the DB, URL, cookies or browser storage. Reloading or opening
  another tab starts hidden. Do not prefetch actuals. A failed reveal stays hidden.
- History is shared. Show a revealed value only for an ID in the current tab's set.
  The saved forecast links to `/explainability?forecast_id={id}`. Resolve its own
  version for global explanations. Show a local explanation even if global data is absent.
- Historical analytics, evaluation plots and earlier observations may include actual
  counts. Reveal is a presentation choice, not access control over public data.
  See the [API contract](API_CONTRACT.md) for the exact payloads.

## Recovery

| Situation | Visitor experience |
|---|---|
| Outside replay window or invalid timestamp | Block invalid input. On 422, explain the expected range or hour and preserve the date when valid. |
| Missing target or lag | Explain the applicable gap, refresh eligibility and suggest the next available hour. Offer another date when empty. |
| No saved history or filter matches | Link to Forecast or clear filters respectively. |
| Explanation unavailable | Keep prediction, history and Reveal usable. State that reasons are unavailable. |
| Retired diagnostics or unknown forecast | Keep any available saved detail. Offer a return to History. |
| Rate limit | Respect Retry-After and indicate when retry becomes available. |
| Network, model or database failure | Preserve inputs, show a retry action and distinguish unavailable service from an empty result. |
| Actual lookup fails | Preserve forecast, allow retry and do not add the ID to revealed results. |
