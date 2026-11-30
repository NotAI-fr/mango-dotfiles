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

Matugen is an input adapter only. The Arch Extra manifest requires Matugen
4.2.0 or later. The CLI passes `image <path> --mode dark --json hex
--old-json-output --source-color-index 0 -c themes/matugen.toml`. The explicit
old JSON option addresses Matugen v4's changed default JSON format; the
normalizer accepts only the selected `colors.dark` structure, requires its
standard Material roles, normalizes hex values, derives the documented extra
roles, then validates schema v1. `themes/matugen.toml` sets
`[config.wallpaper].set = false`; applying colors never changes the wallpaper.
Matugen is not installed on the development machine, so its actual 4.2.0 CLI
and emitted role set still need a runtime acceptance check. The adapter's
standard tests use deterministic v4 legacy-JSON fixtures and do not need the
binary or a downloaded image.

## One application renderer

All application adapters live in `themes/templates/apps/`; one strict
placeholder engine renders them. An unknown placeholder or an unresolved
`{{...}}` token is an error. The current adapters cover Mango, Waybar, SwayNC,
wlogout, Rofi, Luciole, Kitty, and rmpc, matching the applications reserved
by the deployment architecture. Outputs are:

| App | Generated destination |
| --- | --- |
| Mango | `~/.config/mango/generated/colors.conf` |
| Waybar | coexist `~/.config/waybar/mango/generated/colors.css`; standalone `~/.config/waybar/generated/colors.css` |
| SwayNC | `~/.config/swaync/generated/colors.css` |
| wlogout | `~/.config/wlogout/generated/colors.css` |
| Rofi | coexist `~/.config/rofi/mango-generated/colors.rasi`; standalone `~/.config/rofi/generated/colors.rasi` |
| Luciole | `~/.config/luciole/colors.toml` |
| Kitty | coexist `~/.config/kitty/mango-generated/colors.conf`; standalone `~/.config/kitty/generated/colors.conf` |
| rmpc | coexist `~/.config/rmpc/mango-generated/theme.ron`; standalone `~/.config/rmpc/themes/mango.ron` |

The canonical current palette and selection record live under
`$XDG_STATE_HOME/mango-dotfiles/theme/` (default
`~/.local/state/mango-dotfiles/theme/`). Generated app outputs are written
only to manifest-declared application paths, with atomic replacement,
ownership hashes, refusal on unowned or user-modified files, and unique
transaction snapshots. No generated file is written under the Git source
tree. The renderer resolves XDG config/data/state/cache roots rather than
embedding a home path. It does not overwrite Luciole `settings.toml`; Rofi and
Kitty profile entrypoints import only the color snippet and retain distinct
coexist behavior. In coexist, Kitty first includes its conventional user
config only when that path resolves to a regular file at render time. A final
symlink to a regular file is accepted, including a dotfiles target outside the
XDG config root; dangling symlinks and directories are rejected during
planning. An absent file is omitted, so creating `kitty.conf` later requires
rerunning the deployer. Standalone starts from the conventional `kitty.conf`
entrypoint. The installer renders and owns those entrypoints, while every
`{{ palette.* }}` color placeholder stays in the shared theme renderer and its
theme-index transactions. These imports and app parsers still need application-level
runtime checks beyond static rendering and Rofi's configuration parser.
The CLI depends on the official Arch `python-yaml` package to read the
authoritative `profiles/deployment-map.yaml`; this avoids maintaining a second
renderer destination list in code.

Mango's `config.conf` optionally imports `generated/colors.conf` after its
maintained static baseline with `source_optional`, so first-run development
without a generated palette remains parseable. Waybar's shared stylesheet
imports its generated CSS file. Rofi consumes generated colors by import;
Luciole consumes its dedicated `colors.toml` file while retaining its
GUI-owned `settings.toml`. Kitty imports generated color overrides. SwayNC,
wlogout, and rmpc templates are prepared for their future app integrations;
their exact app-format acceptance still requires the matching installed app
versions before runtime deployment.

## CLI

From the repository, or after installing the script on PATH:

```sh
mango-theme.py list
mango-theme.py validate themes/palettes/monochrome.toml
mango-theme.py apply --profile standalone --dry-run
mango-theme.py apply monochrome --profile coexist --dry-run
mango-theme.py apply catppuccin --profile standalone
mango-theme.py apply material_you --wallpaper /path/to/wallpaper.png --profile standalone --dry-run
mango-theme.py rollback 0123456789abcdef0123456789abcdef
```

Omitting the theme selects the Monochrome default. Valid slugs are
`monochrome`, `catppuccin`, `gruvbox`, and `material_you`.
Static choices never invoke Matugen. Material You requires an existing image
file and Matugen >= 4.2.0; failures are reported before output writes. Dry run
prints the concrete XDG destinations without creating them. `apply` records
the selected theme and, for Material You, the resolved wallpaper path in the
XDG state tree. A future wallpaper picker and graphical theme controls can
call this CLI; they are outside this task.

`rollback TRANSACTION-ID` restores the exact pre-transaction files,
permissions, theme ownership record, and selected-theme state recorded by a
committed theme application. It resolves the transaction root from the
manifest's `theme-index`, needs no `--profile`, never invokes Matugen, and
refuses a transaction that is not committed, has been superseded by a newer
application, or whose generated outputs were modified after application.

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

- [Matugen README and CLI overview](https://github.com/InioX/Matugen), [Matugen v4 release notes](https://github.com/InioX/matugen/releases), and [Arch Extra package](https://archlinux.org/packages/extra/x86_64/matugen/).
- [Luciole palette template](https://github.com/noctalia-dev/noctalia/blob/main/assets/templates/luciole/colors.toml) and [Luciole configuration docs](https://docs.noctalia.dev/luciole/configuration/).
- [Rofi configuration manual](https://github.com/davatorium/rofi/blob/next/CONFIG.md) and [Rofi theme manual](https://davatorium.github.io/rofi/current/rofi-theme.5/).
- [Kitty configuration manual](https://sw.kovidgoyal.net/kitty/conf.html).
- [rmpc theme docs](https://rmpc.mierak.dev/configuration/theme/) and [style/color docs](https://rmpc.mierak.dev/configuration/style-color/).
- [Waybar upstream manual](https://github.com/Alexays/Waybar/blob/master/man/waybar.5.scd.in) and the local Waybar 0.16.0 module manuals used by `scripts/validate-waybar.py`.
