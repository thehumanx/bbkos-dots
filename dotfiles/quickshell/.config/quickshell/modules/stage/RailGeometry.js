.pragma library

// Where the stage rail sits (docs/modules/dock.md). The rail's window spans its whole edge and reserves a fixed thickness;
// the body inside it is full length or hugs its contents, placed at start, centre or end (as Bar.qml places a hugging bar,
// and as end-4's dock does). All lengths are logical pixels; `px` is the step every result is a multiple of (one physical
// pixel in grid mode, so the hairlines stay on whole pixels; 1 otherwise).

function vertical(edge) { return edge === "left" || edge === "right" }

function snap(v, px) { return Math.round(v / px) * px }

// The body's rectangle inside the window. o: {edge, hug, align, float, thickness, windowLength, contentLength, px, reach}.
// reach: how far the window goes past the rail, over the windows beside it (the active card's mark). It lies on the inner
// side, so on a right or bottom rail the body starts after it.
function body(o) {
    const px = o.px > 0 ? o.px : 1
    const room = Math.max(0, o.windowLength - 2 * o.float)
    const len = o.hug ? Math.min(Math.ceil(o.contentLength / px - 0.001) * px, room) : room
    const start = !o.hug || o.align === "start" ? o.float
                : o.align === "end" ? o.windowLength - o.float - len
                : (o.windowLength - len) / 2
    const across = o.edge === "left" || o.edge === "top" ? o.float : (o.reach || 0)
    const a = snap(start, px), l = snap(len, px), c = snap(across, px), t = snap(o.thickness, px)
    return vertical(o.edge) ? { x: c, y: a, width: t, height: l } : { x: a, y: c, width: l, height: t }
}

// The window's top-left on its screen, for the blur strip. o: {edge, screenWidth, screenHeight, windowThickness, barPosition, barInset}.
function windowOrigin(o) {
    const inset = side => o.barPosition === side ? o.barInset : 0
    if (vertical(o.edge))
        return { x: o.edge === "left" ? inset("left") : o.screenWidth - o.windowThickness - inset("right"), y: inset("top") }
    return { x: inset("left"), y: o.edge === "top" ? inset("top") : o.screenHeight - o.windowThickness - inset("bottom") }
}

// The name of the screen that holds a global point, "" for none. screens: [{name, x, y, width, height}], logical pixels.
function screenAt(screens, x, y) {
    for (const s of screens)
        if (s.x <= x && x < s.x + s.width && s.y <= y && y < s.y + s.height) return s.name
    return ""
}

// The window's margins. o: {edge, reserve, barPosition, barInset, gridPad}. A reserving rail is placed by the compositor inside
// the area the bar leaves free and only keeps gridPad from the bar; one that does not reserve keeps the bar's inset itself.
// Only the side where the bar is, and only when the rail touches that side (its own edge, or the two edges it runs between).
function windowMargins(o) {
    const out = { top: 0, bottom: 0, left: 0, right: 0 }
    const s = o.barPosition
    const touches = s === o.edge || vertical(s) !== vertical(o.edge)
    if (s in out && touches) out[s] = o.reserve ? o.gridPad : o.barInset
    return out
}

// Where the windows beside the rail begin, across it, in the rail window's coordinates: the space the rail reserves, the
// margin around the windows and their border. Not read from the windows: Quickshell's copy of their positions goes stale.
// Rounded to a physical pixel as Hyprland does. o: {edge, thickness, reach, margin, border, scale}.
function joinEdge(o) {
    const start = o.edge === "left" || o.edge === "top" ? o.thickness + o.margin + o.border : o.reach - o.margin - o.border
    return Math.round(start * o.scale) / o.scale
}

// How far the rail's window goes past the rail: at least `least`, and to a width that is whole in physical pixels where one is
// within 15 px, or the compositor resamples the window and its edges blur (108 px at 16/15 did). o: {thickness, least, scale}.
function reachFor(o) {
    for (let r = o.least; r <= o.least + 15; r++) {
        const p = (o.thickness + r) * o.scale
        if (Math.abs(p - Math.round(p)) < 0.01) return r
    }
    return o.least
}

// The window the active card joins: of those along the rail's edge, the one that lies beside most of [from, to] (along the
// rail, logical pixels on the screen); the nearest when none does. windows: [{address, rect}] with rect as fractions of the
// frame (Windows.js), and `covers` on a maximised one, which hides the others. null without windows.
function joinWindow(o) {
    const over = o.windows.find(w => w.covers)
    if (over) return over
    const side = vertical(o.edge)
    const lead = w => o.edge === "left" ? w.rect.x : o.edge === "right" ? 1 - w.rect.x - w.rect.width
                    : o.edge === "top" ? w.rect.y : 1 - w.rect.y - w.rect.height
    let first = Infinity
    for (const w of o.windows) first = Math.min(first, lead(w))
    let best = null, most = -Infinity
    for (const w of o.windows) {
        if (lead(w) > first + 0.01) continue
        const a = side ? w.rect.y * o.frame.height : w.rect.x * o.frame.width
        const b = a + (side ? w.rect.height * o.frame.height : w.rect.width * o.frame.width)
        const overlap = Math.min(b, o.to) - Math.max(a, o.from)      // negative: how far away
        if (overlap >= most) { best = w; most = overlap }
    }
    return best
}
