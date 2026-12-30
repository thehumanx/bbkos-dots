# Your first 10 minutes

[Back to the README](../../README.md)


`Super` is the Windows key.

## Try these in order

1. **`Super + Q`** opens a terminal. It fills the screen.
2. **`Super + E`** opens Files. It fills the screen too, and the terminal becomes a card in the rail.
3. **Click the terminal's card** to bring it back. Click the card of the window you are in to return to the previous one.
4. **Drag one card onto another.** The two windows now sit side by side as a group. Right-click the card to take a window out.
5. **Hold `Alt` and press `Tab`** to see all windows. Let go to switch.
6. **`Super + R`** opens the menu. Type an app, a sum such as `12*8`, or a setting such as `blur`.
7. **`Super + ,`** opens Settings. Go to *Appearance* and choose a wallpaper: everything changes colour.
8. **Settings > bbkOS > Stage mode, "Active card"**: try *Liquid*, the style in the pictures. New installs start with *Outline*.
9. **Settings > bbkOS > Grid mode**: turn it off for the rounded look in the pictures. Bar thickness, pills and tint are under *Bar* and *Appearance*.

## Keys

| | Keys |
|---|---|
| **Apps** | `Super+Q` terminal · `Super+E` files · `Super+R` launcher · `Super+,` settings · `Super+L` power menu |
| **Windows** | `Super+C` close · `Super+V` float · `Super+F` fullscreen · `Alt+Tab` previews of the open windows |
| **Workspaces** | `Super+1…0` go to · `Super+Shift+1…0` move the window there · `Super+S` scratch workspace |
| **Capture** | `Super+Shift+S` screenshot · `Super+Shift+T` copy text from the screen (OCR) · `Super+Shift+R` record menu |
| **Tools** | `Super+Ctrl+V` clipboard history · `Super+;` emoji · `Super+Ctrl+X` dictation (opt-in) |
| **Session** | `Super+Ctrl+L` lock · `Super+Shift+Space` hide the bar |

All of them are editable in Settings > Keyboard > Shortcuts, or `bbkos-keybinds`.

Also useful: `Super + Tab` next workspace, `Super + arrows` move the focus, `Super + drag` move a floating window, `Super + M` log out.

## Worth setting up

- **Quick preview in Files.** Run `thunar -q; bbkos-preview --setup` once. After that, hold the space bar on a file to look inside it.
- **Your default apps:** Settings > Apps > Default apps.
- **Monitors:** Settings > Displays, for scale, resolution and position.
- **Pinned apps:** the `+` tile in the rail. Hover over a tile and press `×` to unpin.
- **QR codes** need `zbar` (`sudo pacman -S zbar`), which is part of the installer's optional extras.

Something off? Run `bbkos-check`, or see [When something goes wrong](troubleshooting.md).
