.pragma library

// The recent-files stack at the end of the rail (StackTile.qml, StackFan.qml, services/RecentFiles.qml; docs/modules/dock.md):
// which files show and in what order, the URI a drag carries, and where the fanned cards sit. Pure, node-tested (tests/stage).

const PARTIAL = [".part", ".crdownload", ".tmp", ".download"]
const IMAGE = ["png", "jpg", "jpeg", "webp", "gif", "bmp"]
const VIDEO = ["mp4", "mkv", "webm", "mov"]

// A hidden file or a download still being written: never shown, so a half-written file is never dragged.
function isPartial(name) {
    const n = String(name).toLowerCase()
    return n.startsWith(".") || PARTIAL.some(s => n.endsWith(s))
}

function kindOf(name) {
    const n = String(name).toLowerCase()
    const dot = n.lastIndexOf(".")
    const ext = dot > 0 ? n.slice(dot + 1) : ""
    return IMAGE.includes(ext) ? "image" : VIDEO.includes(ext) ? "video" : "file"
}

// lists: one array per folder of {path, name, mtime (ms)}. Newest first (ties by name), each path once, at most `limit`.
function merge(lists, limit) {
    const seen = {}
    const all = []
    for (const list of lists) {
        // Firefox and Zen make an empty x.zip when a download starts and write into x.zip.part, renaming it over x.zip at the
        // end (Chromium uses .crdownload): while the partial is in the same folder, the placeholder is not shown either.
        const names = {}
        for (const f of list) names[f.name] = true
        for (const f of list) {
            if (isPartial(f.name) || seen[f.path] || names[f.name + ".part"] || names[f.name + ".crdownload"]) continue
            seen[f.path] = true
            all.push({ path: f.path, name: f.name, mtime: f.mtime, kind: kindOf(f.name) })
        }
    }
    all.sort((a, b) => b.mtime - a.mtime || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))
    return all.slice(0, limit)
}

// A file:// URI with every path segment escaped: names with spaces, #, % or non-ASCII must survive a drop.
function fileUri(path) {
    return "file://" + String(path).split("/").map(encodeURIComponent).join("/")
}

// The fan: n cards of cardW x cardH in a straight column growing away from the tile (up, except down on a top rail), item 0
// nearest it. Straight on the owner's word (2026-12-05: "lets not make it curved"; a macOS-style bend and tilt came first).
function fan(n, edge, cardW, cardH, gap) {
    const height = n > 0 ? n * cardH + (n - 1) * gap : 0
    const down = edge === "top"
    const items = []
    for (let i = 0; i < n; i++) {
        const along = i * (cardH + gap)
        items.push({ x: 0, y: down ? along : height - cardH - along })
    }
    return { width: cardW, height: height, items: items }
}
