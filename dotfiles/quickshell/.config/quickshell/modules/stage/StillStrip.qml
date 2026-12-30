import QtQuick
import Quickshell.Wayland

// One capture of a window for ActiveMark's strip: it exists only while `source` is set, and `taken` says when the frame is there.
Item {
    id: root
    property var source: null
    property size size: Qt.size(1, 1)          // of the last capture, in physical pixels
    signal taken()
    Loader {
        anchors.fill: parent
        active: root.source !== null
        sourceComponent: Component {
            ScreencopyView {
                anchors.fill: parent
                captureSource: root.source
                live: false
                paintCursor: false
                onHasContentChanged: if (hasContent) { root.size = Qt.size(sourceSize.width, sourceSize.height); root.taken() }
            }
        }
    }
}
