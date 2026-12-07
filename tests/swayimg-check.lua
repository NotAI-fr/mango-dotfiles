-- Loads home/swayimg/.config/swayimg/init.lua on a stand-in for swayimg (the
-- real program is not started) and checks what it set. Run by theme-test.sh:
--   HOME=<a home the theme script wrote catppuccin into> lua swayimg-check.lua <repo>
local repo = arg[1]

-- Any swayimg.x.y the config touches springs into existence as a table.
local auto = {}
auto.__index = function(s, k) local v = setmetatable({}, auto); rawset(s, k, v); return v end
swayimg = setmetatable({}, auto)

local bg, keys, ran = nil, {}, nil
function swayimg.viewer.set_window_background(c) bg = c end
function swayimg.viewer.set_image_chessboard() end
function swayimg.viewer.on_key(k, f) keys[k] = f end
function swayimg.gallery.on_key() end
function swayimg.viewer.get_image() return { path = "/pics/it's here.png" } end
os.execute = function(cmd) ran = cmd end

dofile(repo .. "/home/swayimg/.config/swayimg/init.lua")

-- Catppuccin's colours, not the grey fallback.
assert(bg == 0xff1E1E2E, "window colour is not catppuccin's surface")
assert(rawget(swayimg.gallery, "border_color") == 0xffB4BEFE, "gallery border is not catppuccin's accent")

-- E hands the picture to gThumb, quoted so odd names stay one argument.
assert(keys.e, "no E key")
keys.e()
assert(ran == [[gthumb '/pics/it'\''s here.png' >/dev/null 2>&1 &]], "E ran: " .. tostring(ran))
