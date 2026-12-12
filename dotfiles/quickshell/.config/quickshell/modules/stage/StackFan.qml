import QtQuick
import Quickshell
import qs
import qs.components
import qs.services
import "Stack.js" as Stack

// The fan of recent files over the windows, hung from the rail's StackTile (docs/modules/dock.md), like a Downloads stack in
// the macOS Dock: a straight column of cards growing away from the tile (up, down on a top rail; Stack.fan). Each card drags
// its file into any app (a copy) or opens it on a click. It stays open while the tile, the fan or a
// drag from either holds it and closes 400 ms after the last lets go: the pointer crosses a gap between tile and fan, and an
// immediate close dropped the fan under it on the way in (the 2026-12-05 spike). A PopupWindow, so it needs no layer of its
// own and exists only while open.
Scope {
    id: root

    required property var target               // the StackTile (hovered, dragging, QsWindow)
    required property string edge               // the rail's edge
    property bool forced: false                 // test hook (qs ipc call stage stackfan true)
    readonly property var items: RecentFiles.items
    readonly property bool open: held && items.length > 0
    readonly property int shownCount: open ? items.length : 0
    readonly property bool animations: ((ThemeStore.settings.stage ?? {}).animations ?? true) === true

    property bool fanHovered: false
    property bool fanDragging: false
    readonly property bool want: target.hovered || target.dragging || fanHovered || fanDragging || forced
    property bool held: false
    onWantChanged: if (want) { closer.stop(); held = true } else closer.restart()
    Timer { id: closer; interval: 400; onTriggered: { root.held = false; root.fanHovered = false } }

    readonly property int cardW: 220
    readonly property int cardH: 64
    readonly property int gap: 6
    readonly property var layout: Stack.fan(items.length, edge, cardW, cardH, gap)

    // Material Design Nerd Font glyphs, as StackTile.
    function glyph(kind) { return String.fromCodePoint(kind === "image" ? 0xF02E9 : kind === "video" ? 0xF0567 : 0xF0214) }
    function folderOf(path) { const p = String(path).split("/"); return p.length > 1 ? p[p.length - 2] : "" }

    LazyLoader {
        active: root.open

        PopupWindow {
            id: win
            readonly property int pad: Theme.shadowPad          // room for the cards' shadows
            visible: true
            color: "transparent"
            // Input only on the cards: the transparent shadow room around them lets clicks through to the window below.
            mask: Region { item: fanArea }
            implicitWidth: root.layout.width + 2 * pad
            implicitHeight: root.layout.height + 2 * pad
            anchor.window: root.target.QsWindow.window
            // The window keeps `pad` of shadow room around the cards; the rect is pulled in by pad - near on the side facing the
            // fan, so the cards sit `near` from the tile, not pad (owner: "a bit far from the trigger card"). On a side rail it is
            // also stretched by pad past the tile's bottom, so the newest card's bottom lines up with the tile's.
            readonly property int near: 8
            anchor.rect: {
                const p = root.target.mapToItem(null, 0, 0)
                const w = root.target.width, h = root.target.height, s = pad - near
                if (root.edge === "left") return Qt.rect(p.x, p.y, w - s, h + pad)
                if (root.edge === "right") return Qt.rect(p.x + s, p.y, w - s, h + pad)
                if (root.edge === "top") return Qt.rect(p.x, p.y, w, h - s)
                return Qt.rect(p.x, p.y + s, w, h - s)
            }
            // Away from the rail: right of a left rail and left of a right one, growing up from the tile's bottom; above a bottom
            // rail, below a top one.
            anchor.edges: root.edge === "left" ? Edges.Right | Edges.Bottom : root.edge === "right" ? Edges.Left | Edges.Bottom
                        : root.edge === "top" ? Edges.Bottom : Edges.Top
            anchor.gravity: root.edge === "left" ? Edges.Right | Edges.Top : root.edge === "right" ? Edges.Left | Edges.Top
                          : root.edge === "top" ? Edges.Bottom : Edges.Top

            Item {
                id: fanArea
                x: win.pad; y: win.pad
                width: root.layout.width
                height: root.layout.height
                HoverHandler { onHoveredChanged: root.fanHovered = hovered }

                NumberAnimation on opacity { from: 0; to: 1; duration: root.animations ? Theme.durFast : 0; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut }

                Repeater {
                    model: root.items

                    Item {
                        id: card
                        required property var modelData
                        required property int index
                        readonly property var spot: root.layout.items[index] ?? ({ x: 0, y: 0 })
                        readonly property bool hovered: area.containsMouse
                        x: spot.x; y: spot.y
                        width: root.cardW; height: root.cardH

                        Rectangle {
                            anchors.fill: parent
                            radius: Theme.radius
                            color: Theme.popupBg
                            border.width: Theme.hair
                            border.color: card.hovered ? Theme.accent : Theme.cardEdge
                            CardShadow {}

                            Rectangle {                 // hover plate
                                anchors.fill: parent
                                radius: parent.radius
                                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.15)
                                visible: card.hovered
                            }

                            Rectangle {                 // the picture or the glyph
                                id: pic
                                x: 6; y: 6
                                width: root.cardH - 12; height: root.cardH - 12
                                radius: Theme.controlRadius
                                color: Theme.inset
                                clip: true
                                Image {
                                    id: thumb
                                    anchors.fill: parent
                                    visible: card.modelData.kind === "image" && status === Image.Ready
                                    source: card.modelData.kind === "image" ? Stack.fileUri(card.modelData.path) : ""
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    sourceSize: Qt.size(pic.width, pic.height)      // a small preview, as StackTile
                                }
                                Txt {
                                    anchors.centerIn: parent
                                    visible: !thumb.visible
                                    text: root.glyph(card.modelData.kind)
                                    color: Theme.accent
                                    font.pixelSize: Theme.fontSize + 6
                                }
                            }
                            Column {
                                anchors { left: pic.right; leftMargin: 10; right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
                                spacing: 2
                                Txt {
                                    width: parent.width
                                    elide: Text.ElideMiddle
                                    text: card.modelData.name
                                    color: Theme.fg
                                }
                                Txt {
                                    width: parent.width
                                    elide: Text.ElideRight
                                    text: root.folderOf(card.modelData.path)
                                    color: Theme.dim
                                    font.pixelSize: Theme.fontSize - 1
                                }
                            }
                        }

                        // Drag a copy into any app; the MouseArea moves an invisible proxy so the card stays put. The picture under
                        // the pointer while dragging is a snapshot of the card, taken on press (grabToImage is asynchronous and
                        // the drag starts only after the pointer moves past the drag threshold), held where it was grabbed.
                        Item { id: proxy }
                        property var snapshot: null              // keeps the grab alive: its url is valid only while it lives
                        Drag.imageSource: snapshot ? snapshot.url : ""
                        Drag.active: area.drag.active
                        Drag.dragType: Drag.Automatic
                        Drag.supportedActions: Qt.CopyAction
                        Drag.proposedAction: Qt.CopyAction
                        Drag.mimeData: { "text/uri-list": Stack.fileUri(card.modelData.path) + "\r\n" }
                        Drag.onDragStarted: { root.fanDragging = true; RecentFiles.dragging = true }
                        Drag.onDragFinished: { root.fanDragging = false; RecentFiles.dragging = false }     // its action is 0 even when the drop worked
                        MouseArea {
                            id: area
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            drag.target: proxy
                            onPressed: mouse => {
                                card.Drag.hotSpot = Qt.point(mouse.x, mouse.y)
                                card.grabToImage(r => card.snapshot = r)
                            }
                            onClicked: RecentFiles.open(card.modelData.path)
                        }
                    }
                }
            }
        }
    }
}
