---
name: bikeflow-debugging
description: Use when a test, build, migration or request fails, or results look wrong, before changing any code.
---

1. Reproduce it and record the exact command and error.
2. Gather evidence: logs, inputs, recent changes. Trace to where the bad value first appears.
3. State one hypothesis and test it with the smallest possible check.
4. Fix the root cause. Do not delete or weaken a test to make it pass.
5. Add a regression test for logic bugs, then rerun the affected checks.
6. After three failed fixes, stop and report what is known.
7. Unusually good model metrics are a bug until leakage is ruled out.
