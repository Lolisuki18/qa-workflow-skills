# Phase 5 — Summary Report

Read before running Phase 5.

- Call skill `qa-summary-reporter`.
- Summarize only real numbers from `03-execution-notes.md`, `04-defects.md` and user-provided data. For anything missing, say "no data yet".
- Output: `05-summary-report.md` with a **Go / Conditional Go / No-Go** verdict. Defects in `Re-test` are listed separately as "Re-test (awaiting user close)".
- In the same message as the report, ask the user to close the verified defects. With no answer the verdict is "provisional until closed". This is not an approval stop: do not stall Phase 5. Not Run cases that need a person or device are listed as "Not run: needs person" and cap the verdict at Conditional Go.
