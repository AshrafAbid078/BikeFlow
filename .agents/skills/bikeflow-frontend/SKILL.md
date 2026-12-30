---
name: bikeflow-frontend
description: Use when building or changing BikeFlow's Next.js pages, components, charts or API client.
---

1. Read docs/DESIGN.md, docs/APPLICATION_FLOW.md and docs/API_CONTRACT.md.
2. App Router, TypeScript strict, Tailwind, Recharts, one typed API client.
3. Build shared shell, card, chart container and state components first.
4. No mock or hardcoded data in production code.
5. Every data view has loading, empty and error states.
6. Show dataset-local time as given; do not let the browser convert timezones.
7. Label units, normalized values and the data period on charts.
8. Run lint, type check and build; then check 360 px and 1440 px and keyboard use.
