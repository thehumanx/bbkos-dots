.pragma library
// "Install an app" in the menu (docs/modules/menu.md): the list `bbkos-install list` prints, and the search over it. About
// 20,000 rows, so a plain text match and not Rank.fuzzy(). Tests: tests/launcher/test_install.py (under node).

function parse(text) {
    var out = []
    var lines = text.split("\n")
    for (var i = 0; i < lines.length; i++) {
        var f = lines[i].split("\t")
        if (f.length === 5) out.push({ source: f[0], id: f[1], name: f[2], about: f[3], installed: f[4] === "1", low: f[2].toLowerCase() })
    }
    return out
}

// Parts of other programs: still found, but after the programs themselves.
var PART = /^(lib|lib32-|python-|perl-|ruby-|haskell-|php-|r-|ttf-|qt[56]-|kf[56]-|gst-|cross-)|-(docs?|help|headers|i18n.*|lang.*|data|common|devel|git)$|-(i18n|help)-/

function score(row, q) {
    var n = row.low
    var s = n === q ? 100 : n.indexOf(q) === 0 ? 60 : (" " + n.replace(/[-_.]/g, " ")).indexOf(" " + q) >= 0 ? 45 : n.indexOf(q) > 0 ? 25
          : (" " + row.about.toLowerCase()).indexOf(" " + q) >= 0 ? 10 : 0
    if (s === 0) return 0
    if (s < 100 && PART.test(n)) s -= 9
    return s - Math.min(8, n.length / 8)
}

// The best `limit` rows. Every word of the query must be found; equal matches put the Arch repositories before Flathub.
function search(rows, query, limit) {
    var words = query.trim().toLowerCase().split(/\s+/)
    var whole = words.join(" ")
    if (whole === "") return []
    var hits = []
    for (var i = 0; i < rows.length; i++) {
        var s = score(rows[i], whole)
        if (s === 0 && words.length > 1) {
            s = 100
            for (var w = 0; w < words.length && s > 0; w++) s = Math.min(s, score(rows[i], words[w]))
            s = Math.max(0, s)
        }
        if (s > 0) hits.push({ row: rows[i], s: s, i: i })
    }
    hits.sort(function (a, b) { return (b.s - a.s) || (a.i - b.i) })
    return hits.slice(0, limit).map(function (h) { return h.row })
}
