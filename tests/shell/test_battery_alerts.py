"""Battery alerts (modules/power/BatteryAlerts.qml): the 15 % and 8 % warnings are sent once per discharge, and plugging in
closes them without an error (layer 2). The test shell shares the live D-Bus session, so it is not the notification
daemon and notify-send is a stub: the in-place replace (-r) and the popup closing were checked on the live shell
(docs/modules/panels.md, "Battery alerts")."""
import json
import time
import unittest

from tests.shell import harness
from tests.shell.harness import TestShell, skip_unless_session


@skip_unless_session()
class BatteryAlertTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shell = TestShell().start()
        time.sleep(3.5)                       # past the start-up check (3 s), which would reset the stage on AC

    @classmethod
    def tearDownClass(cls):
        cls.shell.stop()

    def sent(self) -> list:
        return [c for c in self.shell.calls() if c.startswith("notify-send") and " -a Battery " in c]

    def test_levels_once_each_then_charger(self):
        self.shell.ipc("battery", "simulate", "15")
        self.shell.ipc("battery", "simulate", "14")           # same level again: no second popup (none is live here)
        self.shell.ipc("battery", "simulate", "8")
        self.shell.ipc("battery", "simulate", "7")
        time.sleep(0.5)
        sent = self.sent()
        self.assertEqual(len(sent), 2, sent)
        self.assertIn("-u normal", sent[0])
        self.assertIn("Battery 15%", sent[0])
        self.assertIn("-u critical", sent[1])
        self.assertIn("Battery 8%", sent[1])
        self.assertIn("hibernates at 5%", sent[1])
        self.shell.ipc("battery", "simulateCharger")
        self.shell.ipc("battery", "simulate", "15")           # re-armed by the charger: warns again
        time.sleep(0.5)
        self.assertEqual(len(self.sent()), 3, self.sent())

    def test_last_sleep_shows_in_the_popup(self):
        f = self.shell.home / ".local/state/bbkos/sleep.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        for last, text in (({"seconds": 32700, "percent": 3.2, "charged": False}, "3.2% in 9 h 5 min"),
                           ({"seconds": 1800, "percent": None, "charged": True}, "On the charger, 30 min")):
            f.write_text(json.dumps({"last": last, "history": [last]}))
            self.shell.ipc("panel", "toggle", "battery")           # the popup reads the file when it opens
            time.sleep(0.8)
            self.assertEqual(json.loads(self.shell.ipc("battery", "status"))["lastSleep"], text)
            self.shell.ipc("panel", "toggle", "battery")
            time.sleep(0.5)

    def test_preview_colours_the_bar_for_a_moment(self):
        self.shell.ipc("battery", "preview", "low")
        self.assertEqual(json.loads(self.shell.ipc("battery", "status"))["tone"], "low")
        time.sleep(3.6)
        self.assertNotEqual(json.loads(self.shell.ipc("battery", "status"))["tone"], "low")

    def test_zz_no_new_errors(self):
        self.assertEqual(harness.unexpected_warnings(self.shell.log()), [])


if __name__ == "__main__":
    unittest.main()
