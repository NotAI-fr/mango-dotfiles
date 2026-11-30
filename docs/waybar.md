# Waybar desktop bar

Waybar is an official Arch Extra application and a required application in
both profiles. The local machine has `waybar 0.16.0-3` (`Waybar v0.16.0`),
which meets the project minimum. The installed package includes man pages for
`mango/workspaces`, `mango/layout`, `mango/window`, `mango/language`, and
`mango/keymode`, as well as the MPD, Bluetooth, WirePlumber, temperature,
clock, tray, CPU, memory, and battery modules used here. No packages were installed.

## Files and layouts

Maintained sources are under `config/waybar/`:

- `config.jsonc.in` renders to the profile's `config.jsonc` and is the
  default **Minimal** layout.
- `config.floating.jsonc.in` renders to the profile's
  `config.floating.jsonc` and is the **Floating** layout.
- Both entry points include the profile's installed `modules.jsonc` using a
  rendered absolute path.
- `modules.jsonc` owns the shared module ordering and all module settings.
- `style.css` is shared by both layouts and imports the generated semantic
  adapter through its relative `generated/colors.css`.

Coexist uses a named subtree so an ordinary user Waybar configuration is never
overwritten:

| File | Coexist | Standalone |
| --- | --- | --- |
| Minimal | `~/.config/waybar/mango/config.jsonc` | `~/.config/waybar/config.jsonc` |
| Floating | `~/.config/waybar/mango/config.floating.jsonc` | `~/.config/waybar/config.floating.jsonc` |
| Modules | `~/.config/waybar/mango/modules.jsonc` | `~/.config/waybar/modules.jsonc` |
| Stylesheet | `~/.config/waybar/mango/style.css` | `~/.config/waybar/style.css` |
| Generated colours | `~/.config/waybar/mango/generated/colors.css` | `~/.config/waybar/generated/colors.css` |

Waybar's installed `waybar(5)` (also described by the [upstream manual](https://github.com/Alexays/Waybar/blob/master/man/waybar.5.scd.in))
documents that `include` accepts a path or list, that an included object may
contain any bar options, and that the including file takes precedence when an option is defined more than once. The templates
therefore keep layout-specific geometry in the entry point and module order
and definitions in the shared file. Rendering substitutes
`@WAYBAR_MODULES_CONFIG@` with the target XDG config path encoded as a JSON
string, including escaping of quotes, backslashes, and control characters.
The one-time installer rejects a missing or unsupported profile mapping before
writing anything.

Minimal is full width and 34 px high. Floating is 1560 px wide and 34 px high,
with 180 px side margins and 8 px top margin for the specified 1920 px
external display. Its single window surface is rounded; the module sections
remain transparent and do not form separate pills. The `name` option marks
the Floating window with a CSS class so the shared stylesheet can apply only
the small layout-specific difference.

Minimal has no output restriction, so Waybar creates one bar on every active
output. The current Mango configuration disables `eDP-1` and keeps
`HDMI-A-2` active; Floating explicitly sets `output: HDMI-A-2`.

Mango starts exactly one default Waybar process from the rendered
`launch.conf`. The maintained `config.conf` contains no hard-coded
`exec_once=waybar`; the launch template contains exactly one
`exec_once=@WAYBAR_DISPATCH@`. The [current Mango configuration
guide](https://mangowm.github.io/docs/configuration/basics/) documents
`exec_once`; the 0.19.5 parser rejects the hyphenated spelling. No Waybar
systemd user service is enabled.

Coexist starts:

```sh
waybar --config "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/mango/config.jsonc" \
       --style "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/mango/style.css"
```

Standalone starts plain `waybar`, using conventional discovery. To replace
the running bar with Floating from a terminal inside the Mango session:

```sh
# coexist
pkill -x waybar && waybar --config "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/mango/config.floating.jsonc" \
  --style "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/mango/style.css"

# standalone
pkill -x waybar && waybar --config "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/config.floating.jsonc"
```

To return to Minimal, restart the profile's normal startup command shown
above, or end and restart the Mango session. Only run one Waybar command at a
time. The Mango autostart remains Minimal on the next session; Floating is
never selected automatically.

## Modules

Minimal left: Mango workspaces, Crewe weather, and the system tray. The
workspace module has `current-only: false` and `hide-empty: false`, so all five
persistent Mango tags remain available, including empty tags;
`on-click: activate` uses the module's documented action to dispatch
`view,<index>`. The tray follows weather, matching the clarified compact
grouping.

Minimal centre: Waybar's native MPD module connects directly to `127.0.0.1:6600`,
matching the existing rmpc endpoint inspected read-only. No password or music
library settings are copied into Waybar. MPD hides when stopped or
disconnected, refreshes playing metadata every 2 seconds, toggles playback on
left-click, opens rmpc on right-click, and selects next/previous tracks on
scroll up/down. Its tooltip contains artist, album artist, album, date, full
title, elapsed/total time, and URI so truncated bar text can be inspected.
This uses the existing MPD instance directly and does not add MPRIS.

Minimal right: Network, Bluetooth, WirePlumber audio, temperature,
date/time, and a power icon. The power icon launches `wlogout` directly.
Network tooltip is enabled only for Wi-Fi and shows the SSID, signal strength,
IP, and gateway. Bluetooth tooltip is enabled only for a connected device and
shows its name. MPD alone has the other enabled tooltip, containing complete
track information when its bar title is truncated. All other tooltips are
disabled. Temperature uses Waybar automatic discovery; no machine-specific
sensor path is set. Temperature and clock poll every 10 and 60 seconds.

CPU, memory, battery, and the Mango layout indicator remain defined in the
shared module file for future layouts, but Minimal does not display them. This
keeps the everyday bar limited to the requested groups. No PSN or Extras
module is configured. Night light and DND controls belong in SwayNC.

Weather displays the Crewe temperature from `wttr.in/Crewe?format=%t` every
15 minutes. Clicking it launches Kitty with the installed `weather-tui.sh`
companion, which runs the existing `wthrr -f d,w` view. The helper is
deployed as an explicitly managed Mango utility file.

## Visual design

The styling follows the old Polybar's JetBrains Mono Nerd Font, compact icon
language, clear module groups, restrained separators, and consistent padding.
Minimal is a full-width 34 px bar. Floating is a 1560 by 34 px single rounded
surface, centered at 1920 by 1080 with an 8 px top margin. Both use the same
module order and CSS; Floating changes only the bar surface and geometry, so
its left, center, and right sections do not become separate pills. Styling
stays dark and low contrast, with no animations or hover-only decoration.

## Theme adapter

The maintained Waybar adapter is
`themes/templates/apps/waybar/colors.css.in`. It consumes the shared
canonical roles (`surface`, `on_surface`, `on_surface_variant`,
`outline_variant`, `hover`, `on_hover`, and `surface_container`) plus separate
opacity values for floating surface, active indicator, and disabled text. It
keeps the canonical `#RRGGBB` inputs opaque and derives translucent GTK CSS
colors as `rgba(r, g, b, a)`. The template is the one Waybar adapter for Monochrome,
Catppuccin, Gruvbox, and Matugen's Material You palette.

The shared palette validator and renderer are documented in
[`theme-system.md`](theme-system.md). Generated CSS is created at runtime in
the application config directory and is never stored in Git.

## Validation status

The current checks parse both JSONC sources, substitute each profile's
absolute module path, resolve includes and the stylesheet import, verify JSON
string escaping, check module names and ordering, validate the five-workspace
visibility/click contract, check package version and profile-specific manifest
destinations, confirm generated colours are explicit theme outputs and are not
installer entrypoints, inspect the shared theme adapter, verify the rendered
Mango startup command, and run the installed Mango parser against both
configuration chains. Installation tests also apply both profiles to
temporary roots and verify theme outputs create no XDG state or installer
record. Waybar has no non-graphical configuration-check command in its packaged
interface, so this task does not start a Waybar window to test rendering.

A Mango graphical session is still needed to confirm the final bar geometry,
GTK CSS import behavior, Bluetooth/WirePlumber/sensor availability, MPD
connection, and click interaction.
