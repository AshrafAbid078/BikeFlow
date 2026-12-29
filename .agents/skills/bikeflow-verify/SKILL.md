---
name: bikeflow-verify
description: Use before closing a BikeFlow phase, and for integration testing, CI, deployment and handoff.
---

1. Check every relevant criterion in REQUIREMENTS.md against TESTING.md and the phase gate
   in PROJECT_PLAN.md. Distinguish planned checks from observed results.
2. Run the commands; record pass, fail or not run with the reason. Do not weaken tests.
3. Search for secrets, mock data, Docker files and leftover placeholders.
4. Confirm docs match the code.
5. For deployment, verify /health, /ready, a forecast round trip, history and CORS.
6. Ask before creating cloud resources or anything paid. Claim only verified URLs.
