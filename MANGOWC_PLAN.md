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
   Polybar, Picom, or Dunst configuration. Dunst is the sole notification
   provider; SwayNC is deferred/optional until primary-bus session switching
   is proven safe.
2. **standalone** — clean Mango-only deployment using normal XDG paths and
   normal application discovery wherever possible.

Mango config is in `~/.config/mango/` in both profiles. Waybar, SwayNC,
wlogout, and Luciole use their conventional XDG locations in both profiles.
Rofi and Kitty may need named coexist config files because i3 may use their
normal configurations. Coexist rmpc must preserve the existing config, MPD
server, music directory/library, working theme, and state; only an explicit
theme file may be passed when testing Mango's theme. Standalone uses normal
rmpc config and theme discovery.

Application sources and destinations are separate. Deploy maintained files as
managed file-level copies into real app config directories; do not symlink
directories. Keep app-generated preferences and data in their normal app
directories. Preserve Luciole `settings.toml`. Map individual MPD config files
only; never deploy an MPD directory. Theme output is generated separately from
sources and never written into Git directories.

The `profiles/` directory is the only authority for deployment and package
manifests. Every managed file records its source, per-profile destination,
maintained/rendered/generated type, expected permissions, and whether it is
user-mutable. Theme outputs use an explicit `theme_output: true` declaration
and never a persistent ownership record.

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
- Detect destination changes before writing; report local modifications and do
  not overwrite silently.
- Do not create persistent installer or theme ownership indexes, transaction
  history, rollback archives, or backup folders. Git commits and temporary,
  untracked development backups are sufficient.
- Deploy only explicitly listed files; no broad recursive deletion/sync.
- Never remove app state, user data, or packages automatically.
- Provide plan/dry-run, dependency checks, conflict review, native validation,
  and post-deploy verification before destructive-capable operations exist.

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

Current milestone: Task 004, Waybar desktop bar. Mango sources live under
`config/mango/`; Waybar sources live under `config/waybar/`; manifests remain
authoritative in `profiles/`. Mango starts the Minimal Waybar once per session.
Floating is an alternate entry point selected manually. The file deployment
prototype remains scoped to Mango and temporary XDG roots; no files have been
deployed to live configuration paths.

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
Local Matugen is not installed; its exact 4.2.0 output and app-specific formats
remain runtime acceptance checks. Task 006C removes theme ownership,
transactions, rollback, and XDG state; theme selection now uses
`~/.config/mango/theme.toml` and the runtime stays in this repository. The
remaining temporary-root deployer still retains an installer-only index until
Task 006D replaces that framework; it must never claim theme outputs.

Remaining milestones must verify portal priorities, notification-provider
activation/switching, rmpc theme
paths, and the future weather, extras, and power integrations before those
features are configured.
