# Kitty

The maintained behavior settings are in
[`config/kitty/mango-base.conf`](../config/kitty/mango-base.conf). The profile
entry point in [`config/kitty/kitty.conf.in`](../config/kitty/kitty.conf.in)
loads the selected base first and the generated colors last. The shared theme
renderer writes the Kitty adapter at the app-owned generated path; it contains
only foreground/background, selection, cursor, border/tab colors, and all 16
ANSI colors. No complete per-theme Kitty config is maintained.

## Profiles

- **Coexist:** Mango launches `~/.config/kitty/mango.conf`. When a regular
  `~/.config/kitty/kitty.conf` exists, the installer renders a read-only include
  for it, followed by generated Mango colors. Existing ordinary Kitty settings
  are left alone. If that standard config is absent, Kitty uses its normal
  defaults plus the generated theme colors.
- **Standalone:** `~/.config/kitty/kitty.conf` includes the maintained
  `mango-base.conf` and generated theme colors. Kitty uses normal configuration
  discovery.

The maintained base keeps FiraMono Nerd Font at size 14, a 140 by 35 cell initial
window, 0.85 background opacity, hidden decorations, no scrollbar, remote
control, Ctrl+V clipboard paste, and a beam cursor. `remember_window_size no`
keeps the configured initial dimensions meaningful for new Kitty windows.
Kitty interprets the `c` suffix as terminal cells; without it, `140` and `35`
mean pixels in the installed version. The old four-sided 5 px outer padding is
represented by `window_margin_width 5`, and the 3 px text inset by
`window_padding_width 3`.

The old config also set `enable_true_color yes`, which is redundant in Kitty,
and used `scrollbar_position none`, `decorations none`, and `padding`, which the
installed 0.51.1 parser reports as unknown settings. The maintained base uses
the current equivalents `scrollbar never`, `hide_window_decorations yes`, and
`window_margin_width`. Font settings are defined once rather than split across
duplicate commented and marked blocks.

## Theme colors

The adapter maps canonical semantic roles to Kitty's color settings and ANSI
slots. It renders the same source for Monochrome, Catppuccin, Gruvbox, and
Material You. Applying a theme changes only the generated `colors.conf`; font,
window size, opacity, padding, keybindings, and remote-control settings stay
in the maintained base or the user's coexist config. `kitty --config <path>`
loads the explicit coexist entry point; standalone uses plain `kitty`.

The ANSI slots derive from semantic roles rather than a second Kitty-only
palette. A theme that assigns the same value to two roles will therefore have
matching terminal slots. The old hand-authored ANSI file used independent
values, so exact legacy shades are intentionally not kept as a parallel color
source.

## Validation

The installed Kitty 0.51.1 CLI has no headless config-check command (`--debug-config`
is not a supported CLI option in this build). Tests use Kitty's installed
`kitty.config.load_config` parser directly, including nested includes and key
mapping resolution. Both profile chains and all four rendered palette inputs
are parsed without opening a Kitty window. A graphical session is still needed
to judge font rasterization, transparency, padding, and the visual appearance
of each palette.
