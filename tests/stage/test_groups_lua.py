"""The pure part of the stage groups Lua (dotfiles/hypr/.config/hypr/bbkos-groups.lua, BBKOS_GROUPS_LIB), run under the
system `lua` with a stub `hl` so the file's Hyprland section loads without a compositor."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

GROUPS = Path(__file__).resolve().parents[2] / "dotfiles/hypr/.config/hypr/bbkos-groups.lua"

# A stub `hl`: every call is a no-op that returns something harmless, so the hook section of the file can run.
STUB = r"""
local function noop() return nil end
local sub = { remove = noop }
hl = setmetatable({
  on = function() return sub end, dispatch = noop, get_workspaces = function() return {} end,
  get_windows = function() return {} end, get_active_workspace = noop, get_active_window = noop,
  get_workspace = noop, get_window = noop, notification = { create = noop }, timer = function() return sub end,
}, { __index = function() return noop end })
hl.dsp = setmetatable({}, { __index = function(t, k)
  return setmetatable({}, { __index = function() return noop end, __call = noop }) end })
"""

ENCODE = r"""
local function enc(v)
  local t = type(v)
  if v == nil then return "null" end
  if t == "boolean" or t == "number" then return tostring(v) end
  if t == "string" then return (string.format("%q", v):gsub("\\\n", "\\n")) end
  if #v > 0 or next(v) == nil then
    local out = {}
    for i = 1, #v do out[i] = enc(v[i]) end
    return "[" .. table.concat(out, ",") .. "]"
  end
  local keys, out = {}, {}
  for k in pairs(v) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do out[#out + 1] = string.format("%q", k) .. ":" .. enc(v[k]) end
  return "{" .. table.concat(out, ",") .. "}"
end
"""


def lua(expr_body):
    src = STUB + "dofile(" + json.dumps(str(GROUPS)) + ")\n" + ENCODE + \
        "local function body() " + expr_body + " end\nprint(enc(body()))\n"
    out = subprocess.run(["lua", "-"], input=src, capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


L = "BBKOS_GROUPS_LIB"
EXAMPLE = """{
  {address="v", workspace="1", floating=false}, {address="ta", workspace="1-2", floating=false},
  {address="tb", workspace="1-2", floating=false}, {address="w", workspace="1-3", floating=false},
  {address="dlg", workspace="1-3", floating=true}, {address="x", workspace="2", floating=false}}"""


@unittest.skipUnless(shutil.which("lua"), "lua not installed")
class GroupsLuaTest(unittest.TestCase):
    def test_desktop_of(self):
        self.assertEqual(lua(f'return {L}.desktop_of("3")'), 3)
        self.assertEqual(lua(f'return {L}.desktop_of("3-2")'), 3)
        self.assertEqual(lua(f'return {L}.desktop_of("12-10")'), 12)
        for n in ["special:magic", "foo", "0", "-1", "3-x", "3-1", "3-", ""]:
            self.assertIsNone(lua(f'return {L}.desktop_of("{n}")'), n)

    def test_group_index(self):
        self.assertEqual(lua(f'return {L}.group_index("3")'), 1)
        self.assertEqual(lua(f'return {L}.group_index("3-4")'), 4)
        self.assertIsNone(lua(f'return {L}.group_index("special:magic")'))

    def test_next_group_name(self):
        self.assertEqual(lua(f'return {L}.next_group_name(1, {{}})'), "1")
        self.assertEqual(lua(f'return {L}.next_group_name(1, {{["1"]=true}})'), "1-2")
        self.assertEqual(lua(f'return {L}.next_group_name(1, {{["1"]=true, ["1-2"]=true, ["1-4"]=true}})'), "1-3")
        self.assertEqual(lua(f'return {L}.next_group_name(2, {{["1"]=true, ["1-2"]=true}})'), "2")

    def test_views_counts_a_group_once(self):
        # Vivaldi alone on 1, two terminals on 1-2, WhatsApp on 1-3 (with a floating dialog); MRU: tb, v, ta, w.
        got = lua(f'return {L}.views(1, {EXAMPLE}, {{"tb", "v", "ta", "w"}})')
        self.assertEqual(got, [{"workspace": "1-2", "address": "tb"}, {"workspace": "1", "address": "v"},
                               {"workspace": "1-3", "address": "w"}])

    def test_views_unranked_groups_go_last_by_index(self):
        got = lua(f'return {L}.views(1, {EXAMPLE}, {{"w"}})')
        self.assertEqual([g["workspace"] for g in got], ["1-3", "1", "1-2"])

    def test_views_floating_only_group_is_not_a_view(self):
        got = lua(f'return {L}.views(1, {{{{address="d", workspace="1-5", floating=true}}}}, {{"d"}})')
        self.assertEqual(got, [])

    def test_recent_other_group_stays_on_desktop(self):
        self.assertEqual(lua(f'return {L}.recent_other_group(1, "1-2", {EXAMPLE}, {{"x", "tb", "v"}})'), "1")
        self.assertIsNone(lua(f'return {L}.recent_other_group(2, "2", {EXAMPLE}, {{"x"}})'))

    def test_step_desktop_wraps_over_existing_desktops(self):
        self.assertEqual(lua(f'return {L}.step_desktop(1, {{1, 2, 4}}, 1)'), 2)
        self.assertEqual(lua(f'return {L}.step_desktop(2, {{4, 1, 2}}, 1)'), 4)
        self.assertEqual(lua(f'return {L}.step_desktop(4, {{1, 2, 4}}, 1)'), 1)
        self.assertEqual(lua(f'return {L}.step_desktop(1, {{1, 2, 4}}, -1)'), 4)
        self.assertIsNone(lua(f'return {L}.step_desktop(1, {{1}}, 1)'))

    def test_swipe_target(self):
        def to(n, here, step, taken=None, create="false", wrap="false", occupied="true"):
            lst = lambda v: "{" + ",".join(map(str, v)) + "}"
            return lua(f"return {L}.swipe_target({n}, {lst(here)}, {lst(taken or here)}, {step}, "
                       f"{{ create = {create}, wrap = {wrap}, occupied = {occupied} }})")
        self.assertEqual(to(2, [1, 2, 4], 1), 4)
        self.assertEqual(to(2, [4, 2, 1], -1), 1)
        self.assertIsNone(to(1, [1, 2], -1, create="true"))                      # never past the first ...
        self.assertIsNone(to(2, [1, 2], 1))
        self.assertEqual(to(2, [1, 2], 1, create="true"), 3)                     # ... a new desktop after the last
        self.assertIsNone(to(3, [1, 2, 3], 1, create="true", occupied="false"))  # not from an empty one
        self.assertEqual(to(2, [1, 2], 1, taken=[1, 2, 3], create="true"), 4)    # 3 is on the other monitor
        self.assertEqual(to(2, [1, 2], 1, wrap="true"), 1)
        self.assertEqual(to(1, [1, 2], -1, wrap="true"), 2)
        self.assertIsNone(to(1, [1], 1, wrap="true"))

    def test_order_place_appends_or_goes_after(self):
        q = lambda e: lua(f"return table.concat({e}, ' ')")
        self.assertEqual(q(f'{L}.order_place({{"1", "1-2"}}, "1-3")'), "1 1-2 1-3")
        self.assertEqual(q(f'{L}.order_place({{"1", "1-2", "1-3"}}, "1-4", "1")'), "1 1-4 1-2 1-3")
        # A reused name leaves its old place first.
        self.assertEqual(q(f'{L}.order_place({{"1-2", "1", "1-3"}}, "1-2")'), "1 1-3 1-2")
        self.assertEqual(q(f'{L}.order_place({{"1", "1-2"}}, "1-3", "9")'), "1 1-2 1-3")       # unknown `after`: appended
        self.assertEqual(q(f'{L}.order_drop({{"1", "1-2", "1-3"}}, "1-2")'), "1 1-3")

    def test_file_loads_with_stub_hl(self):
        self.assertTrue(lua(f'return type({L}) == "table"'))


if __name__ == "__main__":
    unittest.main()
