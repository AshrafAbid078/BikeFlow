# BikeFlow testing and verification

This is the verification plan. Record executed commands, environment, pass/fail counts,
evidence paths and any checks not run in [the project log](PROJECT_PLAN.md). A planned
test is never evidence of a pass. Keep development fixtures isolated from demo data.

## Acceptance matrix

| ID | First check | Required evidence by handoff |
|---|---|---|
| A1 | Phase 2 | Perturbation, missing-hour and eligibility tests, including prediction invariance |
| A2 | Phase 4 | Saved reference vectors compared with actual API inference inputs and outputs |
| A3 | Phases 2-3 | Scoring indexes, exclusions, frozen selection checksum and split-specific six-model comparison |
| A4 | Phases 3-5 | Trace representative page values to persisted data and artifacts, verify units, rounding and split labels |
| A5 | Phase 5 | Every route at both widths, keyboard notes, state checks and screenshots |
| A6 | Phases 4-6 | Migration, integration, test, lint, typing, production build, smoke and CI logs |
| A7 | Phase 6 | Local latency report for new forecasts and repeated requests separately |
| A8 | Phases 6-7 | Clean PowerShell and POSIX setup logs, checksum verification and forecast round trip |
| A9 | Phases 4-6 | Duplicate and concurrent request tests, reveal isolation, reload, retry and history checks |

## Unit and ML checks

1. **Data, Phase 1.** Verify file hash, schema, field ranges, date bounds, uniqueness,
   count identity and gap report. Test unsorted input, duplicate rejection and a missing
   hour. Check that reindexing keeps missing counts distinct from observed zero.
2. **Causality, Phase 2.** Choose several Train timestamps, including boundaries and
   gaps. Hold time, known calendar, fitted pipeline and earlier observations fixed.
   Change observed counts and weather at and after each target. Compare features and
   predictions before and after, bypassing the eligibility gate in this test. Confirm
   the full batch row also matches a past-only input plus the known target calendar.
   Assert excluded columns and target weather are absent. As a positive control,
   changing a valid count at t-1 must change lag 1.
3. **Eligibility and clock.** Separately remove the target or each required lag and
   assert the right exclusion. Remove an optional lag and verify eligibility remains.
   Test exact lag lookups across gaps, unfilled history and rolling windows immediately
   below and at each minimum. Replay consecutive hours across a split boundary. Verify
   the second forecast sees the first realized count and no estimator is updated.
   Simulate these cases inside Train before the freeze.
4. **Selection.** Assert ordered, disjoint fit and score ranges for each fold, fit-only
   preprocessing statistics, trial counts and seeds, identical timestamp sequences for
   all candidates, coverage arithmetic and deterministic ties. Test the baseline-wins
   path. Fail if tuning or selection reads December outcomes. Save the decision and
   hash in Phase 2. Phase 3 verifies the hash before scoring all six once. Reject
   duplicate or missing model/timestamp pairs and recompute reported metrics
   from the saved CSV. CI checks the frozen outputs without refitting or generating new
   test predictions for the benchmark.
5. **Outputs.** Use small hand-calculated fixtures for residual sign, MAE, RMSE, R²,
   WAPE, weekly improvement, null denominators, peak threshold equality and clipping.
   Reconcile grouped contributions, base and raw output for all explanation methods.
   For XGBoost include the separately recorded numerical adjustment, verify the
   base and feature values are preserved, and reject discrepancies above 0.002
   rentals/hour. Keep the same finite-float reconciliation tolerance.
   Verify a negative raw result displays a separate correction and zero forecast.
   A failed explanation must leave a usable forecast. Test a baseline with one lag.
6. **Parity, Phase 4.** Capture the actual pre-transform feature vector through a test
   hook in the inference service during a new POST. Do not add a public debug endpoint.
   Compare with the offline batch row for the same version at first, middle and last
   eligible hours and near gaps where available. Compare raw and clipped results with
   saved predictions. Check ordered names, types, timestamps, categories and missingness
   exactly. For finite floats and explanation sums use absolute tolerance 1e-5 plus
   relative tolerance 1e-6 times the absolute reference value.

## API and database integration

Use a dedicated native PostgreSQL test database. In the test process require
`TEST_DATABASE_URL` with a loopback host and a database named `bikeflow_test` or
`bikeflow_test_<job_id>` with an alphanumeric job ID. Use a role restricted to that
database. Reject missing, nonlocal, malformed or ambiguous settings and any destination
matching a configured application database, including an equivalent host alias.
Never fall back to `DATABASE_URL`. Validate this guard before migrations or writes.
Use isolated transactions or a fresh per-job database for concurrent commits.
Never reset a developer database or use a cloud database for tests.

Run the Phase 4 suite with the [native test runner](docs/SETUP.md#guarded-integration-tests).
The runner uses temporary credentials and stops its cluster on exit. It runs the ML
tests and backend integration tests together. It also verifies a forecast round trip
over actual loopback HTTP and exercises database process recovery.

- Apply all migrations to an empty test database, check current revision and repeat
  upgrade without schema changes. Verify required indexes and the unique constraint.
- Exercise every route in [API contract](docs/API_CONTRACT.md), each error code, filter
  combination, empty and final pages, sort ties, maximum bounds and invalid inputs.
  Check that unexpected failures return safe envelopes and roll back writes.
- Send two simultaneous creates for one unseen version and hour. Require one 201,
  one 200, identical IDs and a single saved row. Check retry after a lost response,
  cross-version separation, persisted explanation and a restart read.
- Assert POST, detail and list omit target actual and error. Check the actual endpoint
  requires a saved ID, computes from the unrounded prediction and performs no write.
- Corrupt or remove one file at a time in a disposable bundle copy. Test invalid schema,
  feature order, dependency versions, checksums, DB outage and stale migrations. Check
  liveness remains available, readiness fails and recovery restores the correct version.
  Test allowlisted and disallowed origins, rate limit and Retry-After.

## Browser and accessibility

In Phase 5 use Playwright MCP on all seven routes in [Design](docs/DESIGN.md) at 360 and
1440 CSS px. Save named screenshots by route and width. Check keyboard-only navigation,
focus restoration, chart text equivalents, contrast, reduced motion and page overflow.
Exercise loading, empty, failed and retry states using isolated test conditions.
Trace KPI values, a chart bin, the champion and a forecast to their recorded sources.

In Phase 6 automate a smoke journey against the real local API, native test DB, trusted
bundle and production frontend build. Pick a returned eligible hour, run, inspect history,
reveal, navigate to History and Explainability, reload, then check a fresh tab starts
hidden. Ensure no actual request precedes Reveal. Test stale date responses and a failed
reveal followed by retry. Keep test-only fixtures out of production builds.
The smoke suite also checks heading focus, keyboard navigation, visible errors
and page width on all seven routes at 360 and 1440 CSS px. Use the isolated
test build on ports 3010 and 8010. Browser requests to other origins are blocked.

## Warm local latency protocol

1. Record machine, OS, CPU, dependency versions, artifact version, server settings
   and timestamp. Run one backend worker without reload and a local native test DB
   on the same machine. Use loopback HTTP, one client, one in-flight request and
   connection reuse. Leave logging, persistence, explanation and rate limits enabled.
2. Start with an empty dedicated latency database under the test guard. Wait for
   readiness. Select the first 110 distinct eligible hours in chronological order.
   Warm up with 10 successful POSTs and exclude those from measurements. If there
   are insufficient distinct hours, report blocked, never substitute cache hits.
3. Measure 100 new POSTs (201) then repeat the same 100 (200). Space **all** starts
   at least 2.1 seconds apart to respect the limiter. Use a monotonic clock from
   request send through full response body read, excluding intentional pacing.
4. Report per-request duration, status and explanation status, failure count, median,
   nearest-rank p95 (95th sorted duration of 100) and maximum separately for each
   group. Any failed call, unexpected status or missing expected explanation invalidates
   the run. A7 requires a valid run and **new forecast p95 < 1,000 ms**. Report cold
   start separately if measured. Hosted and CI timings cannot replace local evidence.

## CI and reproducibility

Use GitHub Actions on a native Linux runner, with no containers or service containers.
In Phase 6 pin the runner image and Python, Node and PostgreSQL major versions, install
from locks and record exact versions. Install PostgreSQL from native packages, initialize
a temporary cluster under the runner workspace as an unprivileged user and listen only
on loopback. Generate job-local credentials, mask them, create a restricted role and
empty test database, then supply only the guarded test URL to test services. Check
readiness before migrations. Stop the cluster at job end, including after failure.
Use no deployment credentials or external database.

The workflow is `.github/workflows/verify.yml`. Run the local commands in the
[Phase 6 guide](docs/SETUP.md#phase-6-integration) to reproduce browser smoke and
latency. `scripts/integration.py` owns the temporary native cluster and service
processes. `frontend/smoke/replay.spec.ts` uses the real API for its assertions.
Backend typing runs with mypy 2.5.0 and explicit package bases. The frozen ML
dependencies retain their original lock and hash inventory.

Run backend and ML unit tests, artifact checks, database integration, lint, typing,
frontend checks, production build and the browser smoke journey. Upload sanitized
reports and failure screenshots. A missing prerequisite fails the relevant job.
Reproduce setup from clean directories on Windows PowerShell and POSIX with the README
commands. Record failures and blockers explicitly. Deployment verification in Phase 7
covers approved URLs, liveness, readiness, CORS and one forecast, reveal and history
round trip. Never run destructive tests against a deployed service.
