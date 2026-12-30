# BikeFlow UI design

Build a data-focused workspace. Put the current question and its answer above
secondary diagnostics. Use real data only. Omit promotional copy and stock imagery.

## Visual system

| Element | Specification |
|---|---|
| Canvas and panels | Background #F7F8FA, panel #FFFFFF, decorative border #D8E0E8, 12 px corner radius, no heavy shadows |
| Type | System sans-serif, tabular numerals for metrics. Page title 28/36 px semibold, section 20/28 semibold, body 16/24, labels 14/20 medium, KPI 32/40 semibold |
| Text and actions | Main #0F172A, secondary #475569, primary #0F766E with white text, hover #115E59, warning #92400E, error #B91C1C |
| Chart series | Observed #334155 solid line with circles, forecast #0F766E dashed line with diamonds, comparison #4338CA dotted line, errors #B45309 with signed labels |
| Spacing | 8 px base, 4 px for tight label pairs. Desktop page padding 32 px, gap 24 px, panel padding 24 px. Mobile uses 16 px for all three. |
| Controls | At least 44 px high, 8 px radius, visible label, 1 px #64748B control border. Focus ring 3 px #1D4ED8 with 2 px white offset. |
| Charts and tables | Minimum plot height 280 px desktop and 220 px mobile. Table rows at least 48 px. Left-align names, right-align numbers and include units in headers. |

Use 12 columns at 1024 px and wider, six at 768-1023 px and one below 768 px.
Center content in a maximum 1280 px area. At 360 px use a 24/32 px title and
28/36 px KPI. Allow long labels to wrap. Avoid page-wide horizontal scrolling.

## Shell and navigation

Use a 232 px left sidebar from 1024 px. Place BikeFlow at the top and the seven
routes in the order below. Mark the current page with a tinted background, left
indicator and accessible current-page state. Every page has one main heading and a
visible “Historical replay, 2011-2012” badge. Keep the dataset clock local.

Below 1024 px use a 56 px top bar and a labeled menu button. The drawer is at most
320 px wide and leaves a visible backdrop. Move focus inside on open, contain focus,
close on navigation, Escape or backdrop click, and return focus to the trigger when
dismissed. Provide a skip link and move focus to the new heading on route changes.

## Page wireframes

Each row below describes the desktop layout from top to bottom. Numbers in parentheses
are column spans. On tablet, pair small cards and stack larger panels. On mobile,
follow reading order unless noted.

| Route | Desktop rows | Narrow layout |
|---|---|---|
| Overview `/` | Period and source. Total rentals, mean per observed hour, peak hour, test MAE with champion (3 each). Daily totals (8) and hourly means (4). | KPI cards in one column. Place the champion next to its test MAE label. Stack plots. |
| Forecast `/forecast` | Date, eligible hour and Run forecast (4) next to result, version and Reveal actual (8). Prior 48 hours (8) and reasons (4). | Inputs and full-width Run first, then prediction and Reveal, reasons and history chart. |
| Analytics `/analytics` | Date range, season, weather and Reset. Daily totals (12). Weekday by hour heatmap (12). Season and weather means (6 each). | Stack filters, show active range and observed count. Scroll heatmap within its panel with row labels fixed. |
| Model Performance `/models` | Split timeline. Validation/Test control, coverage and six-row benchmark (12). Actual vs predicted (8) and residual histogram (4). Hourly MAE (12). | Keep experiment names visible while scrolling the table. Stack diagnostic charts. |
| Explainability `/explainability` | Saved forecast selector and version. Global importance (6) and signed local contributions (6). Base-to-result calculation and limitations (12). | Show selected local result first, then global reference and limitations. |
| History `/history` | Target range, version and Reset. Target hour, prediction, version, actual if revealed, error and actions (12). Pagination below. | Show each row as a labeled list item with Reveal and Explain actions. |
| About `/about` | Source and attribution (6), historical replay and reporting delay (6). Split timeline, evaluation, gaps and limitations (12). | Stack sections and use a vertical timeline. Keep DOI and project links readable. |

### Overview and analytics

Keep observed dataset statistics visibly separate from model performance. Label peak
hour as the hour of day with the highest mean. Show coverage and missing counts in
context. Display empty bins as gaps, with a distinct “No observations” pattern in the
heatmap. Use light-to-dark teal bins with a labeled legend and a text or table equivalent.
Indicate normalized weather values explicitly. Reset restores the entire source period.
Filters update all analytics panels together. Do not display stale results as current.
Analytics and History apply draft filters together when the visitor submits the form.

### Forecast and History

Use the [application flow](APPLICATION_FLOW.md) for request ordering, retries and
tab-local reveal. Show units next to the result, indicate the simulated issue hour and
label the real save time separately as UTC. Never timezone-convert dataset-local hours.
Plot the forecast as a separate marker after history. Do not connect across missing
observations. After Reveal, show actual and absolute error together and add an actual
marker. The primary forecast stays visible. Display counts as integers and predictions
and errors to two decimals. Compute errors before rounding.

Show up to five largest absolute contributions with signs and group the remainder
as Other. For a baseline, name the lag and show the earlier observed value. Link to
the saved explanation. History starts newest first, with 25 rows per page. Changing
filters resets to page one. A saved result must survive a page reload with actual hidden.

### Model Performance and Explainability

Default to Validation with the validation champion selected. Keep that badge fixed
when switching to Test. Show eligible hours over grid hours and label metric units.
Use percentages for fractional metrics and an em dash with an explanation for undefined
metrics. Selecting a model updates diagnostics for the same split. Plot actual and
predicted counts against time. Label residuals “Actual minus forecast” with zero marked.

Explainability uses the selected forecast's version. With no saved forecast, show
active global importance and a link to Forecast. State the global reference period and
that it describes the refitted champion. Use a zero-centered signed bar chart locally.
Show base, contributions, any numerical rounding adjustment, raw prediction, any
clipping adjustment and final forecast.
The contribution charts show up to eight features and their data tables include all
saved contributions. Saved forecasts outside the newest 25 are reachable from History.
Disclose display rounding and that attribution does not imply causation. Never show
another version's importance as a fallback.

## Feedback and accessibility

- Keep controls and chart space stable while loading. Use skeletons, a polite status
  announcement and clear retry or empty-state actions. Prevent duplicate submissions.
- Use 150 ms opacity transitions for state changes and a 180 ms drawer transition.
  Respect reduced motion. Avoid animated counters, chart redraws and fake progress.
- Show the same tooltip details on focus, hover and tap. Include date or bin, series,
  value, units and observed sample count where relevant. Escape dismisses overlays.
  Provide keyboard-accessible summaries or data tables for dense graphics.
- Check AA contrast, visible focus, keyboard order, labeled controls, form errors
  linked to inputs and redundant signals beyond color. Test every route at 360 and
  1440 CSS px, plus navigation around the breakpoints. Record evidence in Phase 5.
