# SwayNC notifications and control centre

SwayNC is the notification provider and compact control centre in the
standalone Mango profile. It uses its normal `~/.config/swaync/config.json`
and `style.css` discovery paths. Mango starts one `swaync` process at session
startup, and `Super+N` toggles the panel with `swaync-client --toggle-panel`.

The generated Mango import chain is self-contained. Mango uses the packaged
`/etc/mango/config.conf` sample only as a fallback when no user config exists;
this config exists, so the sample's example `Super+N` binding to
`switch_layout` is not active. The desktop therefore has no layout-switch
shortcut. Standalone claims `Super+N` for SwayNC; coexist has no SwayNC binding
or autostart.

In coexist, SwayNC files may be installed at the same conventional paths, but
Mango does not start it. Dunst remains the sole notification provider for both
i3 and Mango until the packaged D-Bus activation and user-manager switching
behavior passes the acceptance checks in `docs/architecture.md`. Do not start
SwayNC manually during coexist use; both daemons claim
`org.freedesktop.Notifications`.

## Control centre

The panel places quick controls before notification history:

- Night light: one toggle plus an adjustable 2500–6500 K slider, defaulting to
  3500 K. The slider uses `value_scale: 0`, so its raw values are the Kelvin
  values rather than a scaled percentage. The helper uses Gammastep's Wayland
  backend and manual one-shot mode; it does not use location services or keep a
  daemon running. Its last selected temperature and enabled state are stored in
  `$XDG_CONFIG_HOME/mango/cli/night-light.state` (defaulting to
  `~/.config/mango/cli/night-light.state`). Turning it off resets the gamma
  ramp; turning it back on reapplies the saved temperature. Gammastep runs in
  one-shot mode, so a fresh login does not reapply the ramp automatically even
  when the saved state is on; toggle it off and on, or move the slider, once
  after login to restore the saved temperature.
- Do Not Disturb: SwayNC's native widget and notification visibility state.
- Volume: SwayNC's native PulseAudio-compatible slider backed by the existing
  PipeWire PulseAudio service.
- Notifications: grouped by application, with per-item dismissal and a Clear
  All action. Critical notifications are styled with the palette error colour
  and remain until dismissed because `timeout-critical` is `0`.

Brightness is intentionally not exposed. The local `intel_backlight` device is
not writable by the logged-in user (mode `0644`), and the internal laptop panel
is disabled, so SwayNC's backlight widget cannot control a usable display.
No permissions, udev rules, or services were added to work around that.

SwayNC executes each configured command as one string through
`/bin/sh -c "<command>"` (GLib `g_shell_parse_argv`), not through a login
shell. The command strings therefore escape their inner quotes so an
`XDG_CONFIG_HOME` containing spaces still resolves as one executable path.
The helper itself quotes every variable expansion.

The CSS imports the generated `generated/colors.css` adapter, so applying any
of Monochrome, Catppuccin, Gruvbox, or Material You regenerates SwayNC's colors
through the existing canonical renderer. In standalone, a running SwayNC
daemon is also sent `swaync-client --reload-css`; otherwise the new CSS is
read on the next launch. The maintained CSS defines layout and typography only;
it does not hold a second palette.

CPU, memory, and temperature readings are intentionally not shown here.
SwayNC's supported widget set has no live command-backed text widget: its
command update hook only refreshes toggle state, and its generic label is
static. A snapshot implementation would require a separate widget or polling
infrastructure. The local host has readable CPU sensors, but that does not
provide a supported SwayNC display path. If these values are needed now, add
the requested metrics to a future Waybar layout; otherwise revisit this if
SwayNC adds a native metrics widget.

## Dependencies and checks

`swaync` is an official Arch Extra package and is required for standalone;
coexist treats it as optional and remains Dunst-only. `gammastep` is also in
Extra and is required for the night-light control. No automatic location
package or indicator is needed. The source helper is copied as a regular
executable to `~/.config/mango/cli/night-light`; the Git checkout is never
executed at runtime. The helper creates the state file with mode `0600`,
creates missing parent directories, and does not change the mode of an
existing configuration directory.

Static validation checks JSON syntax and supported widget/option contracts,
renders and parses GTK CSS for all four palettes, reproduces SwayNC's exact
`/bin/sh -c` plus GLib command parsing to execute toggle/status/set/get with a
mock Gammastep and an `XDG_CONFIG_HOME` containing a space, checks state-file
mode and invalid-state handling, and exercises the file installer in temporary
roots. Mango's own configuration checker parses both rendered profiles and
rejects binding-conflict warnings.

The local machine does not have SwayNC or Gammastep installed, so real daemon
and gamma-ramp behaviour still require an interactive check after those
official packages are installed:

1. Start a standalone Mango session and confirm SwayNC starts exactly once.
2. Confirm `Super+N` opens the panel, does not switch the window layout, and
   produces no binding-conflict warning.
3. In coexist, confirm SwayNC does not start, `Super+N` has no SwayNC binding,
   and Dunst remains the notification provider.
4. Toggle night light, move the slider across its range, restart SwayNC within
   the same graphical session, and confirm the saved temperature and UI state
   are restored. After a fresh login, toggle it off and on once to reapply the
   one-shot gamma ramp.
5. Toggle night light off and confirm the gamma ramp resets.
6. Send normal and critical `notify-send` messages; verify grouping, DND,
   volume, Clear All, and critical styling.
7. Switch each canonical theme and reload SwayNC CSS; confirm surfaces, text,
   controls, and critical accents remain legible.

No permissions or services have been changed, and no graphical verification is
claimed.
