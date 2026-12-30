"""bbkos-sleep-stats: how much battery the last sleep used (docs/modules/panels.md, "Last sleep"). hypridle runs `before` and
`after` around a sleep. `before` is in the shell script, because the laptop may freeze within a tenth of a second; the
rest is here. The idea and the charger rule are Omarchy's omarchy-sleep-stats (MIT); no root helper is needed."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

KEEP = 60
SHORTEST = 60          # seconds: below this the battery's own steps are larger than what was used


def state_dir():
    return Path(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "bbkos")


def parse(line):
    try:
        t, energy, full, ac = (int(x) for x in line.split())
    except ValueError:
        return None
    return {"time": t, "energy": energy, "full": full, "ac": ac}


def result(before, after, hibernated):
    seconds = after["time"] - before["time"]
    if seconds < SHORTEST or before["full"] <= 0:
        return None
    used = before["energy"] - after["energy"]
    charged = bool(before["ac"] or after["ac"] or used < 0)
    return {"time": after["time"], "seconds": seconds, "hibernated": hibernated, "charged": charged,
            "percent": None if charged else round(100 * used / before["full"], 1),
            "wh": None if charged else round(used / 1e6, 2),
            "watts": None if charged else round(used / 1e6 / (seconds / 3600), 2)}


def _hibernated(since):
    r = subprocess.run(["journalctl", "-k", "-q", "--no-pager", "-o", "cat", "--since", f"@{since - 5}", "-g", "hibernation: hibernation entry"],
                       capture_output=True, text=True)
    return "hibernation entry" in r.stdout


def load():
    try:
        d = json.loads((state_dir() / "sleep.json").read_text())
        return [h for h in d["history"] if isinstance(h, dict)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def after(line):
    mark = state_dir() / "sleep-before"
    try:
        before = parse(mark.read_text())
        mark.unlink()
    except OSError:
        return 0
    now = parse(line)
    r = result(before, now, _hibernated(before["time"])) if before and now else None
    if r:
        history = (load() + [r])[-KEEP:]
        tmp = state_dir() / f"sleep.json.{os.getpid()}"
        tmp.write_text(json.dumps({"last": r, "history": history}))
        tmp.replace(state_dir() / "sleep.json")
    return 0


def duration(seconds):
    m = round(seconds / 60)
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min"


def show():
    history = load()
    if not history:
        print("No sleep measured yet.")
    for h in reversed(history[-14:]):
        used = "charger connected" if h.get("charged") else f"{h['percent']}%  ({h['watts']} W)"
        print(f"{datetime.fromtimestamp(h['time']):%a %d %b %H:%M}  {duration(h.get('seconds', 0)):>12}  {used}{'  hibernated' if h.get('hibernated') else ''}")
    return 0


def main(argv):
    if argv[:1] == ["after"] and len(argv) == 2:
        return after(argv[1])
    if argv == ["show"]:
        return show()
    print("usage: bbkos-sleep-stats before|after|show", file=sys.stderr)
    return 2
