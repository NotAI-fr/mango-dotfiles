# SwayNC notifications and control centre

SwayNC is the notification provider and compact control centre in Mango,
in both coexist and standalone. It uses its normal
`~/.config/swaync/config.json` and `style.css` discovery paths. Mango starts
the Mango session target, stops any stale D-Bus-activated `dunst.service`, and
restarts the packaged `swaync.service` through systemd, so a service left from
an earlier session reattaches to the current Wayland display. `Super+N` toggles
the panel with `swaync-client --toggle-panel`.

i3 is unchanged: it starts Dunst directly and never starts SwayNC. Both daemons
claim `org.freedesktop.Notifications`, so only the provider belonging to the
current graphical session should run. Mango's explicit service restart makes
SwayNC the owner; the service's `PartOf=graphical-session.target` stops it when
Mango stops that target. See `docs/architecture.md` for the packaged unit and
activation evidence.

The generated Mango import chain is self-contained. Mango uses the packaged
`/etc/mango/config.conf` sample only as a fallback when no user config exists;
this config exists, so the sample's example `Super+N` binding to
`switch_layout` is not active. The desktop therefore has no layout-switch
shortcut. Both profiles claim `Super+N` for SwayNC.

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
through the existing canonical renderer. In both profiles, a running SwayNC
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

`swaync` is an official Arch Extra package and is required in both profiles;
i3 keeps its existing Dunst package unchanged. `gammastep` is also in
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

SwayNC and Dunst are installed locally, but a real i3 → Mango → i3 switch
has not been performed. Static validation checks the service command,
the Super+N binding, the SwayNC package requirement, and the unit ownership
model. Interactive acceptance still requires a normal logout/login cycle; do
not simulate it by starting both daemons on the same user bus.

1. In i3, confirm `busctl --user status org.freedesktop.Notifications` reports
   Dunst and its process executable is `/usr/bin/dunst`; `pgrep -x swaync` must
   be empty. A private-bus helper such as playing-notify can also use a
   `dunst` process, so use the session bus owner as the authoritative check.
2. Log out of i3 normally and start Mango. Confirm `systemctl --user status
   swaync.service` is active and the notification name belongs to
   `/usr/bin/swaync`, not a Dunst process. Check the owner, not merely the
   presence of any `dunst` process.
3. Confirm `Super+N` opens the SwayNC control centre, does not switch the window
   layout, and produces no binding-conflict warning. Send normal and critical
   `notify-send` messages; verify grouping, DND, volume, Clear All, and critical
   styling.
4. Log out of Mango normally and return to i3. Confirm `swaync.service` is
   inactive, `pgrep -x swaync` is empty, and Dunst owns the name again. Send a
   notification immediately after login to test that first-notification path.
5. Toggle night light, move the slider across its range, restart SwayNC within
   the same graphical session, and confirm the saved temperature and UI state
   are restored. After a fresh login, toggle it off and on once to reapply the
   one-shot gamma ramp. Toggle it off and confirm the gamma ramp resets.
6. Switch each canonical theme and reload SwayNC CSS; confirm surfaces, text,
   controls, and critical accents remain legible.

No permissions, services, or live configuration have been changed, and no
graphical session-switch verification is claimed.
