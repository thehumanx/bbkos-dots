"""The fish prompt (dotfiles/fish/.config/fish/bbkos-prompt.fish) in a real fish with a temporary state folder."""
import fcntl
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "dotfiles/fish/.config/fish/bbkos-prompt.fish"
STYLES = ("card", "divider", "pills", "chat", "tag")
ANSI = re.compile(r"\x1b(\[[0-9;:?<>=]*[a-zA-Z]|\][^\x07\x1b]*(\x07|\x1b\\)|\(B)")


def plain(text):
    return ANSI.sub("", text)


@unittest.skipUnless(shutil.which("fish"), "fish is not installed")
class FishPromptTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.work = self.base / "work"
        self.work.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("BBKOS_", "STARSHIP_", "VIRTUAL_ENV"))}
        self.env.update(HOME=str(self.base), XDG_CONFIG_HOME=str(self.base / "c"), XDG_DATA_HOME=str(self.base / "d"),
                        BBKOS_STATE_DIR=str(self.base), TERM="xterm-256color")

    def style(self, style, **switches):
        sw = dict(path=1, duration=1, clock=1, spacing=1, **{}) | switches
        (self.base / "prompt.fish").write_text(f"set -g __bbkos_p_style {style}\nset -g __bbkos_p_line 6a6a6a\n"
                                               + "".join(f"set -g __bbkos_p_{k} {v}\n" for k, v in sw.items()))

    def fish(self, code, cols=60, **env):
        r = subprocess.run(["fish", "--no-config", "-c", f"source {FILE}; set -g COLUMNS {cols}; {code}"], cwd=self.work,
                           env=self.env | env, capture_output=True, text=True, timeout=10)
        self.assertEqual(r.stderr, "")
        return plain(r.stdout)

    def test_every_style_draws_without_errors_and_never_wider_than_the_window(self):
        for style in STYLES:
            for cols in (12, 30, 60, 200):
                with self.subTest(style=style, cols=cols):
                    self.style(style)
                    out = self.fish("set -g __bbkos_code 1; set -g __bbkos_ms 65000; fish_prompt; fish_right_prompt", cols)
                    self.assertTrue(out.strip())
                    if style in ("card", "divider"):
                        self.assertEqual(len(out.splitlines()[0]), max(cols, 0))

    def test_failure_and_run_time_are_shown_once(self):
        self.style("divider")
        out = self.fish("__bbkos_return 127; set CMD_DURATION 65000; __bbkos_remember; fish_prompt; fish_prompt --final-rendering; echo; echo NEXT; fish_prompt", 90)
        first, following = out.split("NEXT")
        self.assertIn("✗ 127", first)
        self.assertNotIn("✗", following)
        self.assertNotIn("took", following)

    def test_time_format(self):
        self.assertEqual(self.fish("for m in 1000 7300 65000 3700000; __bbkos_time $m; end").splitlines(), ["1s", "7s", "1m 5s", "1h 1m"])

    def test_switches(self):
        self.style("divider", path=0, duration=0, clock=0)
        out = self.fish("set -g __bbkos_ms 5000; fish_prompt")
        self.assertEqual(out.splitlines()[0], "─" * 60)

    def test_no_bold_in_the_styles_with_a_right_prompt(self):
        # fish does not notice that the right prompt's colour reset ends bold, so typed text would lose it
        for style in STYLES:
            self.style(style)
            out = self.fish("fish_prompt >/dev/null; test -n \"$(fish_right_prompt)\"; and echo RIGHT; "
                            "echo $fish_color_normal $fish_color_command $fish_color_param $fish_color_option $fish_color_quote $fish_color_valid_path")
            self.assertEqual("RIGHT" in out, style in ("card", "tag"), style)
            self.assertEqual("--bold" in out, "RIGHT" not in out, style)

    def test_branch_and_venv(self):
        subprocess.run(["git", "init", "-q", "-b", "topic", str(self.work)], check=True)
        self.style("pills")
        out = self.fish("fish_prompt", 90, VIRTUAL_ENV="/x/myenv")
        self.assertIn("topic", out)
        self.assertIn("(myenv)", out)

    def test_missing_state_file_is_a_card(self):
        self.assertTrue(self.fish("fish_prompt").startswith("╭─"))

    @unittest.skipUnless(shutil.which("starship"), "starship is not installed")
    def test_classic_and_back(self):
        self.style("classic")
        path = self.base / "prompt.fish"
        out = self.fish("fish_prompt; echo; echo T=$fish_transient_prompt; echo SPLIT; "
                        f"echo 'set -g __bbkos_p_style card' > {path}; fish_prompt; echo; echo T=$fish_transient_prompt; echo SPLIT; "
                        f"echo 'set -g __bbkos_p_style classic' > {path}; fish_prompt")
        a, b, c = out.split("SPLIT")
        self.assertIn("T=0", a)
        self.assertNotIn("╭", a)
        self.assertIn("╭─", b)
        self.assertIn("T=1", b)
        self.assertNotIn("╭", c)
        self.assertIn("❯", c)

    def session(self, *lines, cols=60):
        """Type lines into an interactive fish; returns what it printed, without colours."""
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.work)
            os.execvpe("fish", ["fish", "-C", f"set -g fish_greeting; source {FILE}"], self.env)
        self.addCleanup(os.close, fd)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, cols, 0, 0))

        def read(quiet, limit=8.0):
            out, end = b"", time.monotonic() + limit
            while time.monotonic() < end and select.select([fd], [], [], quiet)[0]:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    break
                out += data
                if b"\x1b[0c" in data or b"\x1b[c" in data:
                    os.write(fd, b"\x1b[?62;c")
            return out
        out = read(1.0)
        for line in lines:
            os.write(fd, line.encode())
            out += read(0.4)
            os.write(fd, b"\r")
            out += read(0.4)
        os.write(fd, b"exit\r")
        read(0.3)
        os.waitpid(pid, 0)
        return plain(out.decode(errors="replace"))

    def test_chat_moves_a_sent_command_to_the_right_but_not_a_long_one(self):
        self.style("chat", spacing=0)
        out = self.session("echo hi", "echo " + "x" * 70)
        self.assertIn(" " * (60 - len("echo hi") - 4) + "❯ ", out)
        self.assertNotIn(" " * 30 + "❯ echo x", out)

    def test_card_is_closed_and_the_exit_status_survives(self):
        self.style("card")
        out = self.session("false", "echo code=$status")
        self.assertIn("╰" + "─" * 58 + "╯", out)
        self.assertIn("code=1", out)


if __name__ == "__main__":
    unittest.main()
