"""Stage groups in Hyprland (dotfiles/hypr/.config/hypr/bbkos-groups.lua; docs/specs/2026-12-22-stage-groups-design.md),
in a hidden nested Hyprland with no shell: a new window opens alone, merge, take out, closing a group's last window,
bursts, floating windows and a config reload. Every window is a `kitty` running `sleep`."""
import json
import re
import os
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests.shell import harness
from tests.shell.harness import skip_unless_session

REPO = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).with_name("hyprland-groups-test.lua")


class Nested:
    """A hidden nested Hyprland with the groups config and its own state file."""

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="bbkos-groups-test-")
        self.state = os.path.join(self.tmp, "groups.state")
        focused = harness._active_window()
        harness._rule_hidden()
        env = dict(os.environ, BBKOS_REPO=str(REPO), BBKOS_GROUPS_STATE=self.state)
        self.proc = subprocess.Popen(["Hyprland", "-c", str(CONFIG)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     stdin=subprocess.DEVNULL, start_new_session=True, env=env)
        end = time.monotonic() + harness.READY_S
        inst = None
        while time.monotonic() < end and not (harness._window_of(self.proc.pid) and (inst := harness._instance_of(self.proc.pid))):
            time.sleep(0.1)
        harness._hide(self.proc.pid, focused)
        if not inst:
            self.stop()
            raise RuntimeError("nested Hyprland did not start")
        wl, sig = inst
        self.env = dict(os.environ, WAYLAND_DISPLAY=wl, HYPRLAND_INSTANCE_SIGNATURE=sig, BBKOS_REPO=str(REPO),
                        BBKOS_GROUPS_STATE=self.state)
        self.env.pop("DISPLAY", None)

    def stop(self):
        harness._kill_group(self.proc.pid)

    def hc(self, *args):
        r = subprocess.run(["hyprctl", *args], env=self.env, capture_output=True, text=True, timeout=5)
        return (r.stdout or r.stderr).strip()

    def j(self, *args):
        return json.loads(self.hc("-j", *args))

    def eval(self, lua):
        out = self.hc("eval", lua)
        if out != "ok":
            raise AssertionError(f"hyprctl eval {lua!r}: {out}")

    def open(self, cls, rules=None):
        self.eval(f'hl.exec_cmd("kitty --class {cls} -e sleep 600"' + (f", {rules}" if rules else "") + ")")
        return self.wait_window(cls)

    def clients(self, cls=None):
        return [c for c in self.j("clients") if cls is None or c["class"] == cls]

    def wait_window(self, cls, count=1, t=10):
        end = time.monotonic() + t
        while time.monotonic() < end:
            found = self.clients(cls)
            if len(found) >= count:
                time.sleep(0.4)                            # let the open_early move and any follow settle
                return self.clients(cls)[0] if count == 1 else self.clients(cls)
            time.sleep(0.1)
        raise AssertionError(f"no window of class {cls}")

    def ws(self, cls):
        return sorted(c["workspace"]["name"] for c in self.clients(cls))

    def active(self):
        return self.j("activeworkspace")["name"]

    def workspaces(self):
        return sorted(w["name"] for w in self.j("workspaces"))

    def close(self, cls):
        for c in self.clients(cls):
            os.kill(c["pid"], signal.SIGTERM)
        end = time.monotonic() + 5
        while self.clients(cls) and time.monotonic() < end:
            time.sleep(0.1)
        time.sleep(0.4)


@skip_unless_session()
class GroupsTest(unittest.TestCase):
    def setUp(self):
        self.h = Nested()
        self.addCleanup(self.h.stop)

    def test_new_window_opens_alone(self):
        self.h.open("probeA")
        self.h.open("probeB")
        self.assertEqual(self.h.ws("probeA"), ["1"])
        self.assertEqual(self.h.ws("probeB"), ["1-2"])
        self.assertEqual(self.h.active(), "1-2")

    def test_floating_window_stays(self):
        self.h.open("probeA")
        self.h.open("probeF", "{ float = true }")
        self.assertEqual(self.h.ws("probeF"), ["1"])
        self.assertEqual(self.h.workspaces(), ["1"])

    def test_burst_gets_distinct_groups(self):
        self.h.open("probeA")
        self.h.eval('hl.exec_cmd("kitty --class probeE -e sleep 600"); hl.exec_cmd("kitty --class probeE -e sleep 600")')
        self.h.wait_window("probeE", count=2)
        self.assertEqual(self.h.ws("probeE"), ["1-2", "1-3"])

    def test_merge(self):
        self.h.open("probeA")
        self.h.open("probeB")
        self.h.eval('bbkos_group_merge("1-2", "1")')
        time.sleep(0.5)
        self.assertEqual(self.h.ws("probeB"), ["1"])
        self.assertEqual(self.h.active(), "1")
        self.assertNotIn("1-2", self.h.workspaces())

    def test_take_out(self):
        self.h.open("probeA")
        b = self.h.open("probeB")
        self.h.eval('bbkos_group_merge("1-2", "1")')
        time.sleep(0.5)
        self.h.eval(f'bbkos_group_take_out("{b["address"]}")')
        time.sleep(0.5)
        self.assertEqual(self.h.ws("probeB"), ["1-2"])
        self.assertEqual(self.h.active(), "1-2")
        self.assertEqual(self.h.ws("probeA"), ["1"])

    def test_take_out_of_a_single_window_does_nothing(self):
        a = self.h.open("probeA")
        self.h.eval(f'bbkos_group_take_out("{a["address"]}")')
        time.sleep(0.4)
        self.assertEqual(self.h.ws("probeA"), ["1"])
        self.assertEqual(self.h.workspaces(), ["1"])

    def test_close_last_goes_to_recent_group_same_desktop(self):
        self.h.open("probeA")                                    # 1
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "2" }))')
        time.sleep(0.3)
        self.h.open("probeC")                                    # 2
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "1" }))')
        time.sleep(0.3)
        self.h.open("probeB")                                    # 1-2, in front
        self.assertEqual(self.h.active(), "1-2")
        self.h.close("probeB")
        self.assertEqual(self.h.active(), "1")

    def test_go_returns_to_last_group(self):
        self.h.open("probeA")
        self.h.open("probeB")                                    # 1-2 in front
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "2" }))')
        time.sleep(0.3)
        self.h.eval("bbkos_group_go(1)")
        time.sleep(0.4)
        self.assertEqual(self.h.active(), "1-2")

    def test_reload_keeps_groups_and_last_group(self):
        self.h.open("probeA")
        self.h.open("probeB")
        self.h.open("probeD")
        self.h.eval('bbkos_group_merge("1-3", "1")')            # A and D share 1: a reload must not split them
        time.sleep(0.4)
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "1-2" }))')
        time.sleep(0.3)
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "2" }))')
        time.sleep(0.3)
        self.assertEqual(self.h.hc("reload"), "ok")
        time.sleep(1.0)
        self.assertEqual(self.h.ws("probeA"), ["1"])
        self.assertEqual(self.h.ws("probeD"), ["1"])
        self.assertEqual(self.h.ws("probeB"), ["1-2"])
        self.h.eval("bbkos_group_go(1)")
        time.sleep(0.4)
        self.assertEqual(self.h.active(), "1-2")

    def test_first_load_splits_stacked_windows(self):
        # Windows that share a workspace when the groups code first loads (today's stage mode) are split apart, the most
        # recently focused one staying in front. Simulated by clearing the state file and reloading.
        self.h.open("probeA")
        self.h.open("probeB")
        self.h.eval('bbkos_group_merge("1-2", "1")')
        time.sleep(0.4)
        self.h.eval(f'hl.dispatch(hl.dsp.focus({{ window = "address:{self.h.clients("probeB")[0]["address"]}" }}))')
        time.sleep(0.3)
        os.remove(self.h.state)
        self.assertEqual(self.h.hc("reload"), "ok")
        time.sleep(1.0)
        self.assertEqual(self.h.ws("probeB"), ["1"])
        self.assertEqual(self.h.ws("probeA"), ["1-2"])
        self.assertEqual(self.h.active(), "1")

    def test_merge_into_the_front_group_stays_there(self):
        self.h.open("probeA")
        self.h.open("probeB")                                    # 1-2 in front
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "1" }))')
        time.sleep(0.3)
        self.h.eval('bbkos_group_merge("1-2", "1")')            # 1 is already in front
        time.sleep(0.5)
        self.assertEqual(self.h.active(), "1")
        self.assertEqual(self.h.ws("probeB"), ["1"])

    def test_go_to_the_desktop_in_front_stays(self):
        self.h.open("probeA")
        self.h.open("probeB")                                    # 1-2 in front
        self.h.eval("bbkos_group_go(1)")
        time.sleep(0.4)
        self.assertEqual(self.h.active(), "1-2")

    def test_ungroup_all(self):
        self.h.open("probeA")
        self.h.open("probeB")
        self.h.open("probeC")
        self.h.eval('bbkos_group_merge("1-2", "1"); bbkos_group_merge("1-3", "1")')
        time.sleep(0.5)
        self.assertEqual(self.h.ws("probeB"), ["1"])
        self.h.eval('bbkos_group_ungroup("1")')
        time.sleep(0.5)
        names = sorted(self.h.ws("probeA") + self.h.ws("probeB") + self.h.ws("probeC"))
        self.assertEqual(names, ["1", "1-2", "1-3"])
        self.assertEqual(self.h.active(), "1")                   # the view stays on the group it was on

    def test_step_goes_to_the_next_desktops_last_group(self):
        self.h.open("probeA")                                    # 1
        self.h.open("probeB")                                    # 1-2, in front
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "2" }))')
        time.sleep(0.3)
        self.h.open("probeC")                                    # 2
        self.h.open("probeD")                                    # 2-2, in front
        self.h.eval("bbkos_group_step(1)")                      # from desktop 2, wrapping to desktop 1
        time.sleep(0.4)
        self.assertEqual(self.h.active(), "1-2")
        self.h.eval("bbkos_group_step(-1)")
        time.sleep(0.4)
        self.assertEqual(self.h.active(), "2-2")

    def swipe(self, *deltas):
        """Three fingers, as Hyprland's gesture calls it: start, an update per movement, finish."""
        ev = lambda phase, x=0: (f'bbkos_swipe({{ phase = "{phase}", type = "swipe", cancelled = false, '
                                 f"delta = {{ x = {x}, y = 0 }} }})")
        self.h.eval("; ".join([ev("start"), *(ev("update", x) for x in deltas), ev("finish")]))
        time.sleep(0.4)
        return self.h.active()

    def test_swipe_steps_over_groups(self):
        # The owner's case (2026-12-22): desktop 2 has three groups; a swipe went through them one by one.
        self.h.eval("hl.config({ gestures = { workspace_swipe_distance = 300, workspace_swipe_cancel_ratio = 0.2, "
                    "workspace_swipe_invert = true, workspace_swipe_create_new = true } })")
        self.h.open("probeA")                                    # 1
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "2" }))')
        time.sleep(0.3)
        for c in ("probeB", "probeC", "probeD"):                 # 2, 2-2, 2-3 (in front)
            self.h.open(c)
        self.assertEqual(self.h.active(), "2-3")
        self.assertEqual(self.swipe(10, 10), "2-3")              # too short (60 px needed) and slow
        self.assertEqual(self.swipe(20, 20, 20, 20, 90), "1")    # fingers right: the previous desktop, once
        self.assertEqual(self.swipe(20, 20, 20, 20), "1")        # nothing before the first
        self.assertEqual(self.swipe(-20, -20, -20, -20), "2-3")  # fingers left: back to the group that was in front
        self.assertEqual(self.swipe(-45), "3")                   # a quick flick; past the last: a new desktop
        self.assertEqual(self.swipe(-80), "3")                   # not another one from an empty desktop
        self.h.eval("hl.config({ gestures = { workspace_swipe_invert = false } })")
        self.assertEqual(self.swipe(-80), "2-3")

    def ws_style(self):
        return next(a["style"] for a in self.h.j("animations")[0] if a["name"] == "workspaces")

    def test_a_desktop_switch_slides_towards_the_higher_number(self):
        # Hyprland knows no direction between named workspaces and always slid from the left (owner, 2026-12-22).
        self.h.eval('BBKOS_WS_ANIM = { enabled = true, speed = 2.6, bezier = "default", style = "slide", fade_speed = 1.5 }')
        self.h.open("probeA"); self.h.open("probeB")             # 1, 1-2 (in front)
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "2" }))')
        time.sleep(0.3)
        self.h.open("probeC"); self.h.open("probeD")             # 2, 2-2 (in front)
        time.sleep(0.6)
        self.h.eval("bbkos_group_go(1)")
        self.assertEqual((self.h.active(), self.ws_style()), ("1-2", "slide left"))      # comes in from the left
        self.h.eval("bbkos_group_go(2)")
        self.assertEqual((self.h.active(), self.ws_style()), ("2-2", "slide right"))     # comes in from the right
        self.h.eval('bbkos_group_go(1); BBKOS_WS_ANIM.style = "fade"; bbkos_group_go(2)')
        self.assertEqual(self.ws_style(), "fade")                                        # reduced motion stays a fade
        self.h.eval('BBKOS_WS_ANIM.style = "slide"; bbkos_group_go(1)')
        time.sleep(0.9)
        self.assertEqual(self.ws_style(), "slide")                                       # the theme's own is put back

    def test_the_three_finger_gesture_is_accepted(self):
        self.h.eval('hl.gesture({ fingers = 3, direction = "horizontal", action = BBKOS_SWIPE })')
        self.assertIn(self.h.hc("configerrors"), ("", "no errors"))

    def test_merge_takes_floating_windows_along(self):
        # A floating window of the dragged group goes with it; left behind it would sit on a hidden workspace with no card.
        self.h.open("probeA")                                    # 1
        self.h.open("probeB")                                    # 1-2, in front
        self.h.open("probeF", "{ float = true }")                # floats on 1-2
        self.assertEqual(self.h.ws("probeF"), ["1-2"])
        self.h.eval('bbkos_group_merge("1-2", "1")')
        time.sleep(0.5)
        self.assertEqual(self.h.ws("probeB"), ["1"])
        self.assertEqual(self.h.ws("probeF"), ["1"])

    def _hidden_group_of_two(self):
        # Group 1-2 = probeB + probeC, hidden; probeA alone in front on 1.
        self.h.open("probeA")                                    # 1
        b = self.h.open("probeB")                                # 1-2
        c = self.h.open("probeC")                                # 1-3
        self.h.eval('bbkos_group_merge("1-3", "1-2")')
        time.sleep(0.4)
        self.h.eval('hl.dispatch(hl.dsp.focus({ workspace = "1" }))')
        time.sleep(0.4)
        self.assertEqual((self.h.ws("probeB"), self.h.ws("probeC"), self.h.active()), (["1-2"], ["1-2"], "1"))
        return b, c

    def test_take_out_staying(self):
        # A row dragged out of a group card on the rail: the window gets its own group, the view stays.
        b, c = self._hidden_group_of_two()
        self.h.eval(f'bbkos_group_take_out("{c["address"]}", true)')
        time.sleep(0.5)
        self.assertEqual(self.h.ws("probeC"), ["1-3"])
        self.assertEqual(self.h.ws("probeB"), ["1-2"])
        self.assertEqual(self.h.active(), "1")

    def test_move_window_into_another_group(self):
        # A row dropped on another card, or on the screen (the front group): only that window moves; the view stays.
        b, c = self._hidden_group_of_two()
        self.h.eval(f'bbkos_group_move_window("{c["address"]}", "1")')
        time.sleep(0.5)
        self.assertEqual(self.h.ws("probeC"), ["1"])
        self.assertEqual(self.h.ws("probeB"), ["1-2"])
        self.assertEqual(self.h.active(), "1")

    def order(self):
        with open(self.h.state) as f:
            for line in f:
                if line.startswith("order 1 "):
                    return line.split()[2:]
        return []

    def test_order_follows_opening_take_out_and_merge(self):
        # Owner (2026-12-22): cards in open order, new ones at the bottom; a window dragged onto a card takes that card's
        # place; one taken out of a group goes right after it.
        self.h.open("probeA")                                    # 1
        self.h.open("probeB")                                    # 1-2
        c = self.h.open("probeC")                                # 1-3
        self.h.open("probeD")                                    # 1-4
        self.assertEqual(self.order(), ["1", "1-2", "1-3", "1-4"])
        self.h.eval('bbkos_group_merge("1-4", "1-2")')          # 4th dragged onto the 2nd
        time.sleep(0.4)
        self.assertEqual(self.order(), ["1", "1-2", "1-3"])
        self.h.eval(f'bbkos_group_merge("1-3", "1")')
        time.sleep(0.4)
        self.h.eval(f'bbkos_group_take_out("{c["address"]}", true)')   # out of group 1: right after it
        time.sleep(0.4)
        self.assertEqual(self.h.ws("probeC"), ["1-3"])
        self.assertEqual(self.order(), ["1", "1-3", "1-2"])

    def test_ungroup_puts_each_window_after_the_group(self):
        self.h.open("probeA")                                    # 1
        self.h.open("probeB")                                    # 1-2
        self.h.open("probeC")                                    # 1-3
        self.h.open("probeD")                                    # 1-4
        self.h.eval('bbkos_group_merge("1-3", "1"); bbkos_group_merge("1-4", "1")')
        time.sleep(0.5)
        self.assertEqual(self.order(), ["1", "1-2"])
        self.h.eval('bbkos_group_ungroup("1")')
        time.sleep(0.5)
        self.assertEqual(self.order()[0], "1")
        self.assertEqual(self.order()[-1], "1-2")                # the group that was second stays after the new ones
        self.assertEqual(len(self.order()), 4)

    def test_load_adds_groups_missing_from_the_order(self):
        # A session from before the card order (the owner's, 2026-12-22): its groups join the order by group number at
        # load, so a new window still goes last.
        self.h.open("probeA")                                    # 1
        self.h.open("probeB")                                    # 1-2
        self.h.open("probeC")                                    # 1-3
        with open(self.h.state, "w") as f:
            f.write("split 1\n")
        self.assertEqual(self.h.hc("reload"), "ok")
        time.sleep(1.0)
        self.assertEqual(self.order(), ["1", "1-2", "1-3"])
        self.h.open("probeD")
        self.assertEqual(self.order(), ["1", "1-2", "1-3", "1-4"])

    def fades(self):
        # BBKOS_GROUPS_FADES counts the switches set to fade; read back through an eval that fails with the number.
        out = self.h.hc("eval", 'error("fades=" .. tostring(BBKOS_GROUPS_FADES))')
        m = re.search(r"fades=(\d+)", out)
        self.assertIsNotNone(m, out)
        return int(m.group(1))

    def test_switches_inside_a_desktop_fade_and_between_desktops_slide(self):
        # Owner (2026-12-22): a new window (its own group) and a switch between groups fade; a desktop switch slides.
        self.h.open("probeA")                                    # 1
        self.assertEqual(self.fades(), 0)                        # the first window of a group: no switch
        self.h.open("probeB")                                    # 1-2: a switch inside desktop 1
        self.assertEqual(self.fades(), 1)
        self.h.eval('bbkos_group_go(2)')                         # another desktop
        time.sleep(0.3)
        self.assertEqual(self.fades(), 1)
        self.h.eval('bbkos_group_go(1)')
        time.sleep(0.3)
        self.assertEqual(self.fades(), 1)
        b = [c for c in self.h.clients("probeB")][0]
        a = [c for c in self.h.clients("probeA")][0]
        self.h.eval(f'bbkos_group_fade_window("{a["address"]}"); hl.dispatch(hl.dsp.focus({{ window = "address:{a["address"]}" }}))')
        time.sleep(0.3)
        self.assertEqual((self.fades(), self.h.active()), (2, "1"))
        time.sleep(1.0)                                          # the slide is back once the fade is done
        out = self.h.hc("eval", 'error("style=" .. tostring(BBKOS_GROUPS_FADING))')
        self.assertIn("style=false", out)


def _restart_shell(shell):
    """Kill the test shell and start it again in the same nested Hyprland, as `systemctl --user restart quickshell` does."""
    harness._kill_group(shell._proc.pid)
    shell._proc.wait(timeout=10)
    shell._proc = subprocess.Popen(["quickshell", "--path", str(harness.SHELL_DIR)], env=shell._env(), stdout=shell._logf,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    shell.pid = shell._proc.pid
    end = time.monotonic() + harness.READY_S
    while time.monotonic() < end:
        r = subprocess.run(["qs", "ipc", "--pid", str(shell.pid), "show"], env=shell._env(), capture_output=True, text=True, timeout=5)
        if "target panel" in r.stdout:
            return
        time.sleep(0.2)
    raise RuntimeError("the test shell did not come back")


@skip_unless_session()
class RailGroupsTest(unittest.TestCase):
    """The rail lists the other groups of the desktop in front (modules/stage/Groups.js), one card per group."""

    def _eval(self, shell, lua):
        r = subprocess.run(["hyprctl", "eval", lua], env=shell._env(), capture_output=True, text=True, timeout=5)
        self.assertEqual(r.stdout.strip(), "ok", r.stdout + r.stderr)

    def _groups(self, shell, want, t=15, ordered=False):
        # The front group is a card too; the rail shows from two groups on (one alone: no rail, no cards).
        end = time.monotonic() + t
        got = None
        key = (lambda l: l) if ordered else sorted
        while time.monotonic() < end:
            got = json.loads(shell.ipc("stage", "status"))["screens"][0]
            if key([(g["workspace"], g["windows"]) for g in got["groups"]]) == key(want) \
                    and got["cards"] == (len(want) if len(want) >= 2 else 0):
                return got
            time.sleep(0.3)
        self.fail(f"rail groups {got and got['groups']} cards {got and got['cards']}, wanted {want}")

    def _setup(self, shell):
        # Front group 1 with one kitty; group 1-2 with two kitty; another desktop's group 2 (not a card on desktop 1).
        self._eval(shell, 'hl.exec_cmd("kitty --class railA -e sleep 600")')
        self._eval(shell, 'hl.exec_cmd("kitty --class railB -e sleep 600", { workspace = "name:1-2 silent" })')
        self._eval(shell, 'hl.exec_cmd("kitty --class railC -e sleep 600", { workspace = "name:1-2 silent" })')
        self._eval(shell, 'hl.exec_cmd("kitty --class railD -e sleep 600", { workspace = "2 silent" })')

    def test_rail_lists_groups(self):
        with harness.TestShell() as shell:
            self._setup(shell)
            got = self._groups(shell, [("1", 1), ("1-2", 2)])
            g = [g for g in got["groups"] if g["workspace"] == "1-2"][0]
            self.assertIn(g["caption"], ("railB + railC", "railC + railB"))
            self.assertEqual([g["workspace"] for g in got["groups"] if g["front"]], ["1"])
            self.assertTrue(got["visible"])
            time.sleep(1)                                        # the group card's rows are built
            bad = [l for l in shell.log().splitlines() if "StageCard" in l or "GroupMenu" in l]
            self.assertEqual(bad, [])

    def test_shell_restart_keeps_cards(self):
        with harness.TestShell() as shell:
            self._setup(shell)
            self._groups(shell, [("1", 1), ("1-2", 2)])
            _restart_shell(shell)
            self._groups(shell, [("1", 1), ("1-2", 2)])

    def _load_groups(self, shell):
        state = os.path.join(str(shell.home), "groups.state")
        with open(state, "w") as f:
            f.write("split 1\n")                                  # the test's groups are set up already: no first-load split
        self._eval(shell, f'BBKOS_GROUPS_STATE_FILE = "{state}"; dofile("{REPO}/dotfiles/hypr/.config/hypr/bbkos-groups.lua")')

    def test_ipc_merge(self):
        with harness.TestShell() as shell:
            self._setup(shell)
            self._groups(shell, [("1", 1), ("1-2", 2)])       # every window is open before the groups code loads
            self._load_groups(shell)
            shell.ipc("stage", "merge", "1-2", "1")
            self._groups(shell, [("1", 3)])
            r = subprocess.run(["hyprctl", "-j", "clients"], env=shell._env(), capture_output=True, text=True, timeout=5)
            on = sorted(c["workspace"]["name"] for c in json.loads(r.stdout) if c["class"].startswith("rail"))
            self.assertEqual(on, ["1", "1", "1", "2"])

    def test_ipc_takeout(self):
        with harness.TestShell() as shell:
            self._setup(shell)
            self._groups(shell, [("1", 1), ("1-2", 2)])       # every window is open before the groups code loads
            self._load_groups(shell)
            r = subprocess.run(["hyprctl", "-j", "clients"], env=shell._env(), capture_output=True, text=True, timeout=5)
            b = [c for c in json.loads(r.stdout) if c["class"] == "railB"][0]
            shell.ipc("stage", "takeout", b["address"])
            time.sleep(0.6)
            # railB now has its own group, in front.
            self._groups(shell, [("1", 1), ("1-2", 1), ("1-3", 1)])

    def test_menu_rows(self):
        with harness.TestShell() as shell:
            self._setup(shell)
            self._groups(shell, [("1", 1), ("1-2", 2)])
            rows = json.loads(shell.ipc("stage", "menu", "1-2"))
            self.assertEqual(sorted(r["label"] for r in rows if r.get("address")), ["Take out: railB", "Take out: railC"])
            self.assertEqual(rows[-1]["label"], "Ungroup all")
            self.assertEqual(json.loads(shell.ipc("stage", "menu", "1")), [])     # a single window: no menu

    def test_opened_order_follows_the_state_file(self):
        # stage.order "opened": the cards follow the order bbkos-groups.lua keeps (here written by hand).
        with harness.TestShell(settings={"stage": {"order": "opened"}}) as shell:
            self._setup(shell)
            self._groups(shell, [("1", 1), ("1-2", 2)])
            (shell.home / "groups.state").write_text("split 1\norder 1 1-2 1\n")
            self._groups(shell, [("1-2", 2), ("1", 1)], ordered=True)
            (shell.home / "groups.state").write_text("split 1\norder 1 1 1-2\n")
            self._groups(shell, [("1", 1), ("1-2", 2)], ordered=True)

    def test_focus_changes_keep_rows_and_pictures(self):
        # Owner (2026-12-22): hovering between tiled windows (focus follows the mouse) reordered a group card's rows and
        # made the other cards flicker (their pictures were rebuilt on every focus change).
        with harness.TestShell() as shell:
            self._eval(shell, 'hl.exec_cmd("kitty --class railA -e sleep 600")')
            self._eval(shell, 'hl.exec_cmd("kitty --class railE -e sleep 600")')
            self._eval(shell, 'hl.exec_cmd("kitty --class railB -e sleep 600", { workspace = "name:1-2 silent" })')
            # railC retitles itself every 0.3 s, as a terminal running Claude Code does (the live rail rebuilt its pictures
            # 138 times in a minute, 2026-12-22).
            self._eval(shell, r"""hl.exec_cmd([[kitty --class railC -e sh -c 'while :; do printf "\033]2;t%s\007" $RANDOM; sleep 0.3; done']], { workspace = "name:1-2 silent" })""")
            self._groups(shell, [("1", 2), ("1-2", 2)])
            time.sleep(1.5)
            st = lambda: json.loads(shell.ipc("stage", "status"))["screens"][0]
            before = st()
            for cls in ("railA", "railE", "railA", "railE"):
                self._eval(shell, f'hl.dispatch(hl.dsp.focus({{ window = "class:{cls}" }}))')
                time.sleep(0.5)
            after = st()
            self.assertEqual([g["order"] for g in after["groups"]], [g["order"] for g in before["groups"]])
            self.assertEqual(after["pictureBuilds"], before["pictureBuilds"])


if __name__ == "__main__":
    unittest.main()
