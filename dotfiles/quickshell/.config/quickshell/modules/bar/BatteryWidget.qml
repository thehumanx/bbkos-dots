import QtQuick
import qs
import qs.components
import qs.services
import "../../components/BarIcons.js" as BarIcons

// Hidden (by its BarItem in Bar.qml) on machines without a battery. Blue on the charger, green when full,
// red from 20% down, whatever the theme (components/BatteryTone.js).
// Left click opens the battery popup on this bar's screen. The icon set is bar.iconBattery.
Txt {
    property string screenName
    horizontalAlignment: Text.AlignHCenter
    readonly property int pct: Power.percent
    readonly property var icons: BarIcons.style("battery", SettingsStore.shown("bar.iconBattery"))
    readonly property string charging: Power.pluggedIn && icons.bolt !== "" ? icons.bolt + " " : ""     // a gap before the level icon
    readonly property string icon: charging
        + (pct >= 90 ? icons.levels[0] : pct >= 65 ? icons.levels[1] : pct >= 40 ? icons.levels[2] : pct >= 15 ? icons.levels[3] : icons.levels[4])
    text: Theme.barIconsOnly ? icon : Theme.barVertical ? icon + "\n" + pct : BarIcons.label(icon, pct + "%", Theme.barIconGap)
    // The colour itself is the plate behind it (BarItem.tint in Bar.qml); the text only leans to it, so it stays readable.
    color: Power.tone !== "" ? Qt.tint(fgColor, Qt.rgba(Power.toneColor.r, Power.toneColor.g, Power.toneColor.b, 0.12)) : tone(Theme.accent2)

    BarHit { id: hit; cursorShape: Qt.PointingHandCursor
        onClicked: PanelState.toggle("battery", screenName, hit.center())
    }
}
