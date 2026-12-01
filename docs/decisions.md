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

## D005 — Notification ownership follows the graphical session

i3 keeps its existing direct Dunst startup unchanged. In both profiles Mango
activates `mango-session.target` (which pulls in
`graphical-session.target`), then stops any stale D-Bus-activated
`dunst.service` and restarts the packaged `swaync.service`; the unit declares
`BusName=org.freedesktop.Notifications`, `Type=dbus`, and
`PartOf=graphical-session.target`. Mango stops that target at exit, so the same
lifecycle stops SwayNC. Restarting reattaches a service left from an earlier
session to the current Wayland display. Do not switch D-Bus service links, start
SwayNC directly, globally disable Dunst, add a custom service, or rely on
duplicate activation-descriptor scan order. Static checks prove the rendered
design; a live i3 → Mango → i3 test is still required before calling session
switching verified.

## D011 — Mango launch commands use a profile-rendered import

The main Mango compositor config and launch-command template are shared.
Mango's documented `source` mechanism imports a profile-rendered launch file.
Coexist commands specify the Rofi/Kitty config paths; standalone commands use
normal discovery. Both profiles run the wallpaper and theme pickers through the
installed `~/.config/mango/cli/mango`, never repository scripts. Both profiles
render one packaged SwayNC service restart and the Super+N toggle. The import
chain must pass Mango's config parser, including binding-conflict warnings,
before use.

## D012 — Installer destinations are XDG-root URIs

Installer destinations use `xdg_config://` identifiers resolved from
`XDG_CONFIG_HOME` with the standard `$HOME/.config` default. The shared helper
can represent `xdg_data://`, `xdg_state://`, and `xdg_cache://` for future
work, but the current installer and theme backend accept application config
files only. Uniqueness is checked within the selected profile. Theme outputs
are explicit `theme_output: true` entries with `xdg_config://` destinations and
are not installer entrypoints or XDG state.

## D006 — One canonical palette and one app-template pipeline

Luciole's supported color roles inform the canonical palette. Static themes and
Matugen output validate to the same roles. Matugen produces the canonical
palette only; one app-template directory and one renderer produce final files.
The current installer emits Mango, Waybar, Rofi, Kitty, SwayNC, and Luciole
outputs; wlogout and rmpc templates remain in Git for later integration and are
not installed. Canonical colors are opaque `#RRGGBB`;
alpha/opacity values are separate and adapters format them per app. Material
You status roles are deterministically derived from standard Matugen roles
where no built-in role exists; required standard roles remain strict
validation requirements.

## D007 — Theme preferences are ordinary application config

The active theme, profile, and optional wallpaper reference belong in
`~/.config/mango/theme.toml`. Application theme outputs are explicit generated
files inside the actual app config directories so native config discovery can
read them. The user-facing theme command and its helper modules are installed
as ordinary files under `~/.config/mango/cli`, with their sources kept in Git.
The installed copy includes the manifest, palettes, and the six used templates
so it can run without the checkout. No palette snapshot, selection JSON,
ownership index, or transaction history is kept under XDG state. Wallpaper
assets stay at user-owned locations. Never deploy whole MPD dirs or overwrite
Luciole `settings.toml`.

## D008 — Retain Mango portal policy and merge FileChooser only

Use the packaged Mango portal preferences, wlr for supported capture, and GTK
fallback. The maintained Mango-specific user file repeats that complete policy
and adds `FileChooser=luciole;gtk`; it does not edit or replace the generic
`portals.conf`. Mango's `DesktopNames` makes `mango-portals.conf` the first
match. GTK remains the fallback when Luciole is absent in coexist. The AUR
package installs upstream's portal registration and D-Bus service via Meson;
actual registration, portal restart, and chooser behavior stay live tests.
Mango already propagates desktop environment variables; do not add obsolete
manual D-Bus environment update commands. Umbriel is not a generic Luciole
dependency.

## D009 — Package provenance and AUR handling are explicit

Prefer current official Arch packages. Matugen is required in standalone for
Material You. Luciole (`luciole-git`) and wlogout are AUR entries at research
time; Luciole is required in standalone and optional in coexist. Do not
bootstrap helpers or build as root; review the PKGBUILD, build unprivileged,
install only after explicit selection. Never uninstall packages automatically.

## D010 — One-time installer, no persistent ownership or rollback state

Use one straightforward `scripts/install.py` with `--profile`, `--theme`,
`--wallpaper`, `--root`, `--dry-run`, and `--force`; do not add
plan/apply/rollback subcommands, transaction IDs, ownership hashes, journals,
backups, or cross-file transactions. For installer entrypoints, install
missing destinations, skip identical destinations, and stop before writing on
a different existing file. `--force` permits overwriting only declared
installer targets. Recovery uses
Git commits or a temporary untracked backup outside the managed destination.
Protected i3, Polybar, Picom, and Dunst namespaces are rejected; the installer
uses no recursive `rsync --delete`. Theme outputs use explicit
`theme_output: true` declarations and are refreshed by the theme renderer,
never treated as installer-owned files. Runtime command and asset copies are
static installed files, not a management framework, ownership record, or
rollback mechanism. No installer or theme state is written to XDG state.

## D013 — Require a parser-validated native workspace overview

Mango 0.19.5 is the project-validated minimum: its parser accepts
`toggleworkspaceoverview,all` on the complete coexist and standalone import
chains. Super+Tab uses this native workspace overview, including empty tags.
Selection and dragging still require graphical session verification. The
ordinary `enteroverview` is not a substitute.

## D014 — Live snapshots use rsync, with opt-in publish

`scripts/backup` mirrors an explicit allowlist of live application config
directories, including Fish, into `backups/live-config/.config/`. It is
separate from the installer and is never an installation source. The installer
copies the maintained source to `~/.config/mango/cli/backup`; runtime commands
invoke that installed helper, never the checkout.

Each application uses `rsync --archive --delete` confined to that application's
directory below the snapshot root; missing sources are skipped without deleting
their snapshots. Snapshot-only mode stages and commits nothing. `--publish`
enables a strict workflow: it refuses a detached HEAD, missing upstream,
staged changes, unrelated dirty files, divergence, or unpushed non-backup
commits; fast-forwards only when safe; stages only the snapshot; commits; and
pushes the current branch without force. A failed push preserves the local
commit. `--dry-run` never pulls, writes, commits, or pushes. No scheduled
work, index, log, or state directory is kept. Its scoped deletion is the only
recursive mirroring in the repository.

## D015 — Wallpaper history is separate from theme selection

The wallpaper manager treats `~/Pictures/wallpapers` as the only library. The
legacy `~/Pictures/Walls` directory is never a fallback, never enumerated, and
never modified. Current and previous images, favourites, and optional
per-category positions live in `~/.config/mango/wallpaper.toml`, written
atomically and validated on read. Keeping this history out of `theme.toml`
preserves the rule that static theme selections never carry a wallpaper key;
Material You falls back to the current wallpaper only when it needs one.

Thumbnails are disposable, content-addressed cache entries under
`$XDG_CACHE_HOME/mango/wallpapers/thumbnails`; there is no database, daemon, or
background indexer. Applying an image uses one detached `swaybg` process with a
recorded pid and log, never a supervisor or service, and replaces only known
`swaybg` instances. Static themes apply the image without Matugen. Material You
plans and renders all six outputs before starting `swaybg`, commits outputs and
selection last, and restores the previous image if Matugen or rendering fails.

## D016 — Luciole uses its native declarative and palette files

Luciole's package is required in standalone and optional in coexist, so an
existing i3 file manager can remain; its base config and palette are still
prepared in both profiles. The repository owns only
`~/.config/luciole/config.toml` and the generated `colors.toml`; it never writes
the GUI-owned `settings.toml`. The base config selects a compact grid, previews,
tabs, a persistent sidebar, dark colors, reduced animations, and disabled
background folder-size scans. List and Miller views and split panes remain
native runtime actions rather than invented config keys. The generated palette
maps exactly Luciole's 28 supported roles into `[colors]`, `[dark]`, and
`[light]`; the dark scheme is selected because the canonical palettes are
dark-only. Luciole has no supported per-app font key: it follows the system GTK
font, so this repository does not override global GTK settings merely to force
FiraMono. GVfs is part of the Luciole feature dependencies for Trash and remote
folders; SMB, DNS-SD, secure WebDAV, and preview codecs remain optional
utilities.
