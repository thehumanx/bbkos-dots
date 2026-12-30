"""The active card's styles (stage.activeStyle, modules/stage/ActiveMark.qml, docs/modules/stage.md "Active card"): the
space the rail reserves is the same in every style, the mark follows the group in front, and it goes with its card. The
nested Hyprland gets a headless output, since its hidden window draws no frames and the mark would never move."""
import json
import subprocess
import time
import unittest

from tests.shell import harness
from tests.shell.harness import skip_unless_session
from tests.shell.test_groups import _restart_shell

STYLES = ("outline", "liquid", "arrow", "pullout")


@skip_unless_session()
class ActiveCardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shell = harness.TestShell().start(settings={"stage": {"order": "opened", "activeStyle": "liquid"}})
        cls.addClassCleanup(cls.shell.stop)
        cls.hc("output", "create", "headless", "SHOT")
        cls.ev('hl.monitor({output="SHOT",mode="1920x1200@60",position="0x0",scale=1.0666667})')
        for m in json.loads(cls.hc("-j", "monitors")):
            if m["name"] != "SHOT":
                cls.ev(f'hl.monitor({{output="{m["name"]}",disabled=true}})')
        cls.ev("hl.config({general={gaps_out=20,border_size=2}})")         # the built-in settings, which the shell reckons with
        for name, ws in (("markA", "1"), ("markB", "name:1-2"), ("markC", "name:1-3")):
            cls.ev(f'hl.exec_cmd("kitty --class {name} -o background=#c04020 -e sleep 600", {{ workspace = "{ws} silent" }})')
        time.sleep(1)
        cls.ev('hl.dispatch(hl.dsp.focus({workspace="1"}))')      # the new output came up on a desktop of its own
        cls.wait(lambda s: s["cards"] == 3)

    @classmethod
    def hc(cls, *args):
        return subprocess.run(["hyprctl", *args], env=cls.shell._env(), capture_output=True, text=True, timeout=5).stdout.strip()

    @classmethod
    def ev(cls, lua):
        out = cls.hc("eval", lua)
        if out != "ok":
            raise AssertionError(f"{lua}: {out}")

    @classmethod
    def wait(cls, ok, t=10):
        end = time.monotonic() + t
        while True:
            s = [x for x in json.loads(cls.shell.ipc("stage", "status"))["screens"] if x["screen"] == "SHOT"]
            if s and ok(s[0]):
                return s[0]
            if time.monotonic() > end:
                raise AssertionError(f"not reached: {s and s[0]['active']}")
            time.sleep(0.1)

    def go(self, ws):
        self.ev(f'hl.dispatch(hl.dsp.focus({{workspace="{ws}"}}))')

    def card(self, s, ws):
        return [c for c in s["cardRects"] if c["workspace"] == ws][0]

    def window(self, cls):
        return [c for c in json.loads(self.hc("-j", "clients")) if c["class"] == cls][0]

    def test_1_reserved_space_is_the_same_in_every_style(self):
        self.go("1")
        at = {}
        for style in STYLES:
            self.shell.set("stage.activeStyle", style)
            self.wait(lambda s: s["active"]["style"] == style and s["active"]["card"] == "1")
            time.sleep(0.3)
            at[style] = self.window("markA")["at"]
        self.assertEqual(len({tuple(v) for v in at.values()}), 1, at)
        self.shell.set("stage.activeStyle", "liquid")

    def test_2_mark_follows_the_group_in_front(self):
        self.shell.set("stage.activeStyle", "liquid")
        for ws, cls in (("name:1-3", "markC"), ("name:1-2", "markB"), ("1", "markA")):
            self.go(ws)
            name = ws.removeprefix("name:")
            s = self.wait(lambda s: s["active"]["card"] == name and not s["active"]["moving"] and s["active"]["grow"] == 1)
            a, c = s["active"], self.card(s, name)
            self.assertAlmostEqual(a["end"] - a["start"], c["height"], places=1)
            self.assertTrue(a["shown"] and a["joins"])
            self.assertEqual(a["window"], self.window(cls)["address"])
            self.assertAlmostEqual(a["edge"], self.window(cls)["at"][0], delta=0.5)

    def test_3_mark_goes_with_its_card_and_no_warnings(self):
        self.go("name:1-3")
        self.wait(lambda s: s["active"]["card"] == "1-3")
        self.ev(f'hl.dispatch(hl.dsp.window.close({{window="address:{self.window("markC")["address"]}"}}))')
        self.go("1")
        self.wait(lambda s: s["cards"] == 2 and s["active"]["card"] == "1" and not s["active"]["moving"])
        self.assertEqual([l for l in harness.unexpected_warnings(self.shell.log()) if '"mark' not in l], [])      # the test's app ids have no icon

    def join_pixel(self):
        """The screen's colour between the marked card and its window."""
        a = self.wait(lambda s: s["active"]["shown"] and not s["active"]["moving"] and s["active"]["grow"] == 1)["active"]
        png = str(self.shell.home / "join.png")
        subprocess.run(["grim", "-o", "SHOT", png], env=self.shell._env(), check=True, timeout=10)
        x, y = round((a["edge"] - 8) * 16 / 15), round((self.origin + (a["start"] + a["end"]) / 2) * 16 / 15)
        out = subprocess.run(["magick", png, "-format", f"%[hex:p{{{x},{y}}}]", "info:"], capture_output=True, text=True, timeout=10).stdout
        return out[:6].lower()

    def test_4_join_has_the_windows_colour_also_after_a_restart_and_a_resize(self):
        self.go("1")
        s = self.wait(lambda s: s["active"]["card"] == "1")
        type(self).origin = self.card(s, "1")["y"] - s["active"]["start"]
        time.sleep(1)
        self.assertEqual(self.join_pixel(), "c04020")
        _restart_shell(self.shell)
        self.wait(lambda s: s["active"]["card"] == "1")
        time.sleep(2)
        self.assertEqual(self.join_pixel(), "c04020", "after a restart")
        self.ev("hl.config({general={gaps_out=40}})")             # the window changes size; nothing is switched
        self.ev("hl.config({general={gaps_out=20}})")
        time.sleep(1)
        self.assertEqual(self.join_pixel(), "c04020", "after a resize")


if __name__ == "__main__":
    unittest.main()
