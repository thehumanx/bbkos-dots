import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland
import Quickshell.Widgets
import qs
import qs.components
import "../stage"
import "../stage/Windows.js" as Model
import "Switcher.js" as Logic

// The Alt+Tab strip: a picture of each window (or tiled group) while Alt is held (docs/modules/keybindings.md, "Tab binds").
// Hyprland's Lua owns the list, the highlight and the switch (bbkos_theme/keybinds.py) and tells this file what to draw
// through `custom` events; a click on a card asks it to switch there. The window exists only while the strip is shown, and
// the pictures are stills taken as it opens.
Scope {
    id: root
    property bool open: false
    property int index: 0
    property var cards: []             // a snapshot taken at open: a rebuilt list would retake every picture
    property var shownOn: null         // the screen

    function show(ev: var): void {
        const monitor = Hyprland.focusedMonitor
        const frame = Model.monitorFrame(monitor)
        shownOn = Quickshell.screens.find(s => monitor && s.name === monitor.name) ?? Quickshell.screens[0]
        cards = ev.items.map(item => cardFor(item, frame))
        index = ev.index
        open = true
    }
    function hide(): void { open = false; cards = [] }

    // {workspace, address, windows, box}: a group's tiled windows, or the one window when groups are off.
    function cardFor(item: var, frame: var): var {
        const top = toplevelFor(item.address)
        const ws = item.workspace !== "" ? Hyprland.workspaces.values.find(w => w.name === item.workspace) : (top ? top.workspace : null)
        const all = Model.windowsOf(ws, frame)
        let windows = item.workspace !== "" ? all.filter(w => !w.floating) : all.filter(w => w.address === item.address)
        if (windows.length === 0)      // Quickshell has no geometry for it yet
            windows = [{ address: item.address, appId: top?.wayland?.appId ?? "", title: top?.title ?? "", rect: { x: 0, y: 0, width: 1, height: 1 } }]
        const x = Math.min(...windows.map(w => w.rect.x)), y = Math.min(...windows.map(w => w.rect.y))
        return {
            workspace: item.workspace, address: item.address, caption: Logic.caption(windows),
            windows: windows.map(w => ({ address: w.address, appId: w.appId, rect: w.rect })),
            box: { x: x, y: y, width: Math.max(...windows.map(w => w.rect.x + w.rect.width)) - x,
                   height: Math.max(...windows.map(w => w.rect.y + w.rect.height)) - y }
        }
    }
    function toplevelFor(address: string): var {
        return Hyprland.toplevels.values.find(t => Model.normalizeAddress(t.address) === address) ?? null
    }
    function iconFor(appId: string): string {
        void DesktopEntries.applications.values
        const entry = appId !== "" ? DesktopEntries.heuristicLookup(appId) : null
        const name = entry && entry.icon ? entry.icon : appId
        if (name === "") return ""
        return name.startsWith("/") ? "file://" + name : Quickshell.iconPath(name, "application-x-executable")
    }
    function pick(i: int): void {
        if (!open || !cards[i]) return
        Quickshell.execDetached(["hyprctl", "eval", "bbkos_cycle_pick(\"" + cards[i].address + "\")"])     // a checked 0x-hex address
    }

    Connections {
        target: Hyprland
        function onRawEvent(event) {
            // A config reload clears the Lua side's cycle, so no "close" would ever come.
            if (event.name === "configreloaded") return root.hide()
            if (event.name !== "custom") return
            const ev = Logic.parse(event.data)
            if (!ev) return
            if (ev.type === "open") root.show(ev)
            else if (ev.type === "close") root.hide()
            else if (root.open && ev.index < root.cards.length) root.index = ev.index
        }
    }

    IpcHandler {                             // test hooks: what is shown, and what a click on card N (from 0) does
        target: "switcher"
        function status(): string {
            return JSON.stringify({ open: root.open, index: root.index, cards: root.cards.map(c => ({
                workspace: c.workspace, address: c.address, windows: c.windows.length, caption: c.caption })) })
        }
        function click(i: int): void { root.pick(i) }
    }

    LazyLoader {
        active: root.open

        PanelWindow {
            id: win
            screen: root.shownOn
            readonly property var grid: Logic.layout(root.cards.length, screen.width, screen.height)
            // No anchors: centred. Larger than the strip by Theme.shadowPad, room for its shadow. Never takes the keyboard:
            // Hyprland reads the Alt release.
            implicitWidth: grid.columns * (grid.cardWidth + Logic.GAP) + Logic.GAP + 2 * Theme.shadowPad
            implicitHeight: grid.rows * (grid.cardHeight + Logic.GAP) + Logic.GAP + 2 * Theme.shadowPad
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "bbkos-switcher"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
            color: "transparent"
            mask: Region { item: strip }

            Rectangle {
                id: strip
                anchors { fill: parent; margins: Theme.shadowPad }
                radius: Theme.radius
                color: Theme.popupBg
                border.width: Theme.hair
                border.color: Theme.cardEdge

                CardShadow {}

                Grid {
                    x: Logic.GAP
                    y: Logic.GAP
                    columns: win.grid.columns
                    spacing: Logic.GAP

                    Repeater {
                        model: root.cards

                        Rectangle {
                            id: card
                            required property var modelData
                            required property int index
                            readonly property bool selected: index === root.index
                            readonly property string appId: modelData.windows[0].appId
                            width: win.grid.cardWidth
                            height: win.grid.cardHeight
                            radius: Theme.controlRadius
                            color: selected ? Theme.accentSoft : mouse.containsMouse ? Theme.control : Theme.inset
                            border.width: selected ? 2 : Theme.hair
                            border.color: selected ? Theme.accent : Theme.cardEdge

                            Item {
                                id: area
                                anchors { left: parent.left; right: parent.right; top: parent.top; bottom: label.top; margins: 6; bottomMargin: 0 }

                                // The windows' own shape inside the area, so a picture is never stretched.
                                Item {
                                    readonly property var box: card.modelData.box
                                    readonly property real ratio: (box.width * win.screen.width) / (box.height * win.screen.height)
                                    anchors.centerIn: parent
                                    width: Math.min(area.width, area.height * ratio)
                                    height: width / ratio

                                    Repeater {
                                        model: card.modelData.windows

                                        Item {
                                            id: pane
                                            required property var modelData
                                            readonly property var toplevel: root.toplevelFor(modelData.address)
                                            x: (modelData.rect.x - parent.box.x) / parent.box.width * parent.width
                                            y: (modelData.rect.y - parent.box.y) / parent.box.height * parent.height
                                            width: modelData.rect.width / parent.box.width * parent.width
                                            height: modelData.rect.height / parent.box.height * parent.height

                                            StillImage {
                                                id: still
                                                anchors.fill: parent
                                                captureSource: pane.toplevel ? pane.toplevel.wayland : null
                                            }
                                            IconImage {
                                                anchors.centerIn: parent
                                                visible: !still.hasContent
                                                implicitSize: Math.min(32, pane.width * 0.5, pane.height * 0.5)
                                                source: root.iconFor(pane.modelData.appId)
                                            }
                                        }
                                    }
                                }
                            }

                            Item {
                                id: label
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 8; rightMargin: 8 }
                                height: Logic.CAPTION

                                IconImage {
                                    id: icon
                                    anchors.verticalCenter: parent.verticalCenter
                                    implicitSize: 16
                                    source: root.iconFor(card.appId)
                                }
                                Txt {
                                    anchors { left: icon.right; right: parent.right; leftMargin: 6; verticalCenter: parent.verticalCenter }
                                    text: card.modelData.caption
                                    textFormat: Text.PlainText      // web pages choose their titles
                                    elide: Text.ElideRight
                                    font.pixelSize: Theme.fontSize - 1
                                }
                            }

                            MouseArea {
                                id: mouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onPressed: root.pick(card.index)      // on press: lifting Alt before the button would lose a click
                            }
                        }
                    }
                }
            }
        }
    }
}
