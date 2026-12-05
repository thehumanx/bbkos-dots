"""The recent-files stack's pure logic (modules/stage/Stack.js): which files show, in what order, the drag URI and the fan
layout, run under node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

STACK = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell/modules/stage/Stack.js"


def js(expr):
    src = STACK.read_text().replace(".pragma library", "", 1)
    out = subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(" + expr + "))"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class StackTest(unittest.TestCase):
    def test_partials_and_hidden_are_skipped(self):
        for n in [".hidden", "a.part", "b.CRDOWNLOAD", "c.tmp", "d.download"]:
            self.assertTrue(js(f'isPartial({json.dumps(n)})'), n)
        self.assertFalse(js('isPartial("report.pdf")'))

    def test_kind(self):
        self.assertEqual([js(f'kindOf("{n}")') for n in ["a.PNG", "b.webp", "c.mp4", "d.MKV", "e.zip", "noext"]],
                         ["image", "image", "video", "video", "file", "file"])

    def test_merge_sorts_newest_first_and_limits(self):
        out = js('merge([[{path:"/d/a",name:"a",mtime:1},{path:"/d/b",name:"b",mtime:5}],[{path:"/s/c.png",name:"c.png",mtime:3}]], 2)')
        self.assertEqual([o["path"] for o in out], ["/d/b", "/s/c.png"])
        self.assertEqual(out[1]["kind"], "image")

    def test_merge_dedupes_by_path(self):
        out = js('merge([[{path:"/d/x.png",name:"x.png",mtime:2}],[{path:"/d/x.png",name:"x.png",mtime:2}]], 10)')
        self.assertEqual(len(out), 1)

    def test_merge_drops_partials(self):
        self.assertEqual(js('merge([[{path:"/d/x.zip.part",name:"x.zip.part",mtime:9}]], 10)'), [])

    def test_merge_hides_a_browser_placeholder_while_its_part_file_exists(self):
        # Firefox/Zen make an empty x.zip when a download starts and write into x.zip.part, renaming it over x.zip at the end.
        out = js('merge([[{path:"/d/x.zip",name:"x.zip",mtime:9},{path:"/d/x.zip.part",name:"x.zip.part",mtime:9},'
                 '{path:"/d/y.iso",name:"y.iso",mtime:8},{path:"/d/y.iso.crdownload",name:"y.iso.crdownload",mtime:8},'
                 '{path:"/d/old.pdf",name:"old.pdf",mtime:1}],[{path:"/s/x.zip",name:"x.zip",mtime:5}]], 10)')
        self.assertEqual([o["path"] for o in out], ["/s/x.zip", "/d/old.pdf"])     # the same name in another folder stays

    def test_file_uri_escapes(self):
        self.assertEqual(js('fileUri("/home/u/Downloads/Order # 1 [A] — 5L%.png")'),
                         "file:///home/u/Downloads/Order%20%23%201%20%5BA%5D%20%E2%80%94%205L%25.png")

    def test_fan_grows_away_from_the_tile(self):
        f = js('fan(3,"left",160,120,8)')
        ys = [i["y"] for i in f["items"]]
        self.assertTrue(ys[0] > ys[1] > ys[2])                         # upward from the tile
        for i in f["items"]:
            self.assertTrue(0 <= i["x"] and i["x"] + 160 <= f["width"] and 0 <= i["y"] and i["y"] + 120 <= f["height"])
        b = js('fan(3,"top",160,120,8)')
        self.assertTrue(b["items"][0]["y"] < b["items"][2]["y"])       # downward on a top rail
        self.assertEqual(js('fan(0,"left",160,120,8)')["items"], [])

    def test_fan_is_a_straight_column(self):
        """Owner (2026-12-05): no curve, a plain vertical stack."""
        for edge in ("left", "right", "top", "bottom"):
            f = js(f'fan(5,"{edge}",160,120,8)')
            self.assertEqual({i["x"] for i in f["items"]}, {0}, edge)
            self.assertEqual(f["width"], 160, edge)
            self.assertEqual(f["height"], 5 * 120 + 4 * 8, edge)
            self.assertNotIn("rotation", f["items"][0], edge)
        self.assertEqual(js('fan(2,"left",160,120,8)')["items"][0]["y"], 128)    # newest at the bottom, flush with it

if __name__ == "__main__":
    unittest.main()
