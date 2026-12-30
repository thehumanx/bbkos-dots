.pragma library

// Pure helpers for the Alt+Tab strip (Switcher.qml; docs/modules/keybindings.md, "Tab binds"). The generated Hyprland Lua
// (bbkos_theme/keybinds.py, _CYCLE_LUA) sends the events; run under node by tests/stage/test_switcher_js.py.

var GAP = 12          // between cards, and around them
var CARD = 260        // a card's full width
var CARD_MIN = 160    // narrower than this, the cards wrap onto another row
var CAPTION = 28
var ROOM = 0.9        // the share of the screen the strip may take

// The data of a `custom` event as {type: "open", index, items: [{workspace, address}]}, {type: "select", index} or
// {type: "close"}; null for anything else. Indexes are 1-based in the event and 0-based here.
function parse(data) {
    var p = String(data).split(">")
    if (p[0] !== "bbkos-switcher") return null
    if (p[1] === "close") return { type: "close" }
    if (!/^[1-9]\d*$/.test(p[2] || "")) return null
    var index = Number(p[2]) - 1
    if (p[1] === "select") return { type: "select", index: index }
    if (p[1] !== "open") return null
    var items = []
    var parts = (p[3] || "").split(",")
    for (var i = 0; i < parts.length; i++) {
        var m = /^([^|]*)\|(0x[0-9a-f]{1,16})$/.exec(parts[i])
        if (!m) return null
        items.push({ workspace: m[1], address: m[2] })
    }
    return index < items.length ? { type: "open", index: index, items: items } : null
}

// Card size and grid for `count` cards on a screen: full size in one row, then narrower, then more rows, then narrower
// again until the rows fit the height too.
function layout(count, screenWidth, screenHeight) {
    count = Math.max(1, count)
    var width = screenWidth * ROOM - GAP
    var height = screenHeight * ROOM - GAP
    var ratio = screenHeight / screenWidth
    var best = null
    for (var rows = 1; rows <= count; rows++) {
        var columns = Math.ceil(count / rows)
        var byHeight = (Math.floor(height / rows) - GAP - CAPTION - 1) / ratio
        var w = Math.floor(Math.min(CARD, width / columns - GAP, byHeight))
        if (!best || w > best.cardWidth) best = { columns: columns, rows: rows, cardWidth: w, cardHeight: Math.round(w * ratio) + CAPTION }
        if (w >= CARD_MIN) break
    }
    return best
}

// Below a card: a lone window's title, "2 kitty windows" for a group of one app, else the app names.
function caption(windows) {
    if (windows.length === 0) return ""
    if (windows.length === 1) return windows[0].title || windows[0].appId
    var ids = windows.map(function (w) { return w.appId })
    if (ids.every(function (id) { return id === ids[0] })) return ids.length + " " + ids[0] + " windows"
    return ids.join(" + ")
}
