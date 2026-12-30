"""bbkos-qr: read a QR code from the webcam or from the screen, then offer to do what it says (docs/modules/qr.md).

  bbkos-qr camera   a small mirrored camera window; hold the code up to it (Esc or q closes it)
  bbkos-qr screen   the focused monitor at once, then any other; when it shows several codes, drag around the one you want

A web link opens and a Wi-Fi network is joined only after a click on the notification, which names the site or the network
first: a code can say anything. Any other text goes to the clipboard. References: Omarchy's omarchy-capture-qr (grim into
zbarimg, QR codes only) and Android's "show it, then tap". zbarimg (package zbar) does the reading."""
import base64
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

APP = "QR code"
WINDOW_CLASS = "bbkos-qr"
CAMERA_SECONDS = 90
ZBAR = ["zbarimg", "-q", "--xml", "-Sdisable", "-Sqrcode.enable", "-"]     # other codes misread dense screen content


class QrError(Exception):
    pass


def _run(argv, **kw):
    kw.setdefault("capture_output", True)
    return subprocess.run(argv, timeout=kw.pop("timeout", 20), **kw)


# Not kept in the history (a link or a network name is nobody's business later), and shown in do not disturb too: you asked.
SEND = ["notify-send", "-a", APP, "-e", "-h", "boolean:x-bbkos-answer:true"]


def notify(title, body="", *extra):
    subprocess.run([*SEND, *extra, title, body], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ask(title, body):
    """True when the notification is clicked."""
    r = subprocess.run([*SEND, "-t", "20000", "-A", "default=Open", "--wait", title, body], capture_output=True, text=True)
    return r.stdout.strip() == "default"


# --- what a code says --------------------------------------------------------------------------------------------------

def _wifi_fields(rest):
    """T:WPA;S:name;P:pass;; with \\ escaping \\ ; , : and "."""
    fields, buf, i = {}, "", 0
    while i < len(rest):
        ch = rest[i]
        if ch == "\\" and i + 1 < len(rest):
            buf += rest[i:i + 2]
            i += 2
            continue
        if ch == ";":
            key, sep, value = buf.partition(":")
            if sep and key.upper() not in fields:
                fields[key.upper()] = re.sub(r"\\(.)", r"\1", value, flags=re.S)
            buf = ""
        else:
            buf += ch
        i += 1
    return fields


def _control(text):
    return any(ord(c) < 32 or ord(c) == 127 for c in text)


def classify(text):
    if text[:5].upper() == "WIFI:":
        f = _wifi_fields(text[5:] + ";")
        ssid, password = f.get("S", ""), f.get("P", "")
        sec = (f.get("T") or ("WPA" if password else "nopass")).upper()
        if not ssid or _control(ssid) or _control(password):       # a line break would be a command to nmcli's editor
            return {"kind": "unsupported", "why": "The Wi-Fi code is damaged."}
        if "EAP" in sec or "E" in f:
            return {"kind": "unsupported", "why": f"{ssid} needs a user name: join it from the Wi-Fi popup."}
        if sec == "NOPASS":
            return {"kind": "wifi", "ssid": ssid, "password": "", "security": "nopass", "hidden": f.get("H", "").lower() == "true"}
        if sec not in ("WPA", "WPA2", "WPA3", "SAE"):
            return {"kind": "unsupported", "why": f"{ssid} uses {sec}, which is too old to be safe."}
        if not 8 <= len(password.encode()) <= 64 and sec not in ("SAE", "WPA3"):
            return {"kind": "unsupported", "why": "The password in the Wi-Fi code has the wrong length."}
        return {"kind": "wifi", "ssid": ssid, "password": password, "security": "SAE" if sec in ("SAE", "WPA3") else "WPA",
                "hidden": f.get("H", "").lower() == "true"}
    if re.fullmatch(r"https?://[^\s\x00-\x1f\x7f]+", text, re.I):
        try:
            host = urlsplit(text).hostname
        except ValueError:
            host = None
        if host:
            return {"kind": "link", "url": text, "host": host}     # the real host, not a "user@" in front of it
    return {"kind": "text", "text": text}


# --- doing it ---------------------------------------------------------------------------------------------------------

def _nmcli(*args, timeout=20, **kw):
    try:
        return _run(["nmcli", *args], text=True, timeout=timeout, env={**os.environ, "LC_ALL": "C.UTF-8"}, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", "timed out")


def _known(ssid):
    for line in _nmcli("-t", "-f", "NAME,UUID,TYPE", "connection", "show").stdout.splitlines():
        if not line.endswith(":802-11-wireless"):
            continue
        ident = line.rsplit(":", 2)[1]
        if _nmcli("--escape", "no", "-g", "802-11-wireless.ssid", "connection", "show", "uuid", ident).stdout.rstrip("\n") == ssid:
            return ident
    return None


def _wpa3_only(ssid):
    seen = [l.rpartition(":")[2] for l in _nmcli("--escape", "no", "-t", "-f", "SSID,SECURITY", "device", "wifi", "list", "--rescan", "no").stdout.splitlines()
            if l.rpartition(":")[0] == ssid]
    return bool(seen) and all("WPA3" in s and "WPA2" not in s and "WPA1" not in s for s in seen)


def join(c):
    """True when joined. A saved network is tried as it is first; a new profile that does not connect is removed again."""
    known = _known(c["ssid"])
    if known and _nmcli("connection", "up", "uuid", known, timeout=60).returncode == 0:
        return True
    ident = str(uuid.uuid4())
    add = _nmcli("connection", "add", "type", "wifi", "con-name", c["ssid"], "ssid", c["ssid"], "connection.uuid", ident,
                 "802-11-wireless.hidden", "yes" if c["hidden"] else "no")
    if add.returncode != 0:
        return False
    ok = True
    if c["password"]:                       # through the editor's standard input: an argument would show in the process list
        mgmt = "sae" if c["security"] == "SAE" or _wpa3_only(c["ssid"]) else "wpa-psk"
        ok = _nmcli("connection", "edit", "uuid", ident,
                    input=f"set wifi-sec.key-mgmt {mgmt}\nset wifi-sec.psk {c['password']}\nsave persistent\nquit\n").returncode == 0
    if ok and _nmcli("connection", "up", "uuid", ident, timeout=60).returncode == 0:
        return True
    _nmcli("connection", "delete", "uuid", ident)
    return False


def act(text):
    c = classify(text)
    if c["kind"] == "link":
        if ask(f"Open {c['host']}?", f"{c['url'][:300]}\nClick to open."):
            subprocess.Popen(["xdg-open", c["url"]], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait()
    elif c["kind"] == "wifi":
        if ask(f"Join {c['ssid']}?", ("Wi-Fi network" if c["password"] else "Wi-Fi network without a password") + "\nClick to join."):
            if join(c):
                notify(f"Joined {c['ssid']}")
            else:
                notify(f"Could not join {c['ssid']}", "It may be out of range, or the password in the code is wrong.")
    elif c["kind"] == "unsupported":
        notify("Cannot use this QR code", c["why"])
    else:
        subprocess.run(["wl-copy"], input=c["text"].encode(), check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        notify("QR code copied", c["text"][:200])


# --- reading ----------------------------------------------------------------------------------------------------------

def parse_xml(xml):
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8", "replace")
    if not xml.strip():
        return []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    out = []
    for data in root.iter("{http://zbar.sourceforge.net/2008/barcode}data"):
        text = data.text or ""
        if data.get("format") == "base64":
            text = base64.b64decode(text).decode("utf-8", "replace")
        if text and text not in out:
            out.append(text)
    return out


def _grab(*where):
    return _run(["grim", "-t", "ppm", *where, "-"]).stdout          # uncompressed: packing a full screen as PNG takes longer than reading it


# zbar misses light-on-dark codes and very small ones, so a picture without a code gets a second and a third look.
LOOKS = ([], ["-negate"], ["-filter", "point", "-resize", "200%"])


def look(image, change):
    if change:
        image = _run(["magick", "ppm:-", "-colorspace", "gray", *change, "pgm:-"], input=image).stdout
    return parse_xml(_run(ZBAR, input=image).stdout)


def decode(images):
    """The texts in the first of the pictures that has any; the pictures are read side by side."""
    with ThreadPoolExecutor(len(images)) as pool:
        for change in LOOKS:
            for found in pool.map(lambda i: look(i, change), images):
                if found:
                    return found
    return []


def screen():
    monitors = json.loads(_run(["hyprctl", "monitors", "-j"]).stdout)
    monitors.sort(key=lambda m: not m.get("focused"))                       # the focused one wins
    found = decode([_grab("-o", m["name"]) for m in monitors])
    if len(found) > 1:
        notify("Several QR codes", "Drag around the one you want.", "-t", "4000")
        region = subprocess.run(["slurp"], capture_output=True, text=True).stdout.strip()
        if not region:
            return 0
        found = decode([_grab("-g", region)])
    if not found:
        notify("No QR code on the screen", "Make it bigger or show all of it, then try again.")
        return 1
    act(found[0])
    return 0


def _mpv(path, *command):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(3)
        s.connect(path)
        s.sendall(json.dumps({"command": list(command), "request_id": 7}).encode() + b"\n")
        for line in s.makefile():
            reply = json.loads(line)
            if reply.get("request_id") == 7:
                return reply.get("error") == "success"
    return False


def camera_command(sock, source=None):
    if source:                                                     # BBKOS_QR_SOURCE: a test picture instead of the camera
        src = [source, "--loop-file=inf", "--image-display-duration=inf"]
    else:
        from bbkos_theme import camera
        dev = camera.find_device()
        if not dev:
            raise QrError("No camera found.")
        busy = camera.device_users()
        if busy:
            raise QrError("The camera is in use by " + ", ".join(busy) + ".")
        src = [f"av://v4l2:{dev}", "--profile=low-latency", "--untimed", "--no-cache",
               "--demuxer-lavf-o=video_size=1280x720,framerate=30,input_format=mjpeg"]
    return ["mpv", *src, "--no-config", "--no-audio", "--no-osc", "--really-quiet", "--vf=hflip", "--geometry=800x450",
            f"--title={APP}", f"--wayland-app-id={WINDOW_CLASS}", f"--input-ipc-server={sock}",
            "--osd-level=1", "--osd-msg1=Hold the QR code up to the camera  (Esc closes)", "--osd-font-size=28"]


def camera():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))                    # so that the camera is switched off below
    with tempfile.TemporaryDirectory(prefix="bbkos-qr-", dir=os.environ.get("XDG_RUNTIME_DIR")) as d:     # in memory
        sock, frame = os.path.join(d, "mpv"), os.path.join(d, "frame.jpg")
        proc = subprocess.Popen(camera_command(sock, os.environ.get("BBKOS_QR_SOURCE")), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        found, bound, end = [], False, time.monotonic() + CAMERA_SECONDS
        shown = False
        try:
            while not found and proc.poll() is None and time.monotonic() < end:
                time.sleep(0.2)
                try:
                    bound = bound or _mpv(sock, "keybind", "ESC", "quit")
                    if not _mpv(sock, "screenshot-to-file", frame, "video"):
                        continue
                    shown = True
                    with open(frame, "rb") as f:
                        found = parse_xml(_run(ZBAR, input=f.read()).stdout)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    continue                                       # mpv is still starting, or was just closed
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(3)
                except subprocess.TimeoutExpired:
                    proc.kill()
    if found:                                                      # the camera is off again before anything is asked
        act(found[0])
    elif not shown:
        raise QrError("The camera did not start.")
    return 0


def main(argv):
    if argv not in (["camera"], ["screen"]):
        print("usage: bbkos-qr camera|screen", file=sys.stderr)
        return 2
    if not shutil.which("zbarimg"):
        print("zbarimg is not installed: sudo pacman -S zbar", file=sys.stderr)
        if shutil.which("notify-send"):
            notify("QR scanning needs one package", "Run in a terminal: sudo pacman -S zbar")
        return 3
    try:
        return camera() if argv == ["camera"] else screen()
    except QrError as e:
        print(e, file=sys.stderr)
        notify("Cannot scan", str(e))
        return 1
    except subprocess.TimeoutExpired:
        notify("Cannot scan", "It took too long. Try again.")
        return 1
