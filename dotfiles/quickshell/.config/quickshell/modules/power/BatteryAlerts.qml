import QtQuick
import Quickshell
import Quickshell.Io
import qs.services
import "../../components/Duration.js" as Duration

// Battery warnings. The bar only changes colour, so without this nothing would say "plug in" away from the desk.
// UPower hibernates at 5 % (/etc/UPower/UPower.conf.d/10-bbkos.conf); these come first: 15 % normal, 8 % critical.
// Each level pops up once per discharge and re-arms when the charge rises above 18 % or the charger is plugged in.
// The warning follows the battery (owner, 2026-12-10: "dynamically system aware"): while its popup is up it is replaced in
// place (notify-send -r) with the new percentage and time left, the 8 % one replaces the 15 % one instead of stacking, and
// plugging in (or charging back past 18 %) closes it and marks the battery warnings in the history read (Notifs.resolve).
Scope {
    id: root
    property int stage: 0          // 0 none, 1 low sent, 2 critical sent
    readonly property string app: "Battery"

    function live() { return Notifs.server.trackedNotifications.values.find(n => n.appName === root.app) ?? null }

    // Post the warning for this stage, or replace the one still on screen.
    function post(critical: bool, percent: int) {
        const body = critical ? "Plug in now. The laptop hibernates at 5%. Save your work."
                              : (Power.discharging && Power.secondsLeft > 0 ? "About " + Duration.approx(Power.secondsLeft) + " left. " : "") + "Plug in soon."
        const n = live()
        Quickshell.execDetached(["notify-send", "-u", critical ? "critical" : "normal", "-a", app]
                                .concat(n ? ["-r", String(n.id)] : []).concat(["Battery " + percent + "%", body]))
    }

    function evaluate(percent: int, onBattery: bool) {
        if (!onBattery || percent > 18) {
            if (stage > 0 || live()) Notifs.resolve(app)
            stage = 0
            return
        }
        if (percent <= 8 && stage < 2) {
            stage = 2
            post(true, percent)
        } else if (percent <= 15 && stage < 1) {
            stage = 1
            post(false, percent)
        } else if (stage > 0 && live()) {
            post(stage === 2, percent)          // still up: show the new percentage, no new popup
        }
    }

    // The cable (Power.pluggedIn) arrives 2-3 s before UPower's battery state (docs/modules/panels.md): either one ends the warning.
    function check() { if (Power.present) evaluate(Power.percent, Power.discharging && !Power.pluggedIn) }

    // Singletons start lazily and the battery popup may never be opened: touching ScreenTime here starts its counting at login.
    // Same for PowerTuning (runs the power helper at login, then on profile / charger / settings changes).
    Component.onCompleted: { ScreenTime.interval; PowerTuning.status }

    // Services start lazily: wait a moment for UPower before the first reading.
    Timer { interval: 3000; running: true; onTriggered: root.check() }
    Connections {
        target: Power
        function onPercentChanged() { root.check() }
        function onDischargingChanged() { root.check() }
        function onPluggedInChanged() { root.check() }
    }

    IpcHandler {                   // test hook: qs ipc call power status | apply (docs/modules/power-tuning.md)
        target: "power"
        function status(): string { return JSON.stringify({ status: PowerTuning.status, helper: PowerTuning.helperPath, seen: PowerTuning._powerJson, last: PowerTuning.last }) }
        function apply(): void { PowerTuning.apply("ipc") }
    }

    IpcHandler {                   // test hook: qs ipc call battery simulate 8
        target: "battery"
        function simulate(percent: int): void { root.evaluate(percent, true) }
        function simulateCharger(): void { root.evaluate(Power.percent, false) }     // as plugging in: the warning goes
        function preview(tone: string): void { Power.tonePreview = tone }              // charging | full | low: the bar's colour, for 3 s
        function status(): string {
            return JSON.stringify({ tone: Power.tone, percent: Power.percent, discharging: Power.discharging, watts: Power.watts, health: Power.healthPercent,
                                    secondsLeft: Power.secondsLeft, charging: Power.charging, pluggedIn: Power.pluggedIn, profile: Power.profile,
                                    screenBoot: ScreenTime.bootSeconds, screenUnplug: ScreenTime.unplugSeconds,
                                    uptime: ScreenTime.uptimeSeconds, sinceCharger: ScreenTime.chargerSeconds, lastSleep: Power.lastSleep })
        }
    }
}
