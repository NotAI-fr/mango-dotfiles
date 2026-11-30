# Architecture decisions

These decisions reconcile the architectural review. Runtime-sensitive behavior
remains gated on the tests listed in [architecture.md](architecture.md).

## D001 — Standalone is definitive

Standalone uses normal XDG config locations and native application discovery.
Coexist is a sequential, session-scoped development profile beside i3.

## D002 — File-level copies, no directory symlinks

Application source files stay in the repository. The installer copies only
manifest-listed files into real application config directories. The source
tree is never the running mutable config. Every copied/rendered/generated file
records its profile destination, type, owner, mode, and mutability. Keep app
state and app-written settings in normal app directories; preserve them.

## D003 — Profiles and packages have one authority

Only `profiles/` contains deployment and package manifests. `config/`,
`themes/`, and `scripts/` are source roots created as needed, not alternate
manifest authorities. Remove empty placeholders until they contain maintained
files.

## D004 — Coexist uses normal app paths where there is no collision

Mango, SwayNC, wlogout, and Luciole use their usual XDG paths in both profiles.
Rofi, Kitty, and Waybar use named alternate files only where their existing i3
or ordinary user configuration genuinely conflicts. Waybar's coexist files live
under `waybar/mango/` and are launched with explicit `--config`/`--style`;
standalone uses the conventional `waybar/` paths. One maintained Mango launch
template is rendered into a profile include: coexist selects those named files,
standalone uses plain commands and normal discovery. Coexist does not deploy
rmpc config; its existing MPD connection, library, state, settings, and working
theme remain the user's. Use rmpc's explicit `--theme` only to test a separate theme file.
Do not alter global `XDG_CONFIG_HOME` or add wrappers.

## D005 — Coexist keeps Dunst until switching is proven

i3 and Mango both select Dunst in coexist; SwayNC is optional/deferred and is
not a required coexist package. Standalone requires SwayNC. Do not use a
private-bus experiment as evidence for production session switching. Before
enabling coexist SwayNC, test actual packaged services across i3 → Mango → i3
with the persistent user manager, verifying bus ownership, activation choice,
single-owner behavior, and recovery. Do not modify i3 or Dunst config or add an
unverified D-Bus override.

## D011 — Mango launch commands use a profile-rendered import

The main Mango compositor config and launch-command template are shared.
Mango's documented `source` mechanism imports a profile-rendered launch file.
Coexist commands specify the Rofi/Kitty config paths; standalone commands use
normal discovery. The import chain must pass Mango's config parser before use.

## D012 — Manifest destinations are XDG-root URIs

Deployment destinations use `xdg_config://`, `xdg_data://`, `xdg_state://`, or
`xdg_cache://` identifiers resolved from their standard environment variables
and defaults. Uniqueness is checked after profile/provider selection. Portal
FileChooser integration is a typed preference-merge operation, not a managed
file with a fabricated repository source. Theme outputs are explicit
`theme_output: true` entries, use `xdg_config://` destinations, and are not
claimed by installer ownership or written to XDG state.

## D006 — One canonical palette and one app-template pipeline

Luciole's supported color roles inform the canonical palette. Static themes and
Matugen output validate to the same roles. Matugen produces the canonical
palette only; one app-template directory and one renderer produce final
Waybar, SwayNC, Rofi, wlogout, Luciole, Kitty, and rmpc files. Canonical colors
are opaque `#RRGGBB`; alpha/opacity values are separate and adapters format
them per app. Material You status roles are deterministically derived from
standard Matugen roles where no built-in role exists; required standard roles
remain strict validation requirements.

## D007 — Theme preferences are ordinary application config

The active theme, profile, and optional wallpaper reference belong in
`~/.config/mango/theme.toml`. Application theme outputs are explicit generated
files inside the actual app config directories so native config discovery can
read them. The theme runtime and canonical palettes stay in this Git
repository; no palette snapshot, selection JSON, ownership index, or
transaction history is kept under XDG state. Wallpaper assets stay at
user-owned locations. Never deploy whole MPD dirs or overwrite Luciole
`settings.toml`.

## D008 — Retain Mango portal policy and merge FileChooser only

Use the packaged Mango portal preferences, wlr for supported capture, and GTK
fallback. Add Luciole FileChooser preference only when its installed package
registers the required portal and D-Bus files. Merge into the Mango-specific
user portal file; preserve other entries and avoid global replacement. Mango
already propagates desktop environment variables; do not add obsolete manual
D-Bus environment update commands. Umbriel is not a generic Luciole dependency.

## D009 — Package provenance and AUR handling are explicit

Prefer current official Arch packages. Matugen is required in standalone for
Material You. Luciole (`luciole-git`) and wlogout are AUR entries at research
time. Do not bootstrap helpers or build as root; review the PKGBUILD, build
unprivileged, install only after explicit selection. Never uninstall packages
automatically.

## D010 — No persistent deployment ownership or rollback state

Do not create persistent installer or theme ownership indexes, transaction
history, rollback archives, or backup folders. Detect destination changes
before writing and stop for user review; recovery uses Git commits or a
temporary untracked backup outside the managed destination. Protected i3,
Polybar, Picom, and Dunst namespaces are rejected; no recursive
`rsync --delete`. Theme outputs use explicit `theme_output: true` declarations
and are never claimed by the installer. The temporary-root deployer prototype
retains an installer-only index until Task 006D replaces it; theme rendering
never creates XDG state.

## D013 — Require a parser-validated native workspace overview

Mango 0.19.5 is the project-validated minimum: its parser accepts
`toggleworkspaceoverview,all` on the complete coexist and standalone import
chains. Super+Tab uses this native workspace overview, including empty tags.
Selection and dragging still require graphical session verification. The
ordinary `enteroverview` is not a substitute.
