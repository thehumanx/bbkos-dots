import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland
import qs
import qs.components
import "Desktops.js" as Desktops

// One number per desktop (stage groups, docs/modules/stage.md: a desktop's groups are the workspaces "N", "N-2" ...);
// the focused one is highlighted. A click goes to the desktop's last group in front (bbkos_group_go in
// bbkos-groups.lua), or to workspace N if that file is not loaded.
GridLayout {
    columns: Theme.barVertical ? 1 : 1000
    rowSpacing: 2
    columnSpacing: 2

    Repeater {
        model: Desktops.desktops(Hyprland.workspaces.values.map(w => ({ name: w.name, focused: w.focused, active: w.active })))

        delegate: Txt {
            required property var modelData
            text: modelData.n
            padding: 5
            horizontalAlignment: Text.AlignHCenter
            font.bold: modelData.focused
            color: modelData.focused ? Theme.accent : (modelData.active ? tone(Theme.accent3) : dimColor)

            BarHit {
                crossOnly: true
                // modelData.n is an integer from Desktops.js, so it is safe inside the Lua text.
                // The fallback skips the workspace already in front: binds.workspace_back_and_forth would leave it.
                onClicked: Quickshell.execDetached(["hyprctl", "eval", "if bbkos_group_go then bbkos_group_go(" + modelData.n
                    + ") else local a = hl.get_active_workspace(); if not (a and a.name == \"" + modelData.n
                    + "\") then hl.dispatch(hl.dsp.focus({ workspace = " + modelData.n + " })) end end"])
            }
        }
    }
}
