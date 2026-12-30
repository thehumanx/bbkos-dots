# Crash alerts (bbkos-crash-watch)

Added 2026-12-24. A notification when one of your programs crashes ("omanote crashed", a click shows the details from `coredumpctl info` in a terminal) or is stopped because memory ran out ("Memory ran out", with the app's name). User service `bbkos-crash-watch.service`; code `bbkos_theme/crashwatch.py`.

- **How:** it waits on the system journal for three message ids (core dump, systemd-oomd kill, kernel out-of-memory kill). Nothing is polled; it holds about 23 MB. Reference: Omarchy's `omarchy-crash-watch` (MIT).
- **Once a minute per program**, so a crash loop is one alert. A crash within 15 s of an out-of-memory kill counts as part of it.
- **Left out:** other users' programs, CMake's probe programs, and anything from a bbkOS test shell (another `HOME`, or inside a nested Hyprland).
- **When the shell itself crashes** there is no notification server for a moment, so sending is tried for 30 s.
- **Do not disturb** keeps alerts in the history only, like other notifications. To switch them off: the app "Crash alerts" on the Notifications page, or `systemctl --user disable --now bbkos-crash-watch`.
- `bbkos-check` still lists the session's crashes, and checks that this service runs.

**Verified (2026-12-24):** a real crash (`SIGSEGV`) and a real kill by a memory limit each gave one entry in the history; `tests/theme/test_crash_watch.py`. **Not verified:** a kill by systemd-oomd, a crash of Quickshell itself, the click opening the terminal.
