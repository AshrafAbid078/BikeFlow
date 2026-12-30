# BikeFlow phase prompts

Run one phase at a time. Review the evidence before authorizing the next phase.

Include this instruction with every prompt.

> Follow AGENTS.md. Read REQUIREMENTS.md, PROJECT_PLAN.md and the relevant designs.
> Use TESTING.md and $bikeflow-verify for the phase gate and $bikeflow-debugging for
> failures. Record commands, evidence, checks not run and reasons in PROJECT_PLAN.md.
> Report changed files and unresolved issues. Stop and wait for approval.

## Phase 0 — review

Inspect the workspace, tools, documents and skills. Reconcile contradictions and
record design decisions, risks and open questions. Do not write application code.

## Phase 1 — data

Use $bikeflow-causal-features and docs/ML_DESIGN.md. Create a pinned Python environment,
download script with local override, integrity checks, hourly grid, schema and gap
tests and `notebooks/01_data_audit_eda.ipynb`. Save the audit report. Restrict
modeling EDA to Train. Record setup commands, source provenance and a revised estimate.

## Phase 2 — features and model selection

Use $bikeflow-causal-features and $bikeflow-model-eval. Implement the shared builder,
causality and gap tests first. Follow the exact search budget, expanding folds and
selection order in docs/ML_DESIGN.md. Save trials, validation predictions, coverage and
the six-row comparison. Freeze selection.json and log its checksum before Phase 3.
Do not use December outcomes for any decision.

## Phase 3 — final comparison

Use $bikeflow-model-eval. Verify the approved selection checksum, refit all learned
pipelines on Train plus Validation and evaluate all six once on the common December
index. Preserve validation results. Package only the selected champion for serving.
Save metrics, predictions, explanations, plots and the verified manifest. Report
the comparison and limitations without changing the selection.

## Phase 4 — backend

Use $bikeflow-api. Implement docs/ARCHITECTURE.md, docs/API_CONTRACT.md and docs/APPLICATION_FLOW.md
with FastAPI, SQLAlchemy and Alembic. Follow TESTING.md database isolation rules.
Check schemas, artifact recovery, persistence, concurrent duplicates, reveal,
all error codes and offline/API parity. Update setup instructions.

## Phase 5 — frontend

Use $bikeflow-frontend. Implement all seven docs/DESIGN.md routes with the typed API
contract and tab-local behavior in docs/APPLICATION_FLOW.md. Verify keyboard use and states.
Use Playwright MCP at 360 and 1440 px and save named screenshots. Run lint, types
and production build. Document any missing tools and fallback evidence.

## Phase 6 — integration and CI

Use $bikeflow-verify. Implement the browser smoke journey and native PostgreSQL
CI workflow from TESTING.md. No containers. Measure local latency for new and
reused forecasts. Run the acceptance matrix and clean setup checks. Report each
result with evidence. Do not mark remote CI green without a verified run.

## Phase 7 — deployment and handoff

Use $bikeflow-verify. Check current Render, Vercel and Neon docs and ask before
cloud changes. Verify migrations, health, readiness, CORS and the deployed forecast
journey. Finish README.md with reproducible instructions, measured results, actual
screenshots, verified links and any limitations. Record blockers in PROJECT_PLAN.md.
