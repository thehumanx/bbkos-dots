import QtQuick
import qs
import qs.components

// Terminal page: the fish prompt's style (~/.config/fish/bbkos-prompt.fish draws it) and kitty's font size, padding and opacity. Keys and ranges mirror settings.py RANGES.
SettingsPage {
    note: "Open terminals follow at once; the prompt style at the next command."

    SettingsSection {
        title: "Prompt"
        SettingChoice {
            label: "Prompt style"
            hint: "Sets your command apart from its output. Card: a box around it. Divider: a line above it. Pills: coloured folder and branch. Chat: it moves to the right when sent. Tag: all on one line. Classic: the plain starship prompt"
            key: "terminal.promptStyle"
            model: [{ value: "card", label: "Card" }, { value: "divider", label: "Divider" }, { value: "pills", label: "Pills" },
                    { value: "chat", label: "Chat" }, { value: "tag", label: "Tag" }, { value: "classic", label: "Classic" }]
        }
        SettingToggle { label: "Folder and git branch"; hint: "This and the rows below do not change Classic"; key: "terminal.promptPath" }
        SettingToggle { label: "Run time"; hint: "How long the last command took, from 1 second"; key: "terminal.promptDuration" }
        SettingToggle { label: "Clock"; key: "terminal.promptClock" }
        SettingToggle { label: "Space between commands"; hint: "An empty line above each prompt"; key: "terminal.promptSpacing" }
    }

    SettingsSection {
        title: "kitty"
        SettingSlider { label: "Font size"; key: "terminal.fontSize"; from: 8; to: 20; step: 1; suffix: " pt" }
        SettingSlider { label: "Padding"; hint: "Space between the text and the window edge"; key: "terminal.padding"; from: 0; to: 24; step: 1; suffix: " px" }
        SettingSlider { label: "Opacity"; hint: "Below 100% the wallpaper shows through the terminal"; key: "terminal.opacity"; from: 0.6; to: 1.0; step: 0.05; percent: true }
    }
}
