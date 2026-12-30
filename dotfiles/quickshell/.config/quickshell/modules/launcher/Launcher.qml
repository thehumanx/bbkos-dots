import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs
import qs.services
import "Rank.js" as Rank
import "Commands.js" as Commands
import "Install.js" as Install

// The bbkOS menu (docs/modules/menu.md): one search for apps, web apps, bbkOS commands, settings pages, a calculator
// and a web search, ranked like Raycast's root search (Rank.js) and learning from what is opened. The same key and
// IPC target as the old app launcher (`qs ipc call launcher toggle`). The window (and its search state) exists only
// while open.
Scope {
    id: root
    property bool open: false
    // Pin mode (the dock's "+" tile): the menu lists apps only, and picking one pins it instead of starting it.
    property bool pinMode: false
    Connections {
        target: Dock
        function onPickRequested() { root.pinMode = true; root.open = true }
    }

    // Desktop entries load lazily on first use; load them now so the first open is complete.
    Component.onCompleted: void DesktopEntries.applications

    // ---- Usage (frecency and learned search terms), $XDG_STATE_HOME/quickshell/launcher-usage.json, bounded by Rank.record.
    property var usage: ({})
    FileView {
        id: usageFile
        path: Quickshell.statePath("launcher-usage.json")
        atomicWrites: true
        printErrors: false
        blockLoading: true
    }
    function loadUsage() {
        try { const v = JSON.parse(usageFile.text() || "{}"); usage = (v && typeof v === "object" && !Array.isArray(v)) ? v : {} }
        catch (e) { usage = {} }
    }
    function remember(id: string, query: string) {
        if (cfg.learn === false) return                 // launcher.learn off: nothing is recorded
        usage = Rank.record(usage, id, query, Date.now())
        usageFile.setText(JSON.stringify(usage))
    }
    function forgetUsage() { usage = ({}); usageFile.setText("{}") }

    // ---- Settings (Launcher page): launcher.* in settings.json.
    readonly property var cfg: ThemeStore.settings.launcher ?? ({})
    readonly property var engines: ({
        duckduckgo: { name: "DuckDuckGo", url: "https://duckduckgo.com/?q=" },
        google: { name: "Google", url: "https://www.google.com/search?q=" },
        brave: { name: "Brave Search", url: "https://search.brave.com/search?q=" },
        startpage: { name: "Startpage", url: "https://www.startpage.com/do/search?q=" },
        ecosia: { name: "Ecosia", url: "https://www.ecosia.org/search?q=" }
    })
    readonly property var engine: engines[cfg.webSearch ?? "duckduckgo"] ?? null     // null: "off" (no web search result)

    // ---- Web apps (bbkos-webapp list), read each time the menu opens; each gets a "Remove web app" command.
    property var webapps: []
    Process {
        id: webappList
        command: ["bbkos-webapp", "list"]
        stdout: StdioCollector {
            onStreamFinished: {
                const out = []
                for (const line of text.split("\n")) {
                    try { const o = JSON.parse(line); if (o && o.slug) out.push(o) } catch (e) {}
                }
                root.webapps = out.slice(0, 200)
            }
        }
    }
    onOpenChanged: { if (open) { loadUsage(); webappList.running = true } else { pinMode = false; installMode = false; catalog = [] } }

    // ---- Install mode ("Install an app"): the same window searches what can be installed (bbkos-install list: the package lists
    // on the disk, no network). Read when the mode opens and dropped when the menu closes: about 19,000 rows.
    property bool installMode: false
    property var catalog: []
    Process {
        id: catalogList
        command: ["bbkos-install", "list"]
        stdout: StdioCollector { onStreamFinished: if (root.installMode) root.catalog = Install.parse(text) }
    }
    function openInstall(query: string) {
        installMode = true
        if (!catalogList.running) catalogList.running = true
        if (menu.item) { menu.item.showGrid(false); menu.item.setQuery(query) }
    }
    function installable(query: string): var {
        const q = query.trim()
        if (q === "") return []
        const out = Install.search(catalog, q, 30).map(r => ({
            id: "install:" + r.source + ":" + r.id, title: r.name, subtitle: r.about, glyph: r.installed ? "\uf00c" : "\uf019",
            tag: r.installed ? "Installed" : r.source === "pacman" ? "Arch" : "Flathub", installed: r.installed,
            run: { exec: ["bbkos-install", r.source, r.id] } }))
        if (/^[A-Za-z0-9@_+][A-Za-z0-9@._+ -]{0,60}$/.test(q))
            out.push({ id: "install:aur", title: "Search the AUR for “" + q + "”", subtitle: "Packages made by users; opens a terminal", glyph: "\uf002",
                       tag: "AUR", run: { exec: ["bbkos-install", "aur", q] } })
        return out
    }

    // Apps must NOT run inside quickshell.service's cgroup: a Quickshell restart or crash would kill every app
    // started from here. `uwsm app` starts each one in its own systemd scope under app.slice.
    function launchEntry(entry) {
        if (entry.runInTerminal)
            Quickshell.execDetached(["uwsm", "app", "-T", "--"].concat(entry.command))   // the default terminal
        else
            Quickshell.execDetached(["uwsm", "app", "--", entry.id + ".desktop"])
    }

    // ---- Switch to an open app (launcher.focusOpen, after oma-cast): Enter on an app that has a window goes to its most
    // recently used window, on whatever workspace; Shift+Enter always starts another. Windows belong to an app the way the
    // dock matches them (Dock.idFor: Quickshell's heuristic lookup, which reads StartupWMClass, so web apps match too).
    // The address is "" when the app has no window.
    function windowFor(entryId: string): string {
        let best = null
        for (const t of Hyprland.toplevels.values) {
            const ipc = t.lastIpcObject                              // its address has the 0x that t.address lacks
            if (!ipc || ipc.mapped === false) continue
            if (Dock.idFor(t.wayland ? String(t.wayland.appId ?? "") : String(ipc["class"] ?? "")) !== entryId) continue
            const h = ipc.focusHistoryID !== undefined ? ipc.focusHistoryID : 1e9
            if (best === null || h < best.h) best = { h: h, address: String(ipc.address ?? "") }
        }
        return best && /^0x[0-9a-f]{1,16}$/.test(best.address) ? best.address : ""
    }
    // Hyprland will not focus a window while the menu's layer holds the keyboard, so the focus waits for the menu to close.
    // The pointer stays where it is (no_warps for this one focus, as the stage rail and the media widget do).
    property string pendingFocus: ""
    Timer {
        id: focusTimer
        interval: 60
        onTriggered: {
            if (root.pendingFocus === "") return
            Quickshell.execDetached(["hyprctl", "eval",
                "local nw = hl.get_config('cursor.no_warps'); hl.config({cursor={no_warps=true}}); "
                + "hl.dispatch(hl.dsp.focus({window='address:" + root.pendingFocus + "'})); hl.config({cursor={no_warps=nw}})"])
            root.pendingFocus = ""
        }
    }
    // Enter on an app: its open window, else a new instance. Returns what it did, for the test hook.
    function openApp(entry, newWindow: bool): string {
        const a = !newWindow && cfg.focusOpen !== false && !entry.runInTerminal ? windowFor(entry.id) : ""
        if (a === "") { launchEntry(entry); return "launched" }
        pendingFocus = a
        focusTimer.restart()
        return "focused " + a
    }

    function allItems(): var {
        const out = []
        for (const e of DesktopEntries.applications.values) {
            if (e.noDisplay) continue
            const web = e.id.startsWith("bbkos-webapp-")
            out.push({ id: "app:" + e.id, title: e.name, subtitle: web ? "Web app" : (e.genericName || ""),
                       keywords: e.keywords.concat([e.genericName].filter(x => x)),          // not the comment: long descriptions match anything
                       kind: web ? "webapp" : "app",
                       tag: web ? "Web app" : "App", icon: e.icon.startsWith("/") ? "file://" + e.icon            // an absolute icon file (web apps)
                                                     : Quickshell.iconPath(e.icon, "application-x-executable"), entry: e })
        }
        for (const w of webapps)
            out.push({ id: "webapp-remove:" + w.slug, title: "Remove web app: " + w.name, subtitle: w.url, glyph: "",
                       keywords: ["delete", "uninstall", "pwa"], kind: "command", tag: "Web app", confirm: true,
                       run: { webappRemove: w.slug } })
        return cfg.commands === false ? out : out.concat(Commands.items())
    }

    // All apps (the grid): every app and web app, alphabetical; a query keeps only the ones that match it.
    function appsFor(query: string): var {
        const q = query.trim()
        const apps = allItems().filter(i => i.entry)
        if (q === "") return apps.sort((a, b) => a.title.localeCompare(b.title))
        return Rank.rank(apps, q, {}, Date.now())
    }

    function search(query: string): var {
        const q = query.trim()
        const ranked = Rank.rank(allItems(), q, cfg.learn === false ? ({}) : usage, Date.now())
        const out = []
        const value = q === "" || cfg.calculator === false ? null : Rank.calculate(q)
        if (value !== null)
            out.push({ id: "calc", title: "= " + value, subtitle: "Enter copies the result", glyph: "",
                       tag: "Calculator", run: { copy: String(value) } })
        for (const r of ranked.slice(0, cfg.maxResults ?? 40)) out.push(r)
        if (q !== "" && ranked.length < 6)               // few matches: perhaps it is not installed
            out.push({ id: "install-search", title: "Install “" + q + "”…", subtitle: "Look for it in Arch and Flathub", glyph: "\uf019",
                       tag: "Install", run: { install: q } })
        if (q !== "" && engine)
            out.push({ id: "search", title: "Search the web for “" + q + "”", subtitle: engine.name + ", in the default browser",
                       glyph: "", tag: "Web", run: { web: q } })
        return out
    }

    // ---- Carrying out a result. `armed`: a destructive command waits for a second Enter within 4 s.
    property string armed: ""
    Timer { id: disarm; interval: 4000; onTriggered: root.armed = "" }

    function activate(item, query: string, newWindow: bool): string {
        if (item.confirm && root.armed !== item.id) { root.armed = item.id; disarm.restart(); return "" }
        root.armed = ""
        if (root.pinMode) {                                  // pin mode picks an app and nothing else
            if (item.entry) { Dock.pin(item.entry.id); root.open = false }
            return ""
        }
        if (item.installed) return ""                        // install mode: there is nothing to do
        if (!["calc", "search", "install-search"].includes(item.id) && !item.id.startsWith("install:")) remember(item.id, query)
        if (item.entry) { const did = openApp(item.entry, newWindow === true); root.open = false; return did }
        const r = item.run || {}
        if (r.webapp === "create") { menu.item.openForm(); return "" }
        if (r.allApps) { menu.item.setQuery(""); menu.item.showGrid(true); return "" }
        if (r.install !== undefined) { openInstall(r.install); return "" }
        root.open = false
        if (r.exec) Quickshell.execDetached(r.exec)
        else if (r.panel) PanelState.toggle(r.panel, "")
        else if (r.settings !== undefined) { SettingsStore.openPage(r.settings); SettingsStore.reveal = r.reveal ?? "" }
        else if (r.profile !== undefined) Power.setProfile(r.profile)
        else if (r.awake) Awake.set(!Awake.on)
        else if (r.mode) SettingsStore.set("colors.mode", r.mode)
        else if (r.copy !== undefined) Quickshell.execDetached(["wl-copy", "--", r.copy])
        else if (r.web) Quickshell.execDetached(["uwsm", "app", "--", "xdg-open", (engine ?? engines.duckduckgo).url + encodeURIComponent(r.web)])
        else if (r.webappRemove) {
            Quickshell.execDetached(["bbkos-webapp", "remove", r.webappRemove])
            webapps = webapps.filter(w => w.slug !== r.webappRemove)
        }
        return ""
    }

    // ---- Uninstall (the Delete key on an app or web app): a second Delete within 4 s, then bbkos-uninstall, which
    // removes a web app at once and runs `sudo pacman -Rns` (or flatpak uninstall) in a floating terminal, where pacman
    // lists what goes, unneeded dependencies included, and asks Y/n. Core packages and apps from no package manager
    // are refused with a notification.
    function uninstall(item) {
        if (!item || !item.entry || root.pinMode) return        // pin mode only picks
        const key = "uninstall:" + item.id
        if (root.armed !== key) { root.armed = key; disarm.restart(); return }
        root.armed = ""
        Quickshell.execDetached(["bbkos-uninstall", item.entry.id])
        if (item.kind === "webapp") webapps = webapps.filter(w => "app:bbkos-webapp-" + w.slug !== item.id)
        else root.open = false
    }

    // ---- Create web app: bbkos-webapp install NAME URL (fetches the icon, about 1-5 s).
    Process {
        id: installer
        stdout: StdioCollector { id: installOut }
        stderr: StdioCollector { id: installErr }
        onExited: code => {
            const w = menu.item
            if (!w) return
            w.formBusy = false
            if (code === 0) {
                w.formStatus = "Created. It is in this menu now."
                root.remember("app:bbkos-webapp-" + installOut.text.trim(), "")
                webappList.running = true
                w.closeForm()
                w.setQuery(root.lastCreated)
            } else {
                w.formStatus = installErr.text.trim() || "Could not create the web app"
            }
        }
    }
    property string lastCreated: ""
    function createWebApp(name: string, url: string) {
        lastCreated = name
        menu.item.formBusy = true
        menu.item.formStatus = "Creating (fetching the site's icon)…"
        installer.command = ["bbkos-webapp", "install", name, url]
        installer.running = true
    }

    IpcHandler {
        target: "launcher"
        function toggle(): void { root.open = !root.open }
        function close(): void { root.open = false }
        function pin(): void { Dock.pickRequested() }          // what the dock's "+" tile does: the menu in pin mode
        function forget(): void { root.forgetUsage() }          // the Launcher page's "Forget what the menu learned"
        function launch(id: string): void {            // scripting and tests: qs ipc call launcher launch kitty
            const e = DesktopEntries.byId(id)
            if (e) root.launchEntry(e)
        }
        // Test hooks: the top results for a query, as the menu would show them; and the web app form.
        function query(text: string): string {
            return JSON.stringify(root.search(text).slice(0, 9).map(r => ({ id: r.id, title: r.title, tag: r.tag ?? "" })))
        }
        function type(text: string): void { if (menu.item) menu.item.setQuery(text) }
        function install(query: string): void { root.open = true; root.openInstall(query) }
        function installStatus(): string {
            const t = Date.now(), hits = menu.item ? root.installable(menu.item.query) : []
            return JSON.stringify({ rows: root.catalog.length, ms: Date.now() - t, hits: hits.slice(0, 6).map(h => ({ id: h.id, title: h.title, tag: h.tag })) })
        }
        function form(): void { if (menu.item) menu.item.openForm() }
        function grid(on: bool): void { if (menu.item) menu.item.showGrid(on) }
        function create(name: string, url: string): void { if (menu.item) { menu.item.openForm(); root.createWebApp(name, url) } }
        // Carry out the result with this id for this query, as Enter would (twice for a command that asks to confirm).
        function run(id: string, query: string): string { return runAs(id, query, false) }
        // The same with Shift held (a new window of an app); the answer says "focused 0x..." or "launched" for an app.
        function runNew(id: string, query: string): string { return runAs(id, query, true) }
        function runAs(id: string, query: string, newWindow: bool): string {
            const r = (root.pinMode ? root.appsFor(query) : root.search(query)).find(x => x.id === id)
            if (!r) return "not found"
            const did = root.activate(r, query, newWindow)
            return root.armed === id ? "armed" : (did || "done")
        }
        function del(id: string, query: string): string {     // test hook: the Delete key on that result
            const r = root.search(query).find(x => x.id === id)
            if (!r) return "not found"
            root.uninstall(r)
            return root.armed === "uninstall:" + id ? "armed" : "done"
        }
    }

    LazyLoader {
        id: menu
        active: root.open

        MenuWindow {
            pinMode: root.pinMode
            installMode: root.installMode
            installReady: root.catalog.length > 0
            results: root.pinMode ? root.appsFor(query) : root.installMode ? root.installable(settled) : root.search(query)
            apps: grid ? root.appsFor(query) : []
            armedId: root.armed
            onActivated: (item, newWindow) => root.activate(item, query, newWindow)
            onUninstall: item => root.uninstall(item)
            onEdited: root.armed = ""
            onDismissed: if (root.installMode) { root.installMode = false; root.catalog = []; setQuery("") } else root.open = false
            onCreateWebApp: (name, url) => root.createWebApp(name, url)
        }
    }
}
