# Phase 3 — Execution & Automation

Read before running Phase 3.

- Call skill `qa-e2e-writer`.
- `Manual` cases → manual run script / exploratory charters. `Auto (browser)` cases → write and run Playwright. - Record **real** results in `03-execution-notes.md` (per case: Pass / Fail / Blocked / Not Run / Informational + evidence). Manual cases: you may run and record one only if you actually executed it and have evidence; otherwise it stays `Not Run`. Cases needing a real person or device (real terminal, phone, screen reader) stay `Not Run` until the user reports a result.
- Record the environment you actually used (OS, shell, encoding, versions): your shell can differ from the user's, so never assume it matches theirs.
- `Auto (API)` cases, one route: HTTP endpoints → `qa-api-tester` (when installed; otherwise the API tooling already in the repo); CLI/script → `qa-e2e-writer` CLI section (the slot means "automated non-UI run"); browser UI → `qa-e2e-writer` browser. Non-functional cases (performance, compatibility, security basics) → `qa-nonfunctional-writer` when the plan lists them; accessibility audits → `qa-accessibility-auditor`.
- No approval stop in Phase 3. When a defect is found, report it immediately and move to Phase 4.
