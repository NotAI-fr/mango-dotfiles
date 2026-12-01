# Architecture

## Scope and repository layout

The repository stores maintained source files, schemas, templates, and profile
manifests. It is never an application's live mutable config tree. The
project-owned top-level directories are:

| Directory | Responsibility |
| --- | --- |
| `profiles/` | Sole source of truth for profile definitions, the per-file installation map, and package catalog. |
| `config/` | Maintained application configuration sources for Mango, Waybar, and profile-aware Rofi/Kitty entry points. |
| `themes/` | Canonical palette schema and inputs, Matugen adapter settings, and the single application template tree. |
| `scripts/` | One-time installer, app validators, developer `mango-theme.py`, installed runtime sources (`mango`, `lib/theme_switcher.py`), and shared theme/config libraries. |
| `tests/` | Non-destructive checks, including disposable-root installation tests. |
| `docs/` | Architecture, decisions, research sources, and verification records. |

Use `config/<app>/` for
maintained application files, `themes/palettes/` for canonical static palettes,
`themes/templates/apps/` for the single app-template set, and `scripts/` plus
`scripts/lib/` for user commands and shared code. Do not create empty/speculative
configuration files or duplicate manifests outside `profiles/`.

## Installation model

`profiles/deployment-map.yaml` is authoritative for the one-time installer's
file map. It maps repository-relative maintained/template inputs to explicit
file destinations for each profile. It does not map whole directories and it
contains no ownership, status, deployment-group, backup, or transaction data.
The installer copies files to real application config directories; it never
uses a directory symlink and never makes the repository the running config.

Each file mapping declares source path, profile destination, file type
(`maintained` or `rendered`), expected permissions, and optional declarative
template values. Theme outputs add `theme_output: true`; they are written by
the shared theme renderer, not treated as installer entrypoints. There are no
`source-pending` entries: every declared source exists in Git. Runtime state,
app-created preferences, and user data are not installer files.

Destinations use explicit `xdg_config://` URIs resolved through
`XDG_CONFIG_HOME` with the standard `$HOME/.config` default. No managed
destination embeds a literal home path. Duplicate destinations are rejected
within the selected profile. `--root` maps a disposable test root to
`<root>/config`, `<root>/data`, `<root>/state`, and `<root>/cache`; only
application config paths are written.

### Profile differences

**coexist** runs Mango sequentially alongside i3 under the user's existing
account. It leaves i3, Polybar, Picom, Dunst, and ordinary user application
configuration untouched. Mango lives under `~/.config/mango/`. Waybar uses a
dedicated `~/.config/waybar/mango/` subtree because an ordinary Waybar config
is a genuine collision. Rofi uses `~/.config/rofi/mango.rasi` and Kitty uses
`~/.config/kitty/mango.conf`, with documented explicit config paths from Mango
bindings. Existing i3 invocations retain their ordinary discovery.

Coexist must preserve the installed user's MPD and rmpc connection, music
directory/library, database, state, config, and working theme. It does not copy
any MPD or rmpc config. Theme testing can pass rmpc its supported `--theme`
file path, while using the normal existing rmpc config. No wrappers or global
`XDG_CONFIG_HOME` are introduced.

**standalone** copies the currently integrated files to conventional XDG
locations and relies on normal discovery: Mango, Waybar, SwayNC, Rofi, Kitty,
and Luciole under their respective `~/.config/<app>/` paths. wlogout, rmpc, and
MPD are not installed by the current one-time installer. This is the definitive
target direction, but “standalone” does not imply permission to erase
pre-existing data: differing destinations stop before any write.

| App | Standalone destination/discovery | Coexist behavior |
| --- | --- | --- |
| MangoWC | `~/.config/mango/config.conf`, normal discovery; package provides `mango.desktop` session entry. | Same namespace; no i3 config changes. Shared main config imports `launch.conf`; one maintained launch template renders the selected profile's Waybar and SwayNC autostarts plus Rofi, Kitty, wallpaper-picker, and theme-picker commands. |
| Waybar | `~/.config/waybar/config.jsonc`, module file(s), CSS. | `~/.config/waybar/mango/` with explicit `--config` and `--style`; ordinary user Waybar files are untouched. Each rendered entry point includes the home-resolved absolute path to the copied module definitions. |
| SwayNC | `~/.config/swaync/config.json`, `style.css`, and generated `generated/colors.css`; Mango starts the packaged user service and binds Super+N. | Same files and startup; i3 continues to start Dunst directly. The packaged `swaync.service` is session-scoped and does not run in i3. |
| wlogout | Not installed by the current one-time installer; future `~/.config/wlogout/` sources and template only. | Deferred; no directory is created. |
| Luciole | `~/.config/luciole/config.toml` plus generated `~/.config/luciole/colors.toml`; app-written `settings.toml` remains app-owned. | Package optional when i3 keeps its existing file manager, but the same base config and palette are prepared; neither touches `settings.toml`, state, bookmarks, or data. |
| Rofi | `~/.config/rofi/config.rasi`, normal discovery. | `~/.config/rofi/mango.rasi`; launch Mango's Rofi with documented `-config`. Theme imports/generated files remain file-level copies under the Rofi config directory. |
| Kitty | `~/.config/kitty/kitty.conf`, normal discovery. | `~/.config/kitty/mango.conf`; launch with documented `--config`. Include the conventional user `kitty.conf` when present, omit it when absent, then import generated colors; rerun the installer after creating it. Includes/generated colors remain under Kitty's actual config directory. Preserve graphics protocol support. |
| rmpc | Not installed by the current one-time installer; template only. | Do not install config. Preserve all existing MPD/rmpc settings. |
| MPD | Not installed by the current one-time installer. | No MPD file is installed; retain existing service, config, music library, and state. |
| Dunst | Not part of standalone target. | Existing user package/config remains untouched and is selected while i3 is active. |

Documented options are not runtime proof. Mango import syntax and parser check
are upstream-documented. Waybar's Mango modules, Waybar absolute include path
rendering, wlogout config layout, Luciole config/validation and palette reload,
portal precedence and registration, live notification ownership across session
changes, and package behavior still require acceptance tests.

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
one Waybar `exec_once` command. Both profiles start SwayNC once through the
packaged user service and bind Super+N to its panel. Coexist starts
`waybar --config .../waybar/mango/config.jsonc --style
.../waybar/mango/style.css`;
standalone starts plain `waybar` using the conventional paths. Floating is not
started automatically and remains independently selectable with an explicit
`--config`. The installed Waybar 0.16.0 manual documents that the including
file takes precedence over included values. Include resolution, JSONC syntax,
startup selection, and profile paths are statically checked; final GTK and bar
behavior needs a graphical check.

## Notification provider ownership

Arch installs two D-Bus service descriptors that claim the same well-known
name, `org.freedesktop.Notifications`:

- `/usr/share/dbus-1/services/org.knopwob.dunst.service`
  (`Exec=/usr/bin/dunst`, `SystemdService=dunst.service`);
- `/usr/share/dbus-1/services/org.erikreider.swaync.service`
  (`Exec=/usr/bin/swaync`, `SystemdService=swaync.service`).

Both packaged user units are `Type=dbus`, declare
`BusName=org.freedesktop.Notifications`, and are `PartOf=graphical-session.target`.
D-Bus permits exactly one owner for a well-known name, and systemd will not run
a second `Type=dbus` unit for that same bus name. Duplicate activatable
descriptors therefore cannot select a provider reliably: which descriptor the
broker scans first is not a session policy. This configuration never relies on
that ordering.

i3 continues to start `/usr/bin/dunst` directly from its existing
`~/.config/i3/modules/startup.conf`. That file is untouched. The Dunst process
is in the i3 session scope, so it exits when the i3 session ends. The packaged
SwayNC unit also has `ConditionEnvironment=WAYLAND_DISPLAY`, so a stray D-Bus
activation in an X11-only i3 session is skipped rather than starting SwayNC
there.

In both profiles Mango activates the session target and then restarts
the packaged service:

```
exec_once=sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE; systemctl --user start mango-session.target; systemctl --user stop dunst.service 2>/dev/null || true; systemctl --user restart swaync.service'
```

Mango imports the session environment, starts `mango-session.target` (which
`BindsTo=graphical-session.target`), and stops `graphical-session.target` when
Mango exits. The launch command imports the Wayland and
desktop variables again from its own inherited environment and starts
`mango-session.target` synchronously before touching either notification
service, because Mango's initial `systemctl import-environment` is asynchronous
and `swaync.service` has `ConditionEnvironment=WAYLAND_DISPLAY`. It then stops
any stale, D-Bus-activated `dunst.service` and restarts `swaync.service`.
Restarting, rather than starting, replaces a service left from an earlier
session so it reattaches to this session's Wayland display. Because the unit is
`PartOf=graphical-session.target`, the target stop stops SwayNC. SwayNC is also
a Wayland client and exits when its compositor connection closes. No D-Bus link
override, global Dunst disable, direct `exec_once=swaync`, custom service, or
activation-order dependency is used. Super+N remains
`swaync-client --toggle-panel`.

If Dunst unexpectedly still owned the name when Mango starts, the explicit
`stop dunst.service` avoids handing the session to it before SwayNC restarts;
systemd's `Type=dbus` start would fail rather than create a second owner. The
normal i3 logout boundary should already have removed Dunst. Static tests can
verify the rendered service sequence and unit ownership model, but they cannot
prove login/logout timing on the real display manager and persistent user
manager.

### Live acceptance still required

A live i3 → Mango → i3 test on the target Arch installation must confirm:

- i3 has Dunst as the sole owner and no SwayNC process;
- Mango starts `swaync.service` and owns `org.freedesktop.Notifications`; no
  Dunst process owns that session bus name;
- `NameHasOwner`, `GetConnectionUnixProcessID`, executable path, and systemd
  unit all agree at each step;
- notifications and the Super+N control centre work in Mango;
- stopping Mango stops SwayNC and i3's fresh Dunst owns the name again,
  including when the first notification arrives immediately after login.

## Portals and environment

Mango's current official portal guide specifies a user override at
`~/.config/xdg-desktop-portal/mango-portals.conf`, retaining the packaged system
fallback. It documents `xdg-desktop-portal-wlr` for screen sharing and a
`default=gtk` fallback with Screencast/Screenshot mapped to `wlr`. Mango's
current docs explicitly say Mango propagates `WAYLAND_DISPLAY` and
`XDG_CURRENT_DESKTOP` automatically; do not add obsolete manual
`dbus-update-activation-environment` commands.

Luciole's current FileChooser guide requires its installed portal registration
file and D-Bus service, plus `xdg-desktop-portal`. The maintained
`~/.config/xdg-desktop-portal/mango-portals.conf` therefore carries the complete
packaged Mango policy: `default=gtk`, wlr ScreenCast and Screenshot,
`Inhibit=none`, and `org.freedesktop.impl.portal.FileChooser=luciole;gtk`.
Mango's session entry declares `DesktopNames=mango;wlroots`, so the lowercase
desktop name makes this file the first match. It overrides the generic user `portals.conf` without
editing it; the generic file remains for other sessions. If Luciole is not
installed in coexist, the chooser preference falls back to GTK. Upstream's
Meson rules install `/usr/share/xdg-desktop-portal/portals/luciole.portal`
(`FileChooser`, D-Bus name `org.freedesktop.impl.portal.desktop.luciole`) and
`/usr/share/dbus-1/services/org.freedesktop.impl.portal.desktop.luciole.service`
(`Exec=luciole --file-chooser-service`); the AUR `package()` runs that Meson
install. The installed files, portal restart, and chooser behavior remain live
acceptance checks because Luciole is not installed here. Do not
replace the global portal config or add `xdg-desktop-portal-umbriel` as a
generic Luciole dependency.

## Theme architecture

There is exactly one application template tree at `themes/templates/apps/`
and one renderer in `scripts/lib/theme.py`. Static inputs and normalized
Matugen output validate against `themes/palette.schema.json` before passing
through the same renderer. `scripts/lib/theme_switcher.py` is the user-facing
selection layer; it calls that renderer rather than duplicating any palette or
app logic. The implementation and palette details are documented in
[the canonical theme guide](theme-system.md). Generated files are rendered to
explicit manifest destinations and never into Git.

### Canonical palette and output locations

Colors are opaque `#RRGGBB`; opacity is stored separately. The schema rejects
unknown fields. Friendly roles such as background, foreground, accent and
border are adapter aliases, not duplicate palette values. Matugen supplies
standard dark Material roles; the normalizer deterministically derives the
additional utility roles. Exact roles, static palette sources, application
adapters, and generated application config paths are maintained in
[`theme-system.md`](theme-system.md). The renderer uses atomic writes to
ordinary config files; manifest entries opt in with `theme_output: true` and
are never treated as installer entrypoints.

### Mango launch include

The shared `config.conf` imports `~/.config/mango/launch.conf` with Mango's
documented `source` directive. One maintained `launch.conf.in` supplies the
Rofi, Kitty, wallpaper-picker, and theme-picker command template, plus the
profile-specific SwayNC autostart and Super+N binding; rendering selects only
the values for the active profile. Coexist commands point Rofi to
`~/.config/rofi/mango.rasi` and Kitty to `~/.config/kitty/mango.conf`.
Standalone commands are plain `rofi` and `kitty`, preserving normal discovery.
Both profiles run the wallpaper and theme pickers from the installed
`~/.config/mango/cli/mango` command, not from the repository checkout. Both
render one SwayNC service restart and one Super+N binding.
The included launch file is profile-rendered, while the main compositor config
and command source remain shared. Mango documents source imports, optional
imports, path forms, and variable sharing across imported files; parser-check
the actual include chain before installation.

The maintained Mango sources are `config/mango/config.conf`,
`config/mango/config.d/{settings,layout,keybinds}.conf`, and
`config/mango/launch.conf.in`. They map to `xdg_config://mango/` and are copied
individually by the one-time installer. Both profiles use the same main config
and components; `launch.conf` is rendered from manifest profile values, and the
Rofi, Kitty, wallpaper-picker, and theme-picker entrypoint templates are
rendered from manifest profile placeholders. Coexist installs explicit named
`rofi/mango.rasi` and `kitty/mango.conf` files and points its launch commands at
them; standalone
installs the conventional `rofi/config.rasi` and `kitty/kitty.conf` and renders
plain `rofi` and `kitty` invocations. The coexist Kitty entrypoint includes the
user's `kitty.conf` only when it resolves to a regular file at render time; a
final symlink to a regular file is accepted, while dangling symlinks and
directories are rejected. Otherwise the include is omitted, and a later
reinstall adds it after the file is created. The entrypoints are ordinary
installer files; the imported color snippets are separate, explicitly
declared theme outputs. Tests and validation use disposable roots; no live
home is modified.

The project-validated baseline is Mango 0.19.5 or newer. The installed
0.19.5 parser accepts both profile import chains with
`toggleworkspaceoverview,all`; this native workspace overview includes empty
tags. Runtime testing of workspace selection and window dragging remains a
manual session check. `enteroverview` is the separate ordinary window overview
and is not used for this requirement.

Theme selection and an optional Material You wallpaper reference live in the
ordinary `~/.config/mango/theme.toml` file. Wallpaper images remain in the
user-owned `~/Pictures/wallpapers` library and are referenced, never copied.
The wallpaper manager keeps current/previous images, favourites, and optional
per-category positions in the separate ordinary
`~/.config/mango/wallpaper.toml` file, so static theme selections never gain a
wallpaper key. `mango theme set Material-You` uses the wallpaper in
`theme.toml` or falls back to the current image in `wallpaper.toml` and reports
a clear error when neither records one. No canonical-palette snapshot,
selection JSON, ownership index, database, or transaction history is stored in
XDG state; thumbnails are a disposable XDG cache.

## Package architecture

`profiles/packages.yaml` is the only package catalog. It separates required
core runtime, required applications, feature-specific dependencies, optional
utilities, official Arch packages, and AUR packages. Official packages are
preferred. At research time `mangowm`, Waybar, SwayNC, Rofi, Kitty, Matugen,
rmpc, portal packages, Wayland utilities, and supporting fonts/icons are in
official Arch repositories. Current Arch sources are linked below. Upstream
Luciole documents AUR `luciole-git`; `wlogout` is also AUR-only according to
ArchWiki. Both are explicit AUR exceptions until official packages appear.
SwayNC is required in both profiles; i3 keeps its existing Dunst package and
startup unchanged, and Mango starts SwayNC through the packaged user service.
Matugen is required for complete standalone because
Material You is committed. Luciole is required in standalone and optional in
coexist, where i3 may retain its existing file manager. Its feature group pulls
`gvfs` for Trash and remote folders; `luciole-git` itself already declares it as
a hard dependency. `gvfs-smb`, `gvfs-dnssd`, and `glib-networking` remain
optional network backends, while `ffmpeg`/`ffmpegthumbnailer` and `poppler` stay
optional utilities for video and PDF previews.

The AUR process is explicit: do not bootstrap an AUR helper; fetch the AUR
PKGBUILD/.SRCINFO, inspect the build recipe and source URLs/checksums, build
with `makepkg` as an unprivileged user in a clean build directory, inspect the
result, and install only after the user selects it. Never run `makepkg` as root.
An already-installed helper can be used only if the user explicitly chooses it.
The one-time installer does not install, remove, or enable packages or system
services; package preparation remains a separate, explicit user action.

Required package groups account for compositor/session, desktop apps, portals
and GTK fallback, audio (PipeWire/Pulse compatibility/WirePlumber), Bluetooth,
clipboard history, wallpaper, screenshot/recording, lock/idle, polkit, media
and brightness control, icons/fonts, and Matugen. Hardware-specific packages
and optional helpers remain optional. Portal priorities and system service
activation are reported, not changed globally.

## Installer safety architecture

`scripts/install.py` is a one-time installer, not a stateful deployment
framework. It consumes a profile and the file map, then:

1. Validates source presence/type, target containment, protected paths,
   duplicate destinations, permissions, and explicit template declarations.
2. Renders every installer and theme file in memory before writing, so a
   template error cannot leave a partial install.
3. Classifies each declared installer destination: missing means install,
   identical bytes mean skip, and a different existing file means conflict. Any
   conflict stops the whole install before a write; `--force` is the only way
   to overwrite declared installer targets. Generated theme files are
   intentionally refreshed rather than conflict-checked.
4. Writes installer entrypoints, then refreshes the six generated theme
   outputs, then writes the ordinary theme selection file last.
5. Creates no persistent ownership index, transaction history, rollback
   archive, backup folder, or Mango Dotfiles XDG state directory.
6. Copies only explicit files. It never recurses into an app directory, uses
   no directory symlinks, and never runs broad `rsync --delete`.
7. Never deletes unrelated app state, user data, or packages.

Protected roots are validated both as path components and resolved paths;
destinations inside `i3`, `polybar`, `picom`, or `dunst` namespaces are rejected.
Rendered placeholder and launch XDG references share one grammar. Traversal,
symlinked managed destinations or ancestors, unsupported encodings, unresolved
tokens, and paths containing characters that cannot be inserted safely are
rejected before writes. The read-only coexist Kitty user include is the sole
exception: a final symlink to a regular file is accepted, including a dotfiles
target outside the XDG root; dangling symlinks, directories, and symlinked
ancestors are rejected. Theme rendering uses the same config-only destination
checks and writes only Mango, Waybar, Rofi, Kitty, SwayNC, and Luciole outputs.
The dry run performs all checks and reports the plan without creating
directories or files.

## Scripts

User-facing commands are versioned under `scripts/` and share code through
`scripts/lib/`. The installer copies the current Mango command, `lib/`,
the manifest, palettes, and the six used templates into
`$XDG_CONFIG_HOME/mango/cli`; the installed command resolves that tree, never
the Git checkout. `scripts/mango theme list|set|pick` drives the existing
renderer, with Material You reading the selected wallpaper and the best-effort
reloads documented in the theme guide. `scripts/mango wallpaper
list|pick|set|random|restore` reuses the same renderer and refresh path, keeps
wallpaper history in its own config file, and applies images through one
`swaybg` process. The developer `mango-theme.py` remains checkout-only. Future
recording, clipboard, and utility commands should follow the same
installed-runtime pattern. Scripts check their dependencies, accept explicit
paths/options, and do not own app config. Keep the script set small and use
native compositor/app functions first.

## Current research and verification

Checked 2026-11-29. Package availability is time-sensitive; recheck before
implementation.

| Area | Verified source and facts |
| --- | --- |
| Mango package/session/config | [Arch package](https://archlinux.org/packages/extra/x86_64/mangowm/), [package files](https://archlinux.org/packages/extra/x86_64/mangowm/files/), [upstream config basics](https://github.com/mangowm/mango/wiki/basics), [TOML/import details](https://github.com/mangowm/mango/blob/main/docs/configuration/toml.md), [upstream portal guide](https://github.com/mangowm/mango/blob/main/docs/configuration/xdg-portals.md). Upstream documents `source=`, `source_optional=`, variable sharing across imports, and `mango -c <file> -p`; the real include chain and packaged session lifecycle still need runtime verification. |
| Waybar | [Arch package](https://archlinux.org/packages/extra/x86_64/waybar/), [upstream manual](https://github.com/Alexays/Waybar/blob/master/man/waybar.5.scd.in), [Mango configuration basics](https://github.com/mangowm/mango/wiki/basics). Local package is 0.16.0-3; its packaged man pages document JSONC includes, Mango workspace/layout modules, workspace click actions, and the native app modules used here. Both rendered profile paths are statically checked; GTK imports and visual behavior need a graphical check. |
| SwayNC and Dunst | [SwayNC activation descriptor](https://github.com/ErikReider/SwayNotificationCenter/blob/main/services/dbus/org.erikreider.swaync.service.in), [Arch SwayNC package](https://archlinux.org/packages/extra/x86_64/swaync/), [Arch SwayNC manual](https://man.archlinux.org/man/swaync.1.en), [Dunst FAQ](https://dunst-project.org/documentation/faq/), [Dunst Arch package files](https://archlinux.org/packages/extra/x86_64/dunst/files/). Installed descriptors both claim `org.freedesktop.Notifications`; both packaged units are `Type=dbus` with the same `BusName` and are `PartOf=graphical-session.target`. The implementation starts `swaync.service` explicitly and leaves i3's direct Dunst startup untouched. Live login/logout ownership remains untested. |
| D-Bus activation | [D-Bus daemon manual](https://dbus.freedesktop.org/doc/dbus-daemon.1.html). User `$XDG_DATA_HOME/dbus-1/services` precedes system service directories; first matching service wins; user-bus implementations monitor service directories subject to implementation behavior. Reload/activation must be tested on Arch's active broker/systemd setup. |
| Portals | [Mango portal guide](https://github.com/mangowm/mango/blob/main/docs/configuration/xdg-portals.md), [Luciole FileChooser guide](https://docs.noctalia.dev/luciole/file-picker/), [ArchWiki portal](https://wiki.archlinux.org/title/XDG_Desktop_Portal). Mango has a per-session desktop-specific preference file and auto-propagates env; Luciole adds a FileChooser backend while GTK remains the fallback. The maintained file preserves wlr capture and Inhibit policy. |
| Luciole | [Config](https://docs.noctalia.dev/luciole/configuration/), [settings/state paths](https://docs.noctalia.dev/luciole/settings/), [Arch install guide](https://docs.noctalia.dev/luciole/installation/), [official Luciole palette template](https://github.com/noctalia-dev/noctalia/blob/main/assets/templates/luciole/colors.toml). `config.toml` is declarative; UI writes `settings.toml`; palette is `colors.toml` with exactly 28 supported roles; state paths are separate. No per-app font key is supported: Luciole follows the GNOME/GTK system font. AUR package currently documented as `luciole-git` and hard-depends on `gvfs`; preview codecs remain optional. |
| rmpc | [Config](https://rmpc.mierak.dev/configuration/), [theme path precedence](https://rmpc.mierak.dev/configuration/theme/), [CLI](https://rmpc.mierak.dev/reference/cli-command-mode/), [Arch package files](https://archlinux.org/packages/extra/x86_64/rmpc/files/). Theme path checks config `themes/<name>.ron` variants, then other paths; `--theme` supports an explicit file. rmpc is official Extra. |
| Kitty/Rofi/SwayNC | [Kitty config and invocation](https://sw.kovidgoyal.net/kitty/conf/), [Rofi upstream](https://github.com/davatorium/rofi), [Rofi Arch package](https://archlinux.org/packages/extra/x86_64/rofi/), [SwayNC manual](https://man.archlinux.org/man/swaync.1.en). Documented config selectors support per-invocation isolation. Verify on installed builds. |
| Matugen | [Arch Extra package](https://archlinux.org/packages/extra/x86_64/matugen/), [upstream v4 releases](https://github.com/InioX/matugen/releases), [upstream README](https://github.com/InioX/Matugen). Arch offers 4.2.0-1. The CLI uses `--old-json-output` to select the pre-v4 JSON shape and `--source-color-index 0` to avoid an interactive picker; the parser strictly validates `colors.dark`. Wallpaper setting is disabled in the adapter config. |
| Python YAML parser | [Arch Extra package](https://archlinux.org/packages/extra/x86_64/python-yaml/). Declared as a management-tool dependency because installation and theme rendering must consume `profiles/deployment-map.yaml` without duplicating its destinations in code. |
| wlogout | [Upstream option table](https://github.com/ArtsyMacaw/wlogout/blob/master/main.c#L1797-L1844), [manual](https://manpages.debian.org/bookworm/wlogout/wlogout.1.en.html). Current upstream implements `-C` and `--css`. The Debian man page spells the long option `-css`, which does not match upstream `getopt_long`; use `-C` or `--css` after checking the selected Arch package's `--help`. |
| Packages | [Arch search](https://archlinux.org/packages/), [Arch package files for Mangowm](https://archlinux.org/packages/extra/x86_64/mangowm/files/), [rmpc](https://archlinux.org/packages/extra/x86_64/rmpc/), [Matugen](https://archlinux.org/packages/extra/x86_64/matugen/), [wf-recorder](https://archlinux.org/packages/extra/x86_64/wf-recorder/), [cliphist](https://archlinux.org/packages/extra/x86_64/cliphist/), [wl-clip-persist](https://archlinux.org/packages/extra/x86_64/wl-clip-persist/), [ArchWiki wlogout entry](https://wiki.archlinux.org/title/List_of_applications/Other). Official packages vs AUR are separated in `profiles/packages.yaml`. |

### Facts versus decisions needing tests

Documentation confirms conventional discovery, documented explicit selectors,
Mango config import/check options, Waybar 0.16.0 module and include syntax,
current portal/environment behavior, Luciole config/palette/settings paths and
its 28 color roles, rmpc theme lookup/override, and package sources. Static checks are not live desktop tests.
Waybar geometry, GTK theme imports, and device/service module behavior still
need a graphical session. Portal file registration and merged priority,
notification switching, Luciole's config validator and palette reload, portal
registration/chooser behavior, and application-native rendering also need
acceptance tests. No packages, live paths, or desktop services were changed in
this task.
