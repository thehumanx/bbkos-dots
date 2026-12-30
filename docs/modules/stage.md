# Module: stage mode

A macOS Stage Manager-style way of working (added 2026-10-21), **built on groups since 2026-12-22**. Every app opens on
its own, full size; the other windows of the desktop wait in a rail of small picture cards along one edge. A click on a
card brings it to the front, and so does a file dragged from another app and held over it ("Drop onto a card"). Drag a
card onto another card and the two are tiled together as one **group**; a group has one card, and Alt+Tab, the bar and
the rail treat it as one place. Drag a card onto another monitor and the app moves there (since 2026-12-28). Right-click a group's card to take a window out, or use the launcher's "Take window out of
group". There is no stage/tiled switch any more: stage is how every desktop works. Every size and look of the rail is on
bbkOS › Stage mode and bbkOS › Rail and pinned apps. Source: `dotfiles/hypr/.config/hypr/bbkos-groups.lua`,
`dotfiles/quickshell/.config/quickshell/modules/stage/{Stage,StageCard,StillImage,GroupMenu,DropOutline}.qml` and `Groups.js`,
`modules/bar/Desktops.js`, `modules/settings/{PageStage,PageRail}.qml`, `bbkos_theme/{settings,render,keybinds}.py`.
Design: `docs/specs/2026-12-22-stage-groups-design.md`.

Since 2026-10-30 the rail can also hold a grid of pinned apps above the cards and show on every workspace: `dock.md`. Since 2026-10-31 it goes on any of the four edges, full length or hugging its contents, and outside grid mode it takes the bar's style (`dock.md`, "Placement and style").

## Groups (2026-12-22)

- **A group is a Hyprland workspace.** Desktop N's first group is the numbered workspace `N`; its others are named
  workspaces `N-2`, `N-3`, … (`hl.dsp.focus({ workspace = "name:N-2" })`). Each group is tiled with `dwindle` (the only
  layout since this change, `render.py`), so one window fills the screen and two or more tile. Only the group in front is
  shown; the others are hidden workspaces. Hidden apps keep running but are not repainted (measured, "Groups redesign:
  probes" below).
- **New windows open alone** (`bbkos-groups.lua`, `window.open_early`): a tiled window that opens on the front group of a
  desktop that already has a tiled window is moved, before it is drawn, to a new group `N-k` (the lowest free k) and
  follows the view there. Floating windows, special workspaces and windows that open on another desktop are left where
  they are.
- **Closing the last window of a group** brings the desktop's most recently shown other group forward (`window.close`,
  50 ms later); Hyprland removes the empty workspace by itself.
- **Merge, take out, ungroup** are Lua functions the rail and the launcher call through `hyprctl eval`:
  `bbkos_group_merge(src, dst)` moves every window of `src` (floating ones too) to `dst` and shows `dst`; `bbkos_group_take_out(address)`
  moves one window to a new group of its desktop and shows it (with `stay`, the view stays); `bbkos_group_move_window(address, dst)` moves one window into another group of its desktop, the view stays; `bbkos_group_to_monitor(address, home, dst)` moves one to the monitor under the pointer ("Drag to another monitor"); `bbkos_group_ungroup(name)` keeps the group's most
  recently focused window and gives every other one its own group, the view stays.
- **Desktops** (`bbkos_group_go(n)`): the bar lists desktops, not groups (`Desktops.js`); a click on desktop N shows its
  last-shown group, kept in `$XDG_RUNTIME_DIR/bbkos-groups.state` (a Lua global would be lost at `hyprctl reload`).
  Showing the group already in front does nothing (with `binds.workspace_back_and_forth` on, focusing the active workspace
  would jump to the previous one; found live 2026-12-22).
- **First load after a boot** (no `split` line in the state file): every workspace keeps its most recently focused tiled
  window and every other one is moved to its own group. On the first live load on 2026-12-22 this did nothing (cause not
  found; one guess, not proven: the layout change from `monocle` to `dwindle` in the same reload); removing the state file
  and `hyprctl reload` split them. After a boot no windows exist at load, so this only matters when switching over.
- **Keys** (no new shortcuts): Alt+Tab steps one group at a time on the desktop, most recent first (`keybinds.py`,
  `BBKOS_GROUPS_LIB.views`; two tiled terminals in one group are one step); while Alt is held a strip of pictures shows
  the groups, and the switch comes on release or a click (2026-12-24, `keybindings.md`). `Super`+arrows are plain directional focus
  again. Super+scroll and Super+Tab / Super+Shift+Tab step to the next or previous desktop's last group
  (`bbkos_group_step`); Hyprland's own `e+1` would land in an unrelated named group (measured). Super+N and Super+Shift+N
  are unchanged. Each falls back to the old Hyprland action when `bbkos-groups.lua` is not loaded.
- **Animation:** a switch between groups of one desktop (a new window going to its own group, a rail click, Alt+Tab,
  a merge or take-out, the group after a close) cross-fades in 150 ms; a switch between desktops (bar, Super+N,
  Super+scroll and Super+Tab, swipe) keeps the theme's slide (owner, 2026-12-22, after trying a fade for every switch).
  Hyprland has one workspace animation and no event before a switch, so `bbkos-groups.lua` sets the fade just before such
  a switch (`animate_switch`; `bbkos_group_fade_window(address)` for the rail and Alt+Tab) and puts back the theme's
  animation, which `render.py` hands over as `BBKOS_WS_ANIM`, 450 ms later. Test hooks: `BBKOS_GROUPS_FADES` (a count),
  `BBKOS_GROUPS_FADING`. A
  switch between desktops gets its direction the same way (`slide right` to a higher number, `slide left` to a lower one):
  Hyprland itself knows one only between two numbered workspaces and slid in from the left whenever a named group was
  involved. Not verified on screen: how the fade looks.
- **Three-finger swipe** (2026-12-22): goes to the next or previous desktop's last group in front, never through the groups
  of one desktop. `hyprland.lua` gives `hl.gesture` the functions of `BBKOS_SWIPE` (`bbkos_swipe` in `bbkos-groups.lua`)
  instead of Hyprland's own `workspace` action, which visits every group because each is a workspace. It switches once per
  swipe, as soon as the fingers have moved "Swipe distance" x "Cancel point" (or at the end of a quick flick), with the
  theme's slide; the screen no longer follows the fingers. Invert and "New workspace at the end" work as before; "Swipe past
  the first and last" goes round to the other end; "Lock swipe direction" has nothing left to do on the touchpad. Without the
  groups file it falls back to Hyprland's own swipe.
- **Touchscreen edge swipe** (`touchpad.wsSwipeTouch`): still Hyprland's own, so it still steps through groups. Hyprland
  0.57.2 has no Lua hook for touch.
- **Loading:** `hyprland.lua` loads `bbkos-groups.lua` after the binds with `pcall(dofile)`, only if the file exists; a
  load error goes to `hypr-load-errors` and a notification. Event subscriptions are kept in `BBKOS_GROUPS_SUBS` and removed
  before a reload adds them again.

## Rail

- **One Quickshell `PanelWindow` per screen** (`Stage.qml`, layer `Top`, namespace `bbkos-stage`). It lists every group
  of the desktop in front, one card per group, the group on screen included and marked (`activeStyle`, "Active card"; until 2026-12-30 always an accent outline) (owner,
  2026-12-22: "show the active window on the rails as well"; `Groups.js`, `groupsOf(workspaces, front, order, kept)`).
  Order `opened` (the owner's): the card order `bbkos-groups.lua` keeps per desktop in its state file (`order 1 1 1-3
  1-2`), read with a `FileView`: a new group goes last, a window dragged onto a card joins that card's place, and one
  taken out of a group (row drag, menu, launcher, "Ungroup all") goes right after it; groups missing from the list join
  it at load by group number. Order `recent`: by the most recent focus, so the front card is first. The rail shows from
  two groups on (with `stage.showWithOneWindow`, also for one), or always with the dock on. With `stage.reserveSpace` it takes an exclusive zone like the bar, so the
  front window is resized when the rail appears or goes away; a reserving rail sits in the compositor's usable area, so it
  needs no margin for the bar; without reserving it spans the screen edge and takes the bar's inset.
- **Cards** (`StageCard.qml`): a single window's card is its picture, its app icon in the middle on a dark plate and its
  title below. A group's card (two or more windows) is a stack of rows, one per window, app icon on the left and title on
  the right, the card's length split evenly between them, in the order the windows opened (Hyprland's `stableId`, `Windows.js` `opened`; never by focus, which follows the mouse here, so a hover reordered them; positions were tried and Quickshell's copy of them goes stale). A card replaces its window list only when windows join, leave or change order; titles are read live, so a title or focus change rebuilds no picture (it did: 138 rebuilds a minute measured live, the cards flickered) (owner, 2026-12-22: side-by-side pictures of two terminals read
  as one picture at rail size, "I will be tiling 3-4"). Below 16 px a row shows only its icon. The contents are drawn into
  a layer and masked with the rounded card shape (`MultiEffect`), the border on top. Cards come from a `ListModel` keyed
  by the group's workspace, so a Hyprland refresh never recreates a picture. `StillImage.qml` draws through a layer
  because `ScreencopyView` does not blend (`failure-modes.md`).
- **Pictures** are taken when a card is created and again 400 ms after its group comes to the front or leaves it
  (`StageCard.pictureToken`): the capture (`hyprland-toplevel-export-v1`, `live: false`) returns the window's last drawn
  frame and asks it for one new one. There is no timer, so the front card shows the group as it was when it came forward.
- **Drag a single-window card** (past 8 px a small copy of its icon follows the pointer): released on another card, it
  joins that group; released outside the rail (on the screen), it joins the group in front; released on another monitor, it
  moves there ("Drag to another monitor").
- **A group card's rows** each act on their own window: a click brings the group forward with that window focused; a drag
  onto another card moves that window into that group (`bbkos_group_move_window`), onto the screen into the group in
  front, onto another monitor to a group of its own there, and anywhere else on the rail gives it a group of its own (`bbkos_group_take_out(address, true)`); the view
  stays. A whole group is not dragged as one; "Ungroup all" in the menu splits it. Files dragged from another
  app still spring-load cards (`SpringDrop.qml` ignores a dragged card).
- **Right-click a group's card** (`GroupMenu.qml`, a `PopupWindow` beside the card): "Take out: <app>" per window and
  "Ungroup all". No menu on a single-window card. It closes after a choice, or 0.7 s after the pointer has left it and
  the card.
- **Card icon**: the window class is matched to a desktop entry with `DesktopEntries.heuristicLookup`; the binding reads
  `DesktopEntries.applications.values` so it re-runs when Quickshell rescans the entries (owner, 2026-11-14: "sometimes the
  icon changes"; same fix as `dock.md`). An absolute `Icon=` path (web apps) is loaded as a file.
- **Refresh of the lists**: Hyprland events (open, close, move, focus, workspace create/destroy, fullscreen, float) refresh
  Quickshell's window models on a 140 ms debounce.
- **Test hooks:** `qs ipc call stage status` (per screen: `workspace`, `cards`, `groups` with workspace, window count and
  caption, `visible`), `stage merge SRC DST`, `stage takeout ADDRESS`, `stage movewindow ADDRESS DST`, `stage menu WORKSPACE` (the menu's rows as JSON).
- **Verified (2026-12-22):** the Lua library under `lua` with a stub `hl` (`tests/stage/test_groups_lua.py`); in a nested
  Hyprland with back-and-forth on (`tests/shell/test_groups.py`): open alone, a burst of windows, floating and special
  windows left alone, merge, take out, ungroup, closing the last window, the bar's desktop click, reload keeping the state,
  the desktop step, and in a test shell the rail's groups, a shell restart, the merge and take-out hooks and the menu rows.
  Live: the switch-over split 8 windows into 8 groups, `grim` showed two group cards with pictures on desktop 2, and
  `bbkos-keybinds apply` kept the groups. **Not verified:** a real mouse drag and right-click, a real Alt+Tab or
  Super+scroll press, the launcher command run by hand, the flash when a new window moves to its group with animations on,
  a swipe, a real boot.

## History
- 2026-10-21 to 2026-12-22 the mode was Hyprland's `monocle` layout, switchable per workspace (`stage.enabled`,
  `StageState.qml`, `Super+Alt+S`, a two-icon switch at the rail's end, `stagews` IPC) with a `refreshSeconds` timer for
  pictures. All of it was removed on 2026-12-22 for groups: monocle could not show two windows side by side on one
  workspace. `stage.enabled` and `stage.refreshSeconds` in an old settings file are dropped without a warning
  (`settings.RETIRED`). The details are in git history before commit `70b0694`.

## Settings (`stage.*`, `settings.py`)

| Key | Range / values | Default |
|---|---|---|
| `railPosition` | left, right, top, bottom ("Side") | left |
| `railWidth` | 100-320 step 10: a side rail's thickness, and so the tile size on every edge; a top or bottom rail is one row of tiles thick ("Thickness") | 150 |
| `railHug` | on/off: only as long as its tiles and cards ("Hug its contents") | off |
| `railAlign` | start, centre, end: where the tiles and cards sit along a full-length rail, and where a hugging rail sits along its edge ("Alignment") | start |
| `railPadding` | 0-32 step 2 | 12 (the window margin while grid mode is on) |
| `dock` | on/off: pinned apps at the start of the rail, shown on every workspace (`dock.md`; "Pinned apps") | off (on in grid mode) |
| `dockApps` | desktop-file ids of the pinned apps | empty |
| `railOpacity` | 0.0-1.0 | 0.0; not read since 2026-10-31: the rail takes the bar's background in both modes (the row says "Set by the bar style") |
| `cardHeight` | 60-240 step 10: a card's length along the rail ("Card length") | 100 |
| `cardGap` | 0-32 step 2 | 12 (the window margin while grid mode is on) |
| `cardRadius` | 0-24 step 2 | 10 (the window rounding while grid mode is on) |
| `showTitle`, `showIcon` | on/off | on |
| `order` | recent, opened: by the most recent focus, or the open order `bbkos-groups.lua` keeps ("Rail") | recent (the owner's: opened, 2026-12-22) |
| `showWithOneWindow` | on/off | off |
| `reserveSpace` | on/off | on |
| `animations` | on/off (card hover grow, the active card's motion) | on |
| `activeStyle` | outline, liquid, arrow, pullout: how the card in front is marked ("Active card") | outline |

`bbkos-theme set stage.railWidth 180`, `bbkos-theme reset stage`; each card of bbkOS › Stage mode and bbkOS › Rail and
pinned apps has "Reset these". The CLI and the settings page use the same keys.

## Active card (2026-12-30)

Owner: "that white outline is an indicator for the active window but it gets lost sometime". Hovering gave any card the same
outline, and the monochrome accent is white like many pictures. Ten looks were mocked up; the owner picked the liquid one and
asked for four more to switch between (`stage.activeStyle`, bbkOS › Stage mode › Cards; spec
`docs/specs/2026-12-30-active-card-styles-design.md`). Hovering now only brightens a card, in every style.

- **Liquid:** the card and the window are one shape with round necks and the window's border around it. On a switch the bulge
  lets go, ripples along the window's edge, its front end ahead of its back end, and melts in at the new card (0.21 s; 0.48 s at first, which the owner found slow).
- **Arrow:** a triangle on the window's edge glides to the card. **Pull-out:** the card slides against the window, over its
  border, and carries that border on its three outer sides. A filled title strip and a larger active card were built too and
  removed the same day (owner).
- **Where it is drawn.** `ActiveMark.qml` draws what lies between card and window, `StageCard.qml` the rest. For liquid, arrow
  and pull-out the rail's window is wider than the space it reserves (`reach`), to a whole number of physical pixels: at 108 px
  the compositor resampled it and a line showed at the join. That part takes no clicks.
- **The melt** (`shaders/melt.frag`): the smooth minimum of two rounded boxes, the technique of
  [Caelestia's](https://github.com/caelestia-dots/shell) Blobs plugin, written anew. After a change to a `.frag`, run
  `scripts/build-shaders.sh` (qt6-shadertools) and commit the `.qsb`.
- **The join's colour** is the window's outermost row of pixels, from a still, stretched over the bulge; the median of five
  samples keeps a letter at the edge from streaking. Titles on it are dark or light by that colour (`shaders/ink.frag`). The
  still is taken on a switch or a resize, again 400 ms later, and at most every 3 s when the window's title changes; no timer runs otherwise.
- **Which window:** the one along the rail's edge beside most of the card, or the maximised one (`RailGeometry.joinWindow`).
- **Limits.** After scrolling or an app theme change the join keeps the old colour until the next still. A window moved within
  a tiled group is noticed at the next Hyprland event. A card scrolled off the rail has no mark, and the rail does not scroll
  to it. A rail that reserves no space lies over the windows, so nothing joins: liquid only outlines the card.

## Prior art

- [omarchy-stage-manager](https://github.com/debba/omarchy-stage-manager): a Quickshell Stage Manager sidebar with
  preview cards (sidebar only, no layout change) — the reference for the rail.
- Groups as workspaces: macOS Stage Manager groups windows by dragging one onto the stage or a set; Hyprland's own tab
  groups (`togglegroup`) were not used because they show one window at a time, not tiled side by side. (Until 2026-12-22
  the layout was Hyprland's built-in monocle.)

## Measured and verified (2026-10-21, the monocle version; kept as history)

- Live layout switch with open windows, `hyprctl clients`: dwindle halves became full width in monocle and back.
- Windows in monocle are not `hidden`, so the covered ones can be captured (a real Zen window showed as a card).
- Rail geometry and the front window for bar top, left, bottom, right, rail on the right, and `reserveSpace` off, from
  `hyprctl layers` and `hyprctl clients` (for example bar top, rail left: rail `0 36 150 1164`, window `157 43 1756 1150`).
- Focus: `hl.dsp.focus({ window = ... })` brought a covered window to the front and the rail followed;
  `hl.dsp.layout("cyclenext")` and `("cycleprev")` cycle; `focus left` alone does nothing in monocle.
- Switching through `SettingsStore`: off gives `dwindle`, on gives `monocle`.
- CPU of Quickshell over 15 s with a rail of 2 cards: 90 ms with 3 s refresh, 0 with refresh off, 10 ms with stage off.

**Not verified:** a real mouse click on a card or on the rail switch (no pointer injection here; the dispatch and
the settings path were exercised instead), the physical `Super`+arrow keys (the generated Lua loads without errors and
its calls were run through `hyprctl eval`), a second monitor, windows that are fullscreen, and battery impact over time.

## Known limits

- Monitor x/y in Quickshell can go stale after a hotplug or layout change, which drops every window of that monitor (empty rail). `refreshNow` calls `Hyprland.refreshMonitors()`, and `hyprland.lua` runs `qs ipc call display monitorsChanged` on the Lua events `monitor.layout_changed`, `monitor.added` and `monitor.removed` (a monitor move sends no socket event) (2026-10-25); `qs ipc call stage status` shows each screen's `frame` and toplevel count to check.
- The pictures are not live; a card shows its window as it was when its group left the front.
- The front window is resized when the rail appears (one window to two) or goes away, as on macOS.
- A card removed from the rail disappears at once (no exit animation).

## A click on the window in use goes back (2026-12-24)

Owner: "on vivalidi, if we click on the open tab it takes to the last opened tab ... i want similar feature for my open windows".
A click on the card (or the group row) of the window that has the focus goes to the previous window of the desktop, the same
step as an Alt+Tab tap (`bbkos_cycle(1)`, `bbkos_cycle_end()`; `keybindings.md`), so clicking on goes to and fro. Hyprland's live active
window decides, not the rail's copy. Any other row of the group in front is focused as before. Only card clicks do this
(`Stage.clickWindow`): a pinned app's tile and a file held over a card still just focus. With no Alt+Tab bind there is no window
order, and the click does nothing, as before. Test hook: `qs ipc call stage click ADDRESS`.

## Drag to another monitor (2026-12-28)

Owner: "click and drag the window card from the rails into a new monitor and move the app". Design:
`docs/specs/2026-12-28-rail-drag-to-monitor-design.md`.

- **On the other screen**, a card's window (or one row of a group card) moves to the desktop shown there, as a group of its own
  in front with the focus and the last card. An empty desktop's own workspace is used. The owner chose this over tiling it
  with the window in front there.
- **On a card of the other screen's rail**, it is tiled into that group. A card that closed meanwhile counts as the screen.
- **What it leaves:** the desktop's most recent other group comes forward, or the desktop is left empty. The last tiled window of
  a group takes the group's floating windows along, as a merge does, but not pinned ones (camera overlay, picture-in-picture).
- **Guards:** under a fullscreen window the rail there cannot be seen, so its cards do not count; a group counts only on the
  monitor it is on (after a replug a desktop's groups can be on two).
- **A rail long enough to scroll** no longer takes a card's drag (`preventStealing` on both `MouseArea`s): it scrolls with the
  wheel or touchpad, or by dragging beside the cards. Pinned by a test of the source only, not with a real pointer.
- **Known limit:** the switch does not use the groups' cross-fade; it keeps the theme's workspace animation.
- **While dragging**, `DropOutline.qml` draws an accent outline and the app's icon on that screen (layer `bbkos-drop`, no input).
- **How:** on release outside the rail, `Stage.dropOutside` calls `bbkos_group_to_monitor`, which asks Hyprland for the monitor
  under the pointer (`hl.get_monitor_at_cursor`) and answers false on the rail's own; then the old action runs. A new workspace
  is made on the monitor in focus (measured), so the target is focused first, with `cursor.no_warps` on for these focus calls.
- **Test hooks:** `qs ipc call stage dragover X Y APPID`, `stage dragend`, `stage drop ADDRESS X Y` (global logical pixels; for
  `drop` move the pointer there first); `stage status` has `dropScreen` and, per screen, `cardRects`.
- **Verified (2026-12-28):** the moves in a nested Hyprland with two monitors (`MonitorDropTest`) and through the test shell's
  rail; live, `grim` of the outline on `HDMI-A-1` above `eDP-1`, and the computed card places against a screenshot with the
  rail on each of the four edges. **Owner, 2026-12-28, after
  being asked to try real drags:** "looks good". **Not checked one by one:** a drag from a rail long enough to scroll, a drop
  over a fullscreen window, a replugged monitor, a finger on the touchscreen.

## Cursor on rail clicks (2026-10-21)

A rail click focuses the window with `hl.dsp.focus`, which warps the cursor to that window's centre. `Stage.focusWindow` wraps the call in `hyprctl eval` that turns `cursor.no_warps` on for this one focus and restores the value read before (`hl.get_config('cursor.no_warps')`, a boolean). Test hook: `qs ipc call stage focus ADDRESS`. Super+arrows (plain directional focus since 2026-12-22) and Alt+Tab still warp.

## Drop onto a card (2026-12-18)

Owner: drag a picture from Thunar over a rail card, have that app open, and drop the picture into it. **Spring-loading**, as macOS Stage Manager and the Dock do it: a drag held over a window card, or over a running pinned app's tile, for 500 ms brings that window to the front (the same `focusWindow` a click calls, so the cursor is not warped), and the drag goes on so the file is dropped into the window itself. `modules/stage/SpringDrop.qml` is a `DropArea` filling the card (`StageCard.qml`) or tile (`DockTile.qml`); the card or tile lights as on a hover, and a tile's unpin × stays hidden. It accepts the drag as a copy only and refuses a drop on the rail, so nothing is copied or moved there. A pinned app with no window does nothing (it is not started). When a window comes forward the old front window takes a card, perhaps under the pointer; `springBlocked` (`Stage.qml`) stops that card from springing it straight back until the drag has left every card (`springInside` counts the cards the drag is over). The delay is fixed (no setting).

Verified (2026-12-18): `bbkos-qml-audit` clean; Quickshell restarted with no QML errors and `qs ipc call stage status` showed the rail and its 2 cards. **Not verified** (the owner is testing it): a real drag from Thunar reaching the rail's layer surface, Hyprland bringing a window forward while a drag runs, the drop landing in the window that came forward, the refused drop on the rail, the springBlocked guard, the shell tests in a nested Hyprland.

## Groups redesign: probes (2026-12-22)

Owner's idea: drag a rail card onto another to tile them as one group, some apps single, some grouped, and drop the
stage/tiled switch. Proposed design (not built): every group is its own named Hyprland workspace behind the bar's
workspace (`name:1-a`, `name:1-b`), tiled normally; the screen shows one group, the rail shows the others. Monocle
cannot hold a tiled pair, so this replaces it. Probes before any code, Hyprland 0.57.2, silent `kitty` probes (the
owner's screen stayed on workspace 1; everything closed afterwards):

- **Apps keep running on a hidden workspace** (live, workspace 9): a probe wrote one line a second throughout.
- **They do not repaint while hidden, and a capture returns the last frame they drew.** Both `grim -T` (ext-image-copy-capture)
  and the rail's own path (`ScreencopyView` on `HyprlandToplevel.wayland`, `live: false`, in a separate `qs -p` probe)
  first returned the probe's very first frame (09:55:05 shown at 09:56:45); a second capture 4 s later showed the clock
  as of the first capture. So a capture asks the app for one new frame and gets the previous one. A group's card should
  be captured as it leaves the screen, while it is still drawn.
- **Named workspaces are left out of the bar** with no change: `Workspaces.qml` keeps `id > 0` and named ones are
  negative (`grim` of the bar showed only "1 2"). In `hyprctl workspaces -j` a named workspace has no `id` field.
- **An empty workspace is removed** when its last window leaves (workspace 9 and `1-a`).
- **Focusing a window on a hidden workspace switches to it** (nested test Hyprland, `harness.start_compositor_for_test_only`):
  `hl.dsp.focus({ window = "address:..." })` on a window on `name:g1` made `g1` active.
- **A new window can be sent to its own group as it opens** (nested): an `hl.on("window.open_early", ...)` hook moving
  it to `name:grpN` with `follow = true`; socket events: `openwindow` on `1` at +7.6 ms, `movewindow` to `grp1` at +7.8 ms,
  `workspace>>grp1` at +8.7 ms, so it stayed on the old workspace for about 0.2 ms, much less than one 60 Hz frame.

Not verified: that no flash is seen (the nested Hyprland is hidden and does not draw, and it runs without animations,
while the owner's config animates windows), whether windows behind the front one on today's visible monocle workspace
repaint, and power: a fair watts comparison needs the groups built, so it was not run.

### Probes before code (2026-12-22, plan Task 0, nested Hyprland 0.57.2, `tests/shell/probe_groups.py`, deleted after use, in git history at commit `40918dd`)

- **A Lua global does not survive `hyprctl reload`** (measured: set to 41, read back nil after the reload). So the
  `X = X or {}` pattern keeps nothing across a reload; group state that must survive one (first-start split done, the
  last group in front per desktop) goes to a file in `$XDG_RUNTIME_DIR` (a tmpfs, empty after a reboot, when no
  windows are open anyway).
- **`hl.dsp.window.move` follows by default** (measured: the view moved with the window when `follow` was left out).
- **Relative workspace steps get lost among named workspaces** (measured): from `1`, `e+1`, `m+1`, `r+1` and `+1` all
  went to `2`, but from the named `1-2`, `e+1` and `m+1` went to an unrelated named workspace and `e-1`, `m-1` to `2`.
  Hyprland's own swipe was not driven (no touchpad injection), but it cannot be trusted from a group workspace, so the
  gesture has to call the group code.
- **Two windows opening in the same turn**: the second `window.open_early` call already sees the workspace the first
  one created (measured with two `kitty` from one `hyprctl eval`: they went to `e1` and `e2`), so no extra bookkeeping
  is needed to keep their group names apart.
- **Where a window drag ends**: there is no drag event in the Lua event list; `hl.bind` has `drag` and `release`
  options that might report it, but no pointer can be injected here to test that. Not built.
- **Flash when a window opens, with animations on**: not checked (needs the owner to watch).
