"""Tests for scripts/qa-gate.py (stdlib unittest)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "scripts" / "qa-gate.py"


class QaGateTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        (self.root / "qa-artifacts").mkdir()

    def tearDown(self):
        self._td.cleanup()

    def write(self, name, status):
        (self.root / "qa-artifacts" / name).write_text(f"# x\n- **Status:** {status}\n", encoding="utf-8")

    def run_gate(self, target, env=None, raw=None):
        payload = raw if raw is not None else json.dumps(
            {"cwd": str(self.root), "tool_input": {"file_path": str(self.root / target)}})
        e = {**os.environ, **(env or {})}
        return subprocess.run([sys.executable, str(GATE)], input=payload, capture_output=True, text=True, env=e)

    def test_blocks_matrix_while_plan_is_draft(self):
        self.write("01-test-plan.md", "Draft")
        r = self.run_gate("qa-artifacts/02-test-matrix.md")
        self.assertEqual(r.returncode, 2)
        self.assertIn("still 'Status: Draft'", r.stderr)

    def test_allows_matrix_when_plan_approved(self):
        self.write("01-test-plan.md", "Approved (approved on: 2026-11-23)")
        self.assertEqual(self.run_gate("qa-artifacts/02-test-matrix.md").returncode, 0)

    def test_blocks_execution_while_matrix_is_draft(self):
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/03-execution-notes.md").returncode, 2)

    def test_nonfunctional_design_needs_approved_plan(self):
        self.write("01-test-plan.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/02b-nonfunctional.md").returncode, 2)

    def test_editing_the_prerequisite_itself_is_allowed(self):
        self.write("01-test-plan.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/01-test-plan.md").returncode, 0)

    def test_defects_and_summary_are_never_blocked(self):
        self.write("01-test-plan.md", "Draft")
        self.write("02-test-matrix.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/04-defects.md").returncode, 0)
        self.assertEqual(self.run_gate("qa-artifacts/05-summary-report.md").returncode, 0)

    def test_missing_prerequisite_is_allowed(self):
        self.assertEqual(self.run_gate("qa-artifacts/02-test-matrix.md").returncode, 0)

    def test_files_outside_qa_artifacts_are_ignored(self):
        self.write("01-test-plan.md", "Draft")
        self.assertEqual(self.run_gate("src/app.py").returncode, 0)

    def test_bypass_env_and_marker_file(self):
        self.write("01-test-plan.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/02-test-matrix.md", env={"QA_GATE": "off"}).returncode, 0)
        (self.root / "qa-artifacts" / ".no-gate").write_text("", encoding="utf-8")
        self.assertEqual(self.run_gate("qa-artifacts/02-test-matrix.md").returncode, 0)

    def test_execution_blocked_while_nonfunctional_design_is_draft(self):
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Approved")
        self.write("02b-nonfunctional.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/03-execution-notes.md").returncode, 2)

    def test_execution_allowed_when_nonfunctional_design_approved_or_absent(self):
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Approved")
        self.assertEqual(self.run_gate("qa-artifacts/03-execution-notes.md").returncode, 0)
        self.write("02b-nonfunctional.md", "Approved")
        self.assertEqual(self.run_gate("qa-artifacts/03-execution-notes.md").returncode, 0)

    def run_bash(self, command):
        payload = json.dumps({"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": command}})
        return self.run_gate("x", raw=payload)

    def test_bash_write_to_execution_notes_blocked_while_matrix_draft(self):
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Draft")
        self.assertEqual(self.run_bash("echo hi > qa-artifacts/03-execution-notes.md").returncode, 2)
        self.assertEqual(self.run_bash("sed -i s/a/b/ qa-artifacts/03-execution-notes.md").returncode, 2)

    def test_bash_read_or_unrelated_commands_allowed(self):
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Draft")
        self.assertEqual(self.run_bash("cat qa-artifacts/03-execution-notes.md").returncode, 0)
        self.assertEqual(self.run_bash("python -m unittest").returncode, 0)

    def test_fails_open_on_bad_input(self):
        self.assertEqual(self.run_gate("x", raw="not json").returncode, 0)

    def test_namespaced_module_blocks_and_allows_independently(self):
        (self.root / "qa-artifacts" / "vault").mkdir()
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Approved")
        self.write("vault/01-test-plan.md", "Approved")
        self.write("vault/02-test-matrix.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/03-execution-notes.md").returncode, 0)
        self.assertEqual(self.run_gate("qa-artifacts/vault/03-execution-notes.md").returncode, 2)
        self.write("vault/02-test-matrix.md", "Approved")
        self.assertEqual(self.run_gate("qa-artifacts/vault/03-execution-notes.md").returncode, 0)

    def test_bash_write_to_namespaced_execution_notes_blocked(self):
        (self.root / "qa-artifacts" / "vault").mkdir()
        self.write("vault/01-test-plan.md", "Approved")
        self.write("vault/02-test-matrix.md", "Draft")
        self.assertEqual(self.run_bash("echo hi > qa-artifacts/vault/03-execution-notes.md").returncode, 2)

    def test_accessibility_notes_gated_like_execution(self):
        self.write("01-test-plan.md", "Approved")
        self.write("02-test-matrix.md", "Draft")
        self.assertEqual(self.run_gate("qa-artifacts/03c-accessibility.md").returncode, 2)
        self.assertEqual(self.run_bash("echo hi > qa-artifacts/03c-accessibility.md").returncode, 2)
        self.write("02-test-matrix.md", "Approved")
        self.assertEqual(self.run_gate("qa-artifacts/03c-accessibility.md").returncode, 0)


    def test_read_tool_is_never_blocked(self):
        self.write("01-test-plan.md", "Draft")
        payload = json.dumps({"cwd": str(self.root), "hook_event_name": "PreToolUse", "tool_name": "Read",
                              "tool_input": {"file_path": str(self.root / "qa-artifacts" / "02-test-matrix.md")}})
        self.assertEqual(self.run_gate("x", raw=payload).returncode, 0)
        payload = payload.replace('"Read"', '"Write"')
        self.assertEqual(self.run_gate("x", raw=payload).returncode, 2)

    def test_status_with_bom_crlf_and_legacy_encoding(self):
        art = self.root / "qa-artifacts"
        (art / "01-test-plan.md").write_bytes(b"\xef\xbb\xbf- **Status:** Draft\r\n")
        self.assertEqual(self.run_gate("qa-artifacts/02-test-matrix.md").returncode, 2)
        (art / "01-test-plan.md").write_bytes("# t\xe9st\r\n- **Status:** Draft\r\n".encode("cp1252"))
        self.assertEqual(self.run_gate("qa-artifacts/02-test-matrix.md").returncode, 2)

    def test_windows_style_path_and_space_in_folder(self):
        spaced = self.root / "my project"
        (spaced / "qa-artifacts").mkdir(parents=True)
        (spaced / "qa-artifacts" / "01-test-plan.md").write_text("- **Status:** Draft\n", encoding="utf-8")
        fp = str(spaced / "qa-artifacts" / "02-test-matrix.md").replace("/", "\\")
        payload = json.dumps({"cwd": str(spaced), "tool_name": "Write", "tool_input": {"file_path": fp}})
        self.assertEqual(self.run_gate("x", raw=payload).returncode, 2 if os.name == "nt" else 0)


class ReleaseGateTests(unittest.TestCase):
    """Opt-in release gate: blocks release commands unless 05-summary-report.md says Go."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.art = self.root / "qa-artifacts"
        self.art.mkdir()

    def tearDown(self):
        self._td.cleanup()

    def kickoff(self, text="Release gate: on\n"):
        (self.art / "00-kickoff.md").write_bytes(text.encode("utf-8"))

    def summary(self, text, name="05-summary-report.md"):
        (self.art / name).write_bytes(text.encode("utf-8"))

    def run_cmd(self, command, tool="Bash", env=None):
        payload = json.dumps({"cwd": str(self.root), "hook_event_name": "PreToolUse", "tool_name": tool,
                              "tool_input": {"command": command}})
        e = {**os.environ, "QA_GATE": "", **(env or {})}
        return subprocess.run([sys.executable, str(GATE)], input=payload, capture_output=True, text=True, env=e)

    def test_off_by_default_never_blocks(self):
        self.summary("## Executive Verdict: **No-Go**\n")
        self.assertEqual(self.run_cmd("git tag v1.0.0").returncode, 0)  # no kickoff file at all
        for text in ("Release gate: off\n", "Release gate: maybe\n", "release gate is a good idea\n", "Release gate: on|off\n"):
            self.kickoff(text)
            self.assertEqual(self.run_cmd("git tag v1.0.0").returncode, 0, text)

    def test_on_and_go_allows(self):
        self.kickoff()
        self.summary("# Report\n## Executive Verdict: **Go**\n")
        for cmd in ("git tag v1.0.0", "git push origin --tags", "gh release create v1", "npm publish"):
            self.assertEqual(self.run_cmd(cmd).returncode, 0, cmd)

    def test_on_and_no_go_blocks_with_clear_message(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go** (default thresholds - not yet confirmed)\n")
        r = self.run_cmd("git tag v1.0.0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("05-summary-report.md", r.stderr)
        self.assertIn("No-Go", r.stderr)
        self.assertIn("Release gate: off", r.stderr)
        self.assertIn("QA_GATE=off", r.stderr)

    def test_conditional_go_needs_release_approval(self):
        self.kickoff()
        self.summary("## Executive Verdict: Conditional Go\n")
        self.assertEqual(self.run_cmd("npm publish").returncode, 2)
        self.summary("## Executive Verdict: Conditional Go\nRelease approved by: \n")
        self.assertEqual(self.run_cmd("npm publish").returncode, 2)
        self.summary("## Executive Verdict: Conditional Go\nRelease approved by: [Needs input: name]\n")
        self.assertEqual(self.run_cmd("npm publish").returncode, 2)
        self.summary("## Executive Verdict: Conditional Go\nRelease approved by: An Ninh (PO), 2026-12-01\n")
        self.assertEqual(self.run_cmd("npm publish").returncode, 0)

    def test_missing_draft_cannot_conclude_and_unreadable_verdict_block(self):
        self.kickoff()
        r = self.run_cmd("cargo publish")
        self.assertEqual(r.returncode, 2)
        self.assertIn("missing", r.stderr)
        self.summary("- **Status:** Draft\n## Executive Verdict: **Go**\n")
        self.assertEqual(self.run_cmd("cargo publish").returncode, 2)
        self.summary("## Executive Verdict: Cannot conclude\n")
        self.assertEqual(self.run_cmd("cargo publish").returncode, 2)
        self.summary("## 1. Executive Verdict: Go | Conditional Go | No-Go | Cannot conclude\n")  # unfilled template
        self.assertEqual(self.run_cmd("cargo publish").returncode, 2)
        self.summary("no verdict anywhere\n")
        self.assertEqual(self.run_cmd("cargo publish").returncode, 2)

    def test_summary_with_bom_crlf_and_cp1252(self):
        self.kickoff()
        (self.art / "05-summary-report.md").write_bytes(b"\xef\xbb\xbf# R\r\n## Executive Verdict: **Go**\r\n")
        self.assertEqual(self.run_cmd("git tag v1").returncode, 0)
        (self.art / "05-summary-report.md").write_bytes("# T\xe9st\r\n## Executive Verdict: **No-Go**\r\n".encode("cp1252"))
        self.assertEqual(self.run_cmd("git tag v1").returncode, 2)
        (self.art / "00-kickoff.md").write_bytes(b"\xef\xbb\xbf# Kickoff\r\n- **Release gate:** on\r\n")
        self.assertEqual(self.run_cmd("git tag v1").returncode, 2)
        (self.art / "00-kickoff.md").write_bytes("# K\xe9\r\nRelease gate: off\r\n".encode("cp1252"))
        self.assertEqual(self.run_cmd("git tag v1").returncode, 0)

    def test_release_commands_blocked_and_safe_forms_allowed(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go**\n")
        blocked = [
            "git tag v1.0.0", "git tag -a v1 -m 'rel'", "git -C app tag v2", "git push --tags", "git push origin --follow-tags",
            "git push origin v1.2.3", "git push origin refs/tags/v1", "git push origin tag v1",
            "gh release create v1 --notes x", "npm publish", "yarn publish", "pnpm publish --access public",
            "twine upload dist/*", "cargo publish", "dotnet nuget push a.nupkg", "docker push me/app:1",
            "./deploy.sh", "bash scripts/deploy.sh prod", "make release", "npm run deploy",
        ]
        for cmd in blocked:
            self.assertEqual(self.run_cmd(cmd).returncode, 2, cmd)
        allowed = [
            "git tag", "git tag -l", "git tag --list 'v*'", "git push origin main", "git push", "git status",
            "git commit -m 'git tag later'", "npm install", "npm test", "npm publish --dry-run", "docker build .",
            "gh release list", "gh pr create", "cat scripts/deploy.sh", "python -m unittest", "echo npm publish",
        ]
        for cmd in allowed:
            self.assertEqual(self.run_cmd(cmd).returncode, 0, cmd)

    def test_chained_and_quoted_commands(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go**\n")
        for cmd in ("cd x && git tag v1", "npm test; npm publish", "npm test || docker push a/b", "(cd x; git tag v1)",
                    "echo hi | git tag v1", "FOO=1 git tag v1", "sudo docker push a/b", "bash -c 'git tag v1'",
                    'sh -c "cd x && npm publish"', "echo $(git tag v1)", "git tag v1\nnpm test"):
            self.assertEqual(self.run_cmd(cmd).returncode, 2, cmd)
        for cmd in ('echo "git tag"', "echo 'npm publish'", 'echo "a && git tag v1"', 'grep "docker push" Makefile',
                    "git commit -m \"release: git push --tags\"", 'echo "x"; echo "y"', "printf '%s' 'cargo publish'"):
            self.assertEqual(self.run_cmd(cmd).returncode, 0, cmd)

    def test_windows_and_powershell_forms(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go**\n")
        for cmd in ('& "C:\\Program Files\\Git\\cmd\\git.exe" tag v1', "git.exe push --tags", "npm.cmd publish",
                    ".\\deploy.ps1", "powershell -Command \"git tag v1\"", "pwsh -NoProfile -Command 'npm publish'",
                    "cmd /c git push --tags", "Invoke-Expression 'docker push a/b'", "iex \"cargo publish\"",
                    "cd C:\\x; if ($true) { git tag v1 }", "powershell -File scripts\\deploy.ps1"):
            self.assertEqual(self.run_cmd(cmd, tool="PowerShell").returncode, 2, cmd)
        for cmd in ('Write-Host "git tag v1"', "Write-Output 'npm publish'", "Get-Content .\\deploy.ps1", "git.exe status",
                    "Get-ChildItem C:\\Users"):
            self.assertEqual(self.run_cmd(cmd, tool="PowerShell").returncode, 0, cmd)

    def test_other_tools_are_never_blocked(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go**\n")
        for tool in ("Read", "Grep", "Glob", "Write", "Edit"):
            payload = json.dumps({"cwd": str(self.root), "tool_name": tool,
                                  "tool_input": {"command": "git tag v1", "file_path": str(self.root / "src.py")}})
            r = subprocess.run([sys.executable, str(GATE)], input=payload, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, tool)

    def test_qa_gate_off_overrides(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go**\n")
        self.assertEqual(self.run_cmd("git tag v1", env={"QA_GATE": "off"}).returncode, 0)
        self.assertEqual(self.run_cmd("git tag v1", env={"QA_GATE": "OFF"}).returncode, 0)

    def test_user_extended_release_commands(self):
        self.kickoff()
        self.summary("## Executive Verdict: **No-Go**\n")
        self.assertEqual(self.run_cmd("kubectl apply -f prod.yaml").returncode, 0)
        (self.art / "release-commands.txt").write_bytes(b"# my extras\r\n\r\n^kubectl\\s+apply\\b.*prod\r\n[bad(regex\r\n")
        self.assertEqual(self.run_cmd("kubectl apply -f prod.yaml").returncode, 2)
        self.assertEqual(self.run_cmd("kubectl apply -f dev.yaml").returncode, 0)
        self.assertEqual(self.run_cmd('echo "kubectl apply -f prod.yaml"').returncode, 0)

    def test_module_summaries_must_all_pass(self):
        self.kickoff()
        (self.art / "vault").mkdir()
        self.summary("## Executive Verdict: Go\n", "vault/05-summary-report.md")
        self.assertEqual(self.run_cmd("git tag v1").returncode, 0)
        (self.art / "auth").mkdir()
        self.summary("## Executive Verdict: No-Go\n", "auth/05-summary-report.md")
        r = self.run_cmd("git tag v1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("qa-artifacts/auth/05-summary-report.md", r.stderr)

    def test_malformed_json_still_fails_open_and_phase_gate_still_works(self):
        self.kickoff()
        r = subprocess.run([sys.executable, str(GATE)], input="not json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        (self.art / "01-test-plan.md").write_text("- **Status:** Draft\n", encoding="utf-8")
        payload = json.dumps({"cwd": str(self.root), "tool_name": "Write",
                              "tool_input": {"file_path": str(self.art / "02-test-matrix.md")}})
        r = subprocess.run([sys.executable, str(GATE)], input=payload, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Status: Draft", r.stderr)
        self.assertEqual(self.run_cmd("echo hi > qa-artifacts/02-test-matrix.md").returncode, 2)
        self.assertEqual(self.run_cmd("echo hi > qa-artifacts/00-kickoff.md").returncode, 0)


if __name__ == "__main__":
    unittest.main()
