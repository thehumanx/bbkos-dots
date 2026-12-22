"""The recent-files stack (docs/modules/dock.md) in a fresh test shell: the service lists the newest files of the test home's
Downloads, Screenshots and Videos, skips half-written downloads, notices a finished one, and the tile and fan sit where they
should on every rail edge."""
import json
import os
import time
import unittest

from tests.shell.harness import TestShell, skip_unless_session

ON = {"stage": {"recentFiles": True, "dock": True}}


def wait_for(fn, timeout=10.0):
    """Poll fn() until it returns something truthy; the last value either way."""
    deadline = time.time() + timeout
    value = fn()
    while not value and time.time() < deadline:
        time.sleep(0.3)
        value = fn()
    return value


def png(path, width, height):
    """A real (grey) PNG of that size, standard library only."""
    import struct, zlib
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = b"".join(b"\x00" + b"\x80" * width for _ in range(height))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def touch(path, mtime):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    os.utime(path, (mtime, mtime))


@skip_unless_session()
class RecentFilesTest(unittest.TestCase):
    def _recent(self, shell):
        return json.loads(shell.ipc("stage", "recent"))

    def _names(self, shell):
        shell.ipc("stage", "recentrecheck")     # the folders were made after the shell started: what a hover does
        return [i["name"] for i in self._recent(shell)["items"]]

    def test_lists_newest_first_across_folders(self):
        with TestShell(settings=ON) as shell:
            now = time.time()
            touch(shell.home / "Downloads/old.pdf", now - 100)
            touch(shell.home / "Pictures/Screenshots/shot.png", now - 10)
            touch(shell.home / "Downloads/new.zip", now)
            names = wait_for(lambda: self._names(shell) if len(self._names(shell)) == 3 else None)
            self.assertEqual(names, ["new.zip", "shot.png", "old.pdf"])

    def test_partial_then_renamed(self):
        with TestShell(settings=ON) as shell:
            touch(shell.home / "Downloads/seen.txt", time.time() - 50)
            touch(shell.home / "Downloads/big.iso.part", time.time())
            self.assertTrue(wait_for(lambda: self._names(shell) == ["seen.txt"]), self._names(shell))
            (shell.home / "Downloads/big.iso.part").rename(shell.home / "Downloads/big.iso")
            self.assertTrue(wait_for(lambda: self._names(shell)[:1] == ["big.iso"], 5), self._names(shell))

    def test_missing_folder_is_skipped(self):
        with TestShell(settings=ON) as shell:
            touch(shell.home / "Downloads/a.txt", time.time())
            self.assertFalse((shell.home / "Videos").exists())
            self.assertTrue(wait_for(lambda: self._names(shell) == ["a.txt"]), self._names(shell))
            self.assertNotIn("RecentFiles", shell.log())

    def test_folder_with_spaces_and_a_trailing_slash(self):
        settings = {"stage": {"recentFiles": True}, "capture": {"directory": "~/My Shots é/"}}
        with TestShell(settings=settings) as shell:
            touch(shell.home / "My Shots é/é shot.png", time.time())
            self.assertTrue(wait_for(lambda: self._names(shell) == ["é shot.png"]), self._names(shell))

    def test_stack_tile_on_every_edge(self):
        """The tile sits at the far end of the rail's body (one padding in; the stage switch that stood there was removed
        2026-12-22), after the pinned apps, on every edge, full length and hugging."""
        settings = {"stage": {"recentFiles": True, "dock": True, "dockApps": ["kitty"]}}
        with TestShell(settings=settings) as shell:
            time.sleep(3)
            shell.set("stage.railPosition", "left")     # the first set applies the nested monitor's scale; measure after it
            time.sleep(3)
            for hug in ("false", "true"):
                shell.set("stage.railHug", hug)
                for edge in ("left", "bottom", "right", "top"):
                    shell.set("stage.railPosition", edge)
                    time.sleep(3)
                    st = json.loads(shell.ipc("stage", "status"))["screens"][0]
                    body, stack = st["body"], st["stackRect"]
                    where = f"{edge} hug={hug}: {st}"
                    self.assertTrue(stack["visible"], where)
                    self.assertGreaterEqual(stack["x"], 0, where)
                    self.assertGreaterEqual(stack["y"], 0, where)
                    self.assertLessEqual(stack["x"] + stack["width"], body["width"] + 0.5, where)
                    self.assertLessEqual(stack["y"] + stack["height"], body["height"] + 0.5, where)
                    side = edge in ("left", "right")
                    a, length, dock = ("y", "height", st["dockSize"]["height"]) if side else ("x", "width", st["dockSize"]["width"])
                    gap = st["gap"]
                    self.assertAlmostEqual(stack[a] + stack[length] + st["padding"], body[length], delta=0.5, msg=where)
                    self.assertGreaterEqual(stack[a] + 0.5, st["padding"] + dock + gap, where)

    def test_fan_opens_with_the_items(self):
        with TestShell(settings={"stage": {"recentFiles": True, "dock": True}}) as shell:
            now = time.time()
            for i, n in enumerate(["a.png", "b.mp4", "c.zip"]):
                touch(shell.home / "Downloads" / n, now - i)
            self.assertTrue(wait_for(lambda: len(self._names(shell)) == 3))
            fan = lambda: json.loads(shell.ipc("stage", "status"))["screens"][0]["fan"]
            self.assertFalse(fan()["open"])
            shell.ipc("stage", "stackfan", "true")
            self.assertTrue(wait_for(lambda: fan()["open"] and fan()["count"] == 3, 3), fan())
            shell.ipc("stage", "stackfan", "false")
            self.assertTrue(wait_for(lambda: not fan()["open"], 2), fan())      # closes 400 ms after nothing holds it

    def test_list_is_not_replaced_when_nothing_shown_changed(self):
        """Every replacement rebuilds the fan's cards; a card destroyed mid-drag can leave the fan stuck or crash the shell."""
        with TestShell(settings=ON) as shell:
            touch(shell.home / "Downloads/a.txt", time.time() - 5)
            self.assertTrue(wait_for(lambda: self._names(shell) == ["a.txt"]))
            time.sleep(1)
            before = self._recent(shell)["version"]
            touch(shell.home / "Downloads/b.iso.part", time.time())        # the folder changes, the list does not
            time.sleep(1.5)
            self.assertEqual(self._recent(shell)["version"], before)

    def test_changes_wait_while_a_drag_runs(self):
        with TestShell(settings=ON) as shell:
            touch(shell.home / "Downloads/a.txt", time.time() - 5)
            self.assertTrue(wait_for(lambda: self._names(shell) == ["a.txt"]))
            shell.ipc("stage", "recenthold", "true")                        # what a drag from the tile or fan does
            touch(shell.home / "Downloads/new.png", time.time())
            time.sleep(1.5)
            self.assertEqual([i["name"] for i in self._recent(shell)["items"]], ["a.txt"])
            shell.ipc("stage", "recenthold", "false")
            self.assertTrue(wait_for(lambda: self._names(shell)[:1] == ["new.png"], 3), self._names(shell))

    def test_tile_is_a_small_labelled_card(self):
        """Owner (2026-12-05): not the newest file's picture all the time, a minimal card that says "Recent files": one tile long
        on a side rail, two tiles and a gap on a top or bottom one (the size of the stage switch it sat next to until 2026-12-22)."""
        with TestShell(settings={"stage": {"recentFiles": True, "dock": True}}) as shell:
            touch(shell.home / "Downloads/a.png", time.time())
            self.assertTrue(wait_for(lambda: self._names(shell) == ["a.png"]))
            for edge in ("left", "bottom"):
                shell.set("stage.railPosition", edge)
                time.sleep(3)
                st = json.loads(shell.ipc("stage", "status"))["screens"][0]
                stack, tile, gap = st["stackRect"], st["tile"], st["gap"]
                along = stack["height"] if edge == "left" else stack["width"]
                self.assertAlmostEqual(along, tile if edge == "left" else 2 * tile + gap, delta=0.5, msg=f"{edge}: {st}")
                self.assertEqual(st["stackLabel"], "Recent files")
                self.assertFalse(st["stackPreview"], "the tile shows no picture")

    def test_recheck_remakes_only_the_missing_folder(self):
        """Hovering rechecks a missing folder (~/Videos here) without rescanning Downloads."""
        with TestShell(settings=ON) as shell:
            touch(shell.home / "Downloads/a.txt", time.time())
            self.assertTrue(wait_for(lambda: self._names(shell) == ["a.txt"]))
            born = lambda: json.loads(shell.ipc("stage", "recent"))["born"]
            before = born()
            shell.ipc("stage", "recentrecheck")
            time.sleep(1)
            after = born()
            downloads = str(shell.home / "Downloads")
            videos = str(shell.home / "Videos")
            self.assertEqual(after[downloads], before[downloads])          # Downloads kept its model
            self.assertNotEqual(after[videos], before[videos])             # the missing one was made again

    def test_off_lists_nothing(self):
        with TestShell(settings={"stage": {"recentFiles": False}}) as shell:
            touch(shell.home / "Downloads/a.txt", time.time())
            time.sleep(2)
            r = self._recent(shell)
            self.assertFalse(r["on"])
            self.assertEqual(r["items"], [])


if __name__ == "__main__":
    unittest.main()
