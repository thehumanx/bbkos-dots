# Installing

[Back to the README](../../README.md)


## Before you start

- Arch Linux, or a derivative with the same repositories. A fresh install with a user account is the easiest start.
- Hyprland **0.55 or newer** in your repositories. The installer stops if it is older: run `sudo pacman -Syu` first.
- A working network connection.

```sh
sudo pacman -S --needed git stow
git clone https://github.com/thehumanx/bbkos-dots.git
cd bbkos-dots
./install.sh --detect
./install.sh --dry-run
./install.sh
```

`--detect` prints your hardware and the package list, then stops. `--dry-run` goes through every step and prints the `sudo` commands instead of running them.

**Keep the folder where it is.** Your config files are links into it.

![The installer listing the detected hardware](../../assets/screenshots/installer.png)

## Starting it

The installer does not set up a login screen. Log out, then from a TTY:

```sh
uwsm start hyprland-uwsm.desktop
```

If you have a login screen, pick *Hyprland (uwsm-managed)* there. To log in through greetd, see the [session notes](../modules/session.md).

The session may start on the lock screen: type your usual password. Next: [your first 10 minutes](first-steps.md).

## What the installer does

1. **Detects hardware** (see below) and builds a package list from `packages/*.txt`. Official repos only unless you opt in to dictation. Packages already installed are not touched.
2. Runs `sudo pacman -S --needed …` once, showing the list. Nothing is installed silently.
3. **Moves any file in the way** to `~/.local/share/bbkos/backup/<time>/`, then links the dotfiles with Stow. Nothing is overwritten.
4. Renders the two files that hold absolute paths (`hyprlock.conf`, `gtk-4.0/gtk.css`), copies `defaults/settings.json` to `~/.config/bbkos/` if you have none, sets the default wallpaper and generates the theme.
5. Enables the user services (`quickshell`, `cliphist`, `hypridle`, `bbkos-crash-watch`, and `bbkos-camera` if you have a webcam), and asks before enabling `NetworkManager`, `bluetooth`, `systemd-oomd` and `power-profiles-daemon` or installing root helpers.
6. Builds [omasnap](https://github.com/omacom/omasnap) (screenshots, OCR, annotation) from source at a pinned commit.

## Hardware detection

| Detected | Installed |
|---|---|
| CPU Intel / AMD | `intel-ucode` / `amd-ucode` |
| GPU Intel / AMD / NVIDIA | `mesa` + `vulkan-intel` + `intel-media-driver` / `vulkan-radeon` / `nvidia-open-dkms` + `nvidia-utils` (older NVIDIA cards: edit `packages/hw-nvidia-gpu.txt`) |
| Intel HD audio controller | `sof-firmware` |
| Battery (laptop) | `powertop`; offers the power and lid helpers and `power-profiles-daemon` |
| No Bluetooth / no Wi-Fi | drops `bluez*`, `bluetui` / `iw` |
| I2C touchpad | offers the touchpad stall fix |
| btrfs root | `btrfs-progs`; offers snapper snapshots |
| Intel Core Ultra (Meteor Lake and newer) | offers `intel-lpmd` |
| `tlp` or `auto-cpufreq` enabled | skips `power-profiles-daemon` (they conflict) |
| `iwd` or `systemd-networkd` running | leaves your network stack alone (the Wi-Fi panel needs NetworkManager) |

## Options

```
./install.sh [--detect] [--dry-run] [-y] [--with LIST] [--no-extras] [--no-packages]
             [--no-omasnap] [--no-services] [--no-system]
--with   dictation,android,remote,snapshots,lpmd,touchpad,all
```

`--dry-run` runs every step and prints the `sudo` commands instead of running them. `--no-system` touches nothing outside `$HOME` except `pacman`.

## Updating

```sh
git pull && ./install.sh --no-packages    # re-link, re-render, regenerate the theme
```

What changed in each update: [CHANGELOG.md](../../CHANGELOG.md).

## Uninstalling

```sh
./uninstall.sh                # unlink, remove rendered files, disable user services, restore the files it moved aside
./uninstall.sh --system       # also remove the root helpers and the system services it enabled
./uninstall.sh --packages     # also pacman -Rns the packages install.sh added (not those you already had)
./uninstall.sh --purge        # also delete ~/.config/bbkos, ~/.local/state/bbkos and the backups
```

`--dry-run` shows what would happen. Your own settings stay unless you pass `--purge`.

## What has been tested

| | |
|---|---|
| **Used every day** | One laptop: Lenovo Slim 7, Intel Core Ultra 7, Intel Arc graphics, btrfs |
| **Checked for this repository** | Hardware detection and package list on that laptop; linking, backup and uninstall in a throwaway home folder that already had config files; the theme from an empty home folder; the test suites |
| **Not tested** | A complete install and first login on a fresh machine. AMD and NVIDIA graphics, desktops without a battery, and systems without btrfs: written from the Arch Wiki |

If you try one of the untested paths, an [issue](https://github.com/thehumanx/bbkos-dots/issues) saying what happened helps a lot, also when it simply worked.
