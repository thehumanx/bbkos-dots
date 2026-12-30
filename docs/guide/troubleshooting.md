# When something goes wrong

[Back to the README](../../README.md)


Start with the health check. It names what is wrong, and usually where to look:

```sh
bbkos-check
```

| Problem | Try |
|---|---|
| **The bar and rail are gone** | They may be hidden: `Super+Shift+Space`. Otherwise `systemctl --user restart quickshell`, then `journalctl --user -u quickshell -n 50` for the reason |
| **The installer says Hyprland is too old** | `sudo pacman -Syu`, then run it again. The config needs 0.55 or newer |
| **Colours look wrong or did not change** | `bbkos-theme apply` |
| **A setting made things worse** | "Reset these" in that section, or `bbkos-theme reset SECTION`. `bbkos-theme reset` alone resets **everything** |
| **A shortcut does nothing** | Settings > Keyboard > Shortcuts shows what each key does |
| **No Wi-Fi in the popup** | It needs NetworkManager. The installer leaves `iwd` and `systemd-networkd` alone if you use them |
| **Screenshots do nothing** | The screenshot tool is built during the install. Try again: `bash scripts/install-omasnap.sh` |
| **Hyprland reports config errors** | `hyprctl configerrors` lists them |
| **The touchpad stopped working** | `bbkos-touchpad-reset`, if you chose the touchpad fix during the install |

## Getting your old desktop back

From a terminal, or a TTY (`Ctrl+Alt+F3`) if the desktop does not start:

```sh
cd bbkos-dots        # wherever you cloned it
./uninstall.sh --dry-run
./uninstall.sh
```

This removes the links and restores the files the installer moved aside. The backups are in `~/.local/share/bbkos/backup/`.

## Reporting a problem

[Open an issue](https://github.com/thehumanx/bbkos-dots/issues) with what you did, what happened, and the output of `bbkos-check` and `./install.sh --detect`. Read them through first and remove anything private.
