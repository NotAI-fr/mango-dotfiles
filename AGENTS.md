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

## Deployment invariants

- Sources in the repository are never the live mutable application config.
- Deploy maintained files as managed file-level copies into real application
  config directories. Never use whole-directory symlinks.
- Each managed-file entry declares source, destination by profile, type
  (`maintained`, `rendered`, or `generated`), ownership, expected permissions,
  and user mutability.
- Keep generated theme output out of Git and deploy it only to the specific
  app-owned file path that consumes it.
- Preserve application-owned data and state, including Luciole `settings.toml`
  and existing MPD/rmpc configuration, server, library, and state in coexist.
- Never deploy entire MPD directories; standalone may manage only explicitly
  listed MPD config files.
- Detect destination edits by comparing hashes with the last deployed version.
  Never silently overwrite a user-modified destination.
- Keep unique per-run backup snapshots and a transaction index sufficient for
  exact rollback. Never use broad `rsync --delete` against app directories.
- Validate and reject all targets inside i3, Polybar, Picom, or Dunst
  configuration namespaces.

## Profiles and coexistence

- Mango uses `~/.config/mango/` in both profiles.
- Waybar, SwayNC, wlogout, and Luciole use conventional XDG config paths in
  both profiles.
- Only genuine collisions use a named alternate config file or explicit
  documented path in coexist. Review Rofi, Kitty, and rmpc carefully.
- Never globally replace `XDG_CONFIG_HOME`; avoid unnecessary per-app XDG
  overrides and permanent wrappers.
- Dunst is the only coexist notification provider. SwayNC is optional and
  deferred there until actual Arch activation switching passes acceptance
  tests; it is required in standalone. Never add an unverified D-Bus override.
- Never modify existing i3 or Dunst configuration.

## Theme architecture

- Use one validated canonical semantic palette and exactly one application
  template pipeline for Waybar, SwayNC, Rofi, wlogout, Luciole, Kitty, and rmpc.
- Static palettes and Matugen output must satisfy the same schema. Matugen
  generates the canonical palette, not app-specific final files.
- Canonical colors are opaque `#RRGGBB`; opacity is separate. Adapters convert
  colors to CSS, Mango `0xRRGGBBAA`, RASI, TOML, and other app formats.
- Runtime theme and wallpaper selections live in XDG state. Wallpaper images
  remain user-owned and are referenced, not copied.

## Packages and safety

- Prefer official Arch packages. Record official packages and AUR packages
  separately, with explicit feature dependencies and package provenance.
- Never silently bootstrap an AUR helper. Any AUR build is reviewed, performed
  unprivileged, and installed only after explicit selection.
- Never uninstall packages automatically or enable system services without
  explicit user approval.
- Do not modify the live desktop, files outside this repository, or `~/dotfiles`
  unless the user explicitly authorizes a specific action.
- Never overwrite existing files without a verified backup. Never remove user
  data or application state.

## Quality and workflow

- Read `AGENTS.md`, `MANGOWC_PLAN.md`, and the relevant architecture/decision
  docs before work. Work only on the requested task.
- Verify application options against current official documentation; never
  invent CLI flags. Prefer native app features and Waybar modules.
- Keep the design modular and practical; avoid duplicate sources of truth,
  speculative fragments, and endless CSS overrides.
- Validate every requested change. Report changed files, evidence, unresolved
  issues, and implementation risks.
