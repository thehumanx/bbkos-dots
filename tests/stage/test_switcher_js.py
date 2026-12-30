"""The Alt+Tab strip's pure part (modules/switcher/Switcher.js; docs/specs/2026-12-24-alt-tab-previews-design.md): the
events the generated Hyprland Lua sends, the card sizes and the captions. Run under node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell/modules/switcher/Switcher.js"


def js(expr):
    src = FILE.read_text().replace(".pragma library", "", 1)
    out = subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(" + expr + "))"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class SwitcherJsTest(unittest.TestCase):
    def test_parse_open(self):
        self.assertEqual(js("parse('bbkos-switcher>open>2>1|0xabc,1-2|0xdef')"),
                         {"type": "open", "index": 1, "items": [{"workspace": "1", "address": "0xabc"},
                                                                {"workspace": "1-2", "address": "0xdef"}]})

    def test_parse_without_groups(self):
        self.assertEqual(js("parse('bbkos-switcher>open>1>|0xabc,|0xdef').items[0]"), {"workspace": "", "address": "0xabc"})

    def test_parse_select_and_close(self):
        self.assertEqual(js("[parse('bbkos-switcher>select>3'), parse('bbkos-switcher>close')]"),
                         [{"type": "select", "index": 2}, {"type": "close"}])

    def test_bad_events_are_null(self):
        for bad in ("", "other>open>1>1|0xabc", "bbkos-switcher", "bbkos-switcher>open>9>1|0xabc", "bbkos-switcher>open>1>",
                    "bbkos-switcher>open>1>1|zzz", "bbkos-switcher>select>x", "bbkos-switcher>select>0"):
            self.assertIsNone(js(f"parse({json.dumps(bad)})"), bad)

    def test_layout_fits_the_screen(self):
        got = js("[[1800,1125],[1280,720],[1080,1920]].map(s => Array.from({length: 24}, (_, i) => "
                 "Object.assign(layout(i + 1, s[0], s[1]), {n: i + 1, w: s[0], h: s[1]})))")
        for l in sum(got, []):
            self.assertGreaterEqual(l["columns"] * l["rows"], l["n"], l)
            self.assertLessEqual(l["columns"] * (l["cardWidth"] + 12) + 12, l["w"] * 0.9, l)
            self.assertLessEqual(l["rows"] * (l["cardHeight"] + 12) + 12, l["h"] * 0.9, l)
            self.assertGreaterEqual(l["cardWidth"], 100, l)

    def test_layout_of_no_cards_is_still_a_size(self):
        # The strip closing: the list empties a moment before the window goes.
        self.assertEqual(js("layout(0, 1800, 1125).columns"), 1)

    def test_few_cards_are_full_size_in_one_row(self):
        l = js("layout(3, 1800, 1125)")
        self.assertEqual((l["columns"], l["rows"], l["cardWidth"]), (3, 1, 260))

    def test_caption(self):
        k = {"appId": "kitty", "title": "a"}
        self.assertEqual(js(f"caption({json.dumps([k])})"), "a")
        self.assertEqual(js(f"caption({json.dumps([k, k])})"), "2 kitty windows")
        self.assertEqual(js(f"caption({json.dumps([k, {'appId': 'vivaldi', 'title': 'b'}])})"), "kitty + vivaldi")
        self.assertEqual(js("caption([{appId: 'kitty', title: ''}])"), "kitty")
        self.assertEqual(js("caption([])"), "")


if __name__ == "__main__":
    unittest.main()
