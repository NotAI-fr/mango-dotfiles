# Canonical theme system

## Contract

The supported themes are **Monochrome** (default), **Catppuccin Mocha**,
**Gruvbox Dark**, and **Material You**. The machine-readable contract is
[`themes/palette.schema.json`](../themes/palette.schema.json); the runtime
validator in `scripts/lib/theme.py` enforces the same exact shape. A palette
is TOML with `schema_version = 1`, a theme slug, `[colors]`, and `[opacity]`.
All required color roles are opaque `#RRGGBB`; opacity fields are numeric
0–1. Unknown fields are rejected, so adding a role requires a schema version
and adapter review. UI aliases such as `background`, `foreground`, `accent`,
and `border` are derived in adapters and are not duplicated in the schema.

The color roles cover primary, secondary, tertiary and error foreground,
container and on-container pairs; surface and on-surface; four surface
container elevations; outline and outline variant; shadow, scrim, hover and
on-hover; and success, warning, info and muted. `muted` is the semantic
secondary content color. Matugen does not guarantee status colors, so the
Material You adapter deterministically maps success to tertiary, warning to
secondary, info to primary, each on-color to its corresponding on-color, and
muted to on-surface-variant. Missing container elevations derive from
surface/surface-variant roles. These derived values are validated as part of
the same canonical palette before rendering.

The five separate opacity roles are `panel`, `floating_surface`, `overlay`,
`shadow`, and `disabled_content`. Adapters convert opaque colors to CSS,
including numeric-alpha `rgba(r, g, b, a)`, Mango `0xRRGGBBAA`, RASI, TOML,
Kitty, and other application formats.

## Palette inputs and Material You

`themes/palettes/monochrome.toml`, `catppuccin.toml`, and `gruvbox.toml` are
the complete static inputs. They are validated on every render. Catppuccin
uses Mocha and Gruvbox uses the dark palette. Material You has no checked-in
wallpaper-specific palette; Matugen creates one from a supplied image.
The static accents were reconciled against `~/dotfiles`: Monochrome uses the
old i3 focused text/border gray for primary and Kitty's original gray `color4`
for secondary; Catppuccin uses the former focused border `#B4BEFE` and URL /
ANSI blue `#89B4FA`; Gruvbox keeps its focused yellow `#FABD2F` and the former
Rofi selection neutral `#A89984`. This keeps primary and secondary distinct
instead of mapping both monochrome terminal ANSI families to white. Original
status colors (including Monochrome's muted red and Gruvbox's green/yellow
roles) are carried into the corresponding shared semantic roles where the
old configs supplied a clear match.

Matugen is an input adapter only. The Arch Extra manifest requires Matugen
4.2.0 or later. The CLI passes `image <path> --mode dark --json hex
--old-json-output --source-color-index 0`. Matugen v4 changed the default JSON
contract; `--old-json-output` selects the legacy `colors.dark` role map. The
normalizer accepts known direct hex roles (and their documented
`default.hex` form), requires the standard Material roles, and derives
surface-container/hover and status roles using deterministic mappings before
validating schema v1. It does not recursively guess colors from unknown nested
fields. JSON output is used as input only; Matugen application templates are
not configured and applying a theme does not set the wallpaper. Matugen v4
removed the old `wallpaper.set` config option, so this project does not carry
an obsolete Matugen config file.

Matugen is not installed on the development machine. Its CLI invocation and
role normalization are checked against the current upstream v4 documentation,
and the shared adapter is exercised with deterministic fixtures, but a real
image-to-JSON run remains a runtime acceptance check. The fixture exercises
the same canonical validation and four-app renderer used for static themes.

## One application renderer

All application adapters live in `themes/templates/apps/`; one strict
placeholder engine renders them. An unknown placeholder or an unresolved
`{{...}}` token is an error. Adapters exist for Mango, Waybar, SwayNC, wlogout,
Rofi, Luciole, Kitty, and rmpc, but the current installer and theme backend
emit output only for the five integrated apps:

| App | Generated destination |
| --- | --- |
| Mango | `~/.config/mango/generated/colors.conf` |
| Waybar | coexist `~/.config/waybar/mango/generated/colors.css`; standalone `~/.config/waybar/generated/colors.css` |
| Rofi | coexist `~/.config/rofi/mango-generated/colors.rasi`; standalone `~/.config/rofi/generated/colors.rasi` |
| Kitty | coexist `~/.config/kitty/mango-generated/colors.conf`; standalone `~/.config/kitty/generated/colors.conf` |
| SwayNC | `~/.config/swaync/generated/colors.css` |

wlogout, Luciole, and rmpc templates stay in Git for later integration. The
installer does not create their app directories or theme files, even in
standalone. SwayNC's maintained stylesheet imports the generated CSS adapter.

The active theme preference is the ordinary file
`~/.config/mango/theme.toml`, for example:

```toml
profile = "standalone"
theme = "monochrome"
```

For Material You it also stores the resolved wallpaper path. There is no
canonical-palette snapshot, selection JSON, ownership index, transaction
history, or backup archive under `$XDG_STATE_HOME`. The one-time installer
reads this selection before writing and preserves it unless `--theme` is given;
it writes the selection last. The theme runtime stays in this Git repository;
it is not copied into `~/.local/bin`, `~/.local/share`, or another install
location.

Generated app outputs are written only to manifest entries declared with
`theme_output: true`, using atomic replacement and ordinary `0644` application
config files. The theme renderer validates every destination before writing,
rejects traversal, protected namespaces, symlinked destinations or ancestors,
and never treats generated files as installer entrypoints. The selection file
is written last, after every app color file has rendered successfully. Dry-run
performs the same validation and rendering without creating anything. No
generated file is written under the Git source tree. The renderer accepts only
application config destinations and never embeds a home path. It does not
overwrite Luciole `settings.toml`; Rofi and Kitty profile entrypoints import
only the color snippet and retain distinct coexist behavior. In coexist, Kitty
first includes its conventional user config only when that path resolves to a
regular file at render time. A final symlink to a regular file is accepted,
including a dotfiles target outside the XDG config root; dangling symlinks and
directories are rejected during validation. An absent file is omitted, so
creating `kitty.conf` later requires rerunning the installer. Standalone
starts from the conventional `kitty.conf` entrypoint. The installer renders
those entrypoints, while every `{{ palette.* }}` color placeholder stays in the
shared theme renderer. These imports and app parsers still need
application-level runtime checks beyond static rendering and Rofi's
configuration parser. The CLI depends on the official Arch `python-yaml`
package to read the authoritative `profiles/deployment-map.yaml`; this avoids
maintaining a second renderer destination list in code.

Mango's `config.conf` optionally imports `generated/colors.conf` after its
maintained static baseline with `source_optional`, so first-run development
without a generated palette remains parseable. Waybar's shared stylesheet
imports its generated CSS file. Rofi consumes generated colors by import.
Kitty imports generated color overrides. SwayNC imports its generated CSS
adapter through the maintained stylesheet. The dormant Luciole template is
designed to write its dedicated `colors.toml` while retaining GUI-owned
`settings.toml`. wlogout, Luciole, and rmpc templates remain prepared for later
integration; their exact app-format acceptance still requires the matching
installed app versions before activation.

## CLI

From the repository:

```sh
./scripts/mango-theme.py list
./scripts/mango-theme.py validate themes/palettes/monochrome.toml
./scripts/mango-theme.py apply --profile standalone --dry-run
./scripts/mango-theme.py apply monochrome --profile coexist --dry-run
./scripts/mango-theme.py apply catppuccin --profile standalone
./scripts/mango-theme.py apply material_you --wallpaper /path/to/wallpaper.png --profile standalone --dry-run
```

The theme runtime stays in the repository; it is not copied into `~/.local/bin`
or `~/.local/share`. A user command or wrapper may point at this Git checkout
later, but the one-time installer does not provide one. Valid slugs are
`monochrome`, `catppuccin`, `gruvbox`, and `material_you`.

Omitting the theme selects the theme already recorded in
`~/.config/mango/theme.toml`, or Monochrome when no selection exists. Omitting
`--profile` uses the profile already recorded in that file; if neither exists,
`--profile` is required. Static choices never invoke Matugen. Material You
requires an existing image file and Matugen >= 4.2.0; when `--wallpaper` is
omitted it reuses the wallpaper path in `theme.toml`. Failures are reported
before any app output or selection write. Dry run prints the concrete XDG
destinations without creating them. A successful apply rewrites generated app
colors and then writes `theme.toml` last. There is no `rollback` subcommand:
Git history and ordinary file backups are the recovery mechanism. A future
wallpaper picker and graphical theme controls can call this CLI; they are
outside this task.

Matugen's current README documents its own templating engine and JSON export.
This project deliberately uses only its JSON export as palette input; it does
not configure Matugen app templates, so no second application renderer or
Matugen-owned final app files are created.

## Waybar review follow-ups

Floating now has the verified Waybar top-level `output` field set to
`HDMI-A-2`; Minimal applies to each active output. The MPD validator requires
the configured `playing-interval` to equal 2000 ms. The installed Waybar
0.16.0 Bluetooth manual does **not** define `format-bluetooth-muted` for the
Bluetooth controller module; the WirePlumber manual defines it for a muted
Bluetooth audio sink. The validator therefore intentionally retains that
option under WirePlumber rather than implementing the review's requested
move, which conflicts with the installed official module documentation.

## Primary references

- [Matugen JSON and image CLI documentation](https://github.com/InioX/matugen/wiki/Usage), [Matugen v4 release notes](https://github.com/InioX/matugen/releases), and [Arch Extra package](https://archlinux.org/packages/extra/x86_64/matugen/).
- [Luciole palette template](https://github.com/noctalia-dev/noctalia/blob/main/assets/templates/luciole/colors.toml) and [Luciole configuration docs](https://docs.noctalia.dev/luciole/configuration/).
- [Rofi configuration manual](https://github.com/davatorium/rofi/blob/next/CONFIG.md) and [Rofi theme manual](https://davatorium.github.io/rofi/current/rofi-theme.5/).
- [Kitty configuration manual](https://sw.kovidgoyal.net/kitty/conf.html).
- [rmpc theme docs](https://rmpc.mierak.dev/configuration/theme/) and [style/color docs](https://rmpc.mierak.dev/configuration/style-color/).
- [Waybar upstream manual](https://github.com/Alexays/Waybar/blob/master/man/waybar.5.scd.in) and the local Waybar 0.16.0 module manuals used by `scripts/validate-waybar.py`.
