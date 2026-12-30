# How it works

[Back to the README](../../README.md)


## The parts

| Part | Does | Where |
|---|---|---|
| Hyprland | Windows, workspaces, animations, shortcuts | `dotfiles/hypr` |
| Quickshell | Bar, rail, menu, notifications, popups, settings window | `dotfiles/quickshell` |
| `bbkos-theme` | Turns your settings and wallpaper into colours and config for all the others | `dotfiles/bin` |
| Stow | Links `dotfiles/` into your home folder | `install.sh` |

## What happens when you change a setting

1. The settings window writes one value to `~/.config/bbkos/settings.json`. Values are checked first.
2. `bbkos-theme` regenerates the files that depend on it, in `~/.local/state/bbkos/theme/`. With a new wallpaper, [matugen](https://github.com/InioX/matugen) works out the palette.
3. The shell, terminal, windows and lock screen pick up the new files. You do not need to log out.

Do not edit the generated files: they are overwritten. Change the setting, or for anything specific to Hyprland edit `~/.config/hypr/hyprland.lua`.

## How stage mode works

Each group of windows is its own Hyprland workspace. The rail shows a card for each group on the current desktop, and dropping a card on another moves its windows into that workspace, where Hyprland tiles them. Details: [stage notes](../modules/stage.md).

## Folders

```
install.sh  uninstall.sh  lib.sh    detection, packages, stow, backups
packages/                           core, extras, optional-*, hw-* lists (plain text, one package per line)
dotfiles/                           Stow packages (see dotfiles/README.md)
templates/  defaults/  assets/      rendered files, shipped look, wallpaper and screenshots
scripts/  power/  touchpad/         root helpers (each has --uninstall), omasnap and dictation installers
docs/modules/                       one doc per component: what it is, where its config lives, how to undo it
tests/                              python3 -m unittest discover -s tests/<area>
.claude/skills/bbkos/  AGENTS.md    the agent skill
```

## Changing it with an AI agent

The repo ships an agent skill. In Claude Code it loads on its own when you work here: ask *"make the bar taller"*, *"add a shortcut for X"* or *"the touchpad stopped working"* and it uses the right tool (`bbkos-theme`, `bbkos-keybinds`, `bbkos-touchpad-reset`). It encodes the rules that were learned the hard way: never run `sudo` for you, read the live state before fixing, Hyprland config is Lua (not `hyprland.conf`), check the screen is unlocked before touching the session, settings only through the tool. Every `bbkos-*` command and its doc is indexed in `.claude/skills/bbkos/modules-index.md`.

Other agents (Codex, opencode, Gemini CLI, Cursor, …): they read `AGENTS.md`, which points at the same skill; copy `.claude/skills/bbkos/` to where yours looks for skills if it has such a folder. `Super+Ctrl+Enter` opens a terminal running `claude` in the checkout (install Claude Code first: not part of the installer).

## Developer notes

[`docs/modules/`](../modules/) has one note per component: what it is, how it works, what was tried and how to undo it. They are working notes from one machine, so measurements and some paths are the author's.
