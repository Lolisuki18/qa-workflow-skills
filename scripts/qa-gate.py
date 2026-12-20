#!/usr/bin/env python3
"""OPTIONAL Claude Code PreToolUse hook: enforce the two QA hard stops with the artifact status.

qa-lifecycle stops after Phase 1 (test plan) and Phase 2 (test matrix) and waits for approval.
The approval is stored in the artifact header (`Status: Draft | Approved`). This hook refuses
Write/Edit calls that start the next phase while the previous artifact is still Draft:

  qa-artifacts/02-*.md and 02b-*.md   need  01-*.md  with Status: Approved
  qa-artifacts/03-*.md, 03c-*.md      need  02-*.md  with Status: Approved, and 02b-*.md too when one exists

Write/Edit calls are always checked. A Bash call is checked only conservatively: when the command text
both names `qa-artifacts/02*-`/`03*-` and looks like a write (redirect, tee, sed -i, Set-Content/Out-File,
python open/write). Anything else through Bash is not seen. The hook cannot tell who set Approved and does
not block running tests.

Module folders: `qa-artifacts/<module>/` is gated one level deep, each folder on its own prerequisites;
deeper paths (e.g. `<module>/tools/`) are not checked.

Phases 4 and 5 have no hard stop and are never blocked. A missing prerequisite file is allowed (the
phase was skipped at the user's request and the skill records that). Edits to the prerequisite
itself are always allowed, so the agent can set Approved after the user says so.

Reads the hook JSON from stdin. Exit 0 = allow, exit 2 = block (stderr is shown to the agent).
Fails OPEN on any parse problem so it never bricks a session.
Bypass (ask the user first): environment variable QA_GATE=off, or an empty file qa-artifacts/.no-gate.
Opt-in: see docs/hard-stop-enforcement.md.

RELEASE GATE (separate opt-in, default OFF): active only when qa-artifacts/00-kickoff.md contains
`Release gate: on` (the user answers this at kickoff) and QA_GATE is not off. Then a Bash/PowerShell command
that releases (git tag, git push --tags / tag ref, gh release create, npm|yarn|pnpm publish, twine upload,
cargo publish, dotnet nuget push, docker push, deploy/release scripts, plus regexes from
qa-artifacts/release-commands.txt, one per line) is blocked unless 05-summary-report.md has verdict Go
(or Conditional Go plus a `Release approved by: <name>` line). No-Go, Draft, Cannot conclude, a missing
file or an unreadable verdict block. The hook sees only Claude's tool calls, not a person's terminal or CI.
"""
import json
import os
import re
import sys
from pathlib import Path

STATUS_RE = re.compile(r"(?im)^[\s>*\-]*\**status\**\s*:\s*\**\s*(draft|approved)")
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "Bash", "PowerShell", "NotebookEdit"}
NEEDS = [(re.compile(r"^02b?-"), ["01-"]), (re.compile(r"^03[a-z]?-"), ["02-", "02b-"])]
BASH_TARGET_RE = re.compile(r"qa-artifacts[/\\]+(?:([\w.\-]+)[/\\]+)?(0(?:2b?|3[a-z]?)-[\w.\-]*)")
BASH_WRITE_RE = re.compile(
    r">>?\s*['\"]?\S*qa-artifacts|\btee\b[^|;&\n]*qa-artifacts|\bsed\s+(?:-\w+\s+)*-i|"
    r"\b(?:Set-Content|Add-Content|Out-File)\b|\bpython3?\b.*(?:open\(|write)", re.I | re.S)


def find_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / "qa-artifacts").is_dir() or (p / ".git").exists():
            return p
    return start


def status_of(path: Path):
    # utf-8-sig drops a BOM (it would hide a Status on line 1); errors=replace keeps a legacy-encoded file readable
    m = STATUS_RE.search(path.read_text(encoding="utf-8-sig", errors="replace")[:3000])
    return m.group(1).lower() if m else None


def check(art: Path, root: Path, name: str) -> int:
    for pattern, prefixes in NEEDS:
        if pattern.match(name):
            for prefix in prefixes:
                for prereq in sorted(art.glob(prefix + "*.md")):
                    if status_of(prereq) == "draft":
                        print(
                            f"BLOCKED by qa-gate: {prereq.relative_to(root).as_posix()} is still 'Status: Draft'. "
                            "Show the summary and open questions, wait for the user's explicit approval, then set "
                            "Status: Approved in that file. Never approve it yourself. If the user wants to skip the "
                            "stop, ask them to set QA_GATE=off or create qa-artifacts/.no-gate.",
                            file=sys.stderr,
                        )
                        return 2
    return 0


# ---------------------------------------------------------------------------------------------
# RELEASE GATE (opt-in). Active only when qa-artifacts/00-kickoff.md says `Release gate: on`.
# ---------------------------------------------------------------------------------------------
GATE_MODE_RE = re.compile(r"(?im)^[\s>*\-]*\**release[\s_-]*gate\**\s*:\s*\**\s*(on|off)\b(?!\s*\|)")
VERDICT_RE = re.compile(r"^\W*(conditional[\s_-]*go|no[\s_-]*go|cannot[\s_-]+conclude|go)(?![\w-])", re.I)
APPROVAL_RE = re.compile(r"(?im)^[\s>*\-]*\**release\s+approved\s+by\**\s*:\s*\**\s*(.*)$")
EMPTY_APPROVAL_RE = re.compile(r"^(\[.*|<.*|n/?a|none|tbd|pending|-+|\?+|needs input.*)$", re.I)
RELEASE_TOOLS = {"Bash", "PowerShell"}
WRAPPERS = {"sudo", "env", "command", "time", "nohup", "call", "exec", "builtin", "nice"}
SHELLS = {"bash", "sh", "zsh", "dash", "cmd", "powershell", "pwsh"}
INTERPRETERS = SHELLS | {"python", "python3", "py", "node", "perl", "ruby"}
NOOP_PROGRAMS = {"echo", "printf", "cat", "type", "grep", "egrep", "fgrep", "rg", "write-host", "write-output",
                 "select-string", "less", "more", "head", "tail", "man", "help", "get-content"}
DEPLOY_SCRIPT_RE = re.compile(
    r"^(?:deploy|release|publish)(?:[-_](?:prod|production|live|release|all|now))?\.(?:sh|ps1|bat|cmd|py)$", re.I)
TAG_REF_RE = re.compile(r"^\+?(?:refs/tags/\S+|v?\d+\.\d+(?:\.\d+)?[\w.+\-]*)$")
TAG_LIST_FLAGS = {"-l", "--list", "-v", "--verify", "--contains", "--no-contains", "--merged", "--no-merged",
                  "--points-at", "--sort", "--column", "--format"}


def tokenize(cmd: str):
    """Split a shell/PowerShell command into segments (lists of tokens, quotes removed).
    Separators outside quotes: ; & | ( ) { } and newlines. Quoted text stays inside one token."""
    segs, toks, cur, has, q, i = [], [], [], False, None, 0

    def end_tok():
        nonlocal cur, has
        if has:
            toks.append("".join(cur))
        cur, has = [], False

    def end_seg():
        nonlocal toks
        end_tok()
        if toks:
            segs.append(toks)
        toks = []

    while i < len(cmd):
        c = cmd[i]
        nxt = cmd[i + 1] if i + 1 < len(cmd) else ""
        if q:
            if c == "\\" and q == '"' and nxt == '"':
                cur.append('"')
                i += 1
            elif c == q:
                q = None
            else:
                cur.append(c)
        elif c in "\"'":
            q, has = c, True
        elif c == "\\" and nxt and nxt in "\"'":
            cur.append(nxt)
            has = True
            i += 1
        elif c in ";&|(){}\n\r":
            end_seg()
        elif c in " \t":
            end_tok()
        else:
            cur.append(c)
            has = True
        i += 1
    end_seg()
    return segs


def _name(tok: str):
    raw = re.split(r"[\\/]", tok)[-1].lower()
    return raw, re.sub(r"\.(?:exe|cmd)$", "", raw)


def _git_hit(args):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
    if i >= len(args):
        return None
    sub, rest = args[i], args[i + 1:]
    if "--dry-run" in rest:
        return None
    if sub == "tag":
        if not rest or any(a in TAG_LIST_FLAGS or re.match(r"^-n\d*$", a) for a in rest):
            return None
        return "git tag"
    if sub == "push":
        if "--tags" in rest or "--follow-tags" in rest:
            return "git push --tags"
        refs = [a for a in rest if not a.startswith("-")][1:]
        if refs[:1] == ["tag"] or any(TAG_REF_RE.match(r.split(":")[-1]) or "refs/tags/" in r for r in refs):
            return "git push <tag>"
    return None


def _segment_hit(toks, extra, depth):
    """Return a short description when this one command segment is a release command."""
    while toks and (re.match(r"^[A-Za-z_]\w*=", toks[0]) or toks[0].lower() in WRAPPERS):
        toks = toks[1:]
        while toks and toks[0].startswith("-") and len(toks[0]) > 1:
            toks = toks[1:]
    if not toks:
        return None
    raw, name = _name(toks[0])
    args = toks[1:]
    low = [a.lower() for a in args]
    # nested shells: bash -c "...", cmd /c ..., powershell -Command "...", Invoke-Expression "..."
    if depth < 3 and (name in SHELLS or name in ("iex", "invoke-expression")):
        inner = None
        if name in ("iex", "invoke-expression"):
            inner = " ".join(args)
        else:
            for k, a in enumerate(low):
                if a in ("-c", "-command", "/c", "/k") or (name in ("bash", "sh", "zsh", "dash") and re.match(r"^-[a-z]*c$", a)):
                    inner = " ".join(args[k + 1:])
                    break
        if inner:
            hit = release_hit(inner, extra, depth + 1)
            if hit:
                return hit
    if name == "git":
        hit = _git_hit(args)
        if hit:
            return hit
    elif "--dry-run" in low:
        return None
    elif name == "gh" and any(a == "release" and b == "create" for a, b in zip(low, low[1:])):
        return "gh release create"
    elif name in ("npm", "yarn", "pnpm"):
        for k, a in enumerate(low):
            if a == "publish" and (k == 0 or low[k - 1] not in ("run", "run-script")):
                return f"{name} publish"
            if a in ("run", "run-script") and k + 1 < len(low) and low[k + 1] in ("deploy", "release", "publish"):
                return f"{name} run {low[k + 1]}"
    elif name == "twine" and "upload" in low:
        return "twine upload"
    elif name == "cargo" and "publish" in low:
        return "cargo publish"
    elif name == "dotnet" and "nuget" in low and "push" in low:
        return "dotnet nuget push"
    elif name in ("docker", "podman") and ("push" in low or "--push" in low):
        return f"{name} push"
    elif name in ("make", "gmake", "nmake", "just", "task") and any(a in ("deploy", "release", "publish") for a in low):
        return f"{name} deploy/release"
    if DEPLOY_SCRIPT_RE.match(raw):
        return f"deploy script {raw}"
    if name in INTERPRETERS:
        script = next((a for a in args if not a.startswith("-") and not a.startswith("/")), None)
        if script and DEPLOY_SCRIPT_RE.match(_name(script)[0]):
            return f"deploy script {_name(script)[0]}"
    if name not in NOOP_PROGRAMS:
        text = " ".join(toks)
        for rx in extra:
            if rx.search(text):
                return f"command matching release-commands.txt: {rx.pattern}"
    return None


def release_hit(command: str, extra=(), depth=0):
    for toks in tokenize(command):
        hit = _segment_hit(toks, extra, depth)
        if hit:
            return hit
    return None


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def release_gate_on(art: Path) -> bool:
    """True only when a qa-artifacts/00-*.md kickoff file says `Release gate: on` (last valid line wins)."""
    for f in sorted(art.glob("00-*.md")):
        try:
            found = GATE_MODE_RE.findall(read_text(f))
        except OSError:
            continue
        if found:
            return found[-1].lower() == "on"
    return False


def extra_patterns(art: Path):
    out = []
    try:
        lines = read_text(art / "release-commands.txt").splitlines()
    except OSError:
        return out
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#"):
            try:
                out.append(re.compile(line, re.I))
            except re.error:
                pass
    return out


def parse_verdict(text: str):
    """Last recognised verdict: go | conditional | nogo | cannot, or None. A template line listing options ('Go | No-Go') is skipped."""
    lines, found = text.splitlines(), None
    for i, line in enumerate(lines):
        if "verdict" not in line.lower():
            continue
        rest = line.split(":", 1)[1].strip() if ":" in line else ""
        if not rest:
            rest = next((n.strip() for n in lines[i + 1:i + 4] if n.strip()), "")
        if "|" in rest:
            continue
        m = VERDICT_RE.match(rest)
        if m:
            key = re.sub(r"[^a-z]", "", m.group(1).lower())
            found = {"go": "go", "conditionalgo": "conditional", "nogo": "nogo", "cannotconclude": "cannot"}[key]
    return found


def summary_state(f: Path):
    """-> (allowed, why). Unreadable or unclear means not allowed."""
    try:
        text = read_text(f)
    except OSError:
        return False, "the file is unreadable"
    m = STATUS_RE.search(text[:3000])
    if m and m.group(1).lower() == "draft":
        return False, "it is still 'Status: Draft'"
    v = parse_verdict(text)
    if v == "go":
        return True, "Go"
    if v == "conditional":
        approvals = [a.strip(" *_`") for a in APPROVAL_RE.findall(text)]
        if any(a and not EMPTY_APPROVAL_RE.match(a) for a in approvals):
            return True, "Conditional Go (approved)"
        return False, "verdict is Conditional Go without a 'Release approved by: <name>' line"
    return False, {"nogo": "verdict is No-Go", "cannot": "verdict is Cannot conclude"}.get(v, "no readable verdict line")


def release_check(command: str, art: Path, root: Path) -> int:
    if not release_gate_on(art):
        return 0
    hit = release_hit(command, extra_patterns(art))
    if not hit:
        return 0
    files = sorted(art.glob("05-*.md")) or sorted(art.glob("*/05-*.md"))
    if not files:
        bad = [("qa-artifacts/05-summary-report.md", "the file is missing")]
    else:
        bad = []
        for f in files:
            ok, why = summary_state(f)
            if not ok:
                bad.append((f.relative_to(root).as_posix(), why))
    if not bad:
        return 0
    name, why = bad[0]
    print(
        f"BLOCKED by qa-gate (release gate is ON): '{hit}' is a release command and {name}: {why}. "
        "A release needs verdict Go (or Conditional Go plus a 'Release approved by: <name>' line given by the user). "
        "Do not edit the summary, the kickoff file or QA_GATE to get past this: tell the user. "
        "The user can turn the gate off with 'Release gate: off' in qa-artifacts/00-kickoff.md or QA_GATE=off.",
        file=sys.stderr,
    )
    return 2


def bash_phase_check(command: str, art: Path, root: Path) -> int:
    if not BASH_WRITE_RE.search(command):
        return 0
    for mod, name in BASH_TARGET_RE.findall(command):
        target_art = (art / mod) if mod else art
        if target_art.is_dir() and check(target_art, root, name) == 2:
            return 2
    return 0


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool_input = data.get("tool_input") or {}
        tool_name = data.get("tool_name")
        # Claude Code sends tool_name on every hook call; ignore tools that cannot write an artifact
        # (a Read/Grep with a "*" matcher must never be blocked). A missing tool_name is still checked.
        if isinstance(tool_name, str) and tool_name not in WRITE_TOOLS and not tool_name.startswith("mcp__"):
            return 0
        cwd = Path(data.get("cwd") or ".").resolve()
        root = find_root(cwd)
        art = root / "qa-artifacts"
        if not art.is_dir():
            return 0
        if os.environ.get("QA_GATE", "").lower() in ("off", "0", "false") or (art / ".no-gate").exists():
            return 0
        command = tool_input.get("command")
        if isinstance(command, str):
            if tool_name in RELEASE_TOOLS or tool_name is None:
                if release_check(command, art, root) == 2:
                    return 2
            return bash_phase_check(command, art, root)
        file_path = tool_input.get("file_path") or tool_input.get("path")
        if not file_path:
            return 0
        target = Path(file_path)
        if not target.is_absolute():
            target = (cwd / target).resolve()
        try:
            rel = target.relative_to(art)
        except ValueError:
            return 0
        if len(rel.parts) not in (1, 2):
            return 0
        return check(target.parent, root, rel.name)
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
