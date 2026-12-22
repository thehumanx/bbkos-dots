.pragma library
.import "../bar/Desktops.js" as Desktops

// The rail's cards with stage groups (docs/modules/stage.md): every group is its own workspace, so the cards are the
// groups of the front group's desktop, the front one included (marked `front`). Pure, run under node by tests/stage/test_groups_js.py.

function groupIndex(name) {
    var m = /^\d+-(\d+)$/.exec(String(name))
    return m ? Number(m[1]) : 1
}

// A group's rows in open order (Hyprland's stableId, Windows.js `opened`), never by focus: with focus following the mouse a
// hover would otherwise reorder them (owner, 2026-12-22). Positions were tried first; Quickshell's copy of them goes stale.
function byOpened(a, b) {
    var d = (a.opened || 0) - (b.opened || 0)
    if (d !== 0) return d
    return a.address < b.address ? -1 : a.address > b.address ? 1 : 0
}

// workspaces: [{name, windows}] with windows as Windows.js windowsOf() gives them; front: the name of the workspace on
// screen; order: "recent" or "opened"; kept: the desktop's card order from bbkos-groups.lua (parseOrder), used by
// "opened" (groups it does not list go last, by group number). Returns one entry per group of the same desktop that has
// a tiled window: {workspace, front, windows (tiled, in the order given), address, appId, title (of its most recently
// focused window), focus (that window's focus history id), caption ("kitty + kitty"; a single window's title)}.
function groupsOf(workspaces, front, order, kept) {
    var n = Desktops.desktopOf(front)
    if (n === null) return []
    var out = []
    for (var i = 0; i < workspaces.length; i++) {
        var ws = workspaces[i]
        if (Desktops.desktopOf(ws.name) !== n) continue
        var tiled = (ws.windows || []).filter(function (w) { return !w.floating }).slice().sort(byOpened)
        if (tiled.length === 0) continue
        var best = tiled[0]
        for (var j = 1; j < tiled.length; j++) if (tiled[j].focus < best.focus) best = tiled[j]
        out.push({
            workspace: ws.name, front: ws.name === front, windows: tiled, address: best.address, appId: best.appId, title: best.title,
            focus: best.focus,
            caption: tiled.length === 1 ? (best.title || best.appId) : tiled.map(function (w) { return w.appId }).join(" + ")
        })
    }
    var rank = function (g) {
        var i = (kept || []).indexOf(g.workspace)
        return i >= 0 ? i : 1000 + groupIndex(g.workspace)
    }
    out.sort(order === "opened"
        ? function (a, b) { return rank(a) - rank(b) }
        : function (a, b) { return a.focus - b.focus })
    return out
}

// The card order lines of bbkos-groups.lua's state file ("order 1 1 1-3 1-2") as {"1": ["1", "1-3", "1-2"]}.
function parseOrder(text) {
    var out = {}
    String(text || "").split("\n").forEach(function (line) {
        var p = line.trim().split(/\s+/)
        if (p[0] === "order" && p.length > 2) out[p[1]] = p.slice(2)
    })
    return out
}
