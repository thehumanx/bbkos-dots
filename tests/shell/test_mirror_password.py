"""The phone mirror's "Copy password" button (PageNetwork.qml) must not leave the password in the clipboard history: its
own command is run in the nested session, then bbkos-clip-store is asked to store that clipboard, as cliphist.service does."""
import re
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests.shell import harness
from tests.shell.harness import TestShell, skip_unless_session

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "dotfiles/quickshell/.config/quickshell/modules/settings/PageNetwork.qml"
STORE = ROOT / "dotfiles/bin/.local/bin/bbkos-clip-store"


@skip_unless_session()
class MirrorPasswordTest(unittest.TestCase):
    def test_copied_password_can_be_pasted_but_is_not_in_the_history(self):
        shell = TestShell().start()
        self.addCleanup(shell.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = Path(tmp.name) / "bbkos-mirror"
        fake.write_text("#!/bin/sh\nprintf mirror-pass\n")
        fake.chmod(0o755)
        env = shell._env()
        env["PATH"] = f"{tmp.name}:{env['PATH']}"
        command = re.search(r'\["sh", "-c", "(bbkos-mirror password[^"]*)"\]', PAGE.read_text()).group(1)

        def run(args, **kw):
            return subprocess.run(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, **kw).stdout
        # wl-copy stays behind to serve the clipboard: without a pipe on its output, run() returns
        subprocess.run(["sh", "-c", command], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        time.sleep(0.3)
        self.assertEqual(run(["wl-paste", "-n"]), b"mirror-pass")
        run(["bash", str(STORE), "text"], input=b"mirror-pass")
        self.assertNotIn(b"mirror-pass", run(["cliphist", "list"]))


if __name__ == "__main__":
    unittest.main()
