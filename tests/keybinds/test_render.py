import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dotfiles/bin/.local/lib"))

from bbkos_theme import keybinds as K  # noqa: E402
from bbkos_theme.reload import lua_quote  # noqa: E402


GROUPS = Path(__file__).resolve().parents[2] / "dotfiles/hypr/.config/hypr/bbkos-groups.lua"

# The generated Alt+Tab Lua under the system `lua`, with a stub `hl` holding four windows on desktop 1 and the groups
# library loaded (its Hyprland part is skipped: hl.on is nil while it loads). Records focuses, events and the hold timer.
CYCLE_STUB = r"""
local focused, events, timers = {}, {}, {}
local function ws(n) return { name = n } end
local W = {
  { address = "v", workspace = ws("1"), floating = false, mapped = true, focus_history_id = 1, active = false },
  { address = "ta", workspace = ws("1-2"), floating = false, mapped = true, focus_history_id = 2, active = false },
  { address = "tb", workspace = ws("1-2"), floating = false, mapped = true, focus_history_id = 0, active = true },
  { address = "w", workspace = ws("1-3"), floating = false, mapped = true, focus_history_id = 3, active = false },
}
local ACTIVE = "1-2"
hl = {
  get_active_workspace = function() return ws(ACTIVE) end,
  get_active_window = function() for _, w in ipairs(W) do if w.active then return w end end end,
  get_windows = function() return W end,
  dispatch = function(d)
    if d and d.focus then focused[#focused + 1] = d.focus end
    if d and d.event then events[#events + 1] = d.event end
  end,
  timer = function(fn, opts) timers[#timers + 1] = { fn = fn, timeout = opts.timeout } end,
  get_window = function(sel)
    for _, w in ipairs(W) do if "address:" .. w.address == sel then return w end end
  end,
  dsp = { event = function(t) return { event = t } end, focus = function(a) return { focus = a.window:gsub("^address:", "") } end, window = { bring_to_top = function() return {} end } },
  bind = function() end,
}
dofile(GROUPS_PATH)
hl.on = function() return { remove = function() end } end
BBKOS_MRU = { "tb", "v", "ta", "w" }
bbkos_group_fade_window = nil
local function fire_timers()
  local t = timers
  timers = {}
  for _, x in ipairs(t) do x.fn() end
end
local function close_window(a)
  for i, w in ipairs(W) do if w.address == a then table.remove(W, i) return end end
end
"""


def run_cycle(rendered, script):
    """Run `script` after the generated Lua; returns (addresses focused, events sent, timer timeouts still pending)."""
    src = (CYCLE_STUB.replace("GROUPS_PATH", json.dumps(str(GROUPS))) + rendered + "\n" + script +
           '\nlocal ms = {} for i, t in ipairs(timers) do ms[i] = t.timeout end'
           '\nprint(table.concat(focused, ";")) print(table.concat(events, ";")) print(table.concat(ms, ";"))\n')
    out = subprocess.run(["lua", "-"], input=src, capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    focused, events, ms = (line.split(";") if line else [] for line in out.stdout.split("\n")[:3])
    return focused, events, ms


def bind(action, mods=("SUPER",), key="Q", enabled=True, **flags):
    f = {"locked": False, "repeating": False, "mouse": False}
    f.update(flags)
    return {"id": "x", "keys": {"mods": list(mods), "key": key}, "action": action,
            "flags": f, "enabled": enabled}


def exec_bind(cmd, **kw):
    return bind({"type": "exec", "command": cmd}, **kw)


def bind_lines(text):
    return [ln for ln in text.splitlines() if ln.startswith("hl.bind(")]


class RenderTest(unittest.TestCase):
    def test_quoted_command_round_trips(self):
        cmd = 'echo "a\\b; c" && printf \'é\''
        out = K.render_lua([exec_bind(cmd)])
        self.assertIn(lua_quote(cmd), out)

    def test_header_comment_first_and_trailing_newline(self):
        out = K.render_lua([exec_bind("true")])
        self.assertTrue(out.startswith("-- "))
        self.assertIn("generated", out.splitlines()[0].lower())
        self.assertTrue(out.endswith("\n"))

    def test_disabled_bind_not_rendered(self):
        out = K.render_lua([exec_bind("a"), exec_bind("b", enabled=False)])
        self.assertEqual(len(bind_lines(out)), 1)
        self.assertNotIn('"b"', out)

    def test_mouse_flag_renders_mouse_option(self):
        out = K.render_lua([bind({"type": "dispatch", "name": "window.drag", "args": {}},
                                 key="mouse:272", mouse=True)])
        self.assertEqual(bind_lines(out), [
            'hl.bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true })'])

    def test_flag_order_and_omission(self):
        out = K.render_lua([exec_bind("a", repeating=True, locked=True), exec_bind("b")])
        l1, l2 = bind_lines(out)
        self.assertTrue(l1.endswith('), { locked = true, repeating = true })'), l1)
        self.assertTrue(l2.endswith('exec_cmd("b"))'), l2)

    def test_mods_in_canonical_order(self):
        out = K.render_lua([exec_bind("a", mods=("SHIFT", "SUPER"))])
        self.assertIn('"SUPER + SHIFT + Q"', out)

    def test_dispatch_args(self):
        d = lambda n, **a: bind({"type": "dispatch", "name": n, "args": a})  # noqa: E731
        out = K.render_lua([
            d("focus", workspace=3),
            d("window.move", workspace="special:magic"),
            d("layout", layout="togglesplit"),
            d("workspace.toggle_special", name="magic"),
            d("window.float", action="toggle")])
        self.assertEqual([ln.split(", ", 1)[1][:-1] for ln in bind_lines(out)], [
            "hl.dsp.focus({ workspace = 3 })",
            'hl.dsp.window.move({ workspace = "special:magic" })',
            'hl.dsp.layout("togglesplit")',
            'hl.dsp.workspace.toggle_special("magic")',
            'hl.dsp.window.float({ action = "toggle" })'])

    def test_directional_focus_is_plain_focus(self):
        # Stage groups (2026-12-22): a group is tiled normally, so the arrows are Hyprland's directional focus.
        out = K.render_lua([bind({"type": "dispatch", "name": "focus", "args": {"direction": "left"}}),
                            bind({"type": "dispatch", "name": "focus", "args": {"direction": "down"}})])
        left, down = bind_lines(out)
        self.assertEqual(left, 'hl.bind("SUPER + Q", hl.dsp.focus({ direction = "left" }))')
        self.assertEqual(down, 'hl.bind("SUPER + Q", hl.dsp.focus({ direction = "down" }))')
        self.assertNotIn("monocle", out)
        self.assertNotIn("cycleprev", out)

    def test_alt_tab_fades_between_groups(self):
        # Each Alt+Tab step between groups of one desktop fades instead of sliding (bbkos-groups.lua).
        out = K.render_lua([bind({"type": "dispatch", "name": "window.cycle", "args": {"direction": "next"}}, key="TAB")])
        self.assertIn("if bbkos_group_fade_window then bbkos_group_fade_window(address) end", out)

    def test_scroll_workspace_steps_by_desktop(self):
        # Stage groups: Super+scroll goes to the next desktop's last group, never into a hidden group; without the groups
        # code loaded it is Hyprland's own e+1 as before.
        out = K.render_lua([bind({"type": "dispatch", "name": "workspace.step", "args": {"direction": "next"}}, key="mouse_down"),
                            bind({"type": "dispatch", "name": "workspace.step", "args": {"direction": "prev"}}, key="mouse_up")])
        nxt, prev = bind_lines(out)
        self.assertIn("bbkos_group_step(1)", nxt)
        self.assertIn('hl.dsp.focus({ workspace = "e+1" })', nxt)
        self.assertIn("bbkos_group_step(-1)", prev)
        self.assertIn('hl.dsp.focus({ workspace = "e-1" })', prev)

    def test_window_cycle_is_most_recently_used_and_ends_on_modifier_release(self):
        out = K.render_lua([bind({"type": "dispatch", "name": "window.cycle", "args": {"direction": "next"}}, mods=("ALT",), key="Tab"),
                            bind({"type": "dispatch", "name": "window.cycle", "args": {"direction": "prev"}}, mods=("ALT", "SHIFT"), key="Tab")])
        nxt, prev = bind_lines(out)
        self.assertIn("function() bbkos_cycle(1) end", nxt)
        self.assertIn("function() bbkos_cycle(-1) end", prev)
        self.assertIn("BBKOS_MRU", out)
        self.assertIn('hl.on("window.active"', out)
        # Only the held modifier ends the cycle (Shift only picks the direction): Alt_L 64 and Alt_R 108, on key release.
        self.assertIn("local cycle_mods = { [64] = true, [108] = true }", out)
        self.assertIn('hl.on("input.keyboard.key"', out)
        self.assertIn("state == 0 and cycle_mods[code]", out)

    def test_window_cycle_without_a_held_modifier_ends_at_once(self):
        out = K.render_lua([bind({"type": "dispatch", "name": "window.cycle", "args": {"direction": "next"}}, mods=("SHIFT",), key="Tab")])
        self.assertEqual(bind_lines(out), ["hl.bind(\"SHIFT + Tab\", function() bbkos_cycle(1); bbkos_cycle_end() end)"])

    def test_lua_function_binds_look_at_the_live_window_or_config(self):
        d = lambda n: bind({"type": "dispatch", "name": n, "args": {}})  # noqa: E731
        tiled, opaque, gaps = bind_lines(K.render_lua([d("window.tiled_fullscreen"), d("window.toggle_opaque"), d("window.toggle_gaps")]))
        self.assertIn("hl.get_active_window()", tiled)
        self.assertIn("fullscreen_state({ internal = 0, client = (w.fullscreen_client == 2) and 0 or 2 })", tiled)
        self.assertIn('prop = "opaque", value = "toggle"', opaque)
        self.assertIn('"address:" .. w.address', opaque)
        self.assertIn("BBKOS_GAPS", gaps)
        self.assertIn("gaps_in = 0, gaps_out = 0", gaps)

    def test_preset_is_expanded(self):
        out = K.render_lua([bind({"type": "preset", "id": "launch-terminal"})])
        self.assertIn('exec_cmd("uwsm app -T")', out)


@unittest.skipUnless(shutil.which("lua"), "lua not installed")
class CycleTest(unittest.TestCase):
    """Alt+Tab with previews (docs/specs/2026-12-24-alt-tab-previews-design.md). Vivaldi alone on 1, two terminals on 1-2
    (in front, tb focused), WhatsApp on 1-3: the order is the terminal group, Vivaldi, WhatsApp."""
    ALL = "1-2|tb,1|v,1-3|w"

    def run_lua(self, script):
        out = K.render_lua([bind({"type": "dispatch", "name": "window.cycle", "args": {"direction": "next"}}, mods=("ALT",), key="Tab")])
        return run_cycle(out, script)

    def test_one_view_per_group(self):
        # Never from one terminal to the other (owner, 2026-12-22); three steps come round to the front group.
        for steps, want in ((1, ["v"]), (2, ["w"]), (3, [])):
            focused, _, _ = self.run_lua("for _ = 1, %d do bbkos_cycle(1) end bbkos_cycle_end()" % steps)
            self.assertEqual(focused, want)

    def test_tap_focuses_previous_and_sends_no_event(self):
        self.assertEqual(self.run_lua("bbkos_cycle(1) bbkos_cycle_end() fire_timers()"), (["v"], [], []))

    def test_nothing_is_focused_while_held(self):
        self.assertEqual(self.run_lua("bbkos_cycle(1) bbkos_cycle(1) fire_timers()")[0], [])

    def test_hold_opens_the_strip_after_150_ms(self):
        self.assertEqual(self.run_lua("bbkos_cycle(1)")[1:], ([], ["150"]))
        self.assertEqual(self.run_lua("bbkos_cycle(1) fire_timers()")[1], ["bbkos-switcher>open>2>" + self.ALL])

    def test_second_tab_opens_at_once_then_selects(self):
        self.assertEqual(self.run_lua("bbkos_cycle(1) bbkos_cycle(1) bbkos_cycle(1) fire_timers()")[1],
                         ["bbkos-switcher>open>3>" + self.ALL, "bbkos-switcher>select>1"])

    def test_shift_tab_starts_at_the_far_end(self):
        self.assertEqual(self.run_lua("bbkos_cycle(-1) fire_timers()")[1], ["bbkos-switcher>open>3>" + self.ALL])

    def test_release_focuses_once_and_closes(self):
        focused, events, _ = self.run_lua("bbkos_cycle(1) bbkos_cycle(1) bbkos_cycle_end()")
        self.assertEqual((focused, events[-1]), (["w"], "bbkos-switcher>close"))

    def test_release_on_the_front_card_focuses_nothing(self):
        # Focusing the workspace already in front would leave it (binds.workspace_back_and_forth).
        focused, events, _ = self.run_lua("bbkos_cycle(1) bbkos_cycle(-1) bbkos_cycle_end()")
        self.assertEqual((focused, events[-1]), ([], "bbkos-switcher>close"))

    def test_window_closed_while_held_is_not_focused(self):
        self.assertEqual(self.run_lua("bbkos_cycle(1) close_window('v') bbkos_cycle_end()")[0], [])

    def test_an_old_hold_timer_does_not_open_a_new_cycle(self):
        self.assertEqual(self.run_lua("bbkos_cycle(1) bbkos_cycle_end() local old = timers timers = {} "
                                      "bbkos_cycle(1) old[1].fn()")[1], [])

    def test_a_click_picks_that_card_and_ends_the_cycle(self):
        # Owner, 2026-12-24: click a card while Alt is held; the release afterwards must not switch again.
        focused, events, _ = self.run_lua("bbkos_cycle(1) fire_timers() bbkos_cycle_pick('w') bbkos_cycle_end()")
        self.assertEqual((focused, events[-1], len(events)), (["w"], "bbkos-switcher>close", 2))

    def test_a_late_or_unknown_pick_does_nothing(self):
        self.assertEqual(self.run_lua("bbkos_cycle_pick('w')")[0], [])
        focused, events, _ = self.run_lua("bbkos_cycle(1) fire_timers() bbkos_cycle_pick('zz')")
        self.assertEqual((focused, len(events)), ([], 1))

    # The front window floats alone on 1-2, so its group has no card: the first card is another group (review, 2026-12-24).
    FLOAT = "for _, w in ipairs(W) do w.floating = w.workspace.name == '1-2' end "

    def test_floating_front_window_tap_goes_to_the_most_recent_group(self):
        self.assertEqual(self.run_lua(self.FLOAT + "bbkos_cycle(1) bbkos_cycle_end()")[0], ["v"])

    def test_floating_front_window_first_card_works(self):
        self.assertEqual(self.run_lua(self.FLOAT + "bbkos_cycle(1) fire_timers()")[1], ["bbkos-switcher>open>1>1|v,1-3|w"])
        self.assertEqual(self.run_lua(self.FLOAT + "bbkos_cycle(1) fire_timers() bbkos_cycle_pick('v')")[0], ["v"])
        self.assertEqual(self.run_lua(self.FLOAT + "bbkos_cycle(-1) bbkos_cycle_end()")[0], ["w"])

    def test_floating_front_window_with_one_other_group(self):
        self.assertEqual(self.run_lua(self.FLOAT + "close_window('w') bbkos_cycle(1) bbkos_cycle_end()")[0], ["v"])

    def test_first_card_works_when_the_view_moved_during_the_hold(self):
        # A slow app opened meanwhile and took the view to its new group.
        self.assertEqual(self.run_lua("bbkos_cycle(1) bbkos_cycle(-1) ACTIVE = '1-4' bbkos_cycle_end()")[0], ["tb"])

    def test_group_survives_its_recent_window_closing(self):
        got = self.run_lua("ACTIVE = '1' BBKOS_MRU = { 'v', 'tb', 'ta', 'w' } bbkos_cycle(1) close_window('tb') bbkos_cycle_end()")
        self.assertEqual(got[0], ["ta"])

    def test_a_click_that_arrives_just_after_the_release_still_wins(self):
        # The click goes through a new hyprctl process, so lifting Alt right after it can arrive first.
        self.assertEqual(self.run_lua("bbkos_cycle(1) fire_timers() bbkos_cycle_end() bbkos_cycle_pick('w')")[0], ["v", "w"])
        self.assertEqual(self.run_lua("bbkos_cycle(1) fire_timers() bbkos_cycle_end() fire_timers() bbkos_cycle_pick('w')")[0], ["v"])

    def test_a_release_with_no_cycle_does_nothing(self):
        self.assertEqual(self.run_lua("bbkos_cycle_end()"), ([], [], []))


if __name__ == "__main__":
    unittest.main()
