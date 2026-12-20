# Small scope and special situations — qa-lifecycle

Read when the scope is small, a phase is skipped, requirements change, or a sub-skill is missing.

## Small scope

**Small scope = ALL of:** about 5 or fewer source files, about 500 lines or fewer, one actor. Keep the same artifact set but make it compact:

- Keep the same 11-column matrix structure (`id | req | module | title | pre | steps | data | expected | oracle | priority | type`) so it stays aligned with `qa-test-matrix-writer`.
- Skip advisor blocks that would all say N/A; write "advisor: nothing applicable" once.
- List skills considered and skipped with reasons in the handover note.
- You may generate the matrix from a case list script, so the table and the runner cannot drift. Keep helper scripts under `qa-artifacts/tools/` (or `qa-artifacts/<module>/tools/`).
- Case budget and bundling: see `qa-test-matrix-writer`.
- The hard stops still apply.

## Handling situations

- **Sub-skill not installed:** tell the user, then perform that phase yourself as described above using the templates in `references/phase-templates-files.md` (and the shared blocks in `references/phase-templates.md`), keeping all invariant rules.
- **User wants to skip phases** (e.g. "just write the Playwright tests"): briefly warn about the risk (no approved plan/cases → coverage gaps), propose a minimal shortcut, proceed if they still want it, and note "Phase X skipped at user request" in the artifact.
- **Requirements change mid-way:** update `01-test-plan.md` and `02-test-matrix.md` first, bump the version; never edit silently.
- **Your own factual error in an Approved artifact:** correct it in place, mark it ("corrected in v0.3: was ...") with a line in the artifact's change note, bump the version. Keep `Approved` when scope and case meaning are unchanged; ask for re-approval only when they change.
- **No specification:** infer requirements from the existing codebase/UI, label them `[Inferred from code — needs confirmation]`, and ask for confirmation at the Phase 1 Hard Stop.
- **Resuming an old session:** read `qa-artifacts/` to find the unfinished phase, summarize the state, ask where to continue.
- **Scope:** this skill does not write developers' unit tests; if the user needs them, say that is outside this QA skill set.
