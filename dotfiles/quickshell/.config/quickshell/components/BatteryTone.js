.pragma library

// The bar's battery colour (docs/modules/bar.md, "Battery colours"). Fixed colours, not the theme's: blue, green and red must
// mean the same with every wallpaper.
const COLORS = { charging: "#3b82f6", full: "#22c55e", low: "#ef4444" }

// "full" from 99 % (the popup's "Fully charged"; many batteries stop there), "low" from 20 % down without the charger, "" = no colour.
function of(percent, pluggedIn) {
    if (percent >= 99) return "full"
    if (pluggedIn) return "charging"
    return percent <= 20 ? "low" : ""
}
