# Mango Dotfiles — Agent Instructions

## Project goal

Build a clean, responsive Arch Linux desktop using MangoWC. The repository
supports two deployment profiles: `coexist` beside an existing i3 installation
and `standalone` for a clean Mango-only installation. Standalone is definitive.

## Established requirements

- MangoWC, dwindle as default, exactly five persistent numbered workspaces,
  and Mango's native workspace overview.
- Waybar with Minimal and Floating layouts; SwayNC notifications and control
  centre; Rofi; wlogout; Luciole; Kitty.
- MPD and rmpc retained.
- Monochrome, Catppuccin, Gruvbox, and Material You themes; Matugen supplies the
  Material You canonical palette.
- Independent wallpaper, recording, clipboard, and utility commands.
- Portals, audio/Bluetooth, clipboard history, screen capture, locking, idle,
  polkit, brightness/media controls, fonts, and icons are accounted for in the
  package design.

## Repository and manifest authority

- `profiles/` is the sole authority for deployment and package manifests.
- `docs/` contains architecture, decisions, and verification notes.
- Maintained application sources will live under `config/`; canonical palettes
  and the single application-template pipeline under `themes/`; user commands
  and shared libraries under `scripts/`. Create these directories only when
  they contain real files.
- Do not create empty or speculative configuration files.
- `backups/live-config/.config/` is a manual snapshot of selected live
  configurations for the user to review and commit. It is never an installer
  source and must not be read by installer or theme code.

## Installation invariants

- Sources in the repository are never the live mutable application config.
- `scripts/install.py` is a one-time file installer, not a deployment
  framework. It copies explicitly listed files into application config
  directories; it creates no persistent installer state, ownership index,
  transaction history, rollback archive, or backup folder.
- Each installer entry declares source, destination by profile, type
  (`maintained` or `rendered`), expected permissions, and optional declarative
  template values. Theme outputs declare `theme_output: true` and are written
  only by the theme renderer, which refreshes them on every install/apply.
- For installer entrypoints, missing destinations are installed, identical
  destinations are skipped, and different existing destinations stop before any
  write. `--force` permits overwriting only the explicitly mapped installer
  destinations. Generated theme outputs are refreshed by the theme renderer.
- Keep generated theme output out of Git and write it only to the specific
  app-owned file path that consumes it.
- Preserve application-owned data and state, including Luciole `settings.toml`
  and existing MPD/rmpc configuration, server, library, and state in coexist.
- Do not deploy entire MPD directories or whole app directories. Never use
  broad `rsync --delete`. The only recursive mirror is `scripts/backup`, with
  per-application deletion confined to `backups/live-config/.config/`.
- Do not create a Mango Dotfiles XDG state directory. Normal application
  configuration belongs in `$XDG_CONFIG_HOME`; generated app colors and the
  active theme preference are ordinary config files.
- Validate and reject all targets inside i3, Polybar, Picom, or Dunst
  configuration namespaces.
- Installation must be safely rerunnable and must never touch arbitrary files
  outside its declared destinations.

## Profiles and coexistence

- Mango uses `~/.config/mango/` in both profiles.
- Standalone uses conventional `~/.config/waybar`, `~/.config/rofi`, and
  `~/.config/kitty` paths.
- Coexist writes a dedicated `~/.config/waybar/mango/` subtree and named
  `rofi/mango.rasi` and `kitty/mango.conf` entrypoints, preserving ordinary
  user Waybar, Rofi, and Kitty configuration. Its optional Kitty include is
  read-only.
- Only genuine collisions use a named alternate config file or explicit
  documented path in coexist.
- Never globally replace `XDG_CONFIG_HOME`; avoid unnecessary per-app XDG
  overrides and permanent wrappers.
- i3 keeps Dunst unchanged. In coexist and standalone, Mango starts the
  packaged SwayNC user service so SwayNC owns
  `org.freedesktop.Notifications`; the service's
  `PartOf=graphical-session.target` stops it with Mango. Do not start SwayNC
  directly, add a D-Bus override, or leave either daemon running in the wrong
  session.
- The current installer integrates Mango, Waybar, SwayNC, Rofi, Kitty, and
  Luciole. Luciole is required in standalone and optional in coexist; install
  its declarative `config.toml` and generated `colors.toml`, but never its
  GUI-owned `settings.toml`. Do not create wlogout or rmpc config directories
  merely because their templates exist under `themes/templates/apps/`.
- Install only the desktop-specific Mango portal override, with the complete
  packaged fallback and wlr capture policy plus Luciole FileChooser. Do not
  overwrite the generic user `portals.conf`.
- Never modify existing i3 or Dunst configuration.

## Theme architecture

- Use one validated canonical semantic palette and exactly one application
  template pipeline. The current installer emits theme output for Mango,
  Waybar, SwayNC, Rofi, Kitty, and Luciole; templates for deferred applications
  stay in Git until those integrations are activated.
- Static palettes and Matugen output must satisfy the same schema. Matugen
  generates the canonical palette, not app-specific final files.
- Canonical colors are opaque `#RRGGBB`; opacity is separate. Adapters convert
  colors to CSS, Mango `0xRRGGBBAA`, RASI, TOML, and other app formats.
- The active theme and optional wallpaper reference live in the ordinary
  `$XDG_CONFIG_HOME/mango/theme.toml` file. Wallpaper images remain user-owned
  and are referenced, not copied.
- Runtime commands and helper modules are installed as ordinary files under
  `$XDG_CONFIG_HOME/mango/cli`. Their version-controlled sources stay under
  `scripts/` and the installer copies them, with the runtime manifest, palettes,
  and the six used templates, into that tree. Never execute the installed
  command from the Git checkout, never symlink it to the checkout, and never
  install it into `~/.local/bin` or `~/.local/share`. The installed runtime is
  self-contained and creates no persistent management state. No
  canonical-palette snapshot, selection JSON, ownership index, or transaction
  directory is kept in `$XDG_STATE_HOME`.

## Packages and safety

- Prefer official Arch packages. Record official packages and AUR packages
  separately, with explicit feature dependencies and package provenance.
- Never silently bootstrap an AUR helper. Any AUR build is reviewed, performed
  unprivileged, and installed only after explicit selection.
- Never uninstall packages automatically or enable system services without
  explicit user approval.
- Do not modify the live desktop, files outside this repository, or `~/dotfiles`
  unless the user explicitly authorizes a specific action.
- Never overwrite existing files or remove user data/application state without
  explicit authorization and a recoverable Git or temporary backup outside the
  managed destination.

## Quality and workflow

- Read `AGENTS.md`, `MANGOWC_PLAN.md`, and the relevant architecture/decision
  docs before work. Work only on the requested task.
- Verify application options against current official documentation; never
  invent CLI flags. Prefer native app features and Waybar modules.
- Keep the design modular and practical; avoid duplicate sources of truth,
  speculative fragments, and endless CSS overrides.
- Validate every requested change. Report changed files, evidence, unresolved
  issues, and implementation risks.
