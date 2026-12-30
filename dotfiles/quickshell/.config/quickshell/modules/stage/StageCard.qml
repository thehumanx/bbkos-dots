import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Widgets
import qs
import qs.components

// One group in the stage rail (stage groups, docs/modules/stage.md). A single window: a still of it, its app icon in the
// middle (also on a top or bottom rail, where the card has no caption) and its title below; click it to bring it to the
// front, drag it onto another card to tile it there, out of the rail onto the screen to join the group in front, or onto
// another monitor to move it there (Stage.qml dropOutside). A
// group of two or more: one row per window, stacked, app icon on the left and title on the right (owner, 2026-12-22: "I
// will be tiling 3-4"); each row is clicked, dragged and right-clicked on its own (see the rows below). Hold a dragged
// file over either to bring it forward (SpringDrop.qml). Sizes and looks come from the stage settings (the rail passes
// them in), so every one is tunable in the settings app.
Item {
    id: card

    required property var rail                 // the rail window: settings, toplevel lookup and the focus action
    required property string workspace         // the group's workspace ("1-2")
    required property bool front               // the group on screen, marked as stage.activeStyle says (docs/modules/stage.md "Active card")
    readonly property string look: front ? rail.activeStyle : ""
    readonly property bool joined: look === "liquid" && rail.mark.card === card && rail.mark.settled && rail.mark.visible      // the mark draws the line around it
    Connections { target: card.rail; function onActiveStyleChanged() { card.rail.markFront() } }
    // Pictures are retaken when the group comes to the front (once its windows have redrawn) and when it leaves.
    property int pictureToken: 0
    onFrontChanged: { retake.restart(); Qt.callLater(rail.markFront) }
    Timer { id: retake; interval: 400; onTriggered: card.pictureToken++ }
    required property string address           // its most recently focused window: the one a click focuses
    required property string appId
    required property string title

    readonly property bool hovered: cardHover.hovered || spring.containsDrag || groupDrop.containsDrag   // a file or a card held over it lights it
    // The rail rebuilds its window lists on every Hyprland event (a focus change, a title change: a terminal running
    // Claude Code retitles itself all the time), and a Repeater given a new array rebuilds its items, so every picture
    // was retaken from empty: the flicker (owner, 2026-12-22; 138 rebuilds a minute measured live). `windows` is
    // replaced only when the group's windows or their order change; titles are read live by address.
    readonly property var liveWindows: rail.groupWindows[workspace] ?? []
    readonly property var liveByAddress: {
        const m = {}
        for (let i = 0; i < liveWindows.length; i++) m[liveWindows[i].address] = liveWindows[i]
        return m
    }
    property var windows: []
    property string windowsKey: ""
    function syncWindows(): void {
        const k = liveWindows.map(w => w.address).join(",")
        if (k !== windowsKey) { windowsKey = k; windows = liveWindows }
    }
    onLiveWindowsChanged: syncWindows()
    Component.onCompleted: { syncWindows(); if (front) Qt.callLater(rail.markFront) }
    readonly property bool isGroup: windows.length >= 2
    readonly property real rowHeight: isGroup ? height / windows.length : height
    // The pictures' area as the bounding box of the windows (fractions of the monitor), so a group fills the card.
    readonly property var box: {
        let x0 = 1, y0 = 1, x1 = 0, y1 = 0
        for (let i = 0; i < windows.length; i++) {
            const r = windows[i].rect
            x0 = Math.min(x0, r.x); y0 = Math.min(y0, r.y)
            x1 = Math.max(x1, r.x + r.width); y1 = Math.max(y1, r.y + r.height)
        }
        return x1 > x0 && y1 > y0 ? { x: x0, y: y0, width: x1 - x0, height: y1 - y0 } : { x: 0, y: 0, width: 1, height: 1 }
    }
    readonly property bool hasPicture: pictures.count > 0 && pictures.itemAt(0) !== null && pictures.itemAt(0).hasContent
    // Reading `.values` re-runs the lookup whenever Quickshell (re)loads the desktop entries: at start they load lazily,
    // and a later rescan (any change in an applications folder) can replace the entry object this card held, which left
    // the card on the generic gear icon for good (as Dock.qml and WindowTitle.qml already do).
    readonly property var desktopEntry: { void DesktopEntries.applications.values; return appId !== "" ? DesktopEntries.heuristicLookup(appId) : null }
    readonly property string iconSource: iconFrom(desktopEntry, appId)
    function iconFrom(entry: var, id: string): string {
        const name = entry && entry.icon ? entry.icon : id
        if (name === "") return ""
        // A web app's entry names its icon by absolute path (bbkos-webapp), which is not an icon-theme name.
        return name.startsWith("/") ? "file://" + name : Quickshell.iconPath(name, "application-x-executable")
    }
    function iconFor(id: string): string {
        void DesktopEntries.applications.values
        return iconFrom(id !== "" ? DesktopEntries.heuristicLookup(id) : null, id)
    }
    // No caption on a card under 60 px tall (a top or bottom rail is one tile thick): the picture and the icon alone.
    readonly property real captionHeight: rail.showTitle && height >= 60 ? 22 : 0

    // Across the rail its thickness less the padding, along it stage.cardHeight, on every edge.
    width: rail.sideRail ? rail.crossSize : rail.cardHeight
    height: rail.sideRail ? rail.cardHeight : rail.crossSize
    readonly property bool moves: rail.animations && !Theme.reduceMotion

    // "pullout": 0 in its place, 1 against the window's contents, over the window's border.
    property real pull: look === "pullout" && rail.joins ? 1 : 0
    Behavior on pull { enabled: card.moves; NumberAnimation { duration: Theme.durLarge; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut } }
    readonly property bool leading: rail.position === "left" || rail.position === "top"
    readonly property real pullBy: pull * (rail.joinEdge - rail.cardAcross - (leading ? rail.crossSize : 0))
    transform: Translate { x: card.rail.sideRail ? card.pullBy : 0; y: card.rail.sideRail ? 0 : card.pullBy }
    // Enter: grows in with a short fade (off with the animations setting).
    opacity: 1
    scale: hovered && rail.animations && !front ? 1.03 : 1      // the card in front may be joined to its window
    Behavior on scale { enabled: card.rail.animations; NumberAnimation { duration: Theme.durFast; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut } }

    // `clip` only clips to a rectangle, so the screenshot and the caption would poke out of the rounded corners. The
    // contents are drawn into a layer and masked with the rounded shape; the border is drawn on top, outside the mask.
    Item {
        id: frame
        anchors.fill: parent
        layer.enabled: true
        layer.smooth: true
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: roundMask
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }

        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(Theme.surface.r, Theme.surface.g, Theme.surface.b, card.joined ? 0 : 0.94)      // joined: the window's colour, from the mark below
            Behavior on color { enabled: card.moves; ColorAnimation { duration: Theme.durFast } }
        }

        Item {
            id: picture
            visible: !card.isGroup
            anchors { left: parent.left; right: parent.right; top: parent.top; bottom: caption.top }

            Repeater {
                id: pictures
                model: card.isGroup ? [] : card.windows
                // A single window fills the picture area, as before groups; a group's windows sit where they are tiled.
                StillImage {
                    required property var modelData
                    readonly property var toplevel: card.rail.toplevelFor(modelData.address)
                    readonly property bool alone: card.windows.length === 1
                    x: alone ? 0 : (modelData.rect.x - card.box.x) / card.box.width * picture.width
                    y: alone ? 0 : (modelData.rect.y - card.box.y) / card.box.height * picture.height
                    width: alone ? picture.width : modelData.rect.width / card.box.width * picture.width
                    height: alone ? picture.height : modelData.rect.height / card.box.height * picture.height
                    captureSource: toplevel ? toplevel.wayland : null
                    refreshToken: card.pictureToken
                    Component.onCompleted: card.rail.pictureBuilds++
                }
            }
        }

        // The app icon in the middle of the card, on a plate so it reads over any screenshot. Shown alone while there is no still.
        Rectangle {
            readonly property real size: Math.round(Math.min(32, Math.min(card.width, card.height) * 0.5))
            anchors.centerIn: parent
            visible: !card.isGroup && card.iconSource !== "" && (card.rail.showIcon || !card.hasPicture)
            width: size + 8
            height: size + 8
            radius: Math.min(card.rail.cardRadius, width / 2)
            color: card.hasPicture ? Qt.rgba(Theme.bg.r, Theme.bg.g, Theme.bg.b, 0.80) : "transparent"
            IconImage {
                anchors.centerIn: parent
                implicitSize: parent.size
                source: card.iconSource
            }
        }

        Rectangle {
            id: caption
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: card.isGroup ? 0 : card.captionHeight
            visible: height > 0
            color: Qt.rgba(Theme.bg.r, Theme.bg.g, Theme.bg.b, card.joined ? 0 : 0.92)
            Behavior on color { enabled: card.moves; ColorAnimation { duration: Theme.durFast } }

            Txt {
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 6; rightMargin: 6 }
                text: card.title !== "" ? card.title : card.appId
                layer.enabled: card.joined
                layer.effect: Ink { mark: card.rail.mark; along: card.rail.sideRail ? mark.end - card.captionHeight / 2 : (mark.start + mark.end) / 2 }
                elide: Text.ElideRight
                font.pixelSize: Theme.fontSize - 3
            }
        }
    }

    // A group's rows (drawn inside the rounded mask): app icon on the left, title on the right, a hairline between rows.
    Repeater {
        model: card.isGroup ? card.windows : []
        parent: frame
        Rectangle {
            required property var modelData
            required property int index
            readonly property bool lit: card.rowHover === modelData.address || card.rowDrag === modelData.address
            y: index * card.rowHeight
            width: card.width
            height: card.rowHeight
            color: lit ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25) : "transparent"
            Rectangle {
                visible: index > 0
                width: parent.width; height: Theme.hair
                color: Qt.rgba(Theme.fg.r, Theme.fg.g, Theme.fg.b, 0.12)
            }
            IconImage {
                id: rowIcon
                anchors { left: parent.left; leftMargin: 6; verticalCenter: parent.verticalCenter }
                implicitSize: Math.max(8, Math.min(18, card.rowHeight - 6))
                source: card.iconFor(modelData.appId)
            }
            Txt {
                visible: card.rowHeight >= 16 && card.width >= 60
                anchors { left: rowIcon.right; right: parent.right; leftMargin: 6; rightMargin: 6; verticalCenter: parent.verticalCenter }
                readonly property var live: card.liveByAddress[modelData.address] ?? modelData
                text: live.title !== "" ? live.title : live.appId
                layer.enabled: card.joined
                layer.effect: Ink { mark: card.rail.mark; along: card.rail.sideRail ? mark.start + (index + 0.5) * card.rowHeight : (mark.start + mark.end) / 2 }
                elide: Text.ElideRight
                font.pixelSize: Theme.fontSize - 3
            }
        }
    }

    Item {
        id: roundMask
        anchors.fill: parent
        visible: false
        layer.enabled: true
        layer.smooth: true
        Rectangle {
            readonly property string at: card.pull > 0 ? card.rail.position : ""     // pulled out: room for the line on three sides, square where it meets the window
            readonly property real inset: card.pull > 0 ? card.rail.joinBorder : 0
            readonly property real square: card.rail.cardRadius * (1 - card.pull)
            anchors { fill: parent; leftMargin: at === "right" ? 0 : inset; rightMargin: at === "left" ? 0 : inset; topMargin: at === "bottom" ? 0 : inset; bottomMargin: at === "top" ? 0 : inset }
            radius: card.rail.cardRadius
            topLeftRadius: at === "right" || at === "bottom" ? square : radius
            topRightRadius: at === "left" || at === "bottom" ? square : radius
            bottomLeftRadius: at === "right" || at === "top" ? square : radius
            bottomRightRadius: at === "left" || at === "top" ? square : radius
            color: "black"
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: !card.joined && card.pull === 0
        radius: card.rail.cardRadius
        color: card.hovered && !card.front ? Qt.rgba(Theme.fg.r, Theme.fg.g, Theme.fg.b, 0.12) : "transparent"     // hover brightens; only the card in front is outlined
        border.width: card.look === "outline" ? 2 : Theme.hair
        border.color: card.look === "outline" ? Theme.accent
            : card.hovered ? Qt.rgba(Theme.fg.r, Theme.fg.g, Theme.fg.b, 0.45)
            : Theme.gridMode ? Theme.cardEdge : Qt.rgba(Theme.fg.r, Theme.fg.g, Theme.fg.b, 0.22)
    }
    // Pulled out: the window's border goes on around the card's three outer sides; the fourth lies past the cut.
    Item {
        anchors.fill: parent
        visible: card.pull > 0
        clip: true
        Rectangle {
            readonly property real past: card.rail.cardRadius + card.rail.joinBorder
            x: card.rail.position === "right" ? -past : 0
            y: card.rail.position === "bottom" ? -past : 0
            width: parent.width + (card.rail.sideRail ? past : 0)
            height: parent.height + (card.rail.sideRail ? 0 : past)
            radius: card.rail.cardRadius
            color: "transparent"
            border.width: card.rail.joinBorder
            border.color: card.rail.joinColor
        }
    }

    // Dragging the card (stage groups): past a few pixels a ghost follows the pointer. Released on another card, the two
    // groups merge into that one; released outside the rail (the screen), this group joins the group in front.
    property bool dragging: false
    property bool dragged: false               // the press became a drag: no click
    property point pressAt: Qt.point(0, 0)

    function dropAt(x: real, y: real): void {
        const target = ghost.Drag.target
        if (target && target.groupWorkspace !== undefined) {
            if (target.groupWorkspace !== card.workspace) card.rail.groupMerge(card.workspace, target.groupWorkspace)
            return
        }
        const p = card.mapToItem(null, x, y)                  // in the rail window
        const inside = card.rail.holds(p)
        if (!inside) card.rail.dropOutside(card.address, card.workspace, true, p)
    }
    Component.onDestruction: {
        if (!rail) return
        if (dragging || rowDrag !== "") rail.dragEnd()      // its group closed during the drag
        if (rail.mark && rail.mark.card === card) rail.mark.markCard(null)
    }

    HoverHandler { id: cardHover }

    MouseArea {
        id: area
        anchors.fill: parent
        enabled: !card.isGroup                 // a group's rows take the clicks and drags
        preventStealing: true                  // else a rail long enough to scroll takes the drag; the wheel and touchpad still scroll it
        hoverEnabled: true
        cursorShape: card.dragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: (m) => { card.pressAt = Qt.point(m.x, m.y); card.dragged = false }
        onPositionChanged: (m) => {
            if (!(pressedButtons & Qt.LeftButton)) return
            if (!card.dragging && Math.hypot(m.x - card.pressAt.x, m.y - card.pressAt.y) > 8) { card.dragging = true; card.dragged = true }
            if (card.dragging) {
                ghost.x = m.x - ghost.width / 2; ghost.y = m.y - ghost.height / 2
                card.rail.dragOver(card.mapToItem(null, m.x, m.y), card.appId)
            }
        }
        function endDrag(): void {
            card.dragging = false
            ghost.x = 0; ghost.y = 0
            card.rail.dragEnd()
        }
        onReleased: (m) => {
            if (!card.dragging) return
            card.dropAt(m.x, m.y)
            endDrag()
        }
        onCanceled: if (card.dragging) endDrag()
        onClicked: (m) => {
            if (card.dragged) { card.dragged = false; return }
            if (m.button === Qt.RightButton) menu.open = !menu.open
            else card.rail.clickWindow(card.address)
        }
    }

    // What follows the pointer while dragging: a small copy of the card's icon plate.
    Rectangle {
        id: ghost
        width: card.width * 0.6
        height: card.height * 0.6
        z: 10
        visible: card.dragging
        radius: card.rail.cardRadius
        color: Qt.rgba(Theme.bg.r, Theme.bg.g, Theme.bg.b, 0.85)
        border.width: 2
        border.color: Theme.accent
        Drag.active: card.dragging
        Drag.keys: ["bbkos-group"]
        Drag.hotSpot.x: width / 2
        Drag.hotSpot.y: height / 2
        IconImage {
            anchors.centerIn: parent
            implicitSize: Math.min(28, parent.height * 0.6)
            source: card.iconSource
        }
    }

    // A group's rows, each on its own. Click: that window to the front. Right-click: the group's menu. Drag (past 8 px a
    // small copy of its icon follows the pointer): released on another card, the window joins that group; outside the rail
    // (on the screen), it joins the group in front; anywhere else on the rail, it gets a group of its own. The view stays.
    property string rowHover: ""
    property string rowDrag: ""                // the dragged row's window
    property string rowDragApp: ""

    function rowDropAt(address: string, x: real, y: real): void {
        const target = rowGhost.Drag.target
        if (target && target.groupWorkspace !== undefined) {
            if (target.groupWorkspace !== card.workspace) card.rail.groupMoveWindow(address, target.groupWorkspace)
            return
        }
        const p = card.mapToItem(null, x, y)
        const inside = card.rail.holds(p)
        if (!inside) card.rail.dropOutside(address, card.workspace, false, p)
        else card.rail.groupTakeOut(address, true)
    }

    Repeater {
        model: card.isGroup ? card.windows : []
        MouseArea {
            required property var modelData
            required property int index
            property point pressAt: Qt.point(0, 0)
            property bool dragged: false
            y: index * card.rowHeight
            width: card.width
            height: card.rowHeight
            preventStealing: true
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: card.rowDrag !== "" ? Qt.ClosedHandCursor : Qt.PointingHandCursor
            onContainsMouseChanged: {
                if (containsMouse) card.rowHover = modelData.address
                else if (card.rowHover === modelData.address) card.rowHover = ""
            }
            onPressed: (m) => { pressAt = Qt.point(m.x, m.y); dragged = false }
            onPositionChanged: (m) => {
                if (!(pressedButtons & Qt.LeftButton)) return
                if (card.rowDrag === "" && Math.hypot(m.x - pressAt.x, m.y - pressAt.y) > 8) {
                    card.rowDrag = modelData.address; card.rowDragApp = modelData.appId; dragged = true
                }
                if (card.rowDrag !== "") {
                    const p = mapToItem(card, m.x, m.y)
                    rowGhost.x = p.x - rowGhost.width / 2; rowGhost.y = p.y - rowGhost.height / 2
                    card.rail.dragOver(card.mapToItem(null, p.x, p.y), card.rowDragApp)
                }
            }
            function endDrag(): void {
                card.rowDrag = ""
                card.rail.dragEnd()
            }
            onCanceled: if (card.rowDrag === modelData.address) endDrag()
            Component.onDestruction: if (card && card.rail && card.rowDrag === modelData.address) endDrag()     // the group's windows changed
            onReleased: (m) => {
                if (card.rowDrag === "") return
                const p = mapToItem(card, m.x, m.y)
                card.rowDropAt(modelData.address, p.x, p.y)
                endDrag()
            }
            onClicked: (m) => {
                if (dragged) { dragged = false; return }
                if (m.button === Qt.RightButton) menu.open = !menu.open
                else card.rail.clickWindow(modelData.address)
            }
        }
    }

    Rectangle {
        id: rowGhost
        width: Math.min(card.width * 0.6, 48)
        height: width
        z: 10
        visible: card.rowDrag !== ""
        radius: card.rail.cardRadius
        color: Qt.rgba(Theme.bg.r, Theme.bg.g, Theme.bg.b, 0.85)
        border.width: 2
        border.color: Theme.accent
        Drag.active: card.rowDrag !== ""
        Drag.keys: ["bbkos-group"]
        Drag.hotSpot.x: width / 2
        Drag.hotSpot.y: height / 2
        IconImage {
            anchors.centerIn: parent
            implicitSize: Math.min(28, parent.height * 0.6)
            source: card.iconFor(card.rowDragApp)
        }
    }

    // Another card dropped here: this group is the merge target (dropAt reads groupWorkspace).
    DropArea {
        id: groupDrop
        readonly property string groupWorkspace: card.workspace
        anchors.fill: parent
        keys: ["bbkos-group"]
        z: 5
    }

    GroupMenu { id: menu; owner: card }

    SpringDrop {
        id: spring
        anchors.fill: parent
        rail: card.rail
        address: card.address
    }
}
