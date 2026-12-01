# Mango Dotfiles

Arch Linux desktop sources and a one-time installer for MangoWC, with a
coexistence profile beside an existing i3 installation and a definitive
standalone profile for a clean Mango-only system.

The core Mango compositor configuration and Waybar's Minimal/Floating source
configurations are implemented. Mango autostarts one Minimal Waybar instance.
The canonical theme system supports Monochrome, Catppuccin Mocha, Gruvbox Dark,
and Material You through one validated palette schema and one app renderer. The
current installer integrates Mango, Waybar, SwayNC, Rofi, Kitty, and Luciole,
plus the maintained Fish files and runtime helpers. SwayNC starts only in
standalone; coexist remains Dunst-only. Luciole is required in standalone, and
its package is optional in coexist so an existing i3 file manager can remain.
Its base config and generated palette are installed in both profiles without
touching GUI-owned settings. The
Mango-specific portal file preserves wlr capture and adds Luciole FileChooser.
Templates for wlogout and rmpc remain in the repository for later work. No
files have been installed to live XDG locations, and no packages or desktop
services have been changed.

## Repository

- `profiles/` — the sole authority for installation and package manifests.
- `config/mango/` — maintained Mango configuration and launch template.
- `config/waybar/` — shared Waybar modules, two profile-rendered layout entry
  points, and common CSS.
- `config/fish/` — maintained Fish startup, shortcuts, and user functions.
- `config/luciole/` — declarative Luciole base config; the generated palette
  lives beside it at runtime, while GUI-owned `settings.toml` stays untouched.
- `config/xdg-desktop-portal/` — Mango-specific portal preferences with GTK
  fallback, wlr capture, and the Luciole FileChooser backend.
- `themes/palettes/` and `themes/templates/apps/` — static canonical palettes
  and the single application adapter tree.
- `scripts/` — the one-time installer, `backup` and `foldersync`
  utilities, validators, the installed `mango` command and runtime sources,
  and the developer `mango-theme.py` CLI.
- `tests/` — non-destructive checks using temporary roots.
- `docs/` — architecture, decisions, and research/verification notes.
- `AGENTS.md` — repository safety and workflow requirements.
- `MANGOWC_PLAN.md` — project requirements and milestone sequence.

## Installation

The installer runs directly from the Git repository and keeps no persistent
state, ownership database, transaction log, rollback archive, or
installer-created backup folder:

```sh
python scripts/install.py --profile coexist
python scripts/install.py --profile standalone
python scripts/install.py --profile standalone --theme monochrome
python scripts/install.py --profile standalone --dry-run
python scripts/install.py --profile standalone --root /tmp/mango-test
```

`--root` maps to `<root>/config`, `<root>/data`, `<root>/state`, and
`<root>/cache` for disposable testing. `--force` overwrites only explicitly
declared installer destinations after a conflict is reported. Existing theme
selection in `~/.config/mango/theme.toml` is preserved unless `--theme` is
provided; the default is Monochrome. Material You additionally needs
`--wallpaper` or a previously stored wallpaper reference.

## Installation safety

Maintained sources are copied as explicitly listed files into real application
config directories. Whole-directory symlinks and recursive app-directory
installation are not used. For installer entrypoints, missing destinations are
installed, identical files are skipped, and different existing files stop the
install before any write. Generated theme outputs are refreshed on success and
remain outside Git, written only to explicit app config `theme_output`
destinations. The active theme preference is the ordinary
`~/.config/mango/theme.toml`; there is no installer/theme ownership index,
transaction history, rollback command, installer-created backup folder, or
XDG state directory.
The installer does not install/remove packages, change services, or write to
live paths during validation.

## Theme switching

The installer also copies the self-contained theme command to
`~/.config/mango/cli`, including its helper modules, manifest, static palettes,
and the six templates it uses. It does not execute from this Git checkout and
does not use `~/.local/bin` or `~/.local/share`.

The installed Fish configuration puts `~/.config/mango/cli` first on
`PATH` when that directory exists. Once it is on `PATH`:

```sh
mango theme list
mango theme set Monochrome
mango theme set Catppuccin
mango theme set Gruvbox
mango theme set Material-You
mango theme pick
```

If the Fish configuration has not been installed yet, invoke the installed
path directly: `~/.config/mango/cli/mango theme ...`. `theme set` uses the
profile in `theme.toml`, renders every application color file, and updates the
selection last. `theme pick` uses the profile's Mango Rofi configuration.
Material You uses the wallpaper path stored in `theme.toml`, falling back to
the wallpaper
manager's current image, and reports an error if neither records one, the
image is missing, or Matugen is unavailable. The installed `mango`
command shares its name with the MangoWC executable; keep session startup on the
packaged compositor path.

## Fish shell

Fish is the maintained interactive shell. The installer copies
`config/fish/config.fish`, `conf.d/mango-shortcuts.fish`, and the
`backup` and `p` functions into `~/.config/fish`. It does not remove or
replace existing Fish files, so a user-owned `conf.d/termplay.env.fish` keeps
working. Zsh is deliberately left installed and configured as a rollback; the
installer does not set the login shell or run `chsh`.

Fish provides autosuggestions, syntax highlighting, and menu completions
natively, including the packaged `paru` completion. Startup uses the normal
Starship and Zoxide initialisers when those commands exist. History is saved
immediately and shared across sessions using Fish's native history behaviour.

Fish's default welcome greeting is disabled. The installed shortcuts are
`s` → `paru -S`, `ss` → `paru -Ss`, `syu` → `paru -Syu`, `r` → `paru -Rs`,
`f` → `fastfetch`, and `c` → `clear`. They are functions rather than
abbreviations, so the typed shortcut stays in the command line and history
while arguments are forwarded. `p` previews `paccache -d -k 3` for currently
installed packages, asks for confirmation, and only then removes cached
versions. The `backup` function uses the installed helper as described below.
The old
`fwg`, `cs`, and `t` commands, Powerlevel10k, and Zsh plugin machinery are
not carried over.

The maintained `foldersync` script is installed as
`~/.config/mango/cli/foldersync`, so it is available as `foldersync` through
the same PATH entry. Its dry run, checksum verification, and delete
confirmation are unchanged.

The interactive `mango` command and the packaged MangoWC compositor share a
name. The Fish PATH entry deliberately makes `mango theme` and
`mango wallpaper` resolve to the installed CLI; session startup continues to
use the packaged compositor path.

## Wallpaper manager

The wallpaper manager browses the user-owned image library at
`~/Pictures/wallpapers` and applies images through a single `swaybg`
instance. It keeps the old two-stage category and thumbnail-grid picker but
moves the grid into `rofi/mango-wallpaper.rasi`, leaving the application
launcher untouched. The legacy `~/Pictures/Walls` directory is never read,
renamed, or used as a fallback.

```sh
mango wallpaper list
mango wallpaper pick
mango wallpaper set PATH
mango wallpaper random [CATEGORY]
mango wallpaper restore
```

`list` prints sorted absolute paths; `pick` prints the applied path and treats
cancellation as a successful no-op; `set` accepts absolute or library-relative
paths and rejects traversal, symlink escapes, and undecodable images; `random`
avoids the current image when possible; `restore` swaps current and previous
and fails clearly when no previous image exists.

History and favourites live in the ordinary `~/.config/mango/wallpaper.toml`,
separate from `theme.toml`. Thumbnails are content-addressed and disposable
under `$XDG_CACHE_HOME/mango/wallpapers/thumbnails`. A static theme applies the
image and records state without touching Matugen or the generated palettes.
Material You validates the image, runs the existing Matugen pipeline, renders
all six application outputs, and updates the `wallpaper` key in `theme.toml`;
a failure leaves the previous image and theme selection intact.
`theme set Material-You` falls back to the current image in `wallpaper.toml`
when `theme.toml` has no wallpaper key.

Both `swaybg` and ImageMagick are declared in `profiles/packages.yaml` and are
never installed by the runtime. See [docs/wallpaper.md](docs/wallpaper.md) for
the full command, state, cache, and failure behavior.

## Live configuration backup

The installer copies `scripts/backup` to
`~/.config/mango/cli/backup`; the Fish `backup` function invokes that
installed copy with `--publish`. It never runs the script from this checkout.
With `--publish` (supplied by the Fish function), the helper mirrors selected
live configurations, including Fish, into `backups/live-config/.config/`,
stages only that snapshot, commits it, and pushes the current branch to its
configured upstream. It uses scoped rsync deletion, skips missing sources,
rejects unsafe destinations, fast-forwards safely when appropriate, and
refuses to publish unrelated work:

```sh
backup
~/.config/mango/cli/backup --dry-run
~/.config/mango/cli/backup --publish
```

Without `--publish`, the helper only writes the snapshot and prints status. It
never force-pushes, never switches branches, and keeps a local commit if the
push fails. See [the backup guide](docs/backup.md) for the exact allowlist,
exclusions, Git preflight, and safety rules.

See [the architecture](docs/architecture.md) and
[the decisions log](docs/decisions.md).

See [Mango configuration notes](docs/mango-config.md) for parser status and
manual session testing steps, and [Waybar notes](docs/waybar.md) for its
layouts, modules, theme adapter, and manual selection commands.
See [the theme-system guide](docs/theme-system.md) for palettes, Matugen, the
renderer, and CLI examples.
