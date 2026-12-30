pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.UPower
import qs.components
import "../components/Duration.js" as Duration
import "../components/BatteryTone.js" as BatteryTone

// Battery and power-profile state. All values are bindings fed by UPower / power-profiles-daemon over D-Bus.
Singleton {
    id: root
    readonly property var device: UPower.displayDevice
    readonly property bool present: device.isLaptopBattery
    readonly property int percent: Math.round(device.percentage * 100)   // UPower reports a 0-1 fraction
    // Named "discharging", not "onBattery": QML reads a property called on<Capital> as a signal handler and the binding never ran.
    readonly property bool discharging: device.state === UPowerDeviceState.Discharging || device.state === UPowerDeviceState.PendingDischarge
    readonly property bool charging: device.state === UPowerDeviceState.Charging
    readonly property int profile: PowerProfiles.profile                 // 0 power-saver, 1 balanced, 2 performance
    readonly property bool hasPerformance: PowerProfiles.hasPerformanceProfile
    function setProfile(p: int) { PowerProfiles.profile = p }

    // The real battery (the display device is a composite with no path of its own).
    readonly property var battery: UPower.devices.values.find(d => d.isLaptopBattery) ?? null
    readonly property real watts: Math.abs(device.changeRate)
    readonly property real healthPercent: battery && battery.healthSupported ? battery.healthPercentage : -1
    readonly property int secondsLeft: charging ? device.timeToFull : device.timeToEmpty   // 0 = UPower has no estimate yet

    // "charging", "full", "low" or "": the bar's battery colour. tonePreview shows another one for a moment (test hook, BatteryAlerts).
    property string tonePreview: ""
    readonly property string tone: tonePreview !== "" ? tonePreview : BatteryTone.of(percent, pluggedIn)
    readonly property color toneColor: BatteryTone.COLORS[tone] ?? "transparent"
    Timer { running: root.tonePreview !== ""; interval: 3000; onTriggered: root.tonePreview = "" }

    // What the last sleep cost, written by bbkos-sleep-stats after each wake: "3.2% in 9 h 5 min", "" = nothing measured yet.
    FileView {
        id: sleepFile
        path: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") ?? "") + "/.local/state") + "/bbkos/sleep.json"
        printErrors: false                        // no file until the first sleep
    }
    function reloadSleep() { sleepFile.reload() }
    readonly property string lastSleep: {
        try {
            const s = JSON.parse(sleepFile.text()).last
            return (s.charged ? "On the charger, " : s.percent.toFixed(1) + "% in ") + Duration.approx(s.seconds)
        } catch (e) { return "" }
    }

    // Is any charger or USB-C source connected? Windows and macOS show the plug the moment power arrives; UPower only
    // says "charging" 2-3 s later (the embedded controller flips the battery state late, measured 2026-10-19: cable
    // event, adapter online 0.3 s later, UPower 1 s after that, battery "Charging" 2 s after that). So the bar and the
    // popup follow this instead: a long-running `udevadm monitor` (idle until the kernel reports a power-supply
    // change) re-reads the supplies' `online` files straight from sysfs.
    property bool pluggedIn: false
    Process {
        id: probe
        command: ["sh", "-c", "for d in /sys/class/power_supply/*; do [ \"$(cat $d/type)\" = Battery ] && continue; [ \"$(cat $d/online 2>/dev/null)\" = 1 ] && exit 0; done; exit 1"]
        onExited: code => root.pluggedIn = code === 0
    }
    Listener {
        onStarted: debounce.restart()
        command: ["udevadm", "monitor", "--kernel", "--subsystem-match=power_supply"]
        stdout: SplitParser { onRead: line => { if (line.includes("power_supply")) debounce.restart() } }
    }
    Timer { id: debounce; interval: 100; onTriggered: if (!probe.running) probe.running = true }
    Component.onCompleted: probe.running = true
}
