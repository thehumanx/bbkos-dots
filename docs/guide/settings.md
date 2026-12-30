# Settings and bar

[Back to the README](../../README.md)

`Super+,` opens the settings window: 17 pages in five groups, 250 searchable rows. Every value lives in `~/.config/bbkos/settings.json`; `bbkos-theme set section.key value` changes the same thing from a terminal.

| Group | Page (tabs) | What you can change |
|---|---|---|
| **bbkOS** | **bbkOS** (Grid mode, Rail and pinned apps, Stage mode) | grid mode and round controls; pinned apps, recent files, the rail's edge, thickness, hugging, alignment, padding; the window cards and how the active one is marked |
| **Look** | **Appearance** (Wallpaper and colours, Style, Terminal) | wallpaper picker; dark or light, or switch by time of day; colour scheme (9 styles), contrast, accent strength; font, text size, radii, gaps, popup shadow, reduced motion; kitty font, padding, opacity and prompt style |
| | **Bar** (Layout, Look, Widgets) | position (any edge), thickness, floating, hugging, widget order by drag, switch any widget off; opacity, blur, pills, icon style; clock format, hover date, calendar week start, week numbers and moon, music widget width |
| | **Windows** (Look, Behaviour) | gaps, border, rounding, opacity, shadow, blur, animation speed; focus follows mouse, workspace switching |
| | **Lock screen** | avatar picture, position and size of every element (clock, date, welcome text, password field, battery), blur, brightness with auto-dim, 12/24 h |
| **Desktop** | **Notifications** | do not disturb, popup timeout and corner, history size, per-app mute, critical style |
| | **Apps** (Default apps, Startup, Launcher) | default browser, terminal, files, media; apps that start at login; menu web-search engine, calculator, forget what it learned |
| | **Capture and camera** | screenshot folder, preview and editor; recording area, audio, quality and folder; webcam exposure, white balance, power-line frequency |
| | **Privacy and wellbeing** | mic, camera and screen-sharing indicators; clipboard history (text and images); screen time and break reminders |
| **Devices** | **Network** | Wi-Fi, saved connections, Tailscale, screen mirroring to a phone |
| | **Displays** | per-monitor scale, resolution, layout, brightness (DDC/CI for external ones), night-light schedule |
| | **Sound** | outputs, inputs, volume, per-app volume |
| | **Power and sleep** (When idle, Lid and power button, Power profiles) | idle dim, lock and sleep timers, keep-awake; lid and power-button actions; profile tuning (CPU energy preference, turbo, power cap, battery charge mode) with the root helper |
| | **Keyboard** (Typing, Shortcuts, Dictation) | layout, repeat rate; rebind any shortcut; dictation status (service, backend, model, language; read-only) |
| | **Mouse and touchpad** (Mouse and cursor, Touchpad, Gestures) | speed, acceleration, natural scrolling, cursor theme and size; tap, scroll, disable while typing; what three- and four-finger swipes do, touchscreen edge swipe |
| **System** | **Accessibility** | reduced motion, contrast, larger text and cursor, slow keys |
| | **About and system** (About and updates, Reset) | system info and update check; reset a section, a page or everything |

Anything not in the window is a plain key in the JSON file; `bbkos-theme defaults` prints them all with their defaults.

## Bar widgets

Sixteen widgets, placed in the start, centre and end of the bar. Reorder them by dragging in Settings > Bar > Layout, where the switch at the start of each row takes a widget off the bar (it keeps its place for when you switch it back on); the icon sets and "icons only" are in Bar > Look. Widgets marked *when* hide themselves the rest of the time.

| Widget | Shows | Click · scroll · hover | Shown |
|---|---|---|---|
| **Workspaces** | one number per workspace | click activates | always |
| **Window title** | the focused window's icon and title, in a fixed-width cell | none | horizontal bars |
| **Clock** | day, date and time (`Sun 25, 5:26`) | click opens the calendar; hover shows the full date | always |
| **Music** | title of the song playing, any MPRIS player | click opens the player's app, middle click skips, scroll sets the volume; hover shows previous, play or pause, next | *when* a song plays or is paused (horizontal bars) |
| **Timer** | countdown, dim when paused, flashing red when done | click opens the timer popup: pause, +1 min, +5 min, reset | *when* a timer runs |
| **Updates** | icon and the number of pending repo updates | click opens a terminal running `bbkos-update` | *when* updates are pending |
| **Tray** | one icon per app that registers (black icons are recoloured to stay visible) | left click activates, middle click secondary, right click the app's menu | *when* an app registers an icon |
| **Display** | monitor icon and this monitor's brightness | click opens the display popup; scroll changes brightness by 5 % | always |
| **Audio** | speaker icon and volume | click opens the sound popup, middle click mutes, scroll changes volume by 5 % | always |
| **Bluetooth** | icon by state: off, connected (accent), idle | click opens the Bluetooth popup | *when* an adapter exists |
| **Network** | Wi-Fi name with signal bars, wired globe, or `off`, `connecting…`, `offline` | click opens the Wi-Fi popup | always |
| **Battery** | icon and charge: blue on the charger, green when full, red at 20 % or less | click opens the battery and power-profile popup | *when* a battery exists |
| **Notifications** | bell and unread count (`99+` above 99) | click opens the history sheet | always |
| **Recording** | red dot and elapsed time | click stops and saves | *when* recording |
| **Privacy** | amber glyphs for microphone, camera, screen share | none | *when* an app uses one |
| **Settings** | gear, accent while the window is open | click opens or closes the settings window | always |

While a widget's popup is open it gets a highlighted plate. The popup opens under the widget you clicked, on any bar edge. Details and how to add a widget: [bar notes](../modules/bar.md).

## Changing things from a terminal

| Do this | With |
|---|---|
| Look: colours, bar, gaps, radii, blur, fonts, lock screen | `Super+,` or `bbkos-theme set shell.barHeight 36` · `bbkos-theme status` |
| Wallpaper (colours follow it) | Settings > Appearance, `bbkos-theme wallpaper set FILE`, or right-click an image in Thunar |
| Keybindings | `bbkos-keybinds` (never edit the generated file) |
| Monitors | `bbkos-display` or the Display popup |
| Anything Hyprland-specific | `~/.config/hypr/hyprland.lua` is a symlink into this repo: edit it there, keep your changes on a branch |
| Go back to defaults | `bbkos-theme reset` (everything) or `reset SECTION` |

Your settings live in `~/.config/bbkos/settings.json`, a copy that the settings app writes to. `git pull` never touches it.
