# Changelog

What changed for people using bbkOS dots, newest first. Update with `git pull && ./install.sh --no-packages` (see "Update" in the README).

## 2026-12-30

Run the installer after pulling (`git pull && ./install.sh --no-packages`): this version adds files that must be linked and a new user service.

### New

- **Choose how the active window's card stands out.** Settings > bbkOS > Stage mode, "Active card": Outline (as before), Liquid (the card melts into its window in one shape and flows to the next card when you switch), Arrow (a triangle points at the window) or Pull-out (the card slides against the window and shares its border).
- **`Alt+Tab` shows window previews.** Hold Alt for a strip with a picture of each window or group; Tab steps through it, and letting go or clicking a picture switches. A quick tap still goes straight to the previous window.
- **Drag a card to another monitor** to move the app there. Drop it on a card of that monitor's rail and the two tile together.
- **Click the active card to go back** to the previous window; click again to return.
- **Five terminal prompt styles** that set your command apart from its output: Card, Divider, Pills, Chat and Tag, plus Classic (starship, as before). Settings > Appearance > Terminal, "Prompt style", with switches for the folder, run time, clock and spacing.
- **Install apps from the menu**, from Arch, Flathub and, with `yay`, the AUR. A real installation has not been tested yet.
- **Quick preview in Thunar.** Hold the space bar on a file to see it: pictures, video, sound, PDF, text and archive contents. Set the key once with `thunar -q; bbkos-preview --setup`. PDFs need `zathura`.
- **Scan QR codes** with the webcam or from the screen: "Scan QR code" in the menu. It offers to join a Wi-Fi network or open a link, and copies any other text; nothing opens without a click. Needs `zbar` (`sudo pacman -S zbar`).
- **Crash alerts.** A notification says when a program crashed or was stopped because memory ran out.
- **The battery popup shows what the last sleep used.**
- **Protection when memory runs out.** The installer offers to enable `systemd-oomd`, which stops one runaway app instead of letting the machine freeze.

### Changed

- **New installs start with a new look:** grid mode off, a slightly floating bar with rounded pills, the Liquid active card, pinned apps on, cards in the order you opened them, and the window title in the bar. If you already use bbkOS, your settings stay as they are.
- **Hovering a card brightens it** instead of drawing the same outline as the active one.
- **New terminals use the Card prompt.** Choose Classic to keep starship.
- **The battery widget has fixed colours:** blue on the charger, green when full, red at 20 % or less.
- **Refresh rate has its own choices** in the display popup and on the Displays page.
- **A rail too long for the screen** scrolls with the wheel or touchpad, no longer by dragging its cards.

### Fixed

- The Launcher page no longer shows an old shortcut after you changed the menu's key.

## 2026-12-22

Run the installer after pulling (`git pull && ./install.sh --no-packages`): this version adds files that must be linked.

### New

- **Stage groups: some apps alone, some side by side.** Every app opens on its own, and the rail shows a card for each. Drag a card onto another and the two tile together as one group; the group's card lists its windows, and each row can be clicked or dragged out on its own. Right-click a card, or use "Take window out of group" in the menu, to undo it. `Alt+Tab` steps one group at a time.
- **Drop a file into a hidden window.** Drag a file over a card or a running pinned app and hold it there for half a second: that window comes forward and you can drop the file into it.
- **Touchscreen edge swipe.** Switch workspaces with one finger from the left or right screen edge: Settings > Mouse and touchpad > Gestures, "Touchscreen edge swipe" (off by default). It still steps through the groups of a workspace one by one.
- **Screenshots without the preview card.** Settings > Capture and camera > Screenshots and recording, "Show preview". An earlier preview also no longer ends up in your next screenshot.
- **The touchpad repairs itself (optional).** If you installed `bbkos-touchpad-watch`, it now reloads the driver when the touchpad drops to mouse mode, at most three times an hour. Run `sudo scripts/install-touchpad-watch.sh` again to get it. No real fault has been repaired with it yet, so tell us how it goes.
- **`bbkos-update` warns about a Qt update without a matching Quickshell**, which can crash the bar, and asks before going on.

### Changed

- **The bar shows one number per workspace**, and a three-finger swipe goes to the next workspace, not the next group. The switch happens as soon as the swipe is recognised (Settings > Mouse and touchpad > Gestures, "Swipe distance" and "Cancel point"); the screen no longer follows your fingers.
- **Laptop brightness** reacts much faster to the slider and the keys.
- **Suspend in the menu** now hibernates after the usual delay, like closing the lid.
- **If the lock screen cannot start after an automatic login**, bbkOS tries three times and then returns to the password login, instead of leaving the desktop open.
- **`bbkos-check`** fails only when a program of the desktop crashed; crashes of your own apps are a note. It also notes "keep awake" left on for a day or more.

### Fixed

- Extracting a damaged archive keeps the files that came out, and says so.
- The charger, camera and VPN indicators recover when their helper stops.
- The update check gives up after 10 minutes instead of blocking later checks.
- A phone-mirroring password stays out of the clipboard history.
- Apps rank before commands again in the menu when both match equally well.
- `bbkos-theme reset` accepts `branding` and `profile`.

### Removed

- **The tiled/stage switch and `Super+Alt+S`.** Stage is how every workspace works now; to tile windows, drag their cards together. If `bbkos-keybinds` warns about the old shortcut, remove it with `bbkos-keybinds remove stage-workspace`.
- `bbkos-screenshot` (use `bbkos-snap`, on `Super+Shift+S`) and `bbkos-camera-users` (use `bbkos-camera users`).

## 2026-12-12

### New

- **Uninstall AppImages from the menu.** Pressing Delete twice on an AppImage in the menu (one added with AppImageLauncher, kept in your home folder) now removes it completely: the AppImage, its menu entry and icon, and its settings, data and cache folders. A small terminal lists everything that will be deleted, with sizes, and nothing goes until you type `y`. Before, the menu refused and said to remove it by hand.

### Changed

- **The low-battery warning follows the battery.** Plugging in the charger closes the 15 % or 8 % warning; while it is up, the percentage updates in place, and the 8 % warning replaces the 15 % one instead of stacking.
- **Recent files: dragging a file shows its card under the pointer**, so you can see what you are dragging.

### Fixed

- **Touchpad reset after a kernel update** now says to reboot instead of wrongly reporting "touchpad is back" (the new kernel's driver cannot load until you restart). Run `sudo scripts/install-touchpad-helper.sh` again to get the fix.

## 2026-12-05

### New

- **Recent files on the rail.** A small "Recent files" card at the far end of the stage rail, just before the tiled/stage switch. Hover it and your 10 newest downloads, screenshots and screen recordings fan out in a column with small previews; drag one into any app (a chat, a browser upload, a file manager) or click it to open it. Downloads still being written are not shown. Turn it on in Settings > bbkOS > Rail and pinned apps, "Recent files" (off by default). It watches your Downloads folder and the screenshot and recording folders set in Settings.
- **Extract an archive into its own folder.** `bbkos-extract` unpacks a zip, tar, 7z or rar next to it into a folder named after it (`a.zip` → `a/`). To make it what a double-click does in Thunar: `xdg-mime default bbkos-extract.desktop application/zip` (and the same for the other archive types you use).
- **`bbkos-check` warns when Quickshell runs on a newer Qt than it was built with.** This happens for a while after an Arch Qt update and can crash the shell; the check says to update again once Arch's rebuilt quickshell arrives and restart it.

### Changed

- **X11 apps are no longer blurry at a fractional scale** (XWayland `force_zero_scaling`). Some X11 apps may look smaller; they can be scaled in their own settings.

### Fixed

- **Notifications that ask for a timeout now close on time.** A sender's timeout was read as seconds instead of milliseconds, so such a toast (for example the text-recognition result) never closed.

## 2026-11-19

### Fixed

- **Menu: typing no longer selects the row under a resting pointer.** As the results change while you type, a row sliding under a pointer that has not moved used to get selected. Now only a real pointer move selects.
- **Stage mode: a card's app icon no longer turns into the generic gear** after a while, and web app icons that are files load.
- **Touchpad:** the fallback after a stall is measured on the device and no longer fires only on a monitor plug.

### New

- **Touchpad diagnostics (optional).** `bbkos-touchpad-watch` is an optional root logger that records whether the touchpad is still in touchpad mode after each charger, monitor, sleep and input event (see `docs/modules/touchpad.md`).
- **Zen text selection (optional).** If selected text in Zen shows as a white bar (a white accent colour), copy `dotfiles/zen/user.js` and `dotfiles/zen/chrome/userContent.css` into your Zen profile.

## 2026-11-12

### New

- **Date popup: two panels, and world clocks.** The popup is wider instead of very long: the month and your world clocks on the left, the selected day, the year and month tiles and the timer on the right. Add up to 8 places in Settings > Bar and widgets > Calendar, "World clocks" (type a place, pick it; click a place to remove it). Each card shows the place, the time and how far it is from you.
- **About: a profile card and a "Signed in" card.** Settings > About and system > About shows your picture (the same one as on the lock screen) and name (Settings > About, or leave it empty to use the account's full name), plus who Git, GitHub and Claude are signed in as. It reads local files only and never signs you in or out.
- **Screensaver: pick several effects.** Settings > Appearance > Logo, "Screensaver effect": select more than one and they play in turn, looping in list order. Multi-choice pills now carry a checkbox. An old single choice carries over.
- **Network: a saved Wi-Fi's password can be shown.** An eye button on each saved connection shows its password; click again (or wait 20 s) to hide it. The row's actions now appear only while the pointer is over it.

### Changed

- **Timer presets are 1, 5, 10, 30 min and 1 h.** Typed durations still work.
- **Lock screen font is chosen from chips**, each name drawn in its own font, like the Appearance font.
- **Display scale chips show only scales the screen supports**, so picking 1.1 no longer errors and lands on 1.07.
- **Closing a terminal no longer asks for confirmation.**
- **The bar's network widget says "not connected"** when Wi-Fi is on but nothing is joined (it said "offline").

### Fixed

- **The screen no longer jumps to full backlight when a window goes fullscreen** on an HDR-capable panel. Hyprland's automatic HDR switch is off (`cm_auto_hdr = 0`); HDR video plays as SDR.
- **A long Wi-Fi password no longer overflows its field.**
- **The settings icon opens the first page** in the list, not always Appearance.
- **The grid mode no longer squares the lock screen's password field.**
- **Brightness: ddcutil's own retry notes no longer count as shell errors in `bbkos-check`** (`--syslog NEVER`).

## 2026-11-11

### New

- **Your own logo: an animated screensaver, an About window, and fastfetch.** One ASCII logo (the default is BBKOS in block letters) shows in three places. After 2.5 minutes idle it plays as a full-screen animation on every monitor, before the lock at 5 minutes; any key or touch ends it. `bbkos-about-window` opens a floating window with fastfetch and a glint that sweeps over the logo. Plain `fastfetch` in a terminal shows the same logo with the bbkOS layout. Change the logo with `bbkos-branding` (`words about "your text"`, `set-text about FILE`, `reset about`; the files are `~/.config/bbkos/branding/about.txt` and `screensaver.txt`; run `bbkos-branding reset about` once to create them). Settings > Power and sleep > When idle > Screensaver has the switch, the effect (decrypt, beams, matrix, slide, rain, burn, waves), the start time, and buttons to preview the screensaver and open the About window. The animation needs `tte`, from the AUR package `python-terminaltexteffects` (read its PKGBUILD before installing: `yay -S python-terminaltexteffects`). Without it nothing breaks: that idle step dims the screen as before, and `bbkos-check` says `tte` is missing. Inspired by Omarchy's branding.
- **Switch to an open app from the menu.** Settings > Launcher > "Switch to an open app": Enter on an app that is already open goes to its window; Shift+Enter always starts a new one.

### Changed

- **The idle step at 2.5 minutes is the screensaver while it is on** (it replaces the dimming; the keyboard light still goes off with it). Settings > Power and sleep > When idle shows "Screensaver" instead of "Dim the screen" while it is on. Turn the screensaver off to get the dimming back.

## 2026-11-01

### Fixed

- **Brightness keys on an external monitor no longer lag.** Holding the brightness key with the pointer on a DDC/CI monitor used to queue every key repeat, and the monitor kept changing for seconds after you let go. The keys now work like the slider in the Display popup: one press takes about 0.2 s, and the monitor stops within about 0.3 s of letting go. The laptop screen is unchanged.
- **Grid mode's screen border shows on all four edges of a monitor at scale 1.** On a screen with no scaling only the top edge (the bar's line) had a border; the left, right and bottom were missing.

## 2026-10-31

### New

- **Stage switch on the rail.** The far end of the rail (the bottom of a side rail, the right end of a top or bottom one) holds a two-icon switch: tiled or stage, the current one lit. Click the other to switch the workspace you are on. `Super+Alt+S` and "Stage mode for this workspace" in the menu still work.
- **App icons on the window cards.** Each card in the rail shows its app's icon in the middle, so you can tell windows apart on a top or bottom rail too, where the cards have no title strip.
- **Pinned apps in the rail.** The stage rail can hold your apps as tiles: click one to bring its window forward or start it, click `+` to pin an app from the menu, hover a tile and click `×` to unpin. A dot under a tile shows the app is running. Pinned apps are always on in grid mode, and a switch of their own (Settings > bbkOS > Rail and pinned apps) otherwise. While pinned apps are on, the rail shows on every workspace, not only stage ones.
- **Put the rail anywhere.** Any screen edge (left, right, top, bottom). On the top or bottom the tiles and window cards are one row and the rail is as thick as that row. The rail can run the full edge or **hug** its contents, and **Alignment** places the tiles and cards (or a hugging rail) at the start, centre or end. When the rail and the bar share an edge, the rail sits between the bar and your windows.
- **The rail follows the bar's look.** Outside grid mode it takes the bar's background and blur, rounded corners, floating gap and pill style (individual pills, one grouped pill, or none).
- **Window title widget.** A bar widget with the focused window's icon and title, in a fixed-width cell after the workspaces (horizontal bars).
- **Switch any bar widget off.** Settings > Bar > Layout has a switch at the start of each widget's row. A hidden widget leaves no gap and keeps its place for when you switch it back on. From a terminal: `bbkos-theme set bar.hidden tray,updates` (an empty value shows them all).
- **A bbkOS page in Settings.** The first page in the sidebar gathers what is particular to this desktop: Grid mode, Rail and pinned apps, Stage mode. These settings moved there from Appearance > Style and Windows > Stage mode.

### Changed

- **Popups and notifications line up with your windows.** Bar popups, the notification panel and notification popups keep the same margin from the screen edge as your windows (Settings > Windows, "Gaps outside"), instead of the shell's Gap setting (0 in grid mode, so they touched the edge). The Gap setting now only spaces the bar's widget groups.
- **Grid mode looks finished.** One-pixel lines everywhere, all on whole screen pixels (also at fractional scales such as 1.0667): no doubled joints between bar cells, a single line along all four screen edges, and the bar's line no longer flickers while you hover the pinned tiles. Windows keep your own margin and corner radius, so each window is a rounded card inside the grid, and the gap between two tiled windows equals the margin around them. In grid mode the bar's thickness is rounded up to the next whole-pixel size (for example 26 to 30 at a 1.0667 scale); your saved value comes back when grid mode is off.
- **Settings changes no longer flash your windows.** Changing a bar, rail, popup or other shell setting used to reload Hyprland, which re-applied every window. Now Hyprland reloads only when a setting it uses changes (window gaps, borders, rounding, animations, keybindings, colours). `bbkos-theme apply` still reloads everything.
- **Settings window.** "Background opacity" of the rail shows "Set by the bar style" (the rail now takes the bar's background). The rail's Width is now **Thickness**, and Card height is **Card length** (along the rail).

### Fixed

- The window title in the bar no longer shows a window from another workspace when you switch to an empty one.
- The rail no longer takes the full height and pushes the bar aside after the bar was hidden and shown again.
- Pinned app tiles no longer show "?" after a shell restart.
- A pinned tile's border stays visible while you hover it.
- Bar groups outside grid mode no longer end with an extra gap (the end group sat 12 px too far in with the default widget gap).

### Removed

- **The workspace overview** (the grid icon at the start of the bar, the three-finger swipe up). It overlapped with the workspaces widget and the stage rail. A saved bar layout or swipe that still names it is cleaned up quietly; the swipes become "none". If you used the swipe for something, pick a new action in Settings > Mouse and touchpad > Gestures.

### Notes

- Tested on one laptop (Intel, 1920x1200 at 1.0667). A second monitor with another scale, light mode and AMD or NVIDIA machines were not tested with these changes.
