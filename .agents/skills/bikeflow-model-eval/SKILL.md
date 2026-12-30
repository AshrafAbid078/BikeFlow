---
name: bikeflow-model-eval
description: Use when training, tuning, comparing, evaluating or explaining BikeFlow forecasting models.
---

1. Follow the splits, folds and eligibility rules in docs/ML_DESIGN.md exactly.
2. Fit imputers, encoders and scalers inside each training partition only.
3. Compare baselines and models on identical timestamps; report coverage.
4. Use the exact search budgets and validation tie-breaks in docs/ML_DESIGN.md. Save
   selection.json and its checksum before final scoring.
5. Verify the freeze, refit learned pipelines and score all six once on the same test
   hours. Earlier actuals become history only. Never reselect or update fitted state.
6. Apply clip-at-zero consistently. Save metrics.json, predictions.csv, plots and manifest.
7. Check grouped contributions plus base equal raw output for every explanation method.
   Keep the clipping adjustment separate.
8. Report numbers only from saved files. If something looks too good, look for leakage first.
