pragma Singleton
import QtQuick
import QtCore
import Qt.labs.folderlistmodel
import Quickshell
import qs
import "../modules/stage/Stack.js" as Stack

// The recent-files stack (docs/modules/dock.md): the newest files of Downloads, the screenshot folder (capture.directory) and
// the recording folder (capture.recordDirectory), merged newest first (Stack.merge). One FolderListModel per folder, made only
// while stage.recentFiles is on; each watches its folder (QFileSystemWatcher), so nothing polls.
// A folder that does not exist: FolderListModel silently lists the process's current directory instead (its `folder` then reads
// back as that directory; probed 2026-12-05, it leaked the repo's README.md into the stack). Such a model's rows are never
// used, and missing folders are looked at again by recheck() (hovering the tile), so a folder made later (~/Videos at the first
// recording) is picked up without polling.
// Qt limit (probed 2026-12-05): FolderListModel lists nothing for a folder whose name has a '#', escaped or not; spaces and
// non-ASCII work. File names with '#' are fine.
Singleton {
    id: root

    readonly property int limit: 10
    readonly property int perFolder: 30          // rows read from each folder (sorted newest first): enough after partials are dropped
    readonly property bool on: (ThemeStore.settings.stage ?? {}).recentFiles === true
    readonly property string home: Quickshell.env("HOME") ?? ""

    function expand(p) {
        let s = String(p ?? "")
        s = s === "~" ? home : s.startsWith("~/") ? home + s.slice(1) : s
        while (s.length > 1 && s.endsWith("/")) s = s.slice(0, -1)        // "~/Shots/" and "~/Shots" are one folder
        return s
    }
    readonly property string downloads: {
        const u = String(StandardPaths.writableLocation(StandardPaths.DownloadLocation))
        return u.startsWith("file://") ? decodeURIComponent(u.slice(7)) : u
    }
    readonly property var folders: {
        const out = []
        for (const f of [downloads, expand(SettingsStore.shown("capture.directory")), expand(SettingsStore.shown("capture.recordDirectory"))])
            if (f !== "" && f.startsWith("/") && !out.includes(f)) out.push(f)
        return out
    }

    property var items: []
    property int version: 0                      // bumped each time `items` is replaced (test hook)
    // A drag from the tile or the fan is running: changes wait until it ends. Replacing `items` rebuilds the fan's cards, and the
    // card running a Drag.Automatic drag must not be destroyed under it (stuck fan, or a crash; final review 2026-12-05).
    property bool dragging: false
    onDraggingChanged: if (!dragging) debounce.restart()
    property var missing: []                     // folders whose model lists some other directory (they do not exist)
    property int generation: 0                   // bumped by recheck(): the missing folders' models are made again
    property int serial: 0                       // counts models made; each model keeps its number in `born` (test hook)

    // Hovering the tile: if a folder was missing, make its model again so a folder created since is watched. Only the missing
    // ones: remaking Downloads (hundreds of files) on every hover would rescan it and could empty the fan for a moment.
    function recheck(): void { if (on && missing.length > 0) generation++ }
    function born(): var {
        const out = {}
        for (let k = 0; k < watchers.instances.length; k++) out[watchers.instances[k].modelData.path] = watchers.instances[k].born
        return out
    }

    // Click on a file: its default app, started through uwsm as the dock starts apps (a shell restart does not kill it).
    function open(path: string): void {
        if (path !== "") Quickshell.execDetached(["uwsm", "app", "--", "xdg-open", path])
    }

    function rebuild(): void {
        if (dragging) return                     // picked up when the drag ends (onDraggingChanged)
        if (!on) { publish([]); return }
        const lists = []
        const gone = []
        for (let k = 0; k < watchers.instances.length; k++) {
            const m = watchers.instances[k]
            // Missing: it lists some other directory. Compared decoded, since the model may give the URL back escaped differently.
            if (decodeURIComponent(String(m.folder)) !== decodeURIComponent(m.wanted)) { gone.push(m.modelData.path); continue }
            const rows = []
            for (let i = 0; i < Math.min(m.count, perFolder); i++) {
                const when = m.get(i, "fileModified")
                rows.push({ path: m.get(i, "filePath"), name: m.get(i, "fileName"), mtime: when ? when.getTime() : 0 })
            }
            lists.push(rows)
        }
        if (gone.join("\n") !== missing.join("\n")) missing = gone
        publish(Stack.merge(lists, limit))
    }
    // Only a list that differs (path, time, order) replaces `items`: a folder change that shows nothing new (a .part growing)
    // leaves the cards alone.
    function publish(list): void {
        const key = list.map(f => f.path + "\u0000" + f.mtime).join("\u0001")
        if (key === shownKey && list.length === items.length) return
        shownKey = key
        items = list
        version++
    }
    property string shownKey: ""

    Timer { id: debounce; interval: 150; onTriggered: root.rebuild() }
    onOnChanged: debounce.restart()

    Variants {
        id: watchers
        // Only a missing folder's entry carries the generation, so recheck() remakes just that model.
        model: root.on ? root.folders.map(f => ({ path: f, generation: root.missing.includes(f) ? root.generation : 0 })) : []
        onInstancesChanged: debounce.restart()

        FolderListModel {
            id: m
            required property var modelData
            readonly property string wanted: Stack.fileUri(modelData.path)
            property int born: 0
            Component.onCompleted: born = ++root.serial
            folder: wanted
            showDirs: false
            showDotAndDotDot: false
            showHidden: false
            sortField: FolderListModel.Time
            onCountChanged: debounce.restart()
            onStatusChanged: debounce.restart()
            onRowsInserted: debounce.restart()
            onRowsRemoved: debounce.restart()
            onDataChanged: debounce.restart()
            onModelReset: debounce.restart()
        }
    }
}
