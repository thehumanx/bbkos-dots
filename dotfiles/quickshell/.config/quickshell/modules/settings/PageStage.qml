import QtQuick
import QtQuick.Layouts
import qs
import qs.components
import qs.services

// bbkOS > Stage mode: the window cards (modules/stage); the rail itself is bbkOS > Rail and pinned apps (PageRail).
// Keys and ranges mirror settings.py RANGES.
SettingsPage {
    id: page
    note: "Every app opens on its own, full size. The other windows of the workspace wait in a rail of small cards: click one to bring it to the front."


    SettingsSection {
        SettingToggle { label: "Show with a single window"; key: "stage.showWithOneWindow" }
    }


    SettingsSection {
        title: "Cards"
        SettingChoice {
            label: "Active card"
            hint: "How the card of the window in front stands out"
            key: "stage.activeStyle"
            model: [{ value: "outline", label: "Outline" }, { value: "liquid", label: "Liquid" }, { value: "arrow", label: "Arrow" },
                    { value: "pullout", label: "Pull-out" }]
        }
        SettingSlider { label: "Card length"; hint: "Along the rail"; key: "stage.cardHeight"; from: 60; to: 240; step: 10; suffix: " px" }
        SettingSlider { label: "Gap between cards"; key: "stage.cardGap"; from: 0; to: 32; step: 2; suffix: " px" }
        SettingSlider { label: "Corner radius"; key: "stage.cardRadius"; from: 0; to: 24; step: 2; suffix: " px" }
        SettingToggle { label: "Show window title"; key: "stage.showTitle" }
        SettingToggle { label: "Show app icon"; key: "stage.showIcon" }
        SettingChoice { label: "Order"; key: "stage.order"; model: [{ value: "recent", label: "Most recent first" }, { value: "opened", label: "In opening order" }] }
        SettingToggle { label: "Animations"; key: "stage.animations" }
    }
}
