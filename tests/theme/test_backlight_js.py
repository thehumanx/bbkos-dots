"""components/Backlight.js under node gives the same numbers as brightness.py for every raw value and percent."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "dotfiles/quickshell/.config/quickshell/components/Backlight.js"
sys.path.insert(0, str(ROOT / "dotfiles/bin/.local/lib"))
from bbkos_theme import brightness as BR  # noqa: E402

MAXES = (400, 255, 96, 1000, 19393)


def js_tables():
    src = JS.read_text().replace(".pragma library", "")
    expr = ("JSON.stringify([" + ",".join(str(m) for m in MAXES) + "].map(mx => ({"
            "pct: Array.from({length: mx + 1}, (_, r) => toPercent(r, mx)),"
            "raw: Array.from({length: 102}, (_, p) => toRaw(p, mx)),"
            "step: [-5, -1, 1, 5].map(d => Array.from({length: mx - 1}, (_, i) => stepRaw(i + 2, mx, d)))})))")
    out = subprocess.run(["node", "-e", src + f"\nprocess.stdout.write({expr})"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def py_step(raw, mx, delta):
    target = BR.to_raw(BR.to_percent(raw, mx) + delta, mx)
    if delta > 0:
        target = max(target, min(raw + 1, mx))
    elif delta < 0:
        target = min(target, max(raw - 1, BR.FLOOR))
    return target


@unittest.skipUnless(shutil.which("node"), "node not installed")
class BacklightJsTest(unittest.TestCase):
    def test_same_as_python(self):
        for mx, t in zip(MAXES, js_tables()):
            self.assertEqual(t["pct"], [BR.to_percent(r, mx) for r in range(mx + 1)], mx)
            self.assertEqual(t["raw"], [BR.to_raw(p, mx) for p in range(102)], mx)
            for d, row in zip((-5, -1, 1, 5), t["step"]):
                self.assertEqual(row, [py_step(r, mx, d) for r in range(2, mx + 1)], (mx, d))

    def test_step_matches_brightness_step(self):
        # py_step above is a copy of the backlight branch of brightness.step: keep them in step.
        import inspect
        self.assertIn("target = max(target, min(raw + 1, mx))", inspect.getsource(BR.step))
        self.assertIn("target = min(target, max(raw - 1, FLOOR))", inspect.getsource(BR.step))


if __name__ == "__main__":
    unittest.main()
