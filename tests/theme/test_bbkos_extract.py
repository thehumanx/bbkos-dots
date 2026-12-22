"""bbkos-extract: a good archive, a cut-off one (what came out is kept, with a warning) and a file that is no archive."""
import io
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

EXTRACT = Path(__file__).resolve().parents[2] / "dotfiles/bin/.local/bin/bbkos-extract"


class ExtractTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "bin").mkdir()
        note = self.dir / "bin/notify-send"
        note.write_text(f'#!/bin/sh\necho "$@" >> "{self.dir}/notes"\n')
        note.chmod(0o755)

    def tar(self, name, cut=None):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as t:
            for n, content in (("a.txt", b"good"), ("b.bin", os.urandom(200_000))):
                info = tarfile.TarInfo(n)
                info.size = len(content)
                t.addfile(info, io.BytesIO(content))
        (self.dir / name).write_bytes(data.getvalue()[:cut])

    def extract(self, name):
        subprocess.run(["bash", str(EXTRACT), str(self.dir / name)], timeout=30, stderr=subprocess.DEVNULL,
                       env={"PATH": f"{self.dir}/bin:/usr/bin:/bin", "HOME": str(self.dir)})
        notes = self.dir / "notes"
        return notes.read_text() if notes.exists() else ""

    def test_good_archive_is_silent(self):
        self.tar("x.tar.gz")
        self.assertEqual(self.extract("x.tar.gz"), "")
        self.assertEqual((self.dir / "x/a.txt").read_text(), "good")

    def test_cut_off_archive_keeps_what_came_out_and_says_so(self):
        self.tar("x.tar.gz", cut=100_000)
        self.assertIn("Extracted with errors", self.extract("x.tar.gz"))
        self.assertEqual((self.dir / "x/a.txt").read_text(), "good")

    def test_not_an_archive_leaves_no_folder(self):
        (self.dir / "x.zip").write_text("hello\n")
        self.assertIn("Extract failed", self.extract("x.zip"))
        self.assertFalse((self.dir / "x").exists())


if __name__ == "__main__":
    unittest.main()
