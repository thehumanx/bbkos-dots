"""The Alt+Tab strip (modules/switcher; docs/specs/2026-12-24-alt-tab-previews-design.md) with the generated Alt+Tab Lua and
the stage groups code in the nested Hyprland: hold, step, release, click, a reload while held, foreign events. Real keys are
not pressed: the Lua functions the binds call are."""
import json
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

from tests.shell import harness
from tests.shell.harness import skip_unless_session

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "dotfiles/bin/.local/lib"))
from bbkos_theme import keybinds as K  # noqa: E402


@skip_unless_session()
class SwitcherTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shell = harness.TestShell().start()
        cls.addClassCleanup(cls.shell.stop)
        for cls_name, ws in (("swA", "1"), ("swB", "name:1-2"), ("swC", "name:1-2"), ("swD", "2")):
            cls.hc("eval", 'hl.exec_cmd("kitty --class %s -e sleep 600", { workspace = "%s silent" })' % (cls_name, ws))
            end = time.monotonic() + 10
            while cls_name not in cls.addresses() and time.monotonic() < end:
                time.sleep(0.1)
        cls.load()

    @classmethod
    def load(cls):
        state = os.path.join(str(cls.shell.home), "groups.state")
        Path(state).write_text("split 1\n")
        binds = Path(cls.shell.home) / "binds.lua"
        binds.write_text(K.render_lua([{
            "id": "x", "keys": {"mods": ["ALT"], "key": "Tab"}, "enabled": True,
            "action": {"type": "dispatch", "name": "window.cycle", "args": {"direction": "next"}},
            "flags": {"locked": False, "repeating": False, "mouse": False}}]))
        cls.lua(f'BBKOS_GROUPS_STATE_FILE = "{state}"; dofile("{REPO}/dotfiles/hypr/.config/hypr/bbkos-groups.lua"); dofile("{binds}")')

    @classmethod
    def hc(cls, *args):
        return subprocess.run(["hyprctl", *args], env=cls.shell._env(), capture_output=True, text=True, timeout=5).stdout.strip()

    @classmethod
    def lua(cls, text):
        out = cls.hc("eval", text)
        if out != "ok":
            raise AssertionError(f"{text}: {out}")

    @classmethod
    def addresses(cls):
        return {c["class"]: c["address"] for c in json.loads(cls.hc("-j", "clients"))}

    def status(self):
        return json.loads(self.shell.ipc("switcher", "status"))

    def wait(self, check, what):
        end = time.monotonic() + 5
        while time.monotonic() < end:
            got = self.status()
            if check(got):
                return got
            time.sleep(0.1)
        self.fail(f"{what}: {got}")

    def front(self):
        return json.loads(self.hc("-j", "activeworkspace"))["name"]

    def setUp(self):
        self.lua('bbkos_cycle_end()')
        self.lua('hl.dispatch(hl.dsp.focus({ window = "address:%s" }))' % self.addresses()["swA"])
        time.sleep(0.4)
        self.assertEqual(self.front(), "1")

    def test_hold_shows_a_card_per_group_and_release_switches_once(self):
        self.lua("bbkos_cycle(1)")
        got = self.wait(lambda s: s["open"], "strip did not open")
        self.assertEqual([(c["workspace"], c["windows"]) for c in got["cards"]], [("1", 1), ("1-2", 2)])   # not desktop 2's
        self.assertIn(got["cards"][1]["caption"], ("swB + swC", "swC + swB"))
        self.assertEqual((got["index"], self.front()), (1, "1"))
        self.lua("bbkos_cycle(1)")
        self.wait(lambda s: s["index"] == 0, "highlight did not come round")
        self.lua("bbkos_cycle(1) bbkos_cycle_end()")
        self.wait(lambda s: not s["open"], "strip did not close")
        self.assertEqual(self.front(), "1-2")

    def test_tap_switches_without_the_strip(self):
        self.lua("bbkos_cycle(1) bbkos_cycle_end()")
        time.sleep(0.4)
        self.assertEqual((self.status()["open"], self.front()), (False, "1-2"))

    def test_click_switches_at_once(self):
        self.lua("bbkos_cycle(1)")
        self.wait(lambda s: s["open"], "strip did not open")
        self.lua("bbkos_cycle(1)")                               # highlight back on the front card; the click wins
        self.shell.ipc("switcher", "click", "1")
        self.wait(lambda s: not s["open"], "strip did not close")
        self.assertEqual(self.front(), "1-2")
        self.lua("bbkos_cycle_end()")
        self.assertEqual(self.front(), "1-2")

    def rail_click(self, cls):
        self.shell.ipc("stage", "click", self.addresses()[cls])
        time.sleep(0.5)
        return json.loads(self.hc("-j", "activewindow"))["class"]

    def test_rail_click_on_the_window_in_front_goes_back(self):
        # Owner, 2026-12-24: as Vivaldi does with the open tab. Again and again it goes to and fro.
        self.assertEqual(self.rail_click("swB"), "swB")
        self.assertEqual(self.rail_click("swB"), "swA")
        self.assertEqual(self.rail_click("swA"), "swB")
        # The other window of the group in front is not the one in use: a click on its row still goes to it.
        self.assertEqual(self.rail_click("swC"), "swC")
        self.assertEqual(self.rail_click("swC"), "swA")

    def test_reload_while_held_closes_the_strip(self):
        self.lua("bbkos_cycle(1)")
        self.wait(lambda s: s["open"], "strip did not open")
        self.hc("reload")
        self.wait(lambda s: not s["open"], "strip stayed after a reload")
        self.load()

    def test_foreign_events_do_nothing(self):
        for text in ("hello", "bbkos-switcher>open>9>1|0xabc", "bbkos-switcher>select>2"):
            self.lua(f'hl.dispatch(hl.dsp.event("{text}"))')
        time.sleep(0.3)
        self.assertFalse(self.status()["open"])

    def test_no_warnings(self):
        self.lua("bbkos_cycle(1)")
        self.wait(lambda s: s["open"], "strip did not open")
        time.sleep(0.5)
        self.lua("bbkos_cycle_end()")
        # The test windows' made-up classes have no icon (the rail logs the same); a real app has one.
        self.assertEqual([l for l in harness.unexpected_warnings(self.shell.log())
                          if not re.search(r'Could not load icon "sw[A-D]\?', l)], [])


if __name__ == "__main__":
    unittest.main()
