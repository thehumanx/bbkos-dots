import QtQuick
import QtQuick.Shapes
import qs

// What joins the card of the group in front to its window, for the active-card styles that draw between the two
// (stage.activeStyle; docs/modules/stage.md "Active card"): "liquid", the card melts into the window (shaders/melt.frag),
// and "arrow". The other styles are the card's own (StageCard.qml). One mark per rail, over the whole rail window, which
// reaches over the window's border for it. It animates on a switch and is still otherwise.
Item {
    id: mark

    required property var rail                 // the rail window: its geometry, join and looks
    required property Flickable flick               // what scrolls the cards
    required property Item cardGrid            // what lays them out

    readonly property bool side: rail.sideRail
    readonly property bool leading: rail.position === "left" || rail.position === "top"    // the window lies after the card
    readonly property bool liquid: rail.activeStyle === "liquid"
    readonly property bool moves: rail.animations && !Theme.reduceMotion

    // The card marked now. Its place is held when it goes (its group closed, or a pinned app came to the front), so the mark
    // fades where it was.
    property var card: null
    property real held0: 0
    property real held1: 0
    readonly property real flick0: side ? flick.mapToItem(mark, 0, 0).y + 0 * rail.height : flick.mapToItem(mark, 0, 0).x + 0 * rail.width
    readonly property real flick1: flick0 + (side ? flick.height : flick.width)
    readonly property real target0: card === null ? held0
        : flick0 + (side ? cardGrid.y + card.y - flick.contentY : cardGrid.x + card.x - flick.contentX)
    readonly property real target1: card === null ? held1 : target0 + (side ? card.height : card.width)
    // Each end lags behind on its own after a switch: the leading one is quicker, so the mark stretches on its way.
    property real lag0: 0
    property real lag1: 0
    readonly property real start: Math.max(flick0, target0 + lag0)       // cut to the part of the rail that is on screen
    readonly property real end: Math.min(flick1, target1 + lag1)
    readonly property bool shown: card !== null && end - start > 12
    property real grow: 1                      // liquid: 1 around the card, 0 a ripple on the window's edge
    readonly property bool settled: grow > 0.6
    readonly property Item strip: edgeStrip
    readonly property real texel: 1 / Math.max(1, side ? still.height : still.width)

    opacity: shown && (liquid || rail.joins) ? 1 : 0
    visible: opacity > 0
    Behavior on opacity { enabled: mark.moves; NumberAnimation { duration: Theme.durExit } }

    function markCard(next: var): void {
        if (next === card) return
        const from0 = target0 + lag0, from1 = target1 + lag1
        const travels = moves && next !== null && shown
        travel.stop()
        if (next === null) { held0 = target0; held1 = target1 }
        card = next
        lag0 = travels ? from0 - target0 : 0
        lag1 = travels ? from1 - target1 : 0
        if (travels) {
            const forward = lag0 < 0
            lead.property = forward ? "lag1" : "lag0"
            trail.property = forward ? "lag0" : "lag1"
            travel.start()
        } else grow = 1
        still.retake()
    }

    // Quick, since the window itself is there at once (owner, 2026-12-30: half a second felt slow).
    ParallelAnimation {
        id: travel
        NumberAnimation { id: lead; target: mark; to: 0; duration: 120; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut }
        NumberAnimation { id: trail; target: mark; to: 0; duration: 210; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut }
        SequentialAnimation {
            NumberAnimation { target: mark; property: "grow"; to: 0; duration: 50; easing.type: Easing.OutCubic }
            PauseAnimation { duration: 20 }
            NumberAnimation { target: mark; property: "grow"; to: 1; duration: 140; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeOut }
        }
    }

    // Across the rail, in this item: the card's two edges, the window's contents and the space between card and window.
    readonly property real cardFar: rail.cardAcross + (leading ? 0 : rail.crossSize)
    readonly property real cardNear: rail.cardAcross + (leading ? rail.crossSize : 0)
    readonly property real edge: rail.joinEdge
    readonly property real line: rail.joinBorder
    readonly property real room: Math.max(0, Math.abs(edge - cardNear) - line)

    // The window's outermost pixels along the rail, from a still of it, so the join carries on a toolbar or a gradient. One
    // capture per retake, dropped once the strip is drawn; the last strip stays until the next one is there.
    Item {
        id: still
        readonly property var target: mark.liquid && mark.rail.joins ? mark.rail.joinTarget : null
        // The size the capture itself has: a ScreencopyView keeps the proportions, so in any other shape the edge is empty,
        // and the size Hyprland's models give can be an old one (a restart of the shell, 2026-12-30).
        width: Math.max(1, shot.size.width / mark.rail.joinScale)
        height: Math.max(1, shot.size.height / mark.rail.joinScale)
        property bool wanted: false
        property bool arrived: false           // the frame is there, and the strip's next drawing has it
        readonly property point span: mark.rail.joinSpan
        onSpanChanged: retake()                // the window was resized
        function take(): void { arrived = false; wanted = false; wanted = target !== null }
        function retake(): void { if (target) { take(); again.restart() } }
        onTargetChanged: retake()
        Timer { id: again; interval: 400; onTriggered: { mark.rail.refreshWindows(); still.take() } }    // as the cards do: after the switch the window has drawn again
        Connections {                          // a new title is usually new contents; at most one retake every 3 s
            target: still.target
            function onTitleChanged() { if (!titled.running) titled.start() }
        }
        Timer { id: titled; interval: 3000; onTriggered: still.retake() }
        StillStrip {
            id: shot
            anchors.fill: parent
            source: still.wanted && still.target ? still.target.wayland : null
            onTaken: { still.arrived = true; edgeStrip.scheduleUpdate() }
        }
    }
    ShaderEffectSource {
        id: edgeStrip
        sourceItem: still
        hideSource: true
        live: false
        visible: false
        width: 1; height: 1
        sourceRect: mark.side ? Qt.rect(mark.leading ? 0 : still.width - 1, 0, 1, still.height)
                              : Qt.rect(0, mark.leading ? 0 : still.height - 1, still.width, 1)
        textureSize: mark.side ? Qt.size(1, Math.max(1, Math.round(still.height))) : Qt.size(Math.max(1, Math.round(still.width)), 1)
        onScheduledUpdateCompleted: if (still.arrived && !again.running) still.wanted = false
    }

    ShaderEffect {
        anchors.fill: parent
        visible: mark.liquid
        fragmentShader: "shaders/melt.frag.qsb"

        // The bulge's far side goes between the card's outer edge and a ripple that stays in the space beside the cards.
        readonly property real ripple: mark.edge + (mark.leading ? -1 : 1) * (mark.line + Math.max(3, mark.room * 0.6))
        readonly property real far: mark.rail.joins ? ripple + (mark.cardFar + (mark.leading ? -mark.line : mark.line) - ripple) * mark.grow
                                                    : mark.cardFar + (mark.leading ? -mark.line : mark.line)
        readonly property real near: mark.rail.joins ? mark.edge + (mark.leading ? 8 : -8) : mark.cardNear + (mark.leading ? mark.line : -mark.line)
        readonly property real lo: Math.min(far, near)
        readonly property real hi: Math.max(far, near)
        readonly property real winLo: mark.leading ? mark.edge - mark.line : mark.edge - 4000
        readonly property real winHi: mark.leading ? mark.edge + 4000 : mark.edge + mark.line
        readonly property real along0: mark.rail.joinSpan.x - mark.line
        readonly property real along1: mark.rail.joinSpan.y + mark.line

        property vector4d bulge: mark.side ? Qt.vector4d(lo, mark.start - mark.line, hi, mark.end + mark.line)
                                           : Qt.vector4d(mark.start - mark.line, lo, mark.end + mark.line, hi)
        property vector4d windowBox: mark.side ? Qt.vector4d(winLo, along0, winHi, along1) : Qt.vector4d(along0, winLo, along1, winHi)
        property real bulgeRadius: mark.rail.cardRadius + mark.line
        property real windowRadius: mark.rail.joinRadius + mark.line
        property real melt: mark.rail.joins ? Math.max(6, Math.min(mark.rail.cardRadius, mark.room)) : 0
        property real line: mark.line
        property real px: 1 / mark.rail.joinScale
        property real side: mark.side ? 1 : 0
        property real texel: mark.texel
        property vector2d size: Qt.vector2d(width, height)
        property color lineColor: mark.rail.joinColor
        property color baseColor: Theme.bg
        property var strip: edgeStrip
    }

    // The arrow: in the space between card and window, its tip on the window. With little space it starts over the card.
    Shape {
        id: arrow
        visible: rail.activeStyle === "arrow"
        readonly property real depth: Math.max(7, Math.min(10, mark.room))
        readonly property real half: depth * 0.95
        readonly property real tip: mark.edge + (mark.leading ? -mark.line : mark.line)
        readonly property real back: tip + (mark.leading ? -depth : depth)
        readonly property real mid: (mark.start + mark.end) / 2
        function at(across: real, along: real): point { return mark.side ? Qt.point(across, along) : Qt.point(along, across) }
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: Theme.accent
            strokeColor: Theme.accent
            strokeWidth: 1
            joinStyle: ShapePath.RoundJoin
            PathPolyline { path: [arrow.at(arrow.back, arrow.mid - arrow.half), arrow.at(arrow.tip, arrow.mid), arrow.at(arrow.back, arrow.mid + arrow.half), arrow.at(arrow.back, arrow.mid - arrow.half)] }
        }
    }
}
