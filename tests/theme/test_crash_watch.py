"""bbkos-crash-watch: which journal entries become an alert, and what it says."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dotfiles/bin/.local/lib"))
from bbkos_theme import crashwatch as C  # noqa: E402

ENV = "HOME=/home/me\nHYPRLAND_INSTANCE_SIGNATURE=live"


def crash(**kw):
    return {"MESSAGE_ID": C.COREDUMP, "COREDUMP_UID": "1000", "COREDUMP_PID": "42", "COREDUMP_COMM": "omanote",
            "COREDUMP_EXE": "/opt/omanote/bin/omanote", "COREDUMP_ENVIRON": ENV, **kw}


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.w = C.Watcher(uid=1000, home="/home/me", session="live", names={"figma-linux-next": "Figma"}.get)

    def test_a_crash(self):
        self.assertEqual(self.w.alert(crash(), 100), {"title": "omanote crashed", "body": "Click for the details.", "pid": "42"})

    def test_a_crash_loop_alerts_once_a_minute_per_program(self):
        self.assertTrue(self.w.alert(crash(), 100))
        self.assertIsNone(self.w.alert(crash(), 130))
        self.assertTrue(self.w.alert(crash(COREDUMP_EXE="/usr/bin/other"), 130))
        self.assertTrue(self.w.alert(crash(), 161))

    def test_other_users_and_test_sessions_are_ignored(self):
        self.assertIsNone(self.w.alert(crash(COREDUMP_UID="0"), 1))
        self.assertIsNone(self.w.alert(crash(COREDUMP_ENVIRON="HOME=/tmp/bbkos-shelltest-x"), 1))
        self.assertIsNone(self.w.alert(crash(COREDUMP_ENVIRON="HOME=/home/me\nHYPRLAND_INSTANCE_SIGNATURE=nested"), 1))
        self.assertIsNone(self.w.alert(crash(COREDUMP_EXE="/b/CMakeFiles/CMakeScratch/TryCompile-a1/cmTC_0a1b2"), 1))

    def test_fields_that_are_missing_or_binary(self):
        self.assertEqual(self.w.alert(crash(COREDUMP_EXE=None, COREDUMP_ENVIRON=[1, 2]), 1)["title"], "omanote crashed")
        self.assertIsNone(self.w.alert({"MESSAGE_ID": C.COREDUMP}, 1))
        self.assertIsNone(self.w.alert(crash(COREDUMP_PID="1; rm"), 1))

    def oom(self, unit, mid=None):
        return {"MESSAGE_ID": mid or C.OOMD_KILL, "_UID": "1000", "USER_UNIT": unit}

    def test_out_of_memory_names_the_app(self):
        a = self.w.alert(self.oom(r"app-Hyprland-figma\x2dlinux\x2dnext-fb808a42.scope"), 100)
        self.assertEqual(a["title"], "Memory ran out")
        self.assertIn("Figma", a["body"])
        self.assertIsNone(a["pid"])

    def test_out_of_memory_slices_and_the_crashes_it_causes(self):
        self.assertIsNone(self.w.alert(self.oom("app.slice"), 100))
        self.assertTrue(self.w.alert(self.oom("app-x-1234.scope", C.OOM_KILL), 100))
        self.assertIsNone(self.w.alert(crash(), 105))
        self.assertTrue(self.w.alert(crash(), 120))


if __name__ == "__main__":
    unittest.main()
