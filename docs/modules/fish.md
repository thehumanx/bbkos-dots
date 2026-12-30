# Module: fish shell

Applied: 2026-10-18 (Task 3). Dotfiles: `dotfiles/fish`, `dotfiles/kitty` (managed with GNU Stow).

## What is configured

- `fish` (interactive) and its prompt ("Prompt styles"; `starship` only for the Classic style). The **login shell stays bash** (`getent passwd bbk` → `/usr/bin/bash`), so `uwsm`, greetd and scripts keep a POSIX environment. Fish is started only by kitty (`shell fish` in `kitty.conf`).
- `dotfiles/fish/.config/fish/config.fish`: adds `~/.local/bin` to PATH, empties the greeting, color aliases, and `bbkos-prompt.fish` (the prompt, below).
- `dotfiles/fish/.config/fish/functions/bbk.fish` (2026-10-26): `bbk` does `cd ~/.local/share/bbkos/repo` and runs `claude`, passing arguments on (`bbk -c` continues the last session). Stowed with `--no-folding`, so `~/.config/fish/functions` is a real directory holding the link.
- Starship's glyphs need a Nerd Font; installed in Task 7. Until then some symbols may show as boxes.

## Prompt styles (2026-12-25)

Owner: "my input line and the system's result looks the same". `~/.config/fish/bbkos-prompt.fish` draws the prompt in the style chosen in Settings, Appearance › Terminal (`terminal.promptStyle`):

| Style | A command is set apart by |
|---|---|
| `card` (default) | a box around it |
| `divider` | a line above it, with folder, branch, run time and clock |
| `pills` | coloured folder and branch blocks above it |
| `chat` | moving to the right when sent; a long or multi-line one stays on the left |
| `tag` | one line: the folder as a coloured label, red after a failure |
| `classic` | starship with its defaults, as before (the switches do not apply) |

- **Switches:** `promptPath` (folder, git branch, Python venv), `promptDuration` (from 1 s), `promptClock`, `promptSpacing`. A failed command shows `✗ code` and a red mark in the next prompt, once.
- **How:** `bbkos-theme` writes `~/.local/state/bbkos/theme/prompt.fish`; the prompt reads it each time, so open terminals follow at their next prompt. Terminals opened before 2026-12-25 keep starship until reopened. Without the file: Card. Colours are kitty's ANSI colours; only the line colour is written to the file (`render.PROMPT_LINE_STRENGTH`).
- fish draws the prompt again with `--final-rendering` when a command is sent (`fish_transient_prompt`); Chat uses it. `fish_preexec` draws the bottom of the Card.
- **No bold in Card and Tag:** they have a right prompt, whose colour reset also ends bold; fish 4.10 does not notice, and text typed after it lost its bold.
- **Limit:** making a window narrower wraps the lines already printed by Card and Divider (kitty reflows old text). New prompts fit. Pills and Chat are hardly affected.
- **Cost:** 9 ms per prompt (starship 18 ms), nothing runs in between. Measured in the repo, 2026-12-25.
- **Rejected:** a starship config per style (cannot draw the box's bottom or move the command); Warp (replaces kitty); the band, notebook and headline styles (owner, after seeing them). Ideas from end-4, caelestia, Omarchy and Tokyo Night.
- Tests: `tests/theme/test_fish_prompt.py`. To see a style without touching the desktop: kitty in `Xvfb` with `BBKOS_STATE_DIR` set to a folder holding a `prompt.fish`.

## Stow notes (important)

Link with `--no-folding` for anything that writes state into its own directory:

```
stow -d ~/.local/share/bbkos/repo/dotfiles -t ~ kitty
stow -d ~/.local/share/bbkos/repo/dotfiles --no-folding -t ~ fish
```

Without `--no-folding`, Stow links the whole `~/.config/fish` directory into the repo and fish writes `fish_variables` (local state) into git. `dotfiles/.gitignore` also excludes it. `fish_variables` is a real local file, not tracked.

## Why fish

See `docs/decisions/0001-foundation-and-safety.md`. Alternatives: zsh (more plugins, needs config), bash (no features). Scripts keep a bash shebang.

## Undo

`stow -D -d ~/.local/share/bbkos/repo/dotfiles -t ~ fish kitty`; kitty falls back to the login shell (bash).
