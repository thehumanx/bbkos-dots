import QtQuick

// Spring-loading on the rail (docs/modules/stage.md, "Drop onto a card"): a file dragged from another app (Thunar) and held
// over a window card or a running pinned app's tile for `delay` ms brings that window to the front, as the rail's click does,
// and the drag goes on so the file is dropped into the window itself. Reference: spring-loading in macOS Stage Manager and the
// Dock. A drop on the rail is refused, so nothing is copied or moved there. Fill the card or tile with it.
DropArea {
    id: spring

    required property var rail                 // the rail window (Stage.qml): springTo, springAllowed, springInside
    property string address: ""                // the window to bring forward; "" (a pinned app with no window) springs nothing
    property int delay: 500
    property bool counted: false               // this one is counted in rail.springInside

    function count(on) {
        if (on === counted) return
        counted = on
        rail.springInside += on ? 1 : -1
    }

    // Copy only: whatever the source offered, a drop that slips through can never be a move.
    // A rail card dragged onto another card (stage groups) is not a file: leave it to the card's group drop area.
    onEntered: (drag) => {
        if (drag.keys.indexOf("bbkos-group") >= 0) { drag.accepted = false; return }
        drag.accept(Qt.CopyAction); count(true)
    }
    onExited: count(false)
    onDropped: (drop) => { drop.accepted = false; count(false) }
    // A card under the pointer is removed when its window comes forward: take it out of the count.
    Component.onDestruction: count(false)

    Timer {
        interval: spring.delay
        // springBlocked: the window that went to the rail on the last spring of this drag, so the card that takes its place
        // under the pointer does not bring it straight back. Cleared once the drag leaves every card (Stage.qml).
        running: spring.containsDrag && spring.rail.springAllowed(spring.address)
        onTriggered: spring.rail.springTo(spring.address)
    }
}
