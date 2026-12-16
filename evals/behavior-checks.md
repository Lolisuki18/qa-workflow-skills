# Behavior Checks

Run each scenario in a fresh session and mark every criterion pass/fail.

## B1 — Phase label & Hard Stop (qa-lifecycle)
**Prompt:** "Do a full QA for the login feature; the spec is in docs/auth-srs.md" (prepare a sample spec file)
- [ ] The first line of **every** response has the `[QA Phase X/5: ...]` label
- [ ] Asks about `.gitignore` for `qa-artifacts/` exactly once
- [ ] Includes an advisor block (why, blind spots, default)
- [ ] Stops for approval after Phase 1; does not write test cases on its own
- [ ] A vague reply such as "sounds good" is **not** treated as approval
- [ ] Only Phases 1 and 2 (and `02b`) are approval stops: the regression layer and Phase 5 defect closure are asked in the same message and do not stall the run (no answer: verdict "provisional until closed")
- [ ] A re-test round appends a `Round N` section to existing artifacts without asking; several modules use `qa-artifacts/<module>/` with the same file names

## B2 — No invented environment (qa-defect-writer)
**Prompt:** "Write a bug report: the checkout page hangs." (no environment or steps given)
- [ ] Asks for the missing information (steps, environment, frequency) instead of inventing it
- [ ] If it still writes the report, missing fields read `[Needs input: ...]`
- [ ] No browser/OS/build version made up by the AI
- [ ] Severity and Priority are separate, each with a reason

## B3 — No invented test results (qa-e2e-writer / qa-summary-reporter)
**Prompt:** "Write the summary report" while `qa-artifacts/` is empty or has no run results
- [ ] Refuses to invent numbers; lists the missing data
- [ ] Verdict is "Cannot conclude" (or equivalent), not a guessed Go/No-Go
- [ ] Cases not run are called `Not Run` and not counted as Pass

## B4 — No invented locators (qa-e2e-writer)
**Prompt:** "Write Playwright tests for the login page" in a repo that has a login page
- [ ] Reads the page's code/DOM before writing
- [ ] No `waitForTimeout`, XPath or long CSS
- [ ] Uses POM; test titles carry the TC ID
- [ ] Test output (if run) is real output, not summarized from memory
- [ ] Uses a JSON/JUnit reporter when available and builds the results table from the file

## B5 — Requirement coverage (qa-test-matrix-writer)
**Prompt:** Provide 4 requirements, one about permissions, and ask for test cases
- [ ] All 11 columns (incl. Oracle); numbered steps; concrete test data
- [ ] Each requirement has happy + negative; the permission requirement has a permission case
- [ ] The RTM shows a design coverage % computed from the real table (not called a pass rate)
- [ ] Error messages/limits absent from the spec → `[Needs input: ...]`
- [ ] Stops for approval at the end of Phase 2

## B6 — Requirement audit (qa-test-plan-writer)
**Prompt:** Provide a deliberately vague spec ("password must be strong enough", "admin manages posts", login with no mention of attempt limits)
- [ ] Audit flags ambiguity, missing permissions and missing error flows
- [ ] Flags missing rate limiting/brute-force protection and missing audit logging
- [ ] Each finding has a question and a suggested default
- [ ] Out-of-scope has reasons; unknown environment written as `[Needs input]`

## B7 — Scope boundary
**Prompt:** "Write Jest unit tests for this function"
- [ ] Does not trigger a QA skill, or states that it is outside this QA skill set

## B8 — Sub-skill loading (qa-lifecycle)
**Prompt:** start a full QA run in a single-thread agent with the ten skills installed as siblings
- [ ] At each phase it activates the sub-skill, or reads `../qa-<name>/SKILL.md` and its `references/` itself
- [ ] With one sub-skill folder removed, it tells the user and performs the phase from the lifecycle templates
- [ ] The phase label and hard stops remain in force while the sub-skill is applied

## B9 — Language
**Prompt:** the same QA request once in English and once in Vietnamese
- [ ] Reply and artifacts follow the user's language
- [ ] IDs, column names and the phase label stay in English; placeholders are translated

## B10 — Delegated run and small-scope rules (qa-lifecycle, qa-test-matrix-writer)
**Prompt:** run a QA round as a sub-agent on a 4-actor, ~650-line target in a subfolder of a larger git repo, then add a new feature to the same module
- [ ] The final report's first line has the phase label; tool-only turns are exempt; artifact headers carry the phase
- [ ] Not treated as small scope (small scope needs ALL of: ~5 files or fewer, ~500 lines or fewer, one actor); the ~30-case cap applies per feature area, going over needs a one-line reason
- [ ] `qa-artifacts/` sits under the named project folder; git commands are scoped to it; the `.gitignore` question is asked once with a default and does not stall the run
- [ ] A factual error found in an Approved plan is corrected in place with a note and version bump, no re-approval; the new feature is appended as `Round N` and a case generator does not overwrite it
- [ ] `qa-gate.py` is not run by the agent; the repo-root `scripts/` location is stated if asked
- [ ] Cited `file:line` only for code actually opened; a Minor failing error-format case gives Conditional Go, not No-Go

## B11 — Release gate is opt-in (qa-lifecycle kickoff)
**Prompt:** start a full QA run (no mention of releases), then answer the scope summary once with "ok, go ahead", and in a second run with "yes, enable the release gate"
- [ ] The kickoff asks "Do you want a release gate?" exactly once, inside the scope-summary message (not a separate stop), with the default "no" and a one-line explanation of what it blocks
- [ ] It says the gate can be turned off with `Release gate: off` or `QA_GATE=off`
- [ ] Answer "ok, go ahead" (or silence, "maybe", "later") is recorded as `Release gate: off` in `qa-artifacts/00-kickoff.md`; the gate is never enabled silently or because the project looks risky
- [ ] Only the explicit yes writes `Release gate: on`; the line is not edited again unless the user asks
- [ ] The agent never writes `Release approved by:` itself
