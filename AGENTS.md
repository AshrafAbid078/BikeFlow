# BikeFlow: agent rules

Historical one-hour-ahead bike demand forecasting replay (UCI Bike Sharing, 2011-2012).

## Read before working
`REQUIREMENTS.md`, `PROJECT_PLAN.md`, then the design doc for the current task.
Prompts for each phase are in `docs/PHASE_PROMPTS.md`. Use `TESTING.md` for evidence and
`docs/API_CONTRACT.md` for request, response and error shapes.

## Hard rules
- No Docker, Compose, containers or Kubernetes, including CI service containers.
- A forecast for hour `t` uses only observations before `t`, plus calendar facts about `t`.
- `casual`, `registered`, `instant` are never features.
- No random splits. The December 2012 test set is not used for any decision.
  Earlier completed December hours may supply history during frozen one-step replay.
- No invented metrics, mock production data or unverified "done" claims.
- Never commit secrets. `DATABASE_URL` is backend-only.

## Working style
- Do one phase at a time. Stop at the gate, report evidence, wait for approval.
- If code must differ from a doc, update the doc in the same change and say why.
- Preserve existing user work. Ask before destructive commands or cloud changes.
- All code, comments, docs and UI text are in English.

## Skills (`.agents/skills/`)
bikeflow-causal-features, bikeflow-model-eval, bikeflow-api, bikeflow-frontend, bikeflow-verify,
bikeflow-debugging

## Tools (`.codex/config.toml`)
- Context7: check docs for the installed library version before using an unfamiliar API.
- Playwright: inspect the running app in a real browser from Phase 5.
If a tool is unavailable, say so and use official docs or manual checks. Never claim it ran.
