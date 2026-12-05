import QtQuick
import qs
import qs.components
import qs.services

// The recent-files card at the end of the rail (docs/modules/dock.md): a small card that says "Recent files", one switch long,
// just before the stage switch. Hovering it fans out the newest downloads, screenshots and recordings (StackFan.qml); files are
// dragged or opened from the fan. It first showed the newest file's picture, which the owner found odd to see all the time
// (2026-12-05). Cell, hover plate and border as DockTile.
Item {
    id: tile

    required property var rail
    readonly property bool hovered: area.containsMouse
    readonly property bool dragging: false      // the fan reads it; drags start only from the fan's cards
    readonly property string label: "Recent files"
    readonly property bool preview: false       // test hook: the card shows no picture
    property alias fan: fanPopup

    StackFan { id: fanPopup; target: tile; edge: tile.rail.position }

    readonly property bool ownPill: !Theme.gridMode && Theme.barPills === "individual"
    readonly property real radius: Math.min(Theme.gridMode ? tile.rail.cardRadius : Theme.pillRadius, Math.min(tile.width, tile.height) / 2)
    readonly property bool lit: hovered || fanPopup.open

    onHoveredChanged: if (hovered) RecentFiles.recheck()

    Rectangle {                             // the cell
        anchors.fill: parent
        radius: tile.radius
        color: tile.ownPill ? Theme.pillBg : "transparent"

        Rectangle {                         // hover plate, kept while the fan is open
            anchors.fill: parent
            radius: parent.radius
            color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.30)
            opacity: tile.lit ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.durFast; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut } }
        }
    }

    Txt {
        anchors.centerIn: parent
        width: parent.width - 8
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        maximumLineCount: 2
        elide: Text.ElideRight
        lineHeight: 0.9
        text: tile.label
        color: tile.lit ? Theme.accent : Theme.dim
        font.pixelSize: Theme.fontSize - 1
    }

    Rectangle {                             // border above the plate (DockTile's reason); accent on hover
        anchors.fill: parent
        radius: tile.radius
        color: "transparent"
        border.width: tile.hovered || Theme.gridMode ? Theme.hair : 0
        border.color: tile.hovered ? Theme.accent : Theme.cardEdge
    }

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
    }
}
