"""Launcher commands (modules/launcher/Commands.js) that the stage groups need, read under node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

COMMANDS = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell/modules/launcher/Commands.js"


def commands():
    src = "\n".join(l for l in COMMANDS.read_text().splitlines() if not l.startswith(".pragma") and not l.startswith(".import"))
    names = subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(typeof COMMANDS !== 'undefined' ? COMMANDS : commands))"],
                           capture_output=True, text=True, timeout=10)
    if names.returncode != 0:
        raise AssertionError(names.stderr)
    return json.loads(names.stdout)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class BatteryToneTest(unittest.TestCase):
    def test_which_colour(self):
        src = (COMMANDS.parents[2] / "components/BatteryTone.js").read_text().replace(".pragma library", "")
        cases = [(100, True), (99, False), (98, True), (10, True), (21, False), (20, False), (3, False)]
        r = subprocess.run(["node", "-e", src + f"\nconsole.log({json.dumps(cases)}.map(c => of(...c)).join())"],
                           capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(r.stdout.strip(), "full,full,charging,charging,,low,low")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class CommandsTest(unittest.TestCase):
    def test_take_window_out_of_group(self):
        c = next((c for c in commands() if c["id"] == "group-take-out"), None)
        self.assertIsNotNone(c, "no group-take-out command")
        self.assertEqual(c["title"], "Take window out of group")
        exe = c["run"]["exec"]
        self.assertEqual(exe[:2], ["hyprctl", "eval"])
        self.assertIn("bbkos_group_take_out", exe[2])

    def test_suspend_hibernates_later_like_the_lid_and_the_power_menu(self):
        c = next(c for c in commands() if c["id"] == "suspend")
        self.assertEqual(c["run"]["exec"], ["systemctl", "suspend-then-hibernate"])

    def test_qr_commands(self):
        run = {c["id"]: c["run"].get("exec") for c in commands()}
        self.assertEqual(run["qr-camera"], ["bbkos-qr", "camera"])
        self.assertEqual(run["qr-screen"], ["bbkos-qr", "screen"])

    def test_stage_mode_command_is_gone(self):
        self.assertNotIn("stage", [c["id"] for c in commands()])


if __name__ == "__main__":
    unittest.main()
