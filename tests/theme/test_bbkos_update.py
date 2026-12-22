"""bbkos-update warns before a Qt upgrade that comes without a rebuilt Quickshell (2026-12-01: Qt 6.12.1 arrived alone and
the shell ran on a Qt it was not built for). Fake checkupdates, yay and helpers first in PATH; nothing is upgraded."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

UPDATE = Path(__file__).resolve().parents[2] / "dotfiles/bin/.local/bin/bbkos-update"
QT = "qt6-base 6.12.1-2 -> 6.12.2-1\n"


class UpdateTest(unittest.TestCase):
    def run_update(self, pending, answers="\n\n"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = Path(tmp.name)
        scripts = {"checkupdates": f"cat <<'EOF'\n{pending}EOF", "yay": "echo YAY-RAN", "bbkos-kernel-notes": "cat >/dev/null"}
        for name in ("checkupdates", "yay", "bbkos-kernel-notes", "bbkos-progress", "bbkos-check", "qs"):
            (fake / name).write_text("#!/bin/sh\n" + scripts.get(name, ":") + "\n")
            (fake / name).chmod(0o755)
        env = {**os.environ, "PATH": f"{fake}:/usr/bin:/bin", "HOME": tmp.name}
        return subprocess.run(["bash", str(UPDATE)], input=answers, env=env, capture_output=True, text=True, timeout=30).stdout

    def test_qt_without_quickshell_warns_and_enter_waits(self):
        out = self.run_update(QT)
        self.assertIn("Quickshell", out)
        self.assertNotIn("YAY-RAN", out)

    def test_qt_without_quickshell_can_be_continued(self):
        self.assertIn("YAY-RAN", self.run_update(QT, "y\n\n"))

    def test_qt_with_quickshell_does_not_ask(self):
        out = self.run_update(QT + "quickshell 0.3.2-1 -> 0.3.2-2\n")
        self.assertIn("YAY-RAN", out)
        self.assertNotIn("Quickshell", out)

    def test_other_updates_do_not_ask(self):
        self.assertIn("YAY-RAN", self.run_update("fish 4.1-1 -> 4.2-1\n"))


if __name__ == "__main__":
    unittest.main()
