---
name: bikeflow-causal-features
description: Use when loading BikeFlow data or creating or changing lag, rolling, weather or calendar features.
---

1. Read docs/ML_DESIGN.md.
2. Validate, sort and reindex to a full hourly grid before any shift. Never fill targets.
3. Demand features: `shift(k)`; rolling: `shift(1).rolling(w, min_periods=ceil(0.75*w))`.
4. Weather: previous hour only. No bfill, centered windows or future interpolation.
5. Keep one builder in `ml/features.py` with an ordered feature list.
6. Write tests that prove:
   - changing observations at or after t with calendar and fitted pipeline fixed leaves
     features and prediction unchanged. Test target presence and eligibility separately.
   - lags match exact timestamps across gaps;
   - casual, registered, instant and target-hour weather are absent;
   - single-row serving output equals the batch row, including missingness and order.
7. Run the tests and show the output.
