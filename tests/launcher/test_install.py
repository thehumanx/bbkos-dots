"""Installing from the menu: bbkos-install (the list and its cache) and modules/launcher/Install.js (the search)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "dotfiles/bin/.local/bin/bbkos-install"
JS = ROOT / "dotfiles/quickshell/.config/quickshell/modules/launcher/Install.js"

SS = """extra/firefox 159.0-1 [installed]
    Fast, Private & Safe Web Browser
extra/firefox-i18n-ne 159.0-1 (firefox-i18n)
    Nepali language pack for Firefox
extra/libreoffice-fresh 26.8-1
    LibreOffice branch\twith new features
"""
XML = """<components><component type="desktop-application"><id>org.mozilla.firefox</id><name>Firefox</name>
<summary>Fast web browser</summary><summary xml:lang="ne">x</summary><bundle type="flatpak">app/org.mozilla.firefox/x86_64/stable</bundle></component>
<component type="runtime"><id>org.x.Platform</id><name>Platform</name><bundle>runtime/org.x.Platform/x86_64/1</bundle></component></components>"""


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        active = self.tmp / "flatpak/appstream/flathub/x86_64/active"
        active.mkdir(parents=True)
        (active / "appstream.xml").write_text(XML)
        (self.tmp / "flatpak/app/org.mozilla.firefox").mkdir(parents=True)
        (self.tmp / "pacman/sync").mkdir(parents=True)
        (self.tmp / "pacman/sync/extra.db").write_text("1")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.fake("pacman", f'echo run >> {self.tmp}/runs; cat {self.tmp}/ss')
        self.fake("uwsm", f'printf "%s\\n" "$@" > {self.tmp}/uwsm')
        (self.tmp / "ss").write_text(SS)

    def fake(self, name, body):
        (self.bin / name).write_text("#!/bin/sh\n" + body + "\n")
        (self.bin / name).chmod(0o755)

    def tool(self, *args):
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "XDG_CACHE_HOME": str(self.tmp / "cache"),
               "BBKOS_PACMAN_DIR": str(self.tmp / "pacman"), "BBKOS_FLATPAK_DIR": str(self.tmp / "flatpak")}
        return subprocess.run([str(TOOL), *args], capture_output=True, text=True, env=env, timeout=20)

    def test_list_has_both_sources_and_no_runtimes(self):
        rows = [l.split("\t") for l in self.tool("list").stdout.splitlines()]
        self.assertEqual(rows[0], ["pacman", "firefox", "firefox", "Fast, Private & Safe Web Browser", "1"])
        self.assertEqual(rows[2], ["pacman", "libreoffice-fresh", "libreoffice-fresh", "LibreOffice branch with new features", ""])
        self.assertEqual(rows[3], ["flatpak", "org.mozilla.firefox", "Firefox", "Fast web browser", "1"])
        self.assertEqual(len(rows), 4)

    def test_the_list_is_kept_until_something_changes(self):
        first = self.tool("list").stdout
        self.assertEqual(self.tool("list").stdout, first)
        self.assertEqual((self.tmp / "runs").read_text().count("run"), 1)
        os.utime(self.tmp / "pacman/sync/extra.db", (1, 1))
        self.tool("list")
        self.assertEqual((self.tmp / "runs").read_text().count("run"), 2)

    def test_installing_opens_a_terminal_that_asks(self):
        self.assertEqual(self.tool("pacman", "firefox").returncode, 0)
        argv = (self.tmp / "uwsm").read_text()
        self.assertIn("bbkos-tui-install", argv)
        self.assertIn('sudo pacman -S --needed -- "$1"', argv)
        self.assertNotIn("noconfirm", argv)
        self.assertTrue(argv.endswith("_\nfirefox\n"))

    def test_odd_names_are_refused(self):
        for source, name in (("pacman", "-Rns"), ("pacman", "a b"), ("flatpak", "x;y"), ("aur", "--noconfirm"), ("aur", "$(x)")):
            self.assertEqual(self.tool(source, name).returncode, 2, name)
        self.assertFalse((self.tmp / "uwsm").exists())


@unittest.skipUnless(shutil.which("node"), "node not installed")
class SearchTest(unittest.TestCase):
    def find(self, query):
        rows = [("pacman", "firefox-i18n-ne", "firefox-i18n-ne", "Nepali language pack for Firefox", ""),
                ("pacman", "firefox", "firefox", "Web Browser", "1"),
                ("pacman", "libreoffice-fresh", "libreoffice-fresh", "Office suite", ""),
                ("pacman", "gimp", "gimp", "GNU Image Manipulation Program", ""),
                ("flatpak", "org.mozilla.firefox", "Firefox", "Fast web browser", ""),
                ("flatpak", "com.obsproject.Studio", "OBS Studio", "Live stream and record videos", "")]
        text = "".join("\t".join(r) + "\n" for r in rows)
        src = JS.read_text().replace(".pragma library", "")
        r = subprocess.run(["node", "-e", src + f"\nconsole.log(JSON.stringify(search(parse({json.dumps(text)}), {json.dumps(query)}, 5).map(r => r.id)))"],
                           capture_output=True, text=True, timeout=10, check=True)
        return json.loads(r.stdout)

    def test_the_app_comes_before_its_parts_and_arch_before_flathub(self):
        self.assertEqual(self.find("firefox"), ["firefox", "org.mozilla.firefox", "firefox-i18n-ne"])
        self.assertEqual(self.find("Fire")[0], "firefox")

    def test_words_descriptions_and_nothing(self):
        self.assertEqual(self.find("obs studio"), ["com.obsproject.Studio"])
        self.assertEqual(self.find("office fresh"), ["libreoffice-fresh"])
        self.assertEqual(self.find("image"), ["gimp"])
        self.assertEqual(self.find("zzz"), [])
        self.assertEqual(self.find("  "), [])


if __name__ == "__main__":
    unittest.main()
