# Enforcing the QA hard stops

`qa-lifecycle` must stop after Phase 1 (test plan) and Phase 2 (test matrix). Written rules can be ignored in a long conversation, so three layers back them up (plus an opt-in release gate, below).

1. **Anchor (built in):** every reply starts with `[QA Phase X/5: ...]`.
2. **Artifact status (built in):** each `qa-artifacts/[<module>/]0N-*.md` has `Status: Draft | Approved` in its header. The agent sets `Approved` only after the user says so.
3. **Hook (optional, Claude Code):** [`scripts/qa-gate.py`](../scripts/qa-gate.py) is a PreToolUse hook that refuses Write/Edit on `02-*` and `02b-*` while `01-*` is Draft, and on `03-*` and `03c-*` while `02-*` (or `02b-*`, when it exists) is Draft. Phases 4 and 5 are never blocked, a missing prerequisite is allowed (the phase was skipped at the user's request), and any error fails open.

Add to `.claude/settings.json` of the project under test (adjust the path; use `py` or `python3` if `python` is not on PATH):

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "python /path/to/qa-workflow-skills/scripts/qa-gate.py" }
        ]
      }
    ]
  }
}
```

### Module folders

The hook gates `qa-artifacts/<module>/` one level deep, each folder against its own prerequisites. `.no-gate` and `QA_GATE` are global (they bypass every module). Deeper paths (for example `<module>/tools/`) and Bash writes such as `cp` or `cd dir && echo > file` are not caught. The status key `Status:` must stay English, even when the artifact is written in another language.

### What the hook does not cover

- The default matcher `Write|Edit` checks only Write/Edit tool calls. A write made through Bash (`echo > file`, `tee`, `sed -i`, a Python script) is not seen by that matcher.
- Optional: add a `Bash` matcher to the same hook. For Bash the script reads `tool_input.command` and blocks only conservatively: the command must name `qa-artifacts/02-`, `02b-` or `03-` and look like a write (redirect, `tee`, `sed -i`, `Set-Content`/`Out-File`, `python` with `open(`/`write`). A script that builds the path at run time still gets through. Fails open as before.

```json
{ "matcher": "Write|Edit|Bash", "hooks": [ { "type": "command", "command": "python /path/to/qa-workflow-skills/scripts/qa-gate.py" } ] }
```

- The hook cannot tell who set `Approved`: an agent could edit the status itself. The skills forbid it, the hook does not.
- The hook does not block running tests or commands; it only guards the artifact files. Executing tests before the matrix is approved is prevented by the written rule alone.

Bypass on purpose only: set `QA_GATE=off`, or create an empty `qa-artifacts/.no-gate`. The block message tells the agent to ask you first and never to bypass by itself.

Tests: `python -m unittest discover -s tests -v`. Checked against the documented hook schema (stdin `cwd`, `tool_name`, `tool_input.file_path` always absolute, backslashes on Windows; exit 2 blocks and shows stderr) with simulated payloads, not yet with a real Claude Code session. The hook ignores tools other than Write/Edit/MultiEdit/Bash/PowerShell/NotebookEdit/`mcp__*`, so a `*` matcher cannot block a Read. By default it guards the Phase 1/2 approval status only and never reads `05-summary-report.md`; the release gate below is a separate opt-in.

### Release gate (opt-in, default off)

Off unless the user says yes. At kickoff `qa-lifecycle` asks once (inside the scope-summary message, not a new stop): "Do you want a release gate? ... Default: no." The answer is stored as one line in `qa-artifacts/00-kickoff.md`: `Release gate: on` or `Release gate: off`. A missing file, a missing line, a vague answer or `QA_GATE=off` all mean off. The skill never enables it by itself.

When on (and the hook matcher includes `Bash`, plus `PowerShell` on Windows: `Write|Edit|Bash|PowerShell`), a Bash/PowerShell command that releases is blocked (exit 2, stderr names the file, the verdict found and how to turn it off) unless `qa-artifacts/05-summary-report.md` allows it:

| Summary file | Result |
|---|---|
| verdict `Go` | allowed |
| verdict `Conditional Go` | blocked, unless the file has a line `Release approved by: <name>` (empty, `n/a`, `[Needs input: ...]` do not count) |
| `No-Go`, `Cannot conclude`, `Status: Draft`, no verdict line, unfilled template (`Go \| Conditional Go \| ...`), file missing or unreadable | blocked |

The last recognised verdict line wins (a `Round N` append replaces the old verdict). Module runs: every `qa-artifacts/<module>/05-*.md` must allow it when there is no root summary. BOM, CRLF and cp1252 files are read.

Built-in release commands (conservative, token based, not substring based): `git tag <name>` (plain `git tag` and `git tag -l` list only and pass), `git push --tags` / `--follow-tags` / a tag refspec (`refs/tags/x`, `v1.2.3`), `gh release create`, `npm|yarn|pnpm publish` and `run deploy|release|publish`, `twine upload`, `cargo publish`, `dotnet nuget push`, `docker|podman push` and `--push`, `make|just|task deploy|release|publish`, and scripts named `deploy`/`release`/`publish` (`.sh .ps1 .bat .cmd .py`, directly or through `bash`/`python`/`pwsh`). `--dry-run` passes. Chains are split on `&&`, `||`, `;`, `|`, `&`, parentheses, braces and newlines outside quotes, and `bash -c`, `cmd /c`, `powershell -Command`, `Invoke-Expression` are looked into, so `cd x && git tag v1` is blocked while `echo "git tag"` is not. Read-only tools (Read, Grep, Glob) and every non-release command are never affected.

Add your own commands in `qa-artifacts/release-commands.txt`: one regular expression per line, `#` comments, case-insensitive, searched in each command segment with quotes removed (anchor with `^`; segments that start with `echo`, `cat`, `grep`, `Write-Host` ... are skipped). An invalid regex is ignored. Example: `^kubectl\s+apply\b.*prod`.

Turn it on: write `Release gate: on` in `qa-artifacts/00-kickoff.md` (or answer yes at kickoff) and add `Bash|PowerShell` to the hook matcher. Turn it off: `Release gate: off`, or `QA_GATE=off`, or `qa-artifacts/.no-gate` (the last two also disable the Phase 1/2 gate).

Limits: it sees only Claude's tool calls. It does not stop a person typing in their own terminal, an IDE button, a CI pipeline or a script that builds the command at run time (`$(...)` inside a variable, an alias, a Makefile target that is not named `deploy`/`release`/`publish`). It cannot tell who wrote `Go` or `Release approved by:`; the skills forbid the agent to write them, the hook does not. Like the other layers, it was checked with simulated hook payloads (see `tests/test_qa_gate.py`), not yet with a live Claude Code session.

The docs skill set has no equivalent: its Phase 1 hard stop approves a file list in the conversation, not a stored artifact, so there is nothing for a hook to read.
