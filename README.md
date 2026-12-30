<div align="center">

# bbkOS dots

**An Arch Linux desktop where every app gets the whole screen, and the rest wait one click away.**

Built on Hyprland and Quickshell. Coloured by your wallpaper. Set up from a settings window, not from config files.

[Install](#install) · [What makes it different](#what-makes-it-different) · [First 10 minutes](docs/guide/first-steps.md) · [All guides](#guides) · [Changelog](CHANGELOG.md)

![Dropping a terminal and an editor onto a browser's card, so the three windows tile side by side](assets/screenshots/group.webp)

</div>

## Install

You need Arch Linux (or a derivative with the same repositories), a normal user with `sudo`, and Hyprland 0.55 or newer in your repositories.

```sh
sudo pacman -S --needed git stow
git clone https://github.com/thehumanx/bbkos-dots.git
cd bbkos-dots
./install.sh --detect     # look first: changes nothing
./install.sh              # asks a few questions, then installs
```

Then log out and run `uwsm start hyprland-uwsm.desktop` from a TTY, or pick *Hyprland (uwsm-managed)* on your login screen.

- **Your files are safe.** Any config in the way is moved to a backup folder, never overwritten.
- **You can go back.** `./uninstall.sh` unlinks everything and puts your old files back.
- **You can rehearse.** `./install.sh --dry-run` walks through every step and only prints what it would do.

> [!NOTE]
> bbkOS is used every day on one Intel laptop. A complete install on a fresh machine, and the AMD and NVIDIA paths, **have not been tested yet**. Run `--detect` and `--dry-run` first, and please [open an issue](https://github.com/thehumanx/bbkos-dots/issues) with what you find. [What has been tested](docs/guide/install.md#what-has-been-tested)

## What makes it different

### Stage mode: one app at a time, or a few together

Every app opens full size. The others wait as live picture cards in a rail at the edge of the screen: click one to bring it forward. Drop a card onto another and the two tile side by side as one group, with one card and one stop in `Alt+Tab`. It is macOS Stage Manager's idea on a tiling compositor.

![Switching between windows while the active card flows from one to the next](assets/screenshots/stage.webp)

The card in front can melt into its window, as above, or stand out in three other ways:

![The four active card styles: outline, liquid, arrow and pull-out](assets/screenshots/active-card.jpg)

### Your wallpaper sets the colours

Pick a picture and the bar, settings, terminal, GTK apps, lock screen and window borders all follow it, in dark or light. Text colours are adjusted until they are readable on their background.

![The same desktop with four wallpapers, one of them in light mode](assets/screenshots/themes.jpg)

### A real settings app

`Super + ,` opens a window with 17 pages and 250 searchable rows: looks, bar, displays, sound, power, keyboard, touchpad and more. Changes apply as you make them, and every section has its own reset.

![The settings window on the Stage mode page](assets/screenshots/settings.jpg)

### Grid mode, or not

One switch turns the bar and rail into flat cells with one-pixel lines, sharp even at fractional scales. Leave it off for the rounded look in the other pictures. New installs start with it on: Settings > bbkOS > Grid mode. Either way, the bar and rail go on any edge.

![The same corner of the desktop with grid mode off, then on](assets/screenshots/layouts.jpg)

### One menu for everything

`Super + R` finds apps, web apps, commands and every single setting. It also calculates, searches the web, installs apps, and learns what you open.

![Searching the menu for "blur" lists every blur setting](assets/screenshots/menu.jpg)

## The small things

| | |
|---|---|
| **Alt+Tab with pictures** | Hold `Alt` to see every window or group. A quick tap jumps to the last one |
| **Quick preview** | Hold the space bar on a file in Thunar to look inside ([one-time setup](docs/guide/first-steps.md#worth-setting-up)) |
| **Screen tools** | Screenshots with annotation, copy text from the screen, recording, QR codes |
| **Drop onto a card** | Hold a dragged file over a card and that window comes forward to take it |
| **Clipboard history** | Text and images, with previews: `Super + Ctrl + V` |
| **Privacy lights** | The bar shows when an app uses your microphone, camera or screen |
| **Useful popups** | Calendar with world clocks and timers, sound, battery, Wi-Fi, Bluetooth, displays |
| **Terminal prompts** | Six styles that keep your commands apart from their output |
| **Tells you what broke** | A notification when an app crashes or memory runs out, and `bbkos-check` for a health check |

![Calendar, battery and sound popups](assets/screenshots/popups.jpg)

<details>
<summary><b>More pictures: Alt+Tab and the six prompt styles</b></summary>

![The Alt+Tab strip with a picture of every window](assets/screenshots/alttab.webp)

![The six terminal prompt styles](assets/screenshots/prompts.jpg)

</details>

## How it works

There is one settings file. The settings window, the menu and the `bbkos-theme` command all edit it, and everything else is generated from it.

```mermaid
flowchart LR
    W[Wallpaper] --> T
    A[Settings window] --> J[settings.json]
    B[bbkos-theme] --> J
    J --> T[Theme engine]
    T --> S[Bar, rail, menu, popups]
    T --> H[Windows and shortcuts]
    T --> K[Terminal and GTK apps]
    T --> L[Lock screen]
```

- **[Hyprland](https://hypr.land)** draws the windows, using its new Lua config.
- **[Quickshell](https://quickshell.org)** draws the bar, rail, menu, notifications, popups and settings. They are one program, so they look and behave alike.
- **[GNU Stow](https://www.gnu.org/software/stow/)** links the files from this repository into your home folder, so `git pull` updates them. Your settings are a separate copy that updates never touch.

More in [How it works](docs/guide/how-it-works.md).

## Is it for you?

**Probably yes** if you want a tiling desktop that is ready to use, like changing how things look without editing files, and are comfortable on Arch.

**Probably not yet** if you need something proven on many machines, do not use Arch, or already have a Hyprland config you love. Parts are hard to lift out one by one.

## Guides

| | |
|---|---|
| **[Installing](docs/guide/install.md)** | What the installer does, hardware detection, options, updating, uninstalling |
| **[First 10 minutes](docs/guide/first-steps.md)** | The keys to know, and what to try first |
| **[Settings and bar](docs/guide/settings.md)** | Every settings page and bar widget, and how to change things from a terminal |
| **[How it works](docs/guide/how-it-works.md)** | The parts, the folders, and changing bbkOS with an AI agent |
| **[When something goes wrong](docs/guide/troubleshooting.md)** | Common problems, and how to get back to a working desktop |
| **[Developer notes](docs/modules/)** | One detailed note per component, written while building it |

## Credits

[Hyprland](https://hypr.land) and the hypr* tools · [Quickshell](https://quickshell.org) · [matugen](https://github.com/InioX/matugen) · [uwsm](https://github.com/Vladimir-csp/uwsm) · [omasnap](https://github.com/omacom/omasnap) from the Omarchy project · [oma-cast](https://github.com/typecraft-dev/oma-cast) (the idea behind the menu) · macOS Stage Manager (stage mode) · ideas from [end-4/dots-hyprland](https://github.com/end-4/dots-hyprland), [Caelestia](https://github.com/caelestia-dots/caelestia) and [Omarchy](https://github.com/basecamp/omarchy).

MIT, see [LICENSE](LICENSE). The wallpaper is not covered, see [NOTICE](NOTICE).
