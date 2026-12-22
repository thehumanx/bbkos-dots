import QtQuick
import Quickshell
import qs
import qs.components

// A group card's right-click menu (stage groups, docs/modules/stage.md): "Take out: <app>" for each window of the group and
// "Ungroup all". A PopupWindow beside the card, so it needs no layer of its own and exists only while open; it closes after
// a choice, or when the pointer has left it and the card for a moment (as the recent-files fan does).
Scope {
    id: root

    required property var owner                // the StageCard: rail, workspace, hovered
    property bool open: false
    readonly property var rows: open ? owner.rail.menuRows(owner.workspace) : []
    property bool menuHovered: false

    onOpenChanged: if (open) closer.stop()
    readonly property bool want: owner.hovered || menuHovered
    onWantChanged: if (want) closer.stop(); else if (open) closer.restart()
    Timer { id: closer; interval: 700; onTriggered: root.open = false }

    LazyLoader {
        active: root.open && root.rows.length > 0

        PopupWindow {
            id: win
            visible: true
            color: "transparent"
            implicitWidth: 220
            implicitHeight: list.height + 12
            anchor.window: root.owner.QsWindow.window
            anchor.rect: {
                const p = root.owner.mapToItem(null, 0, 0)
                const edge = root.owner.rail.position
                if (edge === "left") return Qt.rect(p.x + root.owner.width + 6, p.y, 1, 1)
                if (edge === "right") return Qt.rect(p.x - implicitWidth - 6, p.y, 1, 1)
                if (edge === "top") return Qt.rect(p.x, p.y + root.owner.height + 6, 1, 1)
                return Qt.rect(p.x, p.y - implicitHeight - 6, 1, 1)
            }

            Rectangle {
                anchors.fill: parent
                radius: Theme.radius
                color: Theme.bg
                border.width: Theme.hair
                border.color: Theme.gridMode ? Theme.cardEdge : Qt.rgba(Theme.fg.r, Theme.fg.g, Theme.fg.b, 0.22)

                HoverHandler { onHoveredChanged: root.menuHovered = hovered }

                Column {
                    id: list
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 6 }

                    Repeater {
                        model: root.rows

                        Rectangle {
                            required property var modelData
                            width: list.width
                            height: 30
                            radius: Theme.radius / 2
                            color: rowArea.containsMouse ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25) : "transparent"

                            Txt {
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 8; rightMargin: 8 }
                                text: modelData.label
                                elide: Text.ElideRight
                            }

                            MouseArea {
                                id: rowArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (modelData.address) root.owner.rail.groupTakeOut(modelData.address, false)
                                    else if (modelData.ungroup) root.owner.rail.groupUngroup(modelData.ungroup)
                                    root.open = false
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
