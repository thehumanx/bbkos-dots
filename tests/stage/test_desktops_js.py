"""The bar's desktop list (modules/bar/Desktops.js; stage groups, docs/specs/2026-12-22-stage-groups-design.md): one number
per desktop that has any group, lit when one of its groups is focused or active. Run under node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

DESKTOPS = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell/modules/bar/Desktops.js"


def js(expr):
    src = DESKTOPS.read_text().replace(".pragma library", "", 1)
    out = subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(" + expr + "))"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


def ws(name, focused=False, active=False):
    return {"name": name, "focused": focused, "active": active}


@unittest.skipUnless(shutil.which("node"), "node not installed")
class DesktopsTest(unittest.TestCase):
    def test_groups_count_toward_their_desktop(self):
        got = js("desktops(" + json.dumps([ws("1"), ws("1-2", focused=True, active=True), ws("2")]) + ")")
        self.assertEqual(got, [{"n": 1, "focused": True, "active": True}, {"n": 2, "focused": False, "active": False}])

    def test_desktop_shows_when_only_a_named_group_is_left(self):
        got = js("desktops(" + json.dumps([ws("3"), ws("1-2")]) + ")")
        self.assertEqual([d["n"] for d in got], [1, 3])

    def test_special_and_other_names_are_ignored(self):
        got = js("desktops(" + json.dumps([ws("special:magic"), ws("foo"), ws("0"), ws("2-1"), ws("10")]) + ")")
        self.assertEqual([d["n"] for d in got], [10])

    def test_desktop_of(self):
        self.assertEqual([js(f'desktopOf("{n}")') for n in ["1", "1-2", "12-10", "x", "1-1", "special:a"]],
                         [1, 1, 12, None, None, None])


if __name__ == "__main__":
    unittest.main()
