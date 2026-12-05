"""bbkos-check: Quickshell built against an older Qt (BBKOS_CHECK_ONLY=qtbuild, log text from BBKOS_QS_LOG).

Quickshell uses Qt's private API, so it must run on the Qt it was built with; Arch rebuilds it after every Qt update, and until
that rebuild arrives (and Quickshell restarts) it warns at start. 2026-12-05: Qt 6.12.1 ran under a quickshell built on 6.12.0
for a day while bbkos-check said "all checks passed"."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "dotfiles/bin/.local/bin/bbkos-check"
WARN = ("\x1b[33m  WARN\x1b[0m: \x1b[31mQuickshell was built against Qt 6.12.0 but the system has updated to Qt 6.12.1 without "
        "rebuilding the package. This is likely to cause crashes, so the quickshell package must be rebuilt.\n")


class QtBuildCheckTest(unittest.TestCase):
    def run_check(self, log_text):
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
            f.write(log_text)
        self.addCleanup(os.unlink, f.name)
        env = {**os.environ, "BBKOS_CHECK_ONLY": "qtbuild", "BBKOS_QS_LOG": f.name}
        return subprocess.run(["bash", str(CHECK)], env=env, capture_output=True, text=True, timeout=30)

    def test_mismatch_fails_with_both_versions_and_what_to_do(self):
        r = self.run_check("\x1b[32m  INFO\x1b[0m: Launching config\n" + WARN)
        self.assertEqual(r.returncode, 1, r.stdout)
        line = next(l for l in r.stdout.splitlines() if "FAIL" in l)
        self.assertIn("Qt 6.12.0", line)
        self.assertIn("Qt 6.12.1", line)
        self.assertIn("restart", r.stdout)

    def test_matching_build_passes(self):
        r = self.run_check("\x1b[32m  INFO\x1b[0m: Launching config\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("ok    quickshell runs on the Qt it was built with", r.stdout)


if __name__ == "__main__":
    unittest.main()
