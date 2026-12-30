import QtQuick
import QtQuick.Layouts
import qs
import qs.components
import qs.services
import "../../components/DisplayText.js" as DisplayText

// Refresh rate of one monitor at its present resolution, one chip per rate; same rules as MonitorScaleRow (bbkos-display owns
// it, Keep / Revert). A screen with a single rate says so.
SettingRow {
    id: root
    required property var mon                // one entry of Displays.monitors
    readonly property var rates: DisplayText.rates(mon.modes, mon.mode)

    label: mon.name.startsWith("eDP") ? "Built-in screen" : mon.name
    hint: rates.length > 1 ? "Higher is smoother and uses more power" : "This screen has one refresh rate"
    enabled: rates.length > 1 && !Displays.pending

    Chips {
        Layout.fillWidth: true
        enabled: root.enabled
        model: root.rates
        current: root.mon.mode
        onChosen: m => { if (m !== root.mon.mode) Displays.setMode(root.mon.name, m) }
    }
}
