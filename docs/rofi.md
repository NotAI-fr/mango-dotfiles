# Rofi

Rofi is the Mango application launcher. Its maintained entry point is
[`config/rofi/config.rasi.in`](../config/rofi/config.rasi.in); the shared theme
renderer supplies only the palette variables from
[`themes/templates/apps/rofi/colors.rasi.in`](../themes/templates/apps/rofi/colors.rasi.in).
The layout, widget hierarchy, typography, spacing, and state styling stay in
one readable RASI file. There are no per-theme copies of the launcher.

The entry point keeps Rofi's desktop application mode (`drun`), icon support,
and compact name/generic-name display. The old i3 calculator invocation uses
the explicit `-modi calc -show calc` command and is unaffected by this config;
the installed `rofi-calc` plugin provides that mode. Coexist launches Mango's
named `mango.rasi` entry point, preserving the ordinary Rofi configuration
used by existing i3 scripts. Standalone installs to `~/.config/rofi/config.rasi`
for standard discovery. Mango launch commands are rendered in
`profiles/deployment-map.yaml` and are unchanged.

The old configuration repeated many zero margins, borders, offsets, cursor,
and layout defaults. Its row-state rules also assigned active and urgent colors
in a crossed pattern for selected rows. The new file keeps only settings that
shape this launcher, uses explicit normal/active/urgent row states, and gives
selection consistent priority. No extra launcher modes or menu actions are
shown unless they have a working implementation.

Visual settings use FiraMono Nerd Font at 12 px, a 620 px centered window,
eight visible rows, 30 px application icons, compact 7 by 12 px row padding,
soft 6 px row corners, and a restrained 1 px outer border with 10 px corners.
Generated opaque semantic colors provide the text, accent, and border; Rofi's
adapter derives translucent window, selection, active, and urgent colors from
the canonical palette and opacity values. The same adapter is rendered for
Monochrome, Catppuccin, Gruvbox, and Material You. The installed
`mango theme pick` reuses the same profile entry point in dmenu mode with
case-insensitive matching, no custom value, and the current theme preselected.

The wallpaper picker is a separate consumer of the same generated palette. It
uses `rofi/mango-wallpaper.rasi` (installed in both profiles) for its own
two-stage category and thumbnail grid, so the launcher layout and discovery
path are unchanged. The older helper scripts remain in `~/dotfiles`; this
project does not copy or rewrite them. Several are tied to i3, Polybar, Picom,
Dunst, X11 clipboard, `feh`, or legacy theme files, so presenting them as Mango
actions would either change the existing desktop or leave nonfunctional
entries. They remain available to the old i3 setup in the coexist profile.
Wayland-native clipboard, power, and recording integrations still need their
own verified Mango support before they are exposed here.

## Validation

`rofi -rasi-validate <config.rasi>` validates the RASI syntax and imports;
`rofi -dump-theme -config <config.rasi>` confirms Rofi can load and merge the
entry point with generated colors. Both are run against temporary deployment
roots for coexist and standalone, across all four palettes. No live config is
written and no graphical session is required. Visual proportions and keyboard
interaction still need a later Mango session check.
