# Mango Dotfiles — Project Plan

## Objective

Build a clean, fast, modular Arch Linux desktop around MangoWC. Maintain a
`coexist` profile for development alongside the existing i3 desktop and a
`standalone` profile for a clean Mango-only Arch install. Standalone is the
definitive target.

## Desktop requirements

### Window manager and workspaces

- MangoWC compositor and session integration.
- Dwindle is the default layout.
- Exactly five persistent numbered workspaces.
- Use MangoWC's native workspace overview.
- Preserve application graphics compatibility, including Kitty's graphics
  protocol.

### Desktop applications

- Waybar with Minimal and Floating layouts and native Mango modules where
  available.
- SwayNC for notifications and its control centre.
- Rofi launcher, wlogout, Luciole file manager, Kitty terminal.
- MPD with rmpc retained.
- Polkit authentication agent and XDG portal integration.

### Themes

- Monochrome, Catppuccin, Gruvbox, and Material You.
- Monochrome is the default; Everforest is not supported.
- Matugen is required by the complete standalone configuration and generates
  the canonical Material You palette.
- Exactly one semantic palette schema and one app-template pipeline.
- Application templates cover Waybar, SwayNC, Rofi, wlogout, Luciole, Kitty,
  and rmpc; no duplicated whole app configs per theme.

### User commands

Provide independent commands for wallpaper selection/application, screen
recording, clipboard history, and general utilities. Shared implementation
belongs in libraries rather than copied scripts.

## Deployment architecture

### Profiles

1. **coexist** — Mango development alongside existing i3. Do not modify i3,
   Polybar, Picom, or Dunst configuration. i3 keeps Dunst; Mango starts
   SwayNC through the packaged user service, whose session-target dependency
   stops it when Mango exits.
2. **standalone** — clean Mango-only deployment using normal XDG paths and
   normal application discovery wherever possible.

Mango config is in `~/.config/mango/` in both profiles. Waybar, SwayNC,
wlogout, and Luciole use their conventional XDG locations in both profiles.
Rofi and Kitty may need named coexist config files because i3 may use their
normal configurations. Coexist rmpc must preserve the existing config, MPD
server, music directory/library, working theme, and state; only an explicit
theme file may be passed when testing Mango's theme. Standalone uses normal
rmpc config and theme discovery.

Application sources and destinations are separate. Copy maintained files as
explicit file-level installs into real app config directories; do not symlink
directories. Keep app-generated preferences and data in their normal app
directories. Preserve Luciole `settings.toml`. Map individual MPD config files
only; never deploy an MPD directory. Theme output is generated separately from
sources and never written into Git directories.

The `profiles/` directory is the only authority for installation and package
manifests. Every installer file records its source, per-profile destination,
maintained/rendered type, and expected permissions. Theme outputs use an
explicit `theme_output: true` declaration and are written by the theme
renderer. There is no ownership record, deployment group, status field, or
persistent installer index.

## Palette contract

Canonical opaque colors use `#RRGGBB`; semantic opacity values are separate.
Adapters convert colors to required CSS/RGBA, Mango `0xRRGGBBAA`, RASI, TOML,
Kitty, and rmpc formats. The semantic contract follows Luciole's supported
palette roles and adds semantic status roles where necessary. Static palettes
and Matugen-generated palettes both validate against the same contract.
Matugen custom colors or a documented deterministic mapping supply roles not
provided by Material You defaults.

Store the active theme, profile, and optional wallpaper reference in the
ordinary `~/.config/mango/theme.toml` file. Generated app colors are ordinary
application config files. Do not keep a canonical-palette snapshot, selection
JSON, installer/theme ownership index, transaction history, or backup folder
under `$XDG_STATE_HOME`. Keep wallpaper images at user-owned locations and
store only references. The theme runtime remains in this Git repository.

## Package policy

- Prefer official Arch repository packages and document source/provenance.
- Separate core runtime, applications, feature dependencies, and optional
  utilities. Account for portal/screen sharing, audio/Bluetooth, clipboard
  history, wallpaper, screenshots/recording, locking/idle, polkit,
  brightness/media control, fonts/icons, and Matugen.
- Explicitly classify AUR-only applications. Do not bootstrap an AUR helper;
  inspect PKGBUILD/.SRCINFO and build unprivileged. Never build AUR packages as
  root or install without explicit selection.
- Do not remove packages or enable services automatically.

## Installer safety requirements

- Parse/validate profile paths and enforce protected i3, Polybar, Picom, and
  Dunst namespaces.
- Implement one straightforward, rerunnable `scripts/install.py` with
  `--profile`, `--theme`, `--wallpaper`, `--root`, `--dry-run`, and `--force`.
  Do not add plan/apply/rollback subcommands, transaction IDs, ownership
  hashes, journals, backups, or cross-file transactions.
- Install missing installer entrypoints, skip identical installer entrypoints,
  and stop before any write when a different existing installer entrypoint is
  found. `--force` permits overwriting only declared installer targets.
  Generated theme outputs are refreshed by the theme renderer on success.
- Do not create persistent installer or theme ownership indexes, transaction
  history, rollback archives, or backup folders. Git commits and temporary,
  untracked development backups are sufficient.
- Install only explicitly listed files; no broad recursive deletion/sync.
- Never remove app state, user data, or packages automatically.
- Validate rendered files before writing and use disposable roots for tests.

## Portal and service policy

- Retain Mango's packaged portal preferences and use `xdg-desktop-portal-wlr`
  for supported screen capture; GTK is the normal fallback.
- Add Luciole's FileChooser backend preference only if the installed package
  registers its portal file and D-Bus service. Merge that key into the
  Mango-specific user portal config; preserve other Mango preferences and
  avoid global portal configuration changes.
- Mango currently propagates session environment automatically; do not add
  obsolete manual D-Bus activation-environment commands.
- Do not use `xdg-desktop-portal-umbriel` as a generic Luciole dependency.

## Current milestone and sequence

Current milestone: post-006E Fish shell migration, with the live-configuration
backup command and installed runtime helpers in place. Mango sources live
under `config/mango/`; Waybar sources live under `config/waybar/`;
manifests remain authoritative in `profiles/`. Mango starts the Minimal Waybar
once per session. Floating is an alternate entry point selected manually. The
installer and developer theme renderer run directly from this repository; no
files have been installed to live configuration paths during development. When
the user runs the installer, the self-contained theme command is copied to
`~/.config/mango/cli` as described in the theme guide.

Task 002A verified Mango 0.19.5-1 (`mango 0.19.5(release)`); this is the
minimum supported version. Task 003 adds exact-name output rules, core window
controls, monochrome appearance, and restrained animations. Both profile
import chains are parser-validated. Live monitor activation, workspace preview
interaction, and mouse movement/resizing still require a graphical session
check; do not substitute the ordinary window overview.

Task 004 implements shared Waybar module definitions, Minimal and Floating
layouts, the Mango-native workspace module, and its canonical palette adapter.
Task 005 adds the strict palette schema, three static palettes, Matugen input
normalization, shared app renderer, CLI, and generated output destinations.
The theme renderer now restores distinct source-derived primary and secondary
roles, maps Matugen's documented v4 legacy JSON into the same canonical
palette, and renders Mango, Waybar, Rofi, Kitty, and SwayNC through one
pipeline.
Local Matugen is not installed; a real wallpaper-to-JSON invocation remains
runtime acceptance work, while deterministic fixtures exercise the full
canonical renderer. Task 006C removes theme ownership,
transactions, rollback, and XDG state; theme selection now uses
`~/.config/mango/theme.toml`. Task 006D replaces the remaining deployment
framework with a one-time installer. The installed theme switcher copies its
runtime into `~/.config/mango/cli`; theme output covers Mango, Waybar, Rofi,
Kitty, and SwayNC. There is no installer
state, ownership index, transaction, or rollback command. Task 006E adds the
separate `scripts/backup` mirror for selected live configurations under
`backups/live-config/.config/`; it is not part of installation. Snapshot-only
mode does not stage, commit, or push; the opt-in `--publish` path uses strict
preflight checks and only publishes the snapshot. The Fish migration installs
the maintained shell files and the backup helper under `~/.config/fish` and
`~/.config/mango/cli`.

Remaining milestones must verify portal priorities, live notification-provider
hand-back, rmpc theme paths, and the future weather, extras, and power
integrations before those features are configured.
