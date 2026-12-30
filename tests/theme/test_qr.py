"""bbkos-qr: reading what a QR code says, asking before anything is opened or joined, and never leaking a Wi-Fi password.
nmcli, notify-send and the rest are fakes that record their calls."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dotfiles/bin/.local/lib"))
from bbkos_theme import qr as Q  # noqa: E402


class ParseTest(unittest.TestCase):
    def test_wifi_with_escapes(self):
        c = Q.classify(r'WIFI:T:WPA;S:My\;Net\\x;P:pa\:s\,s\"1;H:true;;')
        self.assertEqual((c["kind"], c["ssid"], c["password"], c["security"], c["hidden"]),
                         ("wifi", "My;Net\\x", 'pa:s,s"1', "WPA", True))

    def test_wifi_fields_in_any_order_and_open(self):
        c = Q.classify("WIFI:S:Cafe;T:nopass;;")
        self.assertEqual((c["ssid"], c["security"], c["password"], c["hidden"]), ("Cafe", "nopass", "", False))
        self.assertEqual(Q.classify("wifi:P:12345678;S:Home;;")["security"], "WPA")      # a password and no type

    def test_wifi_that_cannot_be_joined_is_said(self):
        for text in ("WIFI:T:WEP;S:Old;P:abcde;;", "WIFI:T:WPA2-EAP;S:Work;E:PEAP;;", "WIFI:T:WPA;P:12345678;;",
                     "WIFI:T:WPA;S:Home;P:short;;"):
            self.assertEqual(Q.classify(text)["kind"], "unsupported", text)

    def test_a_line_break_cannot_inject_an_nmcli_command(self):
        for text in ("WIFI:T:WPA;S:Home;P:12345678\nset connection.id x;;", "WIFI:T:WPA;S:a\nb;P:12345678;;"):
            self.assertEqual(Q.classify(text)["kind"], "unsupported", text)

    def test_links(self):
        c = Q.classify("https://user@example.com:8080/a?b=1")
        self.assertEqual((c["kind"], c["host"], c["url"]), ("link", "example.com", "https://user@example.com:8080/a?b=1"))
        self.assertEqual(Q.classify("HTTP://EXAMPLE.com")["host"], "example.com")

    def test_only_web_links_are_ever_opened(self):
        for text in ("file:///etc/passwd", "javascript:alert(1)", "https://", "https://a b", "ssh://host", "https://x\n--help", "hello"):
            self.assertEqual(Q.classify(text)["kind"], "text", text)

    def test_zbar_xml(self):
        xml = ("<barcodes xmlns='http://zbar.sourceforge.net/2008/barcode'><source href='-'><index num='0'>"
               "<symbol type='QR-Code'><data><![CDATA[one\ntwo]]></data></symbol>"
               "<symbol type='QR-Code'><data format='base64' length='22'><![CDATA[\n4KSo4KSu4KS44KWN4KSk4KWHIOKYlQ==\n]]></data></symbol>"
               "<symbol type='QR-Code'><data><![CDATA[one\ntwo]]></data></symbol></index></source></barcodes>")
        self.assertEqual(Q.parse_xml(xml), ["one\ntwo", "नमस्ते ☕"])          # each code once
        self.assertEqual(Q.parse_xml(""), [])


class ActTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.log = self.d / "log"
        for name in ("nmcli", "notify-send", "xdg-open", "wl-copy", "qs", "hyprctl"):
            p = self.d / name
            p.write_text(f"""#!/usr/bin/env bash
printf '%s' "{name}" >> "{self.log}"; printf ' [%s]' "$@" >> "{self.log}"; echo >> "{self.log}"
case "{name} $*" in
  notify-send*--wait*) [ -n "$FAKE_CLICK" ] && echo default ;;
  "wl-copy"*) cat > "{self.d}/clip" ;;
  *"connection edit"*) cat > "{self.d}/edit" ;;
  *"NAME,UUID,TYPE"*) echo "Known:uuid-known:802-11-wireless" ;;
  *"802-11-wireless.ssid"*) echo "Known" ;;
  *"SSID,SECURITY"*) printf '%s\\n' "$FAKE_SCAN" ;;
  *"connection up"*) exit "${{FAKE_UP:-0}}" ;;
esac
exit 0
""")
            p.chmod(0o755)
        self.env = {"PATH": f"{self.d}:/usr/bin:/bin"}

    def act(self, text, **env):
        with mock.patch.dict(os.environ, {**self.env, **env}):
            Q.act(text)
        return self.log.read_text() if self.log.exists() else ""

    def test_a_link_opens_only_after_a_click(self):
        log = self.act("https://example.com/x")
        self.assertIn("example.com", log)
        self.assertIn("[boolean:x-bbkos-answer:true]", log)                 # shown in do not disturb as well
        self.assertNotIn("xdg-open", log)
        self.assertIn("xdg-open [https://example.com/x]", self.act("https://example.com/x", FAKE_CLICK="1"))

    def test_text_is_copied(self):
        self.act("just text")
        self.assertEqual((self.d / "clip").read_text(), "just text")

    def test_wifi_waits_for_a_click(self):
        log = self.act("WIFI:T:WPA;S:Home;P:secret-pass;;")
        self.assertNotIn("connection [add]", log.replace("[connection]", "connection"))
        self.assertNotIn("secret-pass", log)

    def test_wifi_join_keeps_the_password_off_every_command_line(self):
        log = self.act("WIFI:T:WPA;S:Home;P:secret pass;H:true;;", FAKE_CLICK="1")
        self.assertIn("[connection] [add]", log)
        self.assertIn("[802-11-wireless.hidden] [yes]", log)
        self.assertIn("[connection] [up]", log)
        self.assertNotIn("secret pass", log)
        self.assertIn("set wifi-sec.psk secret pass\n", (self.d / "edit").read_text())
        self.assertIn("set wifi-sec.key-mgmt wpa-psk\n", (self.d / "edit").read_text())
        self.assertIn("Joined Home", log)

    def test_a_wpa3_only_network_uses_sae(self):
        self.act("WIFI:T:WPA;S:Home;P:secret-pass;;", FAKE_CLICK="1", FAKE_SCAN="Other:WPA2\nHome:WPA3")
        self.assertIn("key-mgmt sae\n", (self.d / "edit").read_text())

    def test_a_failed_join_removes_the_new_profile_and_says_so(self):
        log = self.act("WIFI:T:WPA;S:Home;P:secret-pass;;", FAKE_CLICK="1", FAKE_UP="4")
        self.assertIn("[connection] [delete] [uuid]", log)
        self.assertIn("Could not join Home", log)

    def test_a_known_network_is_used_first(self):
        log = self.act("WIFI:T:WPA;S:Known;P:secret-pass;;", FAKE_CLICK="1")
        self.assertIn("[connection] [up] [uuid] [uuid-known]", log)
        self.assertNotIn("[add]", log)

    def test_a_known_network_that_fails_is_kept(self):
        log = self.act("WIFI:T:WPA;S:Known;P:secret-pass;;", FAKE_CLICK="1", FAKE_UP="4")
        self.assertIn("[add]", log)                                          # the code's password is tried next
        self.assertNotIn("[delete] [uuid] [uuid-known]", log)


class ScreenTest(unittest.TestCase):
    def scan(self, codes, region="1,1 5x5", only=None):
        """codes: what each monitor (or the dragged region) shows; only: the look that can read them. (exit, acted on)"""
        acted = []

        def run(argv, **kw):
            self.assertEqual(argv[0], "hyprctl")
            return mock.Mock(stdout='[{"name": "eDP-1", "focused": false}, {"name": "HDMI-A-1", "focused": true}]')
        with mock.patch.object(Q, "_run", run), mock.patch.object(Q, "_grab", lambda flag, where: where), \
                mock.patch.object(Q, "look", lambda key, change: codes.get(key, []) if only is None or change == only else []), \
                mock.patch.object(Q, "act", acted.append), mock.patch.object(Q, "notify"), \
                mock.patch.object(Q.subprocess, "run", return_value=mock.Mock(stdout=region + "\n")):
            return Q.screen(), acted

    def test_the_focused_monitor_wins_and_the_others_count_too(self):
        self.assertEqual(self.scan({"eDP-1": ["a"], "HDMI-A-1": ["b"]}), (0, ["b"]))
        self.assertEqual(self.scan({"eDP-1": ["a"]}), (0, ["a"]))
        self.assertEqual(self.scan({}), (1, []))

    def test_a_light_on_dark_code_is_found_on_the_second_look(self):
        self.assertEqual(self.scan({"eDP-1": ["a"]}, only=["-negate"]), (0, ["a"]))

    def test_several_codes_ask_for_a_region(self):
        self.assertEqual(self.scan({"HDMI-A-1": ["a", "b"], "1,1 5x5": ["b"]}), (0, ["b"]))
        self.assertEqual(self.scan({"HDMI-A-1": ["a", "b"]}, region=""), (0, []))              # Esc


class TimeoutTest(unittest.TestCase):
    def test_a_scan_that_hangs_says_so(self):
        with mock.patch.object(Q, "screen", side_effect=Q.subprocess.TimeoutExpired("zbarimg", 20)), \
                mock.patch.object(Q.shutil, "which", return_value="/usr/bin/zbarimg"), mock.patch.object(Q, "notify") as n:
            self.assertEqual(Q.main(["screen"]), 1)
        self.assertEqual(n.call_args[0][0], "Cannot scan")


class CommandTest(unittest.TestCase):
    def test_missing_zbar_says_how_to_install(self):
        with tempfile.TemporaryDirectory() as d:
            for t in ("env", "python3"):
                Path(d, t).symlink_to(f"/usr/bin/{t}")
            r = subprocess.run([str(ROOT / "dotfiles/bin/.local/bin/bbkos-qr"), "screen"], env={"PATH": d, "HOME": d},
                               capture_output=True, text=True, timeout=10)
            self.assertEqual(r.returncode, 3)
            self.assertIn("pacman -S zbar", r.stderr)


if __name__ == "__main__":
    unittest.main()
