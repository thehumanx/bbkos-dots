"""bbkos-preview: which program shows which file, with stand-ins for the programs."""
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "dotfiles/bin/.local/bin/bbkos-preview"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("bin", "run", "files", "config"):
            (self.tmp / d).mkdir()
        for name in ("mpv", "kitty", "zathura"):
            f = self.tmp / "bin" / name
            f.write_text(f'#!/bin/sh\nprintf "%s\\n" {name} "$@" > "{self.tmp}/argv"\n')
            f.chmod(0o755)
        (self.tmp / "bin/hyprctl").write_text(f'#!/bin/sh\n[ -e "{self.tmp}/key" ] && cp "{self.tmp}/key" "{self.tmp}/run/bbkos-preview/key"\n')
        (self.tmp / "bin/hyprctl").chmod(0o755)
        (self.tmp / "bin/pgrep").write_text(f'#!/bin/sh\n[ -e "{self.tmp}/thunar-runs" ]\n')
        (self.tmp / "bin/pgrep").chmod(0o755)

    def tool(self, *args):
        env = {**os.environ, "PATH": f"{self.tmp}/bin:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(self.tmp / "run"),
               "XDG_CONFIG_HOME": str(self.tmp / "config")}
        return subprocess.run([str(TOOL), *map(str, args)], capture_output=True, text=True, env=env, timeout=15)

    def show(self, name, data):
        f = self.tmp / "files" / name
        f.write_bytes(data)
        r = self.tool(f)
        self.assertEqual(r.returncode, 0, r.stderr)
        return (self.tmp / "argv").read_text().splitlines()

    def test_a_picture_comes_with_the_others_of_its_folder(self):
        for n in ("a [1].png", "c.png"):
            (self.tmp / "files" / n).write_bytes(PNG)
        (self.tmp / "files/notes.txt").write_text("x")
        argv = self.show("b.png", PNG)
        self.assertEqual(argv[0], "mpv")
        self.assertEqual([Path(a).name for a in argv[argv.index("--") + 1:]], ["a [1].png", "b.png", "c.png"])
        self.assertIn("--playlist-start=1", argv)
        self.assertIn("SPACE quit", (self.tmp / "run/bbkos-preview/input.conf").read_text())

    def test_text_is_read_only_and_cannot_set_options(self):
        argv = self.show("-x.txt", b"hello\n")
        self.assertEqual(argv[0], "kitty")
        self.assertIn("-R", argv)
        self.assertIn("set nomodeline", argv)
        self.assertEqual(argv[-1], str(self.tmp / "files/-x.txt"))

    def test_a_big_text_file_shows_its_start(self):
        argv = self.show("big.log", b"line\n" * 500000)
        self.assertEqual(Path(argv[-1]).stat().st_size, 2000000)

    def test_pdf_and_the_rest(self):
        argv = self.show("d.pdf", b"%PDF-1.4\n%%EOF\n")
        self.assertEqual((argv[0], argv[-1]), ("zathura", str(self.tmp / "run/bbkos-preview/doc/d.pdf")))
        argv = self.show("x.bin", b"\x00\x01\x02\x03bbk\xff" * 128)
        self.assertEqual(argv[0], "kitty")
        self.assertIn("1024 bytes", Path(argv[-1]).read_text())

    def test_setup_gives_thunar_the_space_bar_once(self):
        accels = self.tmp / "config/Thunar/accels.scm"
        (self.tmp / "thunar-runs").touch()
        self.assertEqual(self.tool("--setup").returncode, 1)              # Thunar would write its own copy over it
        self.assertFalse(accels.exists())
        (self.tmp / "thunar-runs").unlink()
        self.tool("--setup"); self.tool("--setup")
        self.assertEqual(accels.read_text().count('"space"'), 1)
        action = accels.read_text().split("uca-action-")[1].split('"')[0]
        self.assertIn(f"<unique-id>{action}</unique-id>", (ROOT / "dotfiles/thunar/.config/Thunar/uca.xml").read_text())

    def test_held_space_does_not_close_it_and_a_tap_opens_nothing(self):
        (self.tmp / "key").write_text("held")
        self.assertIn("map space discard_event", self.show("a.txt", b"x\n"))
        self.show("b.png", PNG)
        self.assertIn("SPACE ignore", (self.tmp / "run/bbkos-preview/input.conf").read_text())
        (self.tmp / "argv").unlink()
        (self.tmp / "key").write_text("tap")
        self.assertEqual(self.tool(self.tmp / "files/a.txt").returncode, 0)
        self.assertFalse((self.tmp / "argv").exists())

    def test_one_at_a_time_and_close(self):
        mpv = self.tmp / "bin/mpv"
        mpv.write_text(f'#!/bin/sh\necho x >> "{self.tmp}/opened"\nexec sleep 20\n')
        f = self.tmp / "files/a.png"
        f.write_bytes(PNG)
        env = {**os.environ, "PATH": f"{self.tmp}/bin:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(self.tmp / "run")}
        p = subprocess.Popen([str(TOOL), str(f)], env=env)
        self.addCleanup(p.kill)
        end = time.monotonic() + 5
        while not (self.tmp / "opened").exists() and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual(self.tool(f).returncode, 0)                      # the key repeats while it is held
        self.assertEqual((self.tmp / "opened").read_text(), "x\n")
        run = self.tmp / "run/bbkos-preview"
        self.assertEqual(self.tool("--close", run).returncode, 0)
        self.assertNotEqual(p.wait(5), 0)
        (run / "pid").write_text("1")                                     # nothing open: the old number is not used
        self.assertEqual(self.tool("--close", run).returncode, 0)

    def test_missing_file(self):
        self.assertNotEqual(self.tool(self.tmp / "nope").returncode, 0)


if __name__ == "__main__":
    unittest.main()
