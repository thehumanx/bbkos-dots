.pragma library

// Text for the Display popup, with units as in the settings window: "1920 × 1200 · 60 Hz · 1.07×".
// Tested under node by tests/calendar/test_display_text.py.

// A scale factor with at most two decimals and no trailing zeros: 1.0666667 -> "1.07×", 1 -> "1×"; "" when not known.
function scaleLabel(s) {
    if (s === null || s === undefined || !isFinite(Number(s))) return ""
    return Number(Number(s).toFixed(2)) + "×"
}

// Hyprland's mode text ("1920x1200@60.00") and the scale as one line; an unparsed mode is kept as it is.
function modeLine(mode, scale) {
    const m = /^(\d+)x(\d+)@([\d.]+)$/.exec(mode || "")
    const head = m ? m[1] + " × " + m[2] + " · " + Math.round(Number(m[3])) + " Hz" : (mode || "")
    const sc = scaleLabel(scale)
    return head !== "" && sc !== "" ? head + " · " + sc : head + sc
}

// The choices for one monitor out of its modes ("1920x1080@200"), as { value: mode, label } for Chips.
function parts(mode) {
    const m = /^(\d+)x(\d+)@([\d.]+)$/.exec(mode || "")
    return m ? { w: Number(m[1]), h: Number(m[2]), hz: Number(m[3]) } : null
}

// Refresh rates at the resolution in use, slowest first.
function rates(modes, mode) {
    const now = parts(mode)
    if (!now) return []
    return (modes || []).map(m => ({ value: m, p: parts(m) })).filter(o => o.p && o.p.w === now.w && o.p.h === now.h)
        .sort((a, b) => a.p.hz - b.p.hz).map(o => ({ value: o.value, label: Math.round(o.p.hz) + " Hz" }))
}

// The `limit` largest resolutions and the one in use; each keeps the refresh rate in use when it has it, else its fastest.
function resolutions(modes, mode, limit) {
    const now = parts(mode), best = {}
    for (const m of modes || []) {
        const p = parts(m)
        if (!p) continue
        const key = p.w + " × " + p.h, had = best[key], same = now !== null && p.hz === now.hz
        if (!had || same || (!had.same && p.hz > had.p.hz)) best[key] = { value: m, p: p, same: same, label: key }
    }
    const all = Object.values(best).sort((a, b) => b.p.w * b.p.h - a.p.w * a.p.h)
    return all.filter((o, i) => i < limit || (now && o.p.w === now.w && o.p.h === now.h)).map(o => ({ value: o.value, label: o.label }))
}
