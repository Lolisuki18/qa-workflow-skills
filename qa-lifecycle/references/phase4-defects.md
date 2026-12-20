# Phase 4 — Defect Management

Read before running Phase 4.

- Call skill `qa-defect-writer` for each defect found in Phase 3 (or reported by the user).
- Record in `04-defects.md`. QA never closes a defect: after a passed re-test it stays `Re-test` until the user closes it. When a developer reports a fix → run Re-test & Regression Checklist mode and update the status.
- For each new build, `qa-regression-planner` chooses what to re-run (smoke / targeted / full) and writes `04b-regression-plan.md`. It presents the plan and proceeds on "ok"; for a single-file diff with only smoke/targeted layers it states the plan and continues. This is not an approval stop.
- You may return to Phase 3 to re-run affected cases; show the loop in the label (`[QA Phase 3/5: Execution — Re-test round 2]`). A re-test round appends a `Round N` section (and bumps the version) to the existing `02b`, `03`, `03c`, `04`, `04b` and `05` files instead of creating new ones. A new feature on an already QA'd module is also a `Round N`: append new cases (continue the TC numbering) to `01`, `02`, `03` etc.; before running a case-list generator under `tools/`, check whether the target matrix already has appended Rounds; if yes, do not run it (add new cases by hand or extend the generator) and say "generator not updated". Runners write to `results/round-N.json`, never over an earlier round.
