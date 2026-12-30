-- bbkOS stage groups (docs/specs/2026-12-22-stage-groups-design.md, docs/modules/stage.md).
-- Every group is its own workspace: desktop N's first group is the numbered workspace "N", the others are the named
-- workspaces "N-2", "N-3" ... The bar shows desktops; the rail shows a desktop's groups except the one in front.
--
-- Part 1, BBKOS_GROUPS_LIB: pure functions (no `hl`), unit tested in tests/stage/test_groups_lua.py.

local lib = {}

-- Desktop number of a group workspace name: "3" -> 3, "3-2" -> 3; nil for special, other named or invalid names.
function lib.desktop_of(name)
    if type(name) ~= "string" then return nil end
    local n = name:match("^(%d+)$")
    if not n then
        local k
        n, k = name:match("^(%d+)%-(%d+)$")
        if not n or tonumber(k) < 2 then return nil end
    end
    n = tonumber(n)
    if n < 1 then return nil end
    return n
end

-- Position of a group within its desktop: "3" -> 1, "3-4" -> 4; nil when the name is not a group's.
function lib.group_index(name)
    if not lib.desktop_of(name) then return nil end
    local k = name:match("^%d+%-(%d+)$")
    return k and tonumber(k) or 1
end

-- Name for a new group of desktop n: "n" when free, else "n-k" with the smallest free k >= 2. `taken` is a set of names.
function lib.next_group_name(n, taken)
    local first = tostring(n)
    if not taken[first] then return first end
    local k = 2
    while taken[first .. "-" .. k] do k = k + 1 end
    return first .. "-" .. k
end

-- The views of desktop n for Alt+Tab and the rail: one entry per group that holds a tiled window, ordered by the
-- MRU rank of its best-ranked window (groups with no ranked window last, by group index). `windows` are
-- {address, workspace, floating}; `mru` is a list of addresses, most recent first. Entry: {workspace, address}, where
-- address is the group's best-ranked window (or its first tiled one).
function lib.views(n, windows, mru)
    local rank = {}
    for i, a in ipairs(mru) do rank[a] = i end
    local by_ws, order = {}, {}
    for _, w in ipairs(windows) do
        if not w.floating and lib.desktop_of(w.workspace) == n then
            local g = by_ws[w.workspace]
            if not g then
                g = { workspace = w.workspace, address = w.address, rank = rank[w.address] }
                by_ws[w.workspace] = g
                order[#order + 1] = g
            elseif rank[w.address] and (not g.rank or rank[w.address] < g.rank) then
                g.address, g.rank = w.address, rank[w.address]
            end
        end
    end
    table.sort(order, function(a, b)
        if a.rank and b.rank then return a.rank < b.rank end
        if a.rank or b.rank then return a.rank ~= nil end
        return lib.group_index(a.workspace) < lib.group_index(b.workspace)
    end)
    local out = {}
    for i, g in ipairs(order) do out[i] = { workspace = g.workspace, address = g.address } end
    return out
end

-- The group of desktop n to bring forward when `closed` emptied: its most recent other view, or nil.
function lib.recent_other_group(n, closed, windows, mru)
    for _, v in ipairs(lib.views(n, windows, mru)) do
        if v.workspace ~= closed then return v.workspace end
    end
    return nil
end

-- The desktop after (dir 1) or before (dir -1) n among the existing desktops, wrapping around as Hyprland's "e+1" does; nil
-- when n is the only one.
function lib.step_desktop(n, desktops, dir)
    local sorted = {}
    for _, d in ipairs(desktops) do sorted[#sorted + 1] = d end
    table.sort(sorted)
    if #sorted < 2 then return nil end
    for i, d in ipairs(sorted) do
        if d == n then return sorted[(i - 1 + dir) % #sorted + 1] end
    end
    for _, d in ipairs(sorted) do if (dir > 0 and d > n) then return d end end
    return dir > 0 and sorted[1] or sorted[#sorted]
end

-- The desktop a swipe goes to from desktop n (step 1 next, -1 previous), or nil to stay. `here`: the desktops on this
-- monitor; `taken`: those on every monitor. opt.create: past the last one a new desktop, unless n is empty
-- (opt.occupied); opt.wrap: past an end to the other one. As Hyprland's own swipe, but over desktops, not groups.
function lib.swipe_target(n, here, taken, step, opt)
    local best, far
    for _, d in ipairs(here) do
        if (d - n) * step > 0 and (not best or (best - d) * step > 0) then best = d end
        if d ~= n and (not far or (far - d) * step > 0) then far = d end
    end
    if best then return best end
    if step > 0 and opt.create then
        if not opt.occupied then return nil end
        local used, new = {}, n + 1
        for _, d in ipairs(taken) do used[d] = true end
        while used[new] do new = new + 1 end
        return new
    end
    return opt.wrap and far or nil
end

-- The rail's card order (owner, 2026-12-22: open order, new ones last; a window dragged onto a card takes that card's
-- place; one taken out goes right after its group). A list of group names: `name` leaves its old place (names are
-- reused) and goes right after `after`, or last when `after` is nil or not listed. Returns a new list.
function lib.order_place(list, name, after)
    local out = lib.order_drop(list, name)
    for i, v in ipairs(out) do
        if v == after then table.insert(out, i + 1, name); return out end
    end
    out[#out + 1] = name
    return out
end

function lib.order_drop(list, name)
    local out = {}
    for _, v in ipairs(list or {}) do if v ~= name then out[#out + 1] = v end end
    return out
end

BBKOS_GROUPS_LIB = lib

-- Part 2: the Hyprland side. Hooks: a new window opens as its own group; the group in front is remembered per desktop;
-- when the group in front loses its last window, the desktop's most recent other group comes forward. Functions for
-- the shell, the bar and the binds (called with `hyprctl eval`): bbkos_group_go, bbkos_group_merge, bbkos_group_take_out,
-- bbkos_group_move_window, bbkos_group_to_monitor, bbkos_group_ungroup, bbkos_group_step.
--
-- A Lua global does not survive `hyprctl reload` (measured 2026-12-22), so the state that must (the first-load split
-- done, the last group in front per desktop) is kept in a file on the runtime tmpfs.

if not hl or not hl.on then return end

-- BBKOS_GROUPS_STATE_FILE (a Lua global) or BBKOS_GROUPS_STATE (the environment) move it, for the tests.
local STATE = BBKOS_GROUPS_STATE_FILE or os.getenv("BBKOS_GROUPS_STATE")
    or ((os.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/bbkos-groups.state")
local state = { split = false, last = {}, order = {} }

local function load_state()
    local f = io.open(STATE, "r")
    if not f then return end
    for line in f:lines() do
        local key, a, b = line:match("^(%S+)%s*(%S*)%s*(%S*)$")
        if key == "split" then state.split = true
        elseif key == "last" and tonumber(a) and b ~= "" then state.last[tonumber(a)] = b
        elseif key == "order" and tonumber(a) then
            local list = {}
            for name in line:gmatch("%S+") do list[#list + 1] = name end
            table.remove(list, 1); table.remove(list, 1)        -- "order" and the desktop
            state.order[tonumber(a)] = list
        end
    end
    f:close()
end

local function save_state()
    local f = io.open(STATE, "w")
    if not f then return end
    if state.split then f:write("split 1\n") end
    for n, name in pairs(state.last) do f:write("last ", n, " ", name, "\n") end
    for n, list in pairs(state.order) do
        if #list > 0 then f:write("order ", n, " ", table.concat(list, " "), "\n") end
    end
    f:close()
end

-- Selector for a group workspace: "1" for the numbered one, "name:1-2" for the others.
local function sel(name)
    return name:match("^%d+$") and name or ("name:" .. name)
end

local function ws_name(w)
    return w and w.workspace and w.workspace.name or nil
end

-- Every mapped window as {address, workspace, floating}, and the addresses most recently focused first.
local function snapshot(skip)
    local wins, all = {}, hl.get_windows({}) or {}
    table.sort(all, function(a, b) return (a.focus_history_id or 1e9) < (b.focus_history_id or 1e9) end)
    local mru = {}
    for _, w in ipairs(all) do
        if w.address ~= skip and ws_name(w) then
            wins[#wins + 1] = { address = w.address, workspace = ws_name(w), floating = w.floating }
            mru[#mru + 1] = w.address
        end
    end
    return wins, mru
end

local function taken_names()
    local taken = {}
    for _, s in ipairs(hl.get_workspaces() or {}) do taken[s.name] = true end
    return taken
end

local function tiled_on(name, skip)
    local out = {}
    for _, w in ipairs(snapshot(skip)) do
        if w.workspace == name and not w.floating then out[#out + 1] = w end
    end
    return out
end

-- A switch between groups of one desktop (a new window in its own group, the rail, Alt+Tab) cross-fades; a switch between
-- desktops keeps the theme's slide (owner, 2026-12-22). Hyprland has one workspace animation and no event before a
-- switch, so the fade is set just before such a switch and the theme's animation (BBKOS_WS_ANIM, from hypr-theme.lua) is
-- put back once the fade is over. BBKOS_GROUPS_FADES counts the fades, for the tests.
BBKOS_GROUPS_FADES = 0
BBKOS_GROUPS_FADING = false
local fade_gen = 0
local function ws_anim()
    return BBKOS_WS_ANIM or { enabled = true, speed = 2.6, bezier = "default", style = "slide", fade_speed = 1.5 }
end
-- Set the workspace animation for the switch that follows and put the theme's back `ms` later.
local function anim_next(style, speed, bezier, ms)
    local a = ws_anim()
    pcall(hl.animation, { leaf = "workspaces", enabled = a.enabled, speed = speed, bezier = bezier, style = style })
    fade_gen = fade_gen + 1
    local mine = fade_gen
    hl.timer(function()
        if mine ~= fade_gen then return end              -- a later switch is still running
        pcall(hl.animation, { leaf = "workspaces", enabled = a.enabled, speed = a.speed, bezier = a.bezier, style = a.style })
        BBKOS_GROUPS_FADING = false
    end, { timeout = ms, type = "oneshot" })
end

local function fade_next()
    local a = ws_anim()
    BBKOS_GROUPS_FADES = BBKOS_GROUPS_FADES + 1
    BBKOS_GROUPS_FADING = true
    anim_next("fade", a.fade_speed, BBKOS_WS_ANIM and "bbkOut" or "default", math.floor(a.fade_speed * 100) + 300)
end

-- Hyprland slides towards the higher number only between two numbered workspaces; with a named group on either side it
-- always came in from the left (0.57.2, CMonitor::changeWorkspace; owner, 2026-12-22). "slide right" = in from the right.
local function slide_next(step)
    local a = ws_anim()
    BBKOS_GROUPS_FADING = false
    local style = a.style == "slide" and (step > 0 and "slide right" or "slide left") or a.style
    anim_next(style, a.speed, a.bezier, math.floor(a.speed * 100) + 300)
end

-- Fade the next switch when it goes to another group of the desktop in front; slide it the right way when it goes to
-- another desktop (`step` 1 or -1 overrides the way, for a swipe that goes round from one end to the other).
local function animate_switch(name, step)
    local active = hl.get_active_workspace()
    if not active or not name or name == active.name then return end
    local n = lib.desktop_of(name)
    local from = lib.desktop_of(active.name)
    if not n or not from then return end
    if n == from then fade_next() else slide_next(step or n - from) end
end

-- For the rail's click and Alt+Tab, called just before they focus a window.
function bbkos_group_fade_window(address)
    animate_switch(ws_name(hl.get_window("address:" .. tostring(address))))
end

local function move(address, name, follow)
    if follow then animate_switch(name) end
    hl.dispatch(hl.dsp.window.move({ workspace = sel(name), window = "address:" .. address, follow = follow }))
end

-- Record a new group `name` of desktop n in the card order, right after `after` (or last).
local function place(n, name, after)
    state.order[n] = lib.order_place(state.order[n] or {}, name, after)
    save_state()
end

-- Focus a group, unless it is already in front: with binds.workspace_back_and_forth on (the owner's setting), focusing
-- the active workspace again goes back to the previous one.
local function focus_ws(name, step)
    local active = hl.get_active_workspace()
    if active and active.name == name then return end
    animate_switch(name, step)
    hl.dispatch(hl.dsp.focus({ workspace = sel(name) }))
end

function bbkos_group_go(n, step)
    n = tonumber(n)
    if not n then return end
    local last = state.last[n]
    if last and taken_names()[last] then return focus_ws(last, step) end
    if taken_names()[tostring(n)] then return focus_ws(tostring(n), step) end
    local views = lib.views(n, snapshot(), {})
    focus_ws(views[1] and views[1].workspace or tostring(n), step)
end

-- Every window of src goes, floating ones too: one left behind would sit on a hidden workspace with no card.
function bbkos_group_merge(src, dst)
    if src == dst or not lib.desktop_of(src) or not lib.desktop_of(dst) then return end
    for _, w in ipairs(snapshot()) do
        if w.workspace == src then move(w.address, dst, false) end
    end
    local n = lib.desktop_of(src)
    state.order[n] = lib.order_drop(state.order[n], src)
    save_state()
    focus_ws(dst)
end

-- `stay`: the view stays where it is (a row dragged out of a group card on the rail); otherwise it follows the window
-- (the launcher's "Take window out of group", the card menu).
function bbkos_group_take_out(address, stay)
    local w = hl.get_window("address:" .. tostring(address))
    local name = ws_name(w)
    local n = lib.desktop_of(name)
    if not n or w.floating or #tiled_on(name) < 2 then return end
    local new = lib.next_group_name(n, taken_names())
    place(n, new, name)
    move(w.address, new, not stay)
end

-- One window into another group of the same desktop (a row dropped on another card, or on the screen); the view stays.
function bbkos_group_move_window(address, dst)
    local w = hl.get_window("address:" .. tostring(address))
    local name = ws_name(w)
    local n = lib.desktop_of(name)
    if not n or name == dst or lib.desktop_of(dst) ~= n then return end
    move(w.address, dst, false)
end

-- Run f with the cursor left where it is: Hyprland warps it on every focus otherwise.
local function without_warps(f)
    local before = hl.get_config("cursor.no_warps")
    hl.config({ cursor = { no_warps = true } })
    local ok, err = pcall(f)
    hl.config({ cursor = { no_warps = before } })
    if not ok then error(err, 0) end
end

-- A rail card or a group's row dropped outside its rail (docs/specs/2026-12-28-rail-drag-to-monitor-design.md). `home` is the
-- rail's monitor. When the pointer is on another monitor, the window goes to the desktop shown there: into the group `dst`
-- (a card it was dropped on), else as a group of its own, in front and focused. Returns false, with nothing done, when the
-- pointer is on `home` or on no monitor: the rail then does what a drop on its own screen does.
function bbkos_group_to_monitor(address, home, dst)
    local mon = hl.get_monitor_at_cursor()
    if not mon or mon.name == home then return false end
    local w = hl.get_window("address:" .. tostring(address))
    local src = ws_name(w)
    local shown = hl.get_active_workspace(mon)
    local from, n = lib.desktop_of(src), shown and lib.desktop_of(shown.name)
    if not from or not n or src == shown.name then return true end

    -- A desktop's groups can be on two monitors (a replug), so a group only counts on its own one. Under a fullscreen window
    -- (mode 2; 1 is maximized) the rail is covered: a card there was not seen, so it was not aimed at.
    local taken, on_monitor = {}, {}
    for _, s in ipairs(hl.get_workspaces() or {}) do
        taken[s.name] = true
        on_monitor[s.name] = s.monitor and s.monitor.name
    end
    local covered = shown.has_fullscreen and shown.fullscreen_mode == 2
    local joins = dst and on_monitor[dst] == mon.name and lib.desktop_of(dst) == n and dst ~= src and not covered
    local name = joins and dst or (#tiled_on(shown.name) == 0 and shown.name) or lib.next_group_name(n, taken)

    -- The last tiled window of a group takes the floating ones along, as a merge does: they would be left with no card. Not
    -- the pinned ones (the camera overlay, picture-in-picture): they belong to the screen.
    local emptied = #tiled_on(src, w.address) == 0
    local moving = { w.address }
    if emptied then
        for _, x in ipairs(hl.get_windows({}) or {}) do
            if ws_name(x) == src and x.address ~= w.address and not x.pinned then moving[#moving + 1] = x.address end
        end
    end
    local src_mon = w.workspace.monitor
    local src_active = src_mon and hl.get_active_workspace(src_mon)
    local was_shown = src_active and src_active.name == src

    without_warps(function()
        -- The target monitor first: a new workspace is made on the monitor in focus. Not focused again when it is already
        -- shown there (binds.workspace_back_and_forth would leave it).
        hl.dispatch(hl.dsp.focus({ monitor = mon.name }))
        if name ~= shown.name then hl.dispatch(hl.dsp.focus({ workspace = sel(name) })) end
        for _, a in ipairs(moving) do move(a, name, false) end
        if emptied then
            state.order[from] = lib.order_drop(state.order[from], src)
            local wins, mru = snapshot()
            local here = {}
            for _, x in ipairs(wins) do if src_mon and on_monitor[x.workspace] == src_mon.name then here[#here + 1] = x end end
            local other = was_shown and lib.recent_other_group(from, src, here, mru)
            if other then hl.dispatch(hl.dsp.focus({ workspace = sel(other) })) end
        end
        if joins then save_state() else place(n, name) end
        hl.dispatch(hl.dsp.focus({ window = "address:" .. w.address }))
    end)
    return true
end

-- The next or previous desktop's last group in front (Super+scroll): Hyprland's own "e+1" gets lost among the named group
-- workspaces (measured 2026-12-22).
function bbkos_group_step(dir)
    local active = hl.get_active_workspace()
    local n = active and lib.desktop_of(active.name)
    if not n then return end
    local seen, list = {}, {}
    for name in pairs(taken_names()) do
        local d = lib.desktop_of(name)
        if d and not seen[d] then seen[d] = true; list[#list + 1] = d end
    end
    local m = lib.step_desktop(n, list, dir)
    if m then bbkos_group_go(m) end
end

-- The three-finger swipe (hyprland.lua gives BBKOS_SWIPE to hl.gesture): to the next or previous desktop's last group in
-- front. Hyprland's own workspace swipe goes through every group, as each is a workspace (owner, 2026-12-22). It acts once,
-- as soon as the fingers have moved the cancel point's share of the swipe distance, or at the end of a quick flick; the
-- Gestures page's settings are read from Hyprland's own options. The screen no longer follows the fingers.
local swipe = { sum = 0, moves = 0, done = true }

local function swipe_go(dx)
    local active = hl.get_active_workspace()
    local n = active and lib.desktop_of(active.name)
    if not n then return end
    local here, taken = {}, {}
    for _, s in ipairs(hl.get_workspaces() or {}) do
        local d = lib.desktop_of(s.name)
        if d then
            taken[#taken + 1] = d
            if s.monitor and active.monitor and s.monitor.name == active.monitor.name then here[#here + 1] = d end
        end
    end
    local occupied = false
    for _, w in ipairs(snapshot()) do if lib.desktop_of(w.workspace) == n then occupied = true end end
    local left = dx < 0
    local step = (left == hl.get_config("gestures.workspace_swipe_invert")) and 1 or -1
    local to = lib.swipe_target(n, here, taken, step, { create = hl.get_config("gestures.workspace_swipe_create_new"),
        wrap = hl.get_config("gestures.workspace_swipe_forever"), occupied = occupied })
    if to then bbkos_group_go(to, step) end
end

function bbkos_swipe(e)
    if e.phase == "start" then swipe = { sum = 0, moves = 0, done = false }; return end
    if swipe.done then return end
    if e.phase == "update" then
        swipe.sum, swipe.moves = swipe.sum + e.delta.x, swipe.moves + 1
        local need = hl.get_config("gestures.workspace_swipe_distance") * hl.get_config("gestures.workspace_swipe_cancel_ratio")
        if math.abs(swipe.sum) < math.max(need, 2) then return end
    else
        local flick = hl.get_config("gestures.workspace_swipe_min_speed_to_force")
        if e.cancelled or flick == 0 or swipe.moves == 0 or math.abs(swipe.sum) / swipe.moves < flick then
            swipe.done = true
            return
        end
    end
    swipe.done = true
    swipe_go(swipe.sum)
end
BBKOS_SWIPE = { start = bbkos_swipe, update = bbkos_swipe, finish = bbkos_swipe }

-- Every tiled window of a group except its most recently focused one gets its own group; the view stays where it is.
function bbkos_group_ungroup(name)
    local n = lib.desktop_of(name)
    if not n then return end
    local wins = tiled_on(name)                   -- most recently focused first
    local after = name
    for i = 2, #wins do
        local new = lib.next_group_name(n, taken_names())
        move(wins[i].address, new, false)
        place(n, new, after)
        after = new
    end
end

-- On the first load after a boot (no state file yet), windows that share a workspace (the old stage mode stacked them)
-- are split apart: the most recently focused stays, each other gets its own group.
local function split_all()
    if state.split then return end
    local wins = snapshot()                       -- most recently focused first
    local kept = {}
    for _, w in ipairs(wins) do
        local n = lib.desktop_of(w.workspace)
        if n and not w.floating then
            if kept[w.workspace] then
                local new = lib.next_group_name(n, taken_names())
                move(w.address, new, false)
                place(n, new, w.workspace)
            else kept[w.workspace] = true end
        end
    end
    state.split = true
    save_state()
end

-- Groups the card order does not list yet (a session from before it, or a group made while this file was not loaded)
-- join it at the end, by desktop and group number, so a new window still goes last.
local function seed_order()
    local names = {}
    for name in pairs(taken_names()) do if lib.desktop_of(name) then names[#names + 1] = name end end
    table.sort(names, function(a, b)
        local da, db = lib.desktop_of(a), lib.desktop_of(b)
        if da ~= db then return da < db end
        return lib.group_index(a) < lib.group_index(b)
    end)
    local changed = false
    for _, name in ipairs(names) do
        local n, listed = lib.desktop_of(name), false
        for _, v in ipairs(state.order[n] or {}) do if v == name then listed = true end end
        if not listed then state.order[n] = lib.order_place(state.order[n] or {}, name); changed = true end
    end
    if changed then save_state() end
end

load_state()
pcall(split_all)
pcall(seed_order)

if BBKOS_GROUPS_SUBS then for _, s in ipairs(BBKOS_GROUPS_SUBS) do s:remove() end end
BBKOS_GROUPS_SUBS = {}
local function on(event, cb)
    BBKOS_GROUPS_SUBS[#BBKOS_GROUPS_SUBS + 1] = hl.on(event, cb)
end

-- A new window opens as its own group on the active desktop, unless it floats, was sent somewhere else by a rule, is
-- the shell tests' nested Hyprland, or is the first window of an empty group.
on("window.open_early", function(w)
    if not w or w.floating or w.class == "aquamarine" then return end
    local active = hl.get_active_workspace()
    if not active or active.special then return end
    -- The workspace it opened on. In a burst a later window can still be on the group the view just left (the
    -- earlier window's move switched it), so only a window on another desktop counts as sent elsewhere by a rule.
    local here = ws_name(w) or active.name
    local n = lib.desktop_of(here)
    if not n or n ~= lib.desktop_of(active.name) then return end
    if #tiled_on(here, w.address) == 0 then return place(n, here) end      -- the first window of a new group: last card
    local new = lib.next_group_name(n, taken_names())
    place(n, new)
    move(w.address, new, true)
end)

on("workspace.active", function()
    local active = hl.get_active_workspace()
    local n = active and lib.desktop_of(active.name)
    if n and state.last[n] ~= active.name then
        state.last[n] = active.name
        save_state()
    end
end)

-- The group in front lost its last tiled window: bring the desktop's most recent other group forward.
local function after_close(w)
    local gone = w and w.address
    hl.timer(function()
        local active = hl.get_active_workspace()
        local n = active and lib.desktop_of(active.name)
        if not n or #tiled_on(active.name, gone) > 0 then return end
        local wins, mru = snapshot(gone)
        local other = lib.recent_other_group(n, active.name, wins, mru)
        if other then focus_ws(other) end
    end, { timeout = 50, type = "oneshot" })
end
on("window.close", after_close)
