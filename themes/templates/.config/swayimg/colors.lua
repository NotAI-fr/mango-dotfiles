-- swayimg colours, read by ~/.config/swayimg/init.lua. Written by the `theme`
-- script from themes/templates/.config/swayimg/colors.lua in the repo; edit that.
-- swayimg wants colours as 0xAARRGGBB: "ff" in front means fully solid.
return {
  window = 0xff{{colors.surface.default.hex_stripped}},             -- behind the picture and the gallery
  tile = 0xff{{colors.surface_container.default.hex_stripped}},     -- gallery thumbnails
  tile_selected = 0xff{{colors.surface_container_highest.default.hex_stripped}},
  accent = 0xff{{colors.primary.default.hex_stripped}},             -- border of the selected thumbnail
  text = 0xff{{colors.on_surface.default.hex_stripped}},
  text_dim = 0xff{{colors.on_surface_variant.default.hex_stripped}}, -- marked-image icon
  checker_dark = 0xff{{colors.surface_container_high.default.hex_stripped}},  -- behind see-through images
  checker_light = 0xff{{colors.surface_container_highest.default.hex_stripped}},
}
