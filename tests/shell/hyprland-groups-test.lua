-- The nested Hyprland for the stage groups tests (tests/shell/test_groups.py): the shell tests' config plus the repo's
-- bbkos-groups.lua. BBKOS_REPO is set by the test; BBKOS_GROUPS_STATE points the state file into the test's temp folder.
local repo = os.getenv("BBKOS_REPO")
dofile(repo .. "/tests/shell/hyprland-test.lua")
dofile(repo .. "/dotfiles/hypr/.config/hypr/bbkos-groups.lua")
-- As on the owner's machine: focusing the active workspace again goes back to the previous one. Group actions must not
-- trip over it (found 2026-12-22: focusing the group already in front jumped to the previous workspace).
hl.config({ binds = { workspace_back_and_forth = true } })
