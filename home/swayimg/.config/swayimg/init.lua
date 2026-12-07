-- ~/.config/swayimg/init.lua: settings for swayimg, the image viewer.
-- swayimg's own defaults (keys, zoom, gallery) still apply; this file only
-- changes what is listed here. All options: /usr/share/swayimg/example.lua
--
-- Colours come from colors.lua next to this file, which the `theme` script
-- rewrites for each theme. swayimg reads it when it opens, so a theme change
-- shows the next time you open a picture.

local ok, c = pcall(dofile, os.getenv("HOME") .. "/.config/swayimg/colors.lua")
if not ok then
  -- No theme applied yet: plain dark greys.
  c = { window = 0xff121212, tile = 0xff1c1c1c, tile_selected = 0xff2e2e2e,
        accent = 0xffffffff, text = 0xffd4d4d4, text_dim = 0xff9a9a9a,
        checker_dark = 0xff242424, checker_light = 0xff2e2e2e }
end

-- Opening one picture from Luciole also loads the rest of its folder, so
-- the arrow keys / Page Up / Page Down step through them like in gThumb.
swayimg.imagelist.adjacent = true
swayimg.imagelist.order = "alpha"

-- Text in the corners (file name, size, zoom): same font as everything else,
-- hidden after 3 seconds. Press t to show or hide it.
swayimg.text.font = "FiraMono Nerd Font"
swayimg.text.size = 18
swayimg.text.color = c.text
swayimg.text.shadow = 0x80000000
swayimg.text.timeout = 3

-- Single picture
swayimg.viewer.set_window_background(c.window)
swayimg.viewer.set_image_chessboard(16, c.checker_dark, c.checker_light)
swayimg.viewer.mark_color = c.text_dim

-- Gallery (Enter switches between a picture and the thumbnail grid)
swayimg.gallery.window_color = c.window
swayimg.gallery.unselected_color = c.tile
swayimg.gallery.selected_color = c.tile_selected
swayimg.gallery.border_color = c.accent
swayimg.gallery.border_size = 3
swayimg.gallery.padding_size = 8
-- Keep thumbnails on disk (~/.cache/swayimg) so big folders open quickly the
-- second time.
swayimg.gallery.pstore = true

-- E: open the picture in gThumb to crop, resize, rename or compress it.
-- swayimg stays fast for looking; gThumb's slow start only costs you when
-- you actually edit. swayimg notices the changed file and reloads it.
local function edit_in_gthumb(image)
  if not image then return end
  local quoted = "'" .. image.path:gsub("'", "'\\''") .. "'"
  os.execute("gthumb " .. quoted .. " >/dev/null 2>&1 &")
end
swayimg.viewer.on_key("e", function() edit_in_gthumb(swayimg.viewer.get_image()) end)
swayimg.gallery.on_key("e", function() edit_in_gthumb(swayimg.gallery.get_image()) end)
