-- Quick preview (docs/modules/desktop-tools.md): shown while the space bar is held. The window that gets the key's release
-- changes with the mouse, so Hyprland watches the key: letting go closes the preview wherever the focus is.
BBKOS_PREVIEW = { held = false, released = 0, dir = nil, code = 65 }          -- 65: xkb keycode of the space bar

-- bbkos-preview calls this when it starts; the answer goes to DIR/key: "held", "tap" (let go already) or "none" (opened
-- from the menu or a terminal: it stays until it is closed).
function bbkos_preview_start(dir)
    local p = BBKOS_PREVIEW
    local answer = p.held and "held" or (os.time() - p.released <= 1 and "tap" or "none")
    p.dir = p.held and dir or nil
    local f = io.open(dir .. "/key", "w")
    if f then f:write(answer); f:close() end
end

if BBKOS_PREVIEW_KEYS then BBKOS_PREVIEW_KEYS:remove() end                    -- a config reload must not stack them
BBKOS_PREVIEW_KEYS = hl.on("input.keyboard.key", function(code, _, state)
    local p = BBKOS_PREVIEW
    if code ~= p.code then return end
    p.held = state ~= 0
    if p.held then return end
    p.released = os.time()
    if p.dir then
        hl.exec_cmd((os.getenv("HOME") or "") .. "/.local/bin/bbkos-preview --close '" .. p.dir .. "'")
        p.dir = nil
    end
end)
