import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import qs

// While a rail card is dragged over another monitor (docs/modules/stage.md, "Rail"): an accent outline round that screen with
// the app's icon in the middle, since the card's own ghost cannot leave the rail's window. Takes no input.
Variants {
    id: root

    required property string dropScreen       // the screen the card would land on, "" for none
    required property string iconSource

    model: Quickshell.screens

    PanelWindow {
        required property var modelData
        screen: modelData
        visible: root.dropScreen !== "" && root.dropScreen === modelData.name
        anchors { top: true; bottom: true; left: true; right: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "bbkos-drop"
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        color: "transparent"
        mask: Region {}                       // empty input region: the drag stays with the rail

        Rectangle {
            anchors { fill: parent; margins: 6 }
            radius: Theme.radius
            color: "transparent"
            border.width: 3
            border.color: Theme.accent
        }
        Rectangle {
            anchors.centerIn: parent
            width: 96
            height: 96
            radius: Theme.radius
            color: Qt.rgba(Theme.bg.r, Theme.bg.g, Theme.bg.b, 0.85)
            border.width: 2
            border.color: Theme.accent
            IconImage {
                anchors.centerIn: parent
                implicitSize: 64
                source: root.iconSource
            }
        }
    }
}
