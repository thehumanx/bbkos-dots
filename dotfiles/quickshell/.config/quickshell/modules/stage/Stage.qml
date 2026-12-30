import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland
import qs
import qs.services
import "../bar"
import "Windows.js" as Model
import "Groups.js" as Groups
import "../bar/Desktops.js" as Desktops
import "RailGeometry.js" as Geo

// The stage rail (docs/modules/stage.md). Stage groups (bbkos-groups.lua): every group is its own workspace and a new window
// opens as its own group, so the window or group in front fills the screen. This rail shows the other groups of the
// desktop on screen as small still cards along one edge; a click brings one to the front. The rail only exists while
// there is another group (or with stage.showWithOneWindow, a single one), and it reserves its own space like the bar, so
// the front group is resized when the rail appears or goes away. Everything it shows is read from settings.json
// (stage.*), so every size and look is tunable from the settings app.
Scope {
    id: root

    // Settings with the defaults of settings.py, used only while a key is missing from the file.
    readonly property var cfg: ThemeStore.settings.stage ?? ({})
    function opt(key: string, fallback: var): var { return cfg[key] !== undefined ? cfg[key] : fallback }

    IpcHandler {
        target: "stage"
        function refresh(): void { root.refreshNow() }
        // Test hooks for stage groups: what a card dropped on another card does, the menu's "Take out", and the menu's rows.
        function merge(src: string, dst: string): void { root.groupMerge(src, dst) }
        function takeout(address: string): void { root.groupTakeOut(address, false) }
        function movewindow(address: string, dst: string): void { root.groupMoveWindow(address, dst) }
        // Test hooks for a drag to another monitor, from the first screen's rail; X and Y are global logical pixels. "drop" is
        // a release there: Hyprland goes by the pointer, so move it first.
        function dragover(x: real, y: real, appId: string): void { if (rails.instances.length > 0) root.dragOver(rails.instances[0].panel.screenName, x, y, appId) }
        function dragend(): void { root.dragEnd() }
        function drop(address: string, x: real, y: real): void {
            if (rails.instances.length === 0) return
            const r = rails.instances[0].panel
            root.dropOutside(address, r.screenName, x, y, root.moveLua(address, r.frontName))
        }
        function menu(workspace: string): string {
            return JSON.stringify(rails.instances.length > 0 ? rails.instances[0].panel.menuRows(workspace) : [])
        }
        // Test hook: what a click on that window's rail card does (the first screen's rail), cursor handling included.
        function focus(address: string): void { if (rails.instances.length > 0) rails.instances[0].panel.focusWindow(address) }
        // Test hook: a real card click, where the window in use goes back to the previous one.
        function click(address: string): void { if (rails.instances.length > 0) rails.instances[0].panel.clickWindow(address) }
        // Test hooks for the pinned apps: what a click on that app's tile does, and the unpin ×.
        function dockclick(id: string): void { if (rails.instances.length > 0) rails.instances[0].panel.dockActivate(id) }
        function undock(id: string): void { Dock.unpin(id) }
        function dock(): string {
            return JSON.stringify({ on: Dock.on, apps: Dock.apps, running: Dock.running, alignBar: Dock.alignBar,
                                    resolved: rails.instances.length > 0 ? rails.instances[0].panel.dockResolved() : [] })     // the pins whose tile found its desktop entry
        }
        // Test hook: the recent-files stack's list (services/RecentFiles.qml).
        function recentrecheck(): void { RecentFiles.recheck() }
        // Test hook: hold the first screen's recent-files fan open (true) or let it close (false), as a hover would.
        function stackfan(on: bool): void { if (rails.instances.length > 0) rails.instances[0].panel.stackItem.fan.forced = on }       // what hovering the tile does first
        // Test hook: hold list changes as a running drag does (true), or let them through (false).
        function recenthold(on: bool): void { RecentFiles.dragging = on }
        function recent(): string {
            return JSON.stringify({ on: RecentFiles.on, folders: RecentFiles.folders, items: RecentFiles.items, version: RecentFiles.version, born: RecentFiles.born() })
        }
        function status(): string {
            const out = []
            for (let i = 0; i < rails.instances.length; i++) {
                const r = rails.instances[i].panel
                out.push({ screen: r.screenName, workspace: r.workspace ? r.workspace.name : "",
                           windows: r.windows.length, front: r.frontAddress, frame: r.frame, toplevels: r.workspace ? r.workspace.toplevels.values.length : -1,
                           cards: r.cardModel.count, groups: r.groups.map(g => ({ workspace: g.workspace, front: g.front, windows: g.windows.length, caption: g.caption, order: g.windows.map(w => w.appId) })), pictureBuilds: r.pictureBuilds, visible: r.railVisible, edge: r.position, hug: r.hug,
                           body: { x: r.railStrip.x, y: r.railStrip.y, width: r.railStrip.width, height: r.railStrip.height },
                           style: { radius: r.bodyRadius, blur: r.blurActive, pills: Theme.barPills },
                           tile: r.tile, padding: r.padding, dockSize: { width: r.dockWidth, height: r.dockHeight },
                           gap: r.gap,
                           active: { style: r.activeStyle, card: r.mark.card ? r.mark.card.workspace : "", shown: r.mark.shown, start: r.mark.start, end: r.mark.end,
                                     grow: r.mark.grow, moving: r.mark.lag0 !== 0 || r.mark.lag1 !== 0, joins: r.joins, window: r.joinAddress, edge: r.joinEdge, reach: r.reach },
                           stackRect: { x: r.stackItem.x, y: r.stackItem.y, width: r.stackItem.width, height: r.stackItem.height, visible: r.stackItem.visible },
                           fan: { open: r.stackItem.fan.open, count: r.stackItem.fan.shownCount },
                           cardRects: r.cardRects(),
                           stackLabel: r.stackItem.label, stackPreview: r.stackItem.preview })
            }
            return JSON.stringify({ screens: out, dropScreen: root.dropScreen })
        }
    }

    // Stage groups actions (bbkos-groups.lua, through hyprctl eval). Workspace names and addresses are checked before they
    // go into the Lua text: a group name is "N" or "N-k" (Desktops.desktopOf), an address 0x-hex (Windows.js).
    // The card order bbkos-groups.lua keeps in its state file ({"1": ["1", "1-3", "1-2"]}), for the "opened" order. A
    // rewrite truncates the file first, so an empty read is ignored rather than dropping the order for a moment.
    property var groupOrder: ({})
    FileView {
        path: Quickshell.env("BBKOS_GROUPS_STATE") || ((Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/bbkos-groups.state")
        watchChanges: true
        printErrors: false                      // no file until the first group changes after a login
        onFileChanged: reload()
        onLoaded: { const t = text(); if (t.trim() !== "") root.groupOrder = Groups.parseOrder(t) }
    }

    // The Lua for an action, "" when there is nothing to do.
    function mergeLua(src: string, dst: string): string {
        if (src === dst || Desktops.desktopOf(src) === null || Desktops.desktopOf(dst) === null) return ""
        return "bbkos_group_merge(\"" + src + "\", \"" + dst + "\")"
    }
    function moveLua(address: string, dst: string): string {
        const a = Model.normalizeAddress(address)
        if (a === "" || Desktops.desktopOf(dst) === null) return ""
        return "bbkos_group_move_window(\"" + a + "\", \"" + dst + "\")"
    }
    function evalLua(lua: string): void { if (lua !== "") Quickshell.execDetached(["hyprctl", "eval", lua]) }

    // A card or a row dragged outside its rail (DropOutline.qml shows where it would land). x and y are global logical pixels.
    property string dropScreen: ""             // the monitor under the drag, "" on the rail's own
    property string dropApp: ""
    function screenAt(x: real, y: real): string {
        return Geo.screenAt(Quickshell.screens.map(s => ({ name: s.name, x: s.x, y: s.y, width: s.width, height: s.height })), x, y)
    }
    function dragOver(home: string, x: real, y: real, appId: string): void {
        const s = screenAt(x, y)
        dropApp = appId
        dropScreen = s === home ? "" : s
    }
    function dragEnd(): void { dropScreen = "" }
    // Released outside the rail. Hyprland says which monitor the pointer is on: another one takes the window
    // (bbkos_group_to_monitor), into the group whose card is under the pointer there; on the rail's own, `fallback` runs.
    function dropOutside(address: string, home: string, x: real, y: real, fallback: string): void {
        dragEnd()
        const a = Model.normalizeAddress(address)
        if (a === "" || !/^[A-Za-z0-9_-]+$/.test(home)) return evalLua(fallback)
        const s = screenAt(x, y)
        let dst = ""
        for (let i = 0; i < rails.instances.length; i++) {
            const r = rails.instances[i].panel
            if (r.screenName === s && s !== home) dst = r.cardAt(x, y)
        }
        evalLua("if not (bbkos_group_to_monitor and bbkos_group_to_monitor(\"" + a + "\", \"" + home + "\", "
            + (Desktops.desktopOf(dst) !== null ? "\"" + dst + "\"" : "nil") + ")) then " + fallback + " end")
    }

    function groupMerge(src: string, dst: string): void { evalLua(mergeLua(src, dst)) }
    function groupUngroup(workspace: string): void {
        if (Desktops.desktopOf(workspace) === null) return
        Quickshell.execDetached(["hyprctl", "eval", "bbkos_group_ungroup(\"" + workspace + "\")"])
    }
    // stay: the view stays (a row dragged out of a group card); otherwise it follows the window (the card menu).
    function groupTakeOut(address: string, stay: bool): void {
        const a = Model.normalizeAddress(address)
        if (a !== "") Quickshell.execDetached(["hyprctl", "eval", "bbkos_group_take_out(\"" + a + "\"" + (stay ? ", true" : "") + ")"])
    }
    // One window into another group of its desktop (a row dropped on another card or on the screen).
    function groupMoveWindow(address: string, dst: string): void { evalLua(moveLua(address, dst)) }

    function refreshNow(): void {
        Hyprland.refreshMonitors()      // a monitor's x/y goes stale after a hotplug or layout change, and the frame is built from it
        Hyprland.refreshWorkspaces()
        Hyprland.refreshToplevels()
    }

    // Hyprland's events do not carry geometry or focus history; refresh the models on a debounce.
    Timer { id: refreshTimer; interval: 140; onTriggered: root.refreshNow() }

    Connections {
        target: Hyprland
        function onRawEvent(event) {
            const name = event.name
            if (name === "openwindow" || name === "closewindow" || name === "movewindow" || name === "movewindowv2"
                || name === "activewindow" || name === "activewindowv2" || name === "workspace"
                || name === "moveworkspace" || name === "fullscreen" || name === "changefloatingmode"
                || name === "monitoradded" || name === "monitoraddedv2" || name === "monitorremoved"
                || name === "configreloaded" || name === "createworkspace" || name === "createworkspacev2"
                || name === "destroyworkspace" || name === "destroyworkspacev2" || name === "workspacev2")
                refreshTimer.restart()
        }
    }

    DropOutline {
        dropScreen: root.dropScreen
        iconSource: {
            void DesktopEntries.applications.values      // as StageCard's icon: looked up again once the entries are read
            const e = root.dropApp !== "" ? DesktopEntries.heuristicLookup(root.dropApp) : null
            const name = e && e.icon ? e.icon : root.dropApp
            return name === "" ? "" : name.startsWith("/") ? "file://" + name : Quickshell.iconPath(name, "application-x-executable")
        }
    }

    property bool anyVisible: false
    function updateVisible(): void {
        let any = false
        for (let i = 0; i < rails.instances.length; i++) if (rails.instances[i].panel.railVisible) any = true
        anyVisible = any
    }

    Variants {
        id: rails
        model: Quickshell.screens

        Scope {
            id: per
            required property var modelData
            property alias panel: win

            // Hyprland lays layer windows out in the order they were mapped, and the first takes the edge: a rail that stays
            // mapped while the bar is hidden and shown again ends up before the bar, takes the full height and pushes the bar
            // aside (and covers its edge line). So when the bar comes back the rail is unmapped and mapped again, after it.
            property bool remapping: false
            Connections {
                target: BarState
                function onHiddenChanged() { if (!BarState.hidden) unmapTimer.restart() }
            }
            Timer { id: unmapTimer; interval: 250; onTriggered: { per.remapping = true; mapTimer.restart() } }
            Timer { id: mapTimer; interval: 120; onTriggered: per.remapping = false }

            PanelWindow {
                id: win

                readonly property string screenName: per.modelData.name
                readonly property var monitor: Hyprland.monitorFor(per.modelData)
                readonly property var workspace: monitor ? monitor.activeWorkspace : null
                readonly property var frame: Model.monitorFrame(monitor)

                // The tiled windows of the active workspace; the one with the newest focus is the one on top.
                readonly property var windows: workspace !== null
                    ? Model.windowsOf(workspace, frame).filter(w => !w.floating) : []
                readonly property var front: {
                    let best = null
                    for (let i = 0; i < windows.length; i++) if (best === null || windows[i].focus < best.focus) best = windows[i]
                    return best
                }
                readonly property string frontAddress: front ? front.address : ""
                // The other groups of this desktop (Groups.js), most recently used first or in opening order. A group that is only a
                // pinned app's window shows as its tile in the dock above, so it is not a card as well.
                readonly property var groups: {
                    if (workspace === null) return []
                    const list = Hyprland.workspaces.values.map(w => ({ name: w.name, windows: Model.windowsOf(w, frame) }))
                    const kept = root.groupOrder[String(Desktops.desktopOf(workspace.name))] ?? []
                    return Groups.groupsOf(list, workspace.name, root.opt("order", "recent"), kept)
                        .filter(g => !(Dock.on && g.windows.every(w => Dock.isPinnedWindow(w.appId))))
                }
                // Stage groups actions for the cards and their menu (Stage.qml's root does the checks and the hyprctl call).
                function groupMerge(src: string, dst: string): void { root.groupMerge(src, dst) }
                function groupUngroup(workspace: string): void { root.groupUngroup(workspace) }
                function groupTakeOut(address: string, stay: bool): void { root.groupTakeOut(address, stay) }
                function groupMoveWindow(address: string, dst: string): void { root.groupMoveWindow(address, dst) }
                readonly property string frontName: workspace ? workspace.name : ""
                // A card (whole: its group's only window) or a group's row dragged outside this rail; p is a point in this window.
                readonly property point origin: {
                    const o = Geo.windowOrigin({ edge: position, screenWidth: per.modelData.width, screenHeight: per.modelData.height,
                                                 windowThickness: thickness + reach, barPosition: Theme.barPosition, barInset: Theme.barInset })
                    return Qt.point(per.modelData.x + o.x, per.modelData.y + o.y)
                }
                function globalPoint(p: point): point { return Qt.point(origin.x + p.x, origin.y + p.y) }
                function dragOver(p: point, appId: string): void {
                    const g = globalPoint(p)
                    root.dragOver(screenName, g.x, g.y, appId)
                }
                function dragEnd(): void { root.dragEnd() }
                function dropOutside(address: string, workspace: string, whole: bool, p: point): void {
                    const g = globalPoint(p)
                    root.dropOutside(address, screenName, g.x, g.y, whole ? root.mergeLua(workspace, frontName) : root.moveLua(address, frontName))
                }
                // The cards as they are on screen now (cut to the part the rail shows), in global logical pixels.
                function cardRects(): var {
                    const out = []
                    if (!win.visible) return out
                    const f = flick.mapToItem(null, 0, 0)
                    for (let i = 0; i < cards.count; i++) {
                        const c = cards.itemAt(i)
                        if (!c) continue
                        const p = c.mapToItem(null, 0, 0)
                        const x0 = Math.max(p.x, f.x), y0 = Math.max(p.y, f.y)
                        const x1 = Math.min(p.x + c.width, f.x + flick.width), y1 = Math.min(p.y + c.height, f.y + flick.height)
                        if (x1 > x0 && y1 > y0) out.push({ workspace: c.workspace, x: origin.x + x0, y: origin.y + y0, width: x1 - x0, height: y1 - y0 })
                    }
                    return out
                }
                function cardAt(x: real, y: real): string {
                    const r = cardRects().find(c => c.x <= x && x < c.x + c.width && c.y <= y && y < c.y + c.height)
                    return r ? r.workspace : ""
                }
                // A group card's right-click menu: "Take out: <app>" per window and "Ungroup all"; none for a single window or a
                // workspace that is not a card here.
                function menuRows(workspace: string): var {
                    const wins = groupWindows[workspace] ?? []
                    if (wins.length < 2) return []
                    return wins.map(w => ({ label: "Take out: " + w.appId, address: w.address }))
                        .concat([{ label: "Ungroup all", ungroup: workspace }])
                }
                // A group's windows by workspace name, for its card's pictures.
                readonly property var groupWindows: {
                    const out = {}
                    for (let i = 0; i < groups.length; i++) out[groups[i].workspace] = groups[i].windows
                    return out
                }
                // The dock (pinned apps) shows on every workspace; without it the rail shows only on a stage workspace with windows to list.
                readonly property bool railVisible: Dock.on || (workspace !== null
                    && (groups.length >= 2 || (groups.length >= 1 && root.opt("showWithOneWindow", false) === true)))

                // Looks, all from settings.
                readonly property string position: root.opt("railPosition", "left")
                readonly property bool sideRail: Geo.vertical(position)          // left or right: the rail's length runs down the screen
                // A live change of edge left the layer where it was (measured in the test shell, 2026-10-31: left to right and right to
                // bottom kept the old place): map the window again, as after the bar comes back. A blink of 120 ms, only on a change.
                onPositionChanged: { per.remapping = true; mapTimer.restart() }
                readonly property bool hug: root.opt("railHug", false) === true  // only as long as its contents, at railAlign along the edge
                readonly property string align: root.opt("railAlign", "start")   // the contents along a full rail, the body when hugging
                readonly property int railWidth: root.opt("railWidth", 150)      // a side rail's thickness; sets the tile size on every edge
                readonly property int padding: Theme.gridMode ? Theme.gridMargin : root.opt("railPadding", 12)
                readonly property int cardHeight: root.opt("cardHeight", 100)   // a card's length along the rail, on every edge
                readonly property int gap: Theme.gridMode ? Theme.gridMargin : root.opt("cardGap", 12)   // grid: the window margin, for the padding too
                readonly property int cardRadius: Theme.gridMode ? Theme.gridWindowRadius : root.opt("cardRadius", 10)   // grid: the windows' corner radius
                readonly property bool showTitle: root.opt("showTitle", true) === true
                readonly property bool showIcon: root.opt("showIcon", true) === true
                readonly property bool animations: root.opt("animations", true) === true
                // A tile is the same size on every edge: half of a side rail's inside, less the gap (DockGrid's two columns).
                readonly property real tile: Math.round((Math.max(40, railWidth - 2 * padding) - gap) / 2)
                // The rail's thickness: railWidth on a side; on the top or bottom one row of tiles and the padding (owner, 2026-10-31).
                readonly property real railThick: sideRail ? railWidth : tile + 2 * padding
                readonly property real crossSize: sideRail ? Math.max(40, railWidth - 2 * padding) : tile   // tiles and cards across the rail
                readonly property real cardWidth: crossSize
                readonly property real float: Theme.gridMode ? 0 : Theme.barFloat       // grid mode floats nothing
                readonly property real px: Theme.gridMode ? Theme.hair : 1               // grid: whole physical pixels for the hairlines
                readonly property real thickness: railThick + float
                readonly property real bodyRadius: Theme.gridMode ? 0 : Math.min(Theme.barRadius, railThick / 2)
                readonly property bool blurActive: railBlur.active

                // The active card (stage.activeStyle, docs/modules/stage.md "Active card"): how the card of the group in front is
                // marked, and where the windows beside the rail begin, for the styles that join the two. A rail that reserves no
                // space lies over the windows, so there is nothing to join.
                readonly property string activeStyle: root.opt("activeStyle", "outline")
                readonly property bool joinStyle: reserve && ["liquid", "arrow", "pullout"].includes(activeStyle)
                readonly property var windowLook: ThemeStore.settings.windows ?? ({})
                readonly property int joinBorder: Theme.gridMode ? 1 : windowLook.borderSize ?? 2
                readonly property int joinRadius: Theme.gridWindowRadius
                readonly property color joinColor: windowLook.activeBorder ?? true ? Qt.alpha(ThemeStore.colors.borderActive1, 0.93)
                    : Theme.gridMode ? Theme.gridEdge : Qt.alpha(ThemeStore.colors.borderInactive, 0.667)      // as render.py gives Hyprland
                readonly property real joinScale: monitor && monitor.scale > 0 ? monitor.scale : 1
                readonly property int reach: joinStyle ? Geo.reachFor({ thickness: thickness, least: Theme.windowMargin + joinBorder + 1, scale: joinScale }) : 0
                readonly property real joinEdge: Geo.joinEdge({ edge: position, thickness: thickness, reach: reach, margin: Theme.windowMargin,
                                                                border: joinBorder, scale: joinScale })
                readonly property real cardAcross: (sideRail ? bodyRect.x : bodyRect.y) + padding       // the cards' near corner in this window
                readonly property bool joins: joinStyle && windows.length > 0
                // The window the card joins and its extent along the rail (x: start, y: end) in this window.
                readonly property real alongOrigin: sideRail ? origin.y - per.modelData.y : origin.x - per.modelData.x
                readonly property var joinWindow: joins && frame ? Geo.joinWindow({ edge: position, windows: windows, frame: frame,
                    from: activeMark.target0 + alongOrigin, to: activeMark.target1 + alongOrigin }) : null
                readonly property string joinAddress: joinWindow ? joinWindow.address : ""
                readonly property var joinTarget: { void Hyprland.toplevels.values; return joinAddress !== "" ? toplevelFor(joinAddress) : null }
                readonly property point joinSpan: {
                    if (!joinWindow) return Qt.point(0, 1)
                    const r = joinWindow.rect, at = sideRail ? r.y * frame.height : r.x * frame.width
                    const snap = v => Math.round(v * joinScale) / joinScale - alongOrigin
                    return Qt.point(snap(at), snap(at + (sideRail ? r.height * frame.height : r.width * frame.width)))
                }
                readonly property ActiveMark mark: activeMark
                // Where the windows are now: Quickshell's copy is only as new as the last refresh, and Hyprland sends no event for a resize.
                function refreshWindows(): void { Hyprland.refreshToplevels() }
                function markFront(): void {
                    if (joinStyle) refreshWindows()
                    for (let i = 0; i < cards.count; i++) {
                        const c = cards.itemAt(i)
                        if (c && c.front) { activeMark.markCard(c); return }
                    }
                    activeMark.markCard(null)
                }
                // Whether a point in this window is on the rail (the window goes past it by `reach`).
                function holds(p: point): bool {
                    const across = sideRail ? p.x : p.y, along = sideRail ? p.y : p.x
                    const from = position === "left" || position === "top" ? 0 : reach
                    return across >= from && across <= from + thickness && along >= 0 && along <= (sideRail ? win.height : win.width)
                }

                // Stable cards: a ListModel diffed against `groups` by workspace, so a refresh never recreates a card. A card is
                // created when its group leaves the front, and its pictures are taken then, while the windows' last frames are
                // the ones that were on screen (a capture of a hidden window returns the last frame it drew; stage.md). They are
                // not retaken while the group waits on the rail.
                ListModel { id: cardList }
                property alias cardModel: cardList
                property int pictureBuilds: 0             // test hook: card pictures built (each one starts a capture)

                function syncCards() {
                    const list = win.railVisible ? win.groups : []
                    for (let i = cardList.count - 1; i >= 0; i--)
                        if (!list.some(g => g.workspace === cardList.get(i).workspace)) cardList.remove(i)
                    for (let i = 0; i < list.length; i++) {
                        const g = list[i]
                        const row = { workspace: g.workspace, front: g.front, address: g.address, appId: g.appId, title: g.caption }
                        let at = -1
                        for (let j = 0; j < cardList.count; j++) if (cardList.get(j).workspace === g.workspace) { at = j; break }
                        if (at < 0) cardList.insert(Math.min(i, cardList.count), row)
                        else {
                            cardList.set(at, row)
                            if (at !== i) cardList.move(at, i, 1)
                        }
                    }
                }
                onGroupsChanged: syncCards()
                onRailVisibleChanged: { syncCards(); root.updateVisible() }
                Component.onCompleted: syncCards()

                function toplevelFor(address) {
                    const list = Hyprland.toplevels.values
                    for (let i = 0; i < list.length; i++)
                        if (Model.normalizeAddress(list[i].address) === address) return list[i]
                    return null
                }
                function dockResolved(): var { return dockGrid.resolved() }
                // The recent-files card (StackTile, stage.recentFiles) at the far end of the rail: one tile long on a side rail, two
                // tiles and a gap on a top or bottom one, where the rail is only one tile across (the size the removed stage switch
                // had). endRoom is everything kept clear at the far end.
                property alias stackItem: stackTile
                readonly property bool stackShown: root.opt("recentFiles", false) === true
                readonly property real stackLen: sideRail ? tile : 2 * tile + gap
                readonly property real endRoom: stackShown ? stackLen + gap : 0
                readonly property real dockWidth: dockGrid.width
                readonly property real dockHeight: dockGrid.height
                // A pinned app's tile: focus its window when it has one, start it otherwise.
                function dockActivate(id: string): void {
                    if (id in Dock.running) focusWindow(Dock.running[id])
                    else Dock.launch(id)
                }
                // Spring-loading (SpringDrop.qml): a drag held over a card brings its window forward. The window that leaves the
                // stage for the rail is blocked from springing back until the drag has left every card (springInside counts them).
                property string springBlocked: ""
                property int springInside: 0
                onSpringInsideChanged: if (springInside <= 0) { springInside = 0; springBlocked = "" }
                function springAllowed(address) {
                    const a = Model.normalizeAddress(address)
                    return a !== "" && a !== springBlocked
                }
                function springTo(address) {
                    springBlocked = frontAddress
                    focusWindow(address)
                }
                // A click on a card or a row. On the window already in use it goes to the previous one, as Vivaldi does with the
                // open tab (owner, 2026-12-24): the same step as an Alt+Tab tap. Hyprland decides which window is in use.
                function clickWindow(address) { focusWindow(address, true) }
                function focusWindow(address, back = false) {
                    const target = Model.normalizeAddress(address)
                    // Focusing a window warps the cursor to its centre (Hyprland cursor.no_warps is off). From the rail the
                    // pointer should stay on the card, so no_warps is on for exactly this one focus and then put back to
                    // what it was. `target` is a validated 0x-hex address, so it is safe inside the Lua text.
                    if (target !== "") Quickshell.execDetached(["hyprctl", "eval",
                        "local nw = hl.get_config('cursor.no_warps'); hl.config({cursor={no_warps=true}}); "
                        + "local a = hl.get_active_window(); "
                        + "if " + back + " and bbkos_cycle and a and a.address == '" + target + "' then bbkos_cycle(1); bbkos_cycle_end() else "
                        + "if bbkos_group_fade_window then bbkos_group_fade_window('" + target + "') end; "
                        + "hl.dispatch(hl.dsp.focus({window='address:" + target + "'})) end; hl.config({cursor={no_warps=nw}})"])
                }

                screen: per.modelData
                visible: railVisible && !per.remapping
                anchors {
                    top: win.position !== "bottom"
                    bottom: win.position !== "top"
                    left: win.position !== "right"
                    right: win.position !== "left"
                }
                // A reserving rail is placed inside the usable area, which the compositor already keeps clear of the bar
                // (an extra margin put it 36 px too low). Without reserving it spans the whole monitor edge, so it
                // takes the bar's inset itself.
                readonly property bool reserve: root.opt("reserveSpace", true) === true
                // Grid mode, reserving, and only where the bar's thickness is not a whole number of physical pixels on this screen
                // (Theme.barHeight is rounded to one, so normally never): one logical pixel clear of the bar. A fractional bar edge
                // shares its last row with the rail's first; whenever the rail repainted (a tile's hover animation) the compositor
                // redrew that row from the rail alone and the bar's edge line vanished (screen recordings, 2026-10-30; dock.md).
                readonly property int gridPad: Theme.gridMode && reserve && !Theme.exactOn(per.modelData, Theme.barInset) ? 1 : 0
                readonly property var marginSet: Geo.windowMargins({ edge: position, reserve: reserve, barPosition: Theme.barPosition,
                                                                     barInset: Theme.barInset, gridPad: gridPad })
                margins {
                    top: win.marginSet.top
                    bottom: win.marginSet.bottom
                    left: win.marginSet.left
                    right: win.marginSet.right
                }
                // The window spans its whole edge and reserves the same thickness whether the body hugs or not (as end-4's dock and
                // Bar.qml do), so nothing is re-laid out when an app is pinned; input goes to the body only.
                // For some active-card styles it goes `reach` further than it reserves, over the windows' border (ActiveMark.qml).
                implicitWidth: sideRail ? thickness + reach : 0
                implicitHeight: sideRail ? 0 : thickness + reach
                exclusionMode: reserve ? ExclusionMode.Normal : ExclusionMode.Ignore
                exclusiveZone: thickness
                WlrLayershell.layer: WlrLayer.Top
                WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
                WlrLayershell.namespace: "bbkos-stage"
                color: "transparent"
                mask: Region { item: body }

                readonly property rect bodyRect: {
                    const b = Geo.body({ edge: position, hug: hug, align: align, float: float, thickness: railThick,
                                         windowLength: sideRail ? win.height : win.width,
                                         contentLength: (sideRail ? content.height : content.width) + 2 * padding + endRoom, px: px, reach: reach })
                    return Qt.rect(b.x, b.y, b.width, b.height)
                }
                // Where the body sits on its screen, in logical pixels: what the blur looks at (the bar's own arithmetic, Bar.qml bodyStrip).
                readonly property rect railStrip: {
                    const o = Geo.windowOrigin({ edge: position, screenWidth: per.modelData.width, screenHeight: per.modelData.height,
                                                 windowThickness: thickness + reach, barPosition: Theme.barPosition, barInset: Theme.barInset })
                    return Qt.rect(o.x + bodyRect.x, o.y + bodyRect.y, bodyRect.width, bodyRect.height)
                }

                Rectangle {
                    id: body
                    x: win.bodyRect.x
                    y: win.bodyRect.y
                    width: win.bodyRect.width
                    height: win.bodyRect.height
                    // The bar's background in both modes (barBg, blurred like the bar; stage.railOpacity is no longer read), with the
                    // bar's corners outside grid mode; grid mode puts the bar's cell fill over it (below), so the two read as one style.
                    color: railBlur.active ? "transparent" : Theme.barBg
                    radius: win.bodyRadius

                    BarBlur {
                        id: railBlur
                        anchors.fill: parent
                        z: -1
                        screenWidth: per.modelData.width
                        screenHeight: per.modelData.height
                        strip: win.railStrip
                        radius: body.radius
                    }
                    Rectangle {                    // grid mode: one big empty cell over that, like the bar's empty stretches (Bar.qml gridFills)
                        z: 0
                        visible: Theme.gridMode
                        anchors.fill: parent
                        color: Theme.pillBg
                    }
                    Rectangle {                    // grid mode: the line along the rail's inner edge, like the bar's
                        z: 1
                        visible: Theme.gridMode
                        color: Theme.cardEdge
                        width: win.sideRail ? Theme.hair : parent.width
                        height: win.sideRail ? parent.height : Theme.hair
                        x: win.position === "left" ? parent.width - Theme.hair : 0
                        y: win.position === "top" ? parent.height - Theme.hair : 0
                    }
                    // Grid mode, hugging: the body is one cell, so it draws its two ends along the edge too. The screen's own edges
                    // are drawn by modules/frame alone, above the rail.
                    // Not where the body reaches an end of its window: there the bar's line or the screen frame is already drawn.
                    Repeater {
                        model: Theme.gridMode && win.hug ? 2 : 0
                        Rectangle {
                            required property int index
                            readonly property real start: win.sideRail ? win.bodyRect.y : win.bodyRect.x
                            readonly property real end: start + (win.sideRail ? win.bodyRect.height : win.bodyRect.width)
                            readonly property real windowLength: win.sideRail ? win.height : win.width
                            visible: index === 0 ? start > 0.5 : end < windowLength - 0.5
                            z: 1
                            color: Theme.cardEdge
                            width: win.sideRail ? body.width : Theme.hair
                            height: win.sideRail ? Theme.hair : body.height
                            x: win.sideRail || index === 0 ? 0 : body.width - Theme.hair
                            y: !win.sideRail || index === 0 ? 0 : body.height - Theme.hair
                        }
                    }

                    // Under the cards, over the rail's background and edge line.
                    ActiveMark {
                        id: activeMark
                        z: 1
                        x: -body.x
                        y: -body.y
                        width: win.width
                        height: win.height
                        rail: win
                        flick: flick
                        cardGrid: content
                    }

                    Flickable {
                        id: flick
                        z: 2
                        // A pulled-out card goes on over the window's border, so what cuts the cards does too.
                        readonly property real over: win.activeStyle === "pullout" ? win.reach : 0
                        readonly property bool overStart: win.position === "right" || win.position === "bottom"
                        anchors.fill: parent
                        anchors.leftMargin: win.sideRail && overStart ? -over : 0
                        anchors.topMargin: !win.sideRail && overStart ? -over : 0
                        anchors.bottomMargin: win.sideRail ? win.endRoom : overStart ? 0 : -over      // the recent-files tile has the far end
                        anchors.rightMargin: !win.sideRail ? win.endRoom : overStart ? 0 : -over
                        contentWidth: win.sideRail ? width : Math.max(width, content.width + 2 * win.padding)
                        contentHeight: win.sideRail ? Math.max(height, content.height + 2 * win.padding) : height
                        flickableDirection: win.sideRail ? Flickable.VerticalFlick : Flickable.HorizontalFlick
                        interactive: win.sideRail ? contentHeight > height : contentWidth > width
                        clip: true

                        // Laid out along the rail: a column on a side rail, a row on a top or bottom one.
                        Grid {
                            id: content
                            // One line of children; the other count is left at 0 (computed): a Grid given 1000 rows reserves the spacing of
                            // every one of them (a column 8122 px tall for five tiles, 2026-10-31).
                            columns: win.sideRail ? 1 : 0
                            rows: win.sideRail ? 0 : 1
                            spacing: win.gap
                            // Along a full-length rail the tiles and cards sit at stage.railAlign (start, centre or end); from the start with
                            // scrolling when they do not fit. A hugging body is placed by RailGeometry instead, so its contents start at once.
                            readonly property real room: win.sideRail ? flick.height : flick.width
                            readonly property real len: win.sideRail ? height : width
                            readonly property real alongPos: win.hug || win.align === "start" ? win.padding
                                : win.align === "end" ? Math.max(win.padding, room - len - win.padding)
                                : Math.max(win.padding, (room - len) / 2)
                            readonly property real across: win.padding + (flick.overStart ? flick.over : 0)
                            x: win.sideRail ? across : alongPos
                            y: win.sideRail ? alongPos : across

                            DockGrid { id: dockGrid; visible: Dock.on; rail: win }

                            // The line between the pinned apps and the open windows after them, edge to edge across the rail; only while
                            // there are cards to separate. The grid's spacing puts the same gap on both sides of it. An Item holds it,
                            // since the Grid places its children and the line reaches past the padding.
                            Item {
                                visible: Dock.on && cardList.count > 0
                                width: win.sideRail ? win.crossSize : 1
                                height: win.sideRail ? 1 : win.crossSize
                                Rectangle {
                                    x: win.sideRail ? -win.padding : 0
                                    y: win.sideRail ? 0 : -win.padding
                                    width: win.sideRail ? win.railThick : 1
                                    height: win.sideRail ? 1 : win.railThick   // one logical pixel draws one crisp physical row here; a fractional hairline height was dropped
                                    color: Theme.cardEdge
                                }
                            }

                            Repeater {
                                id: cards
                                model: cardList

                                StageCard { rail: win }
                            }
                        }
                    }

                    // The recent-files tile at the far end of the rail (stage.recentFiles; docs/modules/dock.md).
                    StackTile {
                        id: stackTile
                        z: 2
                        rail: win
                        visible: win.stackShown
                        x: win.sideRail ? win.padding : body.width - win.padding - win.stackLen
                        y: win.sideRail ? body.height - win.padding - win.stackLen : win.padding
                        width: win.sideRail ? win.crossSize : win.stackLen
                        height: win.sideRail ? win.stackLen : win.crossSize
                    }
                }
            }
        }
    }
}
