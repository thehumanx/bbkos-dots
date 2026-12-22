"""The app rows Launcher.qml builds (allItems), run under node with a fake app list.

test_rank.py uses hand-made rows, so it did not notice that `kind` had slipped into a comment (2026-10-23 to 2026-12-22):
the ranking tie-break and the web app uninstall both read it."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell/modules/launcher/Launcher.qml"

FAKES = """
const DesktopEntries = { applications: { values: [
    { id: "firefox", name: "Firefox", genericName: "Browser", keywords: [], icon: "firefox", noDisplay: false },
    { id: "bbkos-webapp-mail", name: "Mail", genericName: "", keywords: [], icon: "/x/mail.png", noDisplay: false }] } }
const Quickshell = { iconPath: n => n }, Commands = { items: () => [] }
const cfg = { commands: false }, webapps = []
"""


def app_items():
    body = re.search(r"^    function allItems\(\): var \{\n(.*?)^    \}$", LAUNCHER.read_text(), re.S | re.M).group(1)
    out = subprocess.run(["node", "-e", FAKES + "function allItems() {" + body + "}\nconsole.log(JSON.stringify(allItems()))"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return {i["id"]: i for i in json.loads(out.stdout)}


@unittest.skipUnless(shutil.which("node"), "node not installed")
class ItemsTest(unittest.TestCase):
    def test_apps_and_web_apps_carry_their_kind(self):
        items = app_items()
        self.assertEqual(items["app:firefox"].get("kind"), "app")
        self.assertEqual(items["app:bbkos-webapp-mail"].get("kind"), "webapp")


if __name__ == "__main__":
    unittest.main()
