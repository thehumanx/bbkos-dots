"""The rail's group model (modules/stage/Groups.js; stage groups, docs/specs/2026-12-22-stage-groups-design.md): the
groups of the front group's desktop except the front one, as cards. Run under node with modules/bar/Desktops.js."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

QS = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell"


def js(expr):
    desktops = (QS / "modules/bar/Desktops.js").read_text().replace(".pragma library", "", 1)
    groups = "\n".join(l for l in (QS / "modules/stage/Groups.js").read_text().splitlines()
                       if not l.startswith(".pragma") and not l.startswith(".import"))
    src = desktops + "\nvar Desktops = { desktopOf: desktopOf };\n" + groups
    out = subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(" + expr + "))"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


def win(address, app, focus, floating=False, title=""):
    return {"address": address, "appId": app, "title": title or app, "focus": focus, "floating": floating,
            "rect": {"x": 0, "y": 0, "w": 1, "h": 1}}


# Vivaldi alone on 1 (in front), two terminals on 1-2, WhatsApp on 1-3 with a floating dialog, Spotify on 2.
WS = [
    {"name": "1", "windows": [win("v", "vivaldi", 0)]},
    {"name": "1-2", "windows": [win("ta", "kitty", 3), win("tb", "kitty", 1)]},
    {"name": "1-3", "windows": [win("w", "whatsapp", 2, title="WhatsApp"), win("d", "whatsapp", 5, floating=True)]},
    {"name": "2", "windows": [win("s", "spotify", 4)]},
]


@unittest.skipUnless(shutil.which("node"), "node not installed")
class GroupsJsTest(unittest.TestCase):
    def test_groups_of_the_front_desktop_most_recent_first(self):
        got = js(f"groupsOf({json.dumps(WS)}, '1', 'recent')")
        self.assertEqual([g["workspace"] for g in got], ["1", "1-2", "1-3"])
        term = got[1]
        self.assertEqual(term["address"], "tb")                      # the group's most recently focused window
        self.assertEqual(term["caption"], "kitty + kitty")
        self.assertEqual([w["address"] for w in term["windows"]], ["ta", "tb"])

    def test_single_window_group_keeps_its_title_and_drops_floating(self):
        got = js(f"groupsOf({json.dumps(WS)}, '1', 'recent')")
        wa = got[2]
        self.assertEqual(wa["caption"], "WhatsApp")
        self.assertEqual([w["address"] for w in wa["windows"]], ["w"])

    def test_opened_order_is_by_group_index(self):
        ws = [{"name": "1-3", "windows": [win("w", "whatsapp", 0)]}, {"name": "1-2", "windows": [win("t", "kitty", 2)]},
              {"name": "1", "windows": [win("v", "vivaldi", 1)]}]
        got = js(f"groupsOf({json.dumps(ws)}, '1-3', 'opened')")
        self.assertEqual([g["workspace"] for g in got], ["1", "1-2", "1-3"])

    def test_floating_only_group_and_other_desktops_are_not_cards(self):
        ws = WS + [{"name": "1-4", "windows": [win("p", "pip", 0, floating=True)]}]
        got = js(f"groupsOf({json.dumps(ws)}, '1-2', 'recent')")
        self.assertEqual([g["workspace"] for g in got], ["1", "1-2", "1-3"])       # 1-2 is the front card

    def test_no_front_desktop_gives_no_cards(self):
        self.assertEqual(js(f"groupsOf({json.dumps(WS)}, 'special:magic', 'recent')"), [])


    def test_front_group_is_a_card_marked_front(self):
        got = js(f"groupsOf({json.dumps(WS)}, '1', 'recent')")
        self.assertEqual([(g["workspace"], g["front"]) for g in got], [("1", True), ("1-2", False), ("1-3", False)])

    def test_opened_order_follows_the_kept_order(self):
        # The order bbkos-groups.lua keeps (its state file); groups it does not list go last, by group number.
        ws = [{"name": n, "windows": [win(n, "kitty", 0)]} for n in ("1", "1-2", "1-3", "1-4")]
        got = js(f"groupsOf({json.dumps(ws)}, '1', 'opened', ['1-3', '1', 'gone', '1-2'])")
        self.assertEqual([g["workspace"] for g in got], ["1-3", "1", "1-2", "1-4"])

    def test_parse_order_lines(self):
        got = js('parseOrder("split 1\\nlast 1 1-2\\norder 1 1 1-3 1-2\\norder 2 2\\n")')
        self.assertEqual(got, {"1": ["1", "1-3", "1-2"], "2": ["2"]})

    def test_group_windows_keep_their_open_order_not_their_focus(self):
        # Owner (2026-12-22): hovering a tiled window (focus follows the mouse) must not reorder its card's rows. Rows
        # follow the open order (Hyprland's stableId, which counts up and never changes); positions were tried first,
        # but Quickshell's copy of them goes stale.
        def opened(address, focus, n):
            w = win(address, "kitty", focus)
            w["opened"] = n
            return w
        for focus in ((0, 1, 2), (2, 0, 1), (1, 2, 0)):
            ws = [{"name": "1", "windows": [opened("aa-third", focus[0], 0x1800009f), opened("zz-first", focus[1], 0x18000005),
                                            opened("mm-second", focus[2], 0x18000007)]}]
            got = js(f"groupsOf({json.dumps(ws)}, '1', 'opened')")
            self.assertEqual([w["address"] for w in got[0]["windows"]], ["zz-first", "mm-second", "aa-third"], focus)

if __name__ == "__main__":
    unittest.main()
