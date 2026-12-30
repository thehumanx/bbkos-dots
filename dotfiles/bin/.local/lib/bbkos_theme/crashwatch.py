"""bbkos-crash-watch: a notification when one of your programs crashes or is closed because memory ran out
(docs/modules/crash-alerts.md). Reads the journal as it is written; nothing is polled. The method, the message ids and the
rule "a crash right after an out-of-memory kill is part of it" are Omarchy's omarchy-crash-watch (MIT)."""
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

COREDUMP = "fc2e22bc6ee647b6b90729ab34a250b1"
OOMD_KILL = "d989611b15e44c9dbf31e3c81256e4ed"      # systemd-oomd closed a unit
OOM_KILL = "fe6faa94e7774663a0da52717891d8ef"       # the kernel killed a process of a unit
APP = "Crash alerts"
REPEAT_SECONDS = 60
OOM_GRACE_SECONDS = 15
CMAKE_PROBE = re.compile(r"/(.*/)?CMakeFiles/(CMakeScratch/TryCompile-[^/]+|CMakeTmp)/([^/]+/)?cmTC_[0-9a-fA-F]{5}")


def _text(value):
    return value if isinstance(value, str) else ""         # journalctl gives a list of bytes for non-UTF-8 values


def desktop_name(app_id):
    """The Name of an application's desktop entry, or None."""
    data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    for d in [data, *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]:
        try:
            lines = Path(d, "applications", app_id + ".desktop").read_text(errors="replace").splitlines()
        except OSError:
            continue
        return next((l[5:].strip() for l in lines if l.startswith("Name=")), None)
    return None


def unit_app(unit, names):
    """app-Hyprland-figma\\x2dlinux\\x2dnext-fb808a42.scope -> Figma (or the id when there is no desktop entry)."""
    m = re.fullmatch(r"app-(.+?)(?:[-@][0-9a-fA-F]+)?\.(?:scope|service)", unit)
    if not m:
        return ""
    app = re.sub(r"\\x([0-9a-f]{2})", lambda h: chr(int(h[1], 16)), m[1].split("-", 1)[-1])
    return names(app) or app


class Watcher:
    def __init__(self, uid, home, session, names=desktop_name):
        self.uid, self.home, self.session, self.names = str(uid), home, session, names
        self.last, self.last_oom = {}, None

    def _repeat(self, key, now):
        if now - self.last.get(key, -REPEAT_SECONDS) < REPEAT_SECONDS:
            return True
        self.last[key] = now
        return False

    def _foreign(self, environ):
        """A bbkOS test shell: another home folder, or a program inside a nested Hyprland."""
        env = dict(l.split("=", 1) for l in environ.splitlines() if "=" in l)
        return (env.get("HOME", self.home) != self.home
                or bool(self.session) and env.get("HYPRLAND_INSTANCE_SIGNATURE", self.session) != self.session)

    def alert(self, e, now):
        """The alert for one journal entry, or None: { title, body, pid }."""
        if e.get("MESSAGE_ID") in (OOMD_KILL, OOM_KILL):
            unit = _text(e.get("USER_UNIT"))
            if _text(e.get("_UID")) != self.uid or unit.endswith(".slice"):
                return None
            self.last_oom = now
            app = unit_app(unit, self.names)
            if self._repeat("oom " + app, now):
                return None
            return {"title": "Memory ran out", "body": f"{app or 'A program'} was stopped to keep the desktop running.", "pid": None}
        pid, exe = _text(e.get("COREDUMP_PID")), _text(e.get("COREDUMP_EXE"))
        if _text(e.get("COREDUMP_UID")) != self.uid or not pid.isdigit() or CMAKE_PROBE.fullmatch(exe):
            return None
        if self._foreign(_text(e.get("COREDUMP_ENVIRON"))):
            return None
        if self.last_oom is not None and now - self.last_oom <= OOM_GRACE_SECONDS:
            return None
        name = os.path.basename(exe) or _text(e.get("COREDUMP_COMM")) or "A program"
        if self._repeat(name, now):
            return None
        return {"title": f"{name} crashed", "body": "Click for the details.", "pid": pid}


def show(alert):
    """Send it. When the shell itself crashed there is no notification server for a moment, so try for half a minute."""
    argv = ["notify-send", "-a", APP, "-t", "10000"]
    if alert["pid"]:
        argv += ["-A", "default=Details", "--wait"]
    for _ in range(10):
        r = subprocess.run([*argv, alert["title"], alert["body"]], capture_output=True, text=True)
        if r.returncode == 0:
            break
        time.sleep(3)
    if alert["pid"] and r.stdout.strip() == "default":
        subprocess.Popen(["uwsm", "app", "--", "kitty", "--class", "bbkos-tui-crash", "-e", "sh", "-c",
                          'coredumpctl info "$1"; printf "\\nPress Enter to close. "; read -r _', "sh", alert["pid"]],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(argv):
    w = Watcher(os.getuid(), os.path.expanduser("~"), os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""))
    # -n 0: a restart of this service does not repeat old crashes.
    with subprocess.Popen(["journalctl", "-f", "-n", "0", "-o", "json", *(f"MESSAGE_ID={m}" for m in (COREDUMP, OOMD_KILL, OOM_KILL))],
                          stdout=subprocess.PIPE, text=True, errors="replace") as p:
        for line in p.stdout:
            try:
                a = w.alert(json.loads(line), time.monotonic())
            except ValueError:
                continue
            if a:
                print(a["title"], flush=True)
                threading.Thread(target=show, args=(a,), daemon=True).start()
    return 1                                                # journalctl ended: systemd starts the service again
