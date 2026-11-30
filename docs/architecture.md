# Architecture

## Scope and repository layout

The repository stores maintained source files, schemas, templates, and profile
manifests. It is never an application's live mutable config tree. The
project-owned top-level directories are:

| Directory | Responsibility |
| --- | --- |
| `profiles/` | Sole source of truth for profile definitions, the per-file deployment map, and package catalog. |
| `config/` | Maintained application configuration sources for Mango, Waybar, and profile-aware Rofi/Kitty entry points. |
| `themes/` | Canonical palette schema and inputs, Matugen adapter settings, and the single application template tree. |
| `scripts/` | Deployment prototype, app validators, `mango-theme.py`, and its shared theme library. |
| `tests/` | Non-destructive checks, including temporary-root deployment tests. |
| `docs/` | Architecture, decisions, research sources, and verification records. |

Use `config/<app>/` for
maintained application files, `themes/palettes/` for canonical static palettes,
`themes/templates/apps/` for the single app-template set, and `scripts/` plus
`scripts/lib/` for user commands and shared code. Do not create empty/speculative
configuration files or duplicate manifests outside `profiles/`.

## Deployment model

`profiles/deployment-map.yaml` is authoritative for every file and typed merge
operation the future installer may manage. It maps repository-relative
maintained/template inputs to explicit file destinations for each profile. It
does not map whole directories.
The installer copies files to real application config directories; it never
uses a directory symlink and never makes the repository the running config.

Each file mapping declares source path, profile destination(s), file type
(`maintained`, `rendered`, `generated`), owner, expected permissions, and
whether the destination is user-mutable. Entries with `source-pending` are
future interfaces whose files are not present yet. They are not license to
create empty files. Runtime state, app-created preferences, and user data are
not managed files.

Destinations use explicit root URIs (`xdg_config://`, `xdg_data://`,
`xdg_state://`, `xdg_cache://`) resolved through their matching XDG environment
variable with the standard `$HOME` default. No managed destination embeds a
literal home path. Duplicate destinations are rejected within the selected
profile. A mutually exclusive provider can share a path only when its group is
declared and exactly one provider is selected.

### Profile differences

**coexist** runs Mango sequentially alongside i3 under the user's existing
account. It leaves i3, Polybar, Picom, and Dunst configuration untouched.
Mango lives under `~/.config/mango/`. Waybar, SwayNC, wlogout, and Luciole use
their standard XDG directories in both profiles. Only genuine collisions use
named per-file destinations: Rofi config in `~/.config/rofi/mango.rasi`, Kitty
config in `~/.config/kitty/mango.conf`, with documented explicit config paths
from Mango bindings. Existing i3 invocations retain their ordinary discovery.

Coexist must preserve the installed user's MPD and rmpc connection, music
directory/library, database, state, config, and working theme. It does not copy
any MPD or rmpc config. Theme testing can pass rmpc its supported `--theme`
file path, while using the normal existing rmpc config. No wrappers or global
`XDG_CONFIG_HOME` are introduced.

**standalone** copies managed files to conventional XDG locations and relies on
normal app discovery: Mango, Waybar, SwayNC, Rofi, Kitty, Luciole, rmpc, and
explicit MPD config files under their respective `~/.config/<app>/` paths.
This is the definitive target. Any existing destination is subject to the
installer hash/backup/conflict rules; “standalone” does not imply permission to
erase pre-existing data.

| App | Standalone destination/discovery | Coexist behavior |
| --- | --- | --- |
| MangoWC | `~/.config/mango/config.conf`, normal discovery; package provides `mango.desktop` session entry. | Same namespace; no i3 config changes. Shared main config imports `launch.conf`; one maintained launch template renders the selected profile's Waybar autostart plus Rofi/Kitty commands. |
| Waybar | `~/.config/waybar/config.jsonc`, module file(s), CSS. | `~/.config/waybar/mango/` with explicit `--config` and `--style`; ordinary user Waybar files are untouched. Each rendered entry point includes the home-resolved absolute path to the copied module definitions. |
| SwayNC | `~/.config/swaync/config.json`, `style.css`; package-default activation. | Optional/deferred package and configuration. Dunst is the only coexist provider; do not run SwayNC on the shared user bus until switching tests pass. |
| wlogout | `~/.config/wlogout/` explicit files. | Same XDG directory; no known collision with the existing i3 stack. |
| Luciole | `~/.config/luciole/config.toml`, generated palette `colors.toml`; app-written `settings.toml` remains app-owned. | Same XDG directory. Copy only `config.toml` and generated palette if clear ownership is established; preserve `settings.toml`, state, bookmarks, and data. |
| Rofi | `~/.config/rofi/config.rasi`, normal discovery. | `~/.config/rofi/mango.rasi`; launch Mango's Rofi with documented `-config`. Theme imports/generated files remain file-level copies under the Rofi config directory. |
| Kitty | `~/.config/kitty/kitty.conf`, normal discovery. | `~/.config/kitty/mango.conf`; launch with documented `--config`. Include the conventional user `kitty.conf` when present, omit it when absent, then import generated colors; rerun deployment after creating it. Includes/generated colors remain under Kitty's actual config directory. Preserve graphics protocol support. |
| rmpc | `~/.config/rmpc/config.ron` plus `~/.config/rmpc/themes/<name>.ron`; normal discovery. | Do not deploy config. Preserve all existing MPD/rmpc settings. Pass `--theme <explicit-file>` only when testing a generated theme. |
| MPD | Only explicit config file(s), initially `~/.config/mpd/mpd.conf`; never directory deployment. | No MPD file is deployed; retain existing service, config, music library, and state. |
| Dunst | Not part of standalone target. | Existing user package/config remains untouched and is selected while i3 is active. |

Documented options are not runtime proof. Mango import syntax and parser check
are upstream-documented. Waybar's Mango modules, Waybar absolute include path
rendering, wlogout config layout, portal precedence, notification service
switching, and package behavior still require acceptance tests.

### Waybar entry point

Waybar supports a top-level `include`, but the shared module file must not rely
on resolving a relative include from the entry-point's directory. The source
entry points are templates. Rendering replaces `@WAYBAR_MODULES_CONFIG@` with
the target user's absolute path, JSON-string encoded (including escaping of
quotes, backslashes, and control characters). The module path is selected per
profile: coexist uses `~/.config/waybar/mango/modules.jsonc`; standalone uses
`~/.config/waybar/modules.jsonc`.

Coexist deliberately uses a named subtree, because an ordinary user Waybar
configuration is a genuine collision and must remain untouched:
`~/.config/waybar/mango/config.jsonc`,
`~/.config/waybar/mango/config.floating.jsonc`,
`~/.config/waybar/mango/modules.jsonc`, and
`~/.config/waybar/mango/style.css`. Standalone uses the conventional four
paths directly under `~/.config/waybar/`. The stylesheet keeps its relative
`@import "generated/colors.css"`, so the theme renderer writes
`waybar/mango/generated/colors.css` in coexist and
`waybar/generated/colors.css` in standalone.

Layout geometry stays in each entry point; module order and settings are
shared. Minimal is the default: the rendered `launch.conf` contains exactly
one profile-selected `exec_once` command. Coexist starts
`waybar --config .../waybar/mango/config.jsonc --style .../waybar/mango/style.css`;
standalone starts plain `waybar` using the conventional paths. Floating is not
started automatically and remains independently selectable with an explicit
`--config`. The installed Waybar 0.16.0 manual documents that the including
file takes precedence over included values. Include resolution, JSONC syntax,
startup selection, and profile paths are statically checked; final GTK and bar
behavior needs a graphical check.

## Notifications and session integration

Dunst and SwayNC both provide `org.freedesktop.Notifications`. Dunst's current
FAQ documents the per-user override directory
`$XDG_DATA_HOME/dbus-1/services/` (default `~/.local/share/dbus-1/services/`)
and selecting a service descriptor there. SwayNC's upstream activation file
declares the same well-known name and `SystemdService=swaync.service`; Arch's
Dunst package ships `org.knopwob.dunst.service` and a user unit. A link switch
alone is insufficient because the user D-Bus/systemd manager may outlive both
graphical sessions and a daemon may already own the name.

### Conditions for enabling coexist SwayNC

Coexist switching is not implemented. Dunst remains the only notification
provider on the shared user bus. SwayNC is excluded from required coexist
packages and deferred as an optional test until the target Arch acceptance
tests pass. Do not create a user D-Bus activation override or run SwayNC against
the shared bus. The previous synthetic descriptor probe was inconclusive and
does not justify switching.

Before enabling coexist SwayNC, test the actual packaged Dunst and SwayNC
descriptors on target Arch's D-Bus broker and persistent systemd user manager.
Keep the user manager alive while simulating i3 → Mango → i3. At each edge
confirm:

- old process stops and relinquishes `org.freedesktop.Notifications`;
- the user override resolves to the selected package descriptor;
- D-Bus re-reads the selected descriptor and activates the selected provider;
- `NameHasOwner`, `GetConnectionUnixProcessID`, executable path, and systemd
  unit all agree;
- exactly one daemon owns the name;
- stopping Mango restores Dunst selection and no stale SwayNC activation starts
  in i3, including when the first notification is sent after session change.

An initial private-bus synthetic test did not verify descriptor switching or
provider ownership. It is inconclusive about the real Arch broker. No user
activation file or daemon is changed by this architecture task.

## Portals and environment

Mango's current official portal guide specifies a user override at
`~/.config/xdg-desktop-portal/mango-portals.conf`, retaining the packaged system
fallback. It documents `xdg-desktop-portal-wlr` for screen sharing and a
`default=gtk` fallback with Screencast/Screenshot mapped to `wlr`. Mango's
current docs explicitly say Mango propagates `WAYLAND_DISPLAY` and
`XDG_CURRENT_DESKTOP` automatically; do not add obsolete manual
`dbus-update-activation-environment` commands.

Luciole's current FileChooser guide requires its installed portal registration
file and D-Bus service, plus `xdg-desktop-portal`. Add
`org.freedesktop.impl.portal.FileChooser=luciole;gtk` to the existing
Mango-specific user portal config only when the installed Luciole package
registers those files. Preserve `default=gtk`, wlr screen-capture entries, and
all other existing portal preferences. Do not replace global portal config or
add `xdg-desktop-portal-umbriel` as a generic Luciole dependency. If an existing
user Mango portal override exists, merge the single FileChooser preference
after conflict review and backup.

## Theme architecture

There is exactly one application template tree at `themes/templates/apps/`
and one renderer in `scripts/lib/theme.py`. Static inputs and normalized
Matugen output validate against `themes/palette.schema.json` before passing
through the same renderer. The implementation and palette details are
documented in [the canonical theme guide](theme-system.md). Generated files
are rendered to explicit manifest destinations and never into Git.

### Canonical palette and output locations

Colors are opaque `#RRGGBB`; opacity is stored separately. The schema rejects
unknown fields. Friendly roles such as background, foreground, accent and
border are adapter aliases, not duplicate palette values. Matugen supplies
standard dark Material roles; the normalizer deterministically derives the
additional utility roles. Exact roles, static palette sources, application
adapters, and generated application config paths are maintained in
[`theme-system.md`](theme-system.md). The renderer uses atomic writes to
ordinary config files; manifest entries opt in with `theme_output: true` and
are never claimed by the installer ownership index.

### Mango launch include

The shared `config.conf` imports `~/.config/mango/launch.conf` with Mango's
documented `source` directive. One maintained `launch.conf.in` supplies the
Rofi and Kitty launch-command template; rendering selects only the command
values for the active profile. Coexist commands point Rofi to
`~/.config/rofi/mango.rasi` and Kitty to `~/.config/kitty/mango.conf`.
Standalone commands are plain `rofi` and `kitty`, preserving normal discovery.
The included launch file is profile-rendered, while the main compositor config
and command source remain shared. Mango documents source imports, optional
imports, path forms, and variable sharing across imported files; parser-check
the actual include chain before deployment.

The maintained Mango sources are `config/mango/config.conf`,
`config/mango/config.d/{settings,layout,keybinds}.conf`, and
`config/mango/launch.conf.in`. They map to `xdg_config://mango/` and are copied
individually by the prototype. Both profiles use the same main config and
components; `launch.conf` is rendered from manifest profile values, and the
Rofi/Kitty entrypoint templates are rendered from manifest profile
placeholders. Coexist deploys explicit named `rofi/mango.rasi` and
`kitty/mango.conf` files and points its launch commands at them; standalone
deploys the conventional `rofi/config.rasi` and `kitty/kitty.conf` and renders
plain `rofi` and `kitty` invocations. The coexist Kitty entrypoint includes the
user's `kitty.conf` only when it resolves to a regular file at render time; a
final symlink to a regular file is accepted, while dangling symlinks and
directories are rejected. Otherwise the include is omitted, and a later
deployment adds it after the file is created. The entrypoints are
installer-owned; the imported color snippets are separate, explicitly
declared theme outputs and never installer-owned. The prototype permits
mutation only in a dedicated temporary root; it refuses live-home roots.

The project-validated baseline is Mango 0.19.5 or newer. The installed
0.19.5 parser accepts both profile import chains with
`toggleworkspaceoverview,all`; this native workspace overview includes empty
tags. Runtime testing of workspace selection and window dragging remains a
manual session check. `enteroverview` is the separate ordinary window overview
and is not used for this requirement.

Theme selection and an optional wallpaper reference live in the ordinary
`~/.config/mango/theme.toml` file. Wallpaper images remain wherever the user
stores them; the selection records a path. Setting wallpaper and selecting a
theme are separate actions. No canonical-palette snapshot, selection JSON,
ownership index, or transaction history is stored in XDG state.

## Package architecture

`profiles/packages.yaml` is the only package catalog. It separates required
core runtime, required applications, feature-specific dependencies, optional
utilities, official Arch packages, and AUR packages. Official packages are
preferred. At research time `mangowm`, Waybar, SwayNC, Rofi, Kitty, Matugen,
rmpc, portal packages, Wayland utilities, and supporting fonts/icons are in
official Arch repositories. Current Arch sources are linked below. Upstream
Luciole documents AUR `luciole-git`; `wlogout` is also AUR-only according to
ArchWiki. Both are explicit AUR exceptions until official packages appear.
SwayNC is required for standalone but excluded from coexist's required package
set; Dunst remains coexist's sole notification provider until switching passes
the acceptance tests. Matugen is required for complete standalone because
Material You is committed.

The AUR process is explicit: do not bootstrap an AUR helper; fetch the AUR
PKGBUILD/.SRCINFO, inspect the build recipe and source URLs/checksums, build
with `makepkg` as an unprivileged user in a clean build directory, inspect the
result, and install only after the user selects it. Never run `makepkg` as root.
An already-installed helper can be used only if the user explicitly chooses it.
The future installer reports missing packages; it never removes packages or
enables system services automatically.

Required package groups account for compositor/session, desktop apps, portals
and GTK fallback, audio (PipeWire/Pulse compatibility/WirePlumber), Bluetooth,
clipboard history, wallpaper, screenshot/recording, lock/idle, polkit, media
and brightness control, icons/fonts, and Matugen. Hardware-specific packages
and optional helpers remain optional. Portal priorities and system service
activation are reported, not changed globally.

## Installer safety architecture

The future installer consumes a profile, file map, and package catalog. Before
deploying a managed copy it will:

1. Validate source file presence/type, target containment, protected paths,
   duplicate targets, permissions, and explicit output declarations.
2. Detect destination changes before writing. A destination that differs from
   the expected source or reviewed baseline is a user modification; stop and
   show a conflict instead of silently replacing it.
3. Never silently overwrite. If the user explicitly authorizes a replacement,
   use a recoverable Git commit or a temporary untracked backup outside the
   managed destination.
4. Do not create persistent ownership indexes, transaction history, rollback
   archives, or installer backup folders.
5. Copy only explicit listed files. Never recurse into an app directory and
   never use broad `rsync --delete`.
6. Never delete unrelated app state, user data, or packages.

Protected roots are validated both as path components and resolved paths;
destinations inside `i3`, `polybar`, `picom`, or `dunst` namespaces are rejected.
Rendered placeholder and launch XDG references share one grammar. Traversal,
symlinked managed destinations or ancestors, unsupported encodings, unresolved
tokens, and resolved roots containing spaces, quotes, or other characters that
cannot be inserted unquoted are rejected during planning before writes. The
read-only coexist Kitty user include is the sole exception: a final symlink to a
regular file is accepted, including a dotfiles target outside the XDG root;
dangling symlinks, directories and symlinked ancestors are rejected. The
current temporary-root deployer prototype still writes an installer-only index
under `$XDG_STATE_HOME/mango-dotfiles/installer/` for its disposable test
roots; Task 006D replaces that framework. Theme rendering creates no state
directory and never uses that index. This architecture does not implement
live installer operations.

## Scripts

When implemented, user-facing wallpaper, recording, clipboard, and utility
commands live under `scripts/` and share code through `scripts/lib/`. Scripts
check their dependencies, accept explicit paths/options, and do not own app
config. Keep the script set small and use native compositor/app functions first.

## Current research and verification

Checked 2026-11-29. Package availability is time-sensitive; recheck before
implementation.

| Area | Verified source and facts |
| --- | --- |
| Mango package/session/config | [Arch package](https://archlinux.org/packages/extra/x86_64/mangowm/), [package files](https://archlinux.org/packages/extra/x86_64/mangowm/files/), [upstream config basics](https://github.com/mangowm/mango/wiki/basics), [TOML/import details](https://github.com/mangowm/mango/blob/main/docs/configuration/toml.md), [upstream portal guide](https://github.com/mangowm/mango/blob/main/docs/configuration/xdg-portals.md). Upstream documents `source=`, `source_optional=`, variable sharing across imports, and `mango -c <file> -p`; the real include chain and packaged session lifecycle still need runtime verification. |
| Waybar | [Arch package](https://archlinux.org/packages/extra/x86_64/waybar/), [upstream manual](https://github.com/Alexays/Waybar/blob/master/man/waybar.5.scd.in), [Mango configuration basics](https://github.com/mangowm/mango/wiki/basics). Local package is 0.16.0-3; its packaged man pages document JSONC includes, Mango workspace/layout modules, workspace click actions, and the native app modules used here. Both rendered profile paths are statically checked; GTK imports and visual behavior need a graphical check. |
| SwayNC and Dunst | [SwayNC activation descriptor](https://github.com/ErikReider/SwayNotificationCenter/blob/main/services/dbus/org.erikreider.swaync.service.in), [Arch SwayNC package](https://archlinux.org/packages/extra/x86_64/swaync/), [Arch SwayNC manual](https://man.archlinux.org/man/swaync.1.en), [Dunst FAQ](https://dunst-project.org/documentation/faq/), [Dunst Arch package files](https://archlinux.org/packages/extra/x86_64/dunst/files/). Both claim the standard notifications name. SwayNC descriptor ties to `swaync.service`; Dunst FAQ documents the user D-Bus override location and service selection. Actual persistent-user-manager switching has not been tested. |
| D-Bus activation | [D-Bus daemon manual](https://dbus.freedesktop.org/doc/dbus-daemon.1.html). User `$XDG_DATA_HOME/dbus-1/services` precedes system service directories; first matching service wins; user-bus implementations monitor service directories subject to implementation behavior. Reload/activation must be tested on Arch's active broker/systemd setup. |
| Portals | [Mango portal guide](https://github.com/mangowm/mango/blob/main/docs/configuration/xdg-portals.md), [Luciole FileChooser guide](https://docs.noctalia.dev/luciole/file-picker/), [ArchWiki portal](https://wiki.archlinux.org/title/XDG_Desktop_Portal). Mango has a per-session user preference file and auto-propagates env; Luciole supports a FileChooser preference merged into existing portal settings. |
| Luciole | [Config](https://docs.noctalia.dev/luciole/configuration/), [settings/state paths](https://docs.noctalia.dev/luciole/settings/), [Arch install guide](https://docs.noctalia.dev/luciole/installation/), [official Luciole palette template](https://github.com/noctalia-dev/noctalia/blob/main/assets/templates/luciole/colors.toml). `config.toml` is declarative; UI writes `settings.toml`; palette is `colors.toml`; state paths are separate. AUR package currently documented as `luciole-git`. |
| rmpc | [Config](https://rmpc.mierak.dev/configuration/), [theme path precedence](https://rmpc.mierak.dev/configuration/theme/), [CLI](https://rmpc.mierak.dev/reference/cli-command-mode/), [Arch package files](https://archlinux.org/packages/extra/x86_64/rmpc/files/). Theme path checks config `themes/<name>.ron` variants, then other paths; `--theme` supports an explicit file. rmpc is official Extra. |
| Kitty/Rofi/SwayNC | [Kitty config and invocation](https://sw.kovidgoyal.net/kitty/conf/), [Rofi upstream](https://github.com/davatorium/rofi), [Rofi Arch package](https://archlinux.org/packages/extra/x86_64/rofi/), [SwayNC manual](https://man.archlinux.org/man/swaync.1.en). Documented config selectors support per-invocation isolation. Verify on installed builds. |
| Matugen | [Arch Extra package](https://archlinux.org/packages/extra/x86_64/matugen/), [upstream v4 releases](https://github.com/InioX/matugen/releases), [upstream README](https://github.com/InioX/Matugen). Arch offers 4.2.0-1. The CLI uses `--old-json-output` to select the pre-v4 JSON shape and `--source-color-index 0` to avoid an interactive picker; the parser strictly validates `colors.dark`. Wallpaper setting is disabled in the adapter config. |
| Python YAML parser | [Arch Extra package](https://archlinux.org/packages/extra/x86_64/python-yaml/). Declared as a management-tool dependency because deployment and theme rendering must consume `profiles/deployment-map.yaml` without duplicating its destinations in code. |
| wlogout | [Upstream option table](https://github.com/ArtsyMacaw/wlogout/blob/master/main.c#L1797-L1844), [manual](https://manpages.debian.org/bookworm/wlogout/wlogout.1.en.html). Current upstream implements `-C` and `--css`. The Debian man page spells the long option `-css`, which does not match upstream `getopt_long`; use `-C` or `--css` after checking the selected Arch package's `--help`. |
| Packages | [Arch search](https://archlinux.org/packages/), [Arch package files for Mangowm](https://archlinux.org/packages/extra/x86_64/mangowm/files/), [rmpc](https://archlinux.org/packages/extra/x86_64/rmpc/), [Matugen](https://archlinux.org/packages/extra/x86_64/matugen/), [wf-recorder](https://archlinux.org/packages/extra/x86_64/wf-recorder/), [cliphist](https://archlinux.org/packages/extra/x86_64/cliphist/), [wl-clip-persist](https://archlinux.org/packages/extra/x86_64/wl-clip-persist/), [ArchWiki wlogout entry](https://wiki.archlinux.org/title/List_of_applications/Other). Official packages vs AUR are separated in `profiles/packages.yaml`. |

### Facts versus decisions needing tests

Documentation confirms conventional discovery, documented explicit selectors,
Mango config import/check options, Waybar 0.16.0 module and include syntax,
current portal/environment behavior, Luciole palette/settings paths, rmpc theme
lookup/override, and package sources. Static checks are not live desktop tests.
Waybar geometry, GTK theme imports, and device/service module behavior still
need a graphical session. Portal file registration and merged priority,
notification switching, and application-native rendering also need acceptance
tests. No packages, live paths, or desktop services were changed in this task.
