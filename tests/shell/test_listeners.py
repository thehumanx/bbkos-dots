"""The shell's long-running helpers (charger, camera, VPN) come back when they die: killed in the test shell, each must be
running again a few seconds later (components/Listener.qml). Until 2026-12-22 they stayed dead until a shell restart."""
import os
import signal
import time
import unittest
from pathlib import Path

from tests.shell import harness
from tests.shell.harness import TestShell, skip_unless_session

HELPERS = {"charger": "udevadm monitor --kernel", "camera": "inotifywait -m -q -e open,close", "vpn": "tailscale debug watch-ipn"}


@skip_unless_session()
class ListenerTest(unittest.TestCase):
    def helpers(self) -> dict:
        """{name: pid} of the helpers running with the test home."""
        out = {}
        for pid in harness.processes_with_home(str(self.shell.home)):
            try:
                cmd = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
            except OSError:
                continue
            for name, start in HELPERS.items():
                if start in cmd and not cmd.startswith("sh "):
                    out[name] = pid
        return out

    def wait(self, ready, timeout=8.0) -> dict:
        end = time.monotonic() + timeout
        while True:
            now = self.helpers()
            if ready(now) or time.monotonic() > end:
                return now
            time.sleep(0.2)

    def test_killed_helpers_come_back(self):
        self.shell = TestShell().start()
        self.addCleanup(self.shell.stop)
        before = self.wait(lambda n: "charger" in n and "camera" in n)
        self.assertLessEqual({"charger", "camera"}, set(before))       # vpn: only where Tailscale runs
        for pid in before.values():
            os.kill(pid, signal.SIGKILL)
        after = self.wait(lambda n: set(n) == set(before) and not set(n.values()) & set(before.values()))
        self.assertEqual(set(after), set(before))
        self.assertEqual(harness.unexpected_warnings(self.shell.log()), [])


if __name__ == "__main__":
    unittest.main()
