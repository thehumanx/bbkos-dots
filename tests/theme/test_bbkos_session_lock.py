"""bbkos-session-lock: the lock at session start. A lock that cannot start must not leave an open desktop after the
automatic login, and must not throw the owner out again and again either. bbkos-lock, hyprctl and uwsm are fakes: the
lock fake follows a script of outcomes, one word per start."""
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "dotfiles/bin/.local/bin/bbkos-session-lock"
# ok: locks, then the password unlocks it. fail: ends at once, never locked. crash-after: unlocked, then a crash on the
# way out. quits: ends without an error, never locked. died: locked, then the lock screen dies and the session stays locked. hang: runs but never locks.
LOCK = """#!/bin/sh
cd "$FAKE"; echo x >> starts
n=$(wc -l < starts); what=$(cut -d' ' -f"$n" plan); [ -n "$what" ] || what=fail
case $what in
    ok) echo true > locked; sleep 0.4; echo false > locked ;;
    crash-after) echo true > locked; sleep 0.4; echo false > locked; exit 139 ;;
    died) echo true > locked; sleep 0.4; exit 139 ;;
    hang) sleep 5 ;;
    quits) exit 0 ;;
    fail) exit 1 ;;
esac
"""


class SessionLockTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, body in (("bbkos-lock", LOCK), ("hyprctl", '#!/bin/sh\ncat "$FAKE/locked"\n'),
                           ("uwsm", '#!/bin/sh\necho "$@" >> "$FAKE/uwsm.log"\n'), ("notify-send", '#!/bin/sh\necho "$@" >> "$FAKE/notes"\n'),
                           ("pgrep", "#!/bin/sh\nexit 1\n")):   # never look at the real screen
            (self.dir / name).write_text(body)
            (self.dir / name).chmod(0o755)

    def run_plan(self, plan, locked="false"):
        (self.dir / "plan").write_text(plan + "\n")
        (self.dir / "locked").write_text(locked + "\n")
        (self.dir / "starts").write_text("")
        subprocess.run(["bash", str(SCRIPT)], timeout=30, check=True, capture_output=True,
                       env={"PATH": f"{self.dir}:/usr/bin:/bin", "FAKE": str(self.dir), "HOME": str(self.dir),
                            "BBKOS_SESSION_LOCK_MARK": str(self.dir / "mark"), "BBKOS_SESSION_LOCK_WAIT": "2",
                            "BBKOS_SESSION_LOCK_PAUSE": "0.1"})
        return len((self.dir / "starts").read_text().split())

    def ended(self):
        f = self.dir / "uwsm.log"
        return f.read_text().split() if f.exists() else []

    def test_normal_unlock(self):
        self.assertEqual(self.run_plan("ok"), 1)
        self.assertEqual(self.ended(), [])

    def test_a_failed_start_is_tried_again(self):
        self.assertEqual(self.run_plan("fail ok"), 2)
        self.assertEqual(self.ended(), [])

    def test_a_lock_that_quits_without_locking_is_a_failure(self):
        self.assertEqual(self.run_plan("quits ok"), 2)
        self.assertEqual(self.ended(), [])

    def test_three_failures_go_back_to_the_password_login(self):
        self.assertEqual(self.run_plan("fail fail fail"), 3)
        self.assertEqual(self.ended(), ["stop"])

    def test_after_that_login_the_desktop_stays_and_says_so(self):
        self.run_plan("fail fail fail")
        self.run_plan("fail fail fail")                       # the password was just typed at the login screen
        self.assertEqual(self.ended(), ["stop"])              # not a second time: that would be a login loop
        self.assertIn("lock screen", (self.dir / "notes").read_text())

    def test_a_crash_after_unlocking_is_not_a_failure(self):
        self.assertEqual(self.run_plan("crash-after"), 1)
        self.assertEqual(self.ended(), [])

    def test_a_lock_screen_that_dies_locked_is_started_again(self):
        self.assertEqual(self.run_plan("died ok"), 2)
        self.assertEqual(self.ended(), [])

    def test_a_lock_that_hangs_without_locking_goes_back_to_the_login(self):
        self.assertEqual(self.run_plan("hang"), 1)
        self.assertEqual(self.ended(), ["stop"])

    def test_an_unclear_answer_never_ends_the_session(self):
        # e.g. a Hyprland update that changes `hyprctl locked`
        self.run_plan("fail fail fail", locked="unknown request")
        self.assertEqual(self.ended(), [])


if __name__ == "__main__":
    unittest.main()
