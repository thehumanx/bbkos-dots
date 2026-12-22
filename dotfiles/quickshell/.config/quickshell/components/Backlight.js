.pragma library
// The laptop panel's percent scale, the same arithmetic as to_percent / to_raw / step in brightness.py (the shell runs
// brightnessctl itself, so a slider move costs about 10 ms instead of a 90 ms Python start). tests/theme/test_backlight_js.py
// checks every value against the Python.
const FLOOR = 2       // lowest raw value written (0 is off)
const EXPONENT = 4

// Python's round(): halves go to the even neighbour.
function pyRound(x) {
    const r = Math.round(x)
    return (Math.abs(x % 1) === 0.5 && r % 2 !== 0) ? r - 1 : r
}

function toPercent(raw, mx) {
    const lo = Math.pow(FLOOR / mx, 1 / EXPONENT)
    return Math.max(1, Math.min(100, pyRound(1 + 99 * (Math.pow(raw / mx, 1 / EXPONENT) - lo) / (1 - lo))))
}

function toRaw(percent, mx) {
    const lo = Math.pow(FLOOR / mx, 1 / EXPONENT)
    const raw = pyRound(mx * Math.pow(lo + (Math.max(1, Math.min(100, percent)) - 1) / 99 * (1 - lo), EXPONENT))
    return Math.max(FLOOR, Math.min(mx, raw))
}

// A key press: `delta` percent points, but always at least one raw step (at the dark end one raw step is several percent).
function stepRaw(raw, mx, delta) {
    let target = toRaw(toPercent(raw, mx) + delta, mx)
    if (delta > 0) target = Math.max(target, Math.min(raw + 1, mx))
    else if (delta < 0) target = Math.min(target, Math.max(raw - 1, FLOOR))
    return target
}
