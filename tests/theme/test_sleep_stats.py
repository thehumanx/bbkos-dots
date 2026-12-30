"""bbkos-sleep-stats: the battery used while the laptop slept."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dotfiles/bin/.local/lib"))
from bbkos_theme import render, settings, sleepstats as S  # noqa: E402

BIN = ROOT / "dotfiles/bin/.local/bin/bbkos-sleep-stats"


def reading(t, energy, ac=0, full=50_000_000):
    return {"time": t, "energy": energy, "full": full, "ac": ac}


class ResultTest(unittest.TestCase):
    def test_used(self):
        r = S.result(reading(1000, 40_000_000), reading(1000 + 36000, 38_000_000), hibernated=True)
        self.assertEqual((r["seconds"], r["percent"], r["wh"], r["watts"], r["charged"], r["hibernated"]),
                         (36000, 4.0, 2.0, 0.2, False, True))

    def test_the_charger_makes_it_unmeasurable(self):
        for a, b in ((reading(0, 40, 1), reading(3600, 39)), (reading(0, 40), reading(3600, 39, 1)), (reading(0, 40), reading(3600, 45))):
            r = S.result(a, b, False)
            self.assertTrue(r["charged"])
            self.assertIsNone(r["percent"])

    def test_too_short_or_nonsense_is_dropped(self):
        self.assertIsNone(S.result(reading(0, 40), reading(59, 40), False))
        self.assertIsNone(S.result(reading(100, 40), reading(50, 40), False))
        self.assertIsNone(S.result(reading(0, 40, full=0), reading(3600, 40), False))


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.ps, self.state = self.d / "ps", self.d / "state"
        (self.ps / "BAT0").mkdir(parents=True)
        (self.ps / "ADP1").mkdir()
        (self.ps / "BAT0/type").write_text("Battery\n")
        (self.ps / "ADP1/type").write_text("Mains\n")
        (self.ps / "ADP1/online").write_text("0\n")
        (self.ps / "BAT0/energy_full").write_text("50000000\n")
        (self.d / "journalctl").write_text("#!/bin/sh\necho 'PM: hibernation: hibernation entry'\n")
        (self.d / "journalctl").chmod(0o755)
        self.energy(40_000_000)

    def energy(self, v):
        (self.ps / "BAT0/energy_now").write_text(f"{v}\n")

    def run_it(self, *args):
        env = {"PATH": f"{self.d}:/usr/bin:/bin", "HOME": str(self.d), "XDG_STATE_HOME": str(self.state),
               "BBKOS_POWER_SUPPLY": str(self.ps), "BBKOS_SLEEP_SETTLE": "0"}
        return subprocess.run([str(BIN), *args], env=env, capture_output=True, text=True, timeout=10)

    def age(self, seconds):
        p = self.state / "bbkos/sleep-before"
        t, rest = p.read_text().split(" ", 1)
        p.write_text(f"{int(t) - seconds} {rest}")

    def test_a_night(self):
        self.assertEqual(self.run_it("before").returncode, 0)
        self.age(36000)
        self.energy(38_500_000)
        r = self.run_it("after")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((self.state / "bbkos/sleep.json").read_text())
        self.assertEqual((d["last"]["percent"], d["last"]["hibernated"], len(d["history"])), (3.0, True, 1))
        self.assertFalse((self.state / "bbkos/sleep-before").exists())
        self.assertIn("3.0%", self.run_it("show").stdout)
        self.assertEqual(self.run_it("after").returncode, 0)              # no reading before: nothing is added
        self.assertEqual(len(json.loads((self.state / "bbkos/sleep.json").read_text())["history"]), 1)

    def test_history_is_capped_and_a_damaged_file_starts_again(self):
        (self.state / "bbkos").mkdir(parents=True)
        f = self.state / "bbkos/sleep.json"
        for start in ("{broken", json.dumps({"history": [{"time": i} for i in range(80)]})):
            f.write_text(start)
            self.run_it("before")
            self.age(7200)
            self.run_it("after")
            self.assertLessEqual(len(json.loads(f.read_text())["history"]), 60)
            self.assertEqual(json.loads(f.read_text())["last"]["seconds"] // 60, 120)

    def test_nothing_to_show(self):
        self.assertIn("No sleep", self.run_it("show").stdout)


class HypridleTest(unittest.TestCase):
    def test_both_configs_measure_and_still_lock(self):
        static = (ROOT / "dotfiles/hypr/.config/hypr/hypridle.conf").read_text()
        for conf in (static, render.render_hypridle(settings.DEFAULTS)):
            before = next(l for l in conf.splitlines() if "before_sleep_cmd" in l)
            after = next(l for l in conf.splitlines() if "after_sleep_cmd" in l)
            self.assertIn("bbkos-sleep-stats before & loginctl lock-session", before)
            self.assertIn("loginctl lock-session; bbkos-sleep-stats after", after)


if __name__ == "__main__":
    unittest.main()
