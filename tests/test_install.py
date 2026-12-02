"""Tests for scripts/install.py (stdlib unittest)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INSTALL = REPO / "scripts" / "install.py"


class InstallTests(unittest.TestCase):
    def run_install(self, *extra):
        with tempfile.TemporaryDirectory() as td:
            return subprocess.run([sys.executable, str(INSTALL), "--target", td, "--dry-run", *extra],
                                  capture_output=True, text=True)

    def test_prints_gate_hook_path(self):
        r = self.run_install()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("qa-gate.py", r.stdout)
        self.assertTrue((REPO / "scripts" / "qa-gate.py").exists())

    def test_no_hint_without_lifecycle(self):
        r = self.run_install("--exclude", "qa-lifecycle")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("qa-gate.py", r.stdout)


if __name__ == "__main__":
    unittest.main()
