# QR codes (bbkos-qr)

Added 2026-12-24. `bbkos-qr camera` reads a code held up to the webcam, `bbkos-qr screen` one that is on the screen; then it offers to join the Wi-Fi network, open the link, or copies the text. Code: `bbkos_theme/qr.py`. Needs `zbar` (`sudo pacman -S zbar`).

**Use:** in the menu (the owner's key is `Super+Space`), "Scan QR code" and "Scan QR code on the screen". Both are also shortcuts to choose on the Keybindings page (`qr-camera`, `qr-screen`); neither has a key by default.

## What happens with a code

| Code | Result |
|---|---|
| `http://` or `https://` link | "Open example.com?" with the full address; a click opens it. The title is the real host, not a `user@` in front of it |
| Wi-Fi (`WIFI:`) | "Join NAME?"; a click joins. A saved network of that name is tried first, then a new profile with the code's password; a new profile that does not connect is deleted again |
| anything else | copied. Other link types (`file:`, `ssh:`, ...) count as text and are never opened |
| Wi-Fi with a user name (enterprise), WEP, damaged | says why it cannot be used |

- **Nothing opens or joins without a click**: a code can say anything.
- **The password** goes to `nmcli connection edit` through its standard input, never on a command line (other programs can read those), and is not shown. A name or password with a line break is refused, since it would be a command to that editor. WPA3-only networks (seen in the last scan) use `sae`.
- **Do not disturb** does not hide these popups, and they stay out of the history (`notifications.md`, "Answers").
- **Camera:** mpv shows a mirrored 1280x720 picture; five times a second a frame goes to memory (`$XDG_RUNTIME_DIR`) and to `zbarimg`. The camera is off again before anything is asked. It closes on a code, Esc, `q` or after 90 s. In use by another app: it says by which.
- **Screen:** every monitor is captured and read side by side; the focused one wins. Several codes on it: drag around one. A picture with no code is read again inverted (light-on-dark codes) and at double size (tiny codes).

References: Omarchy's `omarchy-capture-qr` (grim into zbarimg, QR codes only) and Android's show-then-tap.

## Verified (2026-12-24)

Tests in `tests/theme/test_qr.py`. Live: a text code read from the screen and copied; the link question shown in do not disturb, opened only by a click (through the hook, with a stand-in for the browser); the camera window with a test picture instead of the webcam (`BBKOS_QR_SOURCE`), Esc, and an early stop. Codes from 80 to 500 px, both light and dark, pasted into a capture of the owner's screen: all read. A Wi-Fi profile with an awkward password was saved, read back and deleted.

**Not verified:** the real webcam (focus at close range, and whether the owner's fixed exposure washes out a bright phone screen), really joining a network from a code, a real mouse click.
