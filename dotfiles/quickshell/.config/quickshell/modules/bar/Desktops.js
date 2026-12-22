.pragma library

// The bar's workspace numbers with stage groups (docs/modules/stage.md): each group is its own Hyprland workspace, desktop
// N's first group is the numbered workspace "N" and the others are named "N-2", "N-3" ... The bar shows one number per
// desktop that has any group. Same rule as desktop_of in dotfiles/hypr/.config/hypr/bbkos-groups.lua.

function desktopOf(name) {
    var m = /^(\d+)(?:-(\d+))?$/.exec(String(name))
    if (!m) return null
    var n = Number(m[1])
    if (n < 1 || (m[2] !== undefined && Number(m[2]) < 2)) return null
    return n
}

// workspaces: [{name, focused, active}] -> [{n, focused, active}], sorted by n; a desktop is focused or active when any
// of its groups is.
function desktops(workspaces) {
    var by = {}
    for (var i = 0; i < workspaces.length; i++) {
        var w = workspaces[i]
        var n = desktopOf(w.name)
        if (n === null) continue
        var d = by[n] || (by[n] = { n: n, focused: false, active: false })
        d.focused = d.focused || !!w.focused
        d.active = d.active || !!w.active
    }
    return Object.keys(by).map(function (k) { return by[k] }).sort(function (a, b) { return a.n - b.n })
}
