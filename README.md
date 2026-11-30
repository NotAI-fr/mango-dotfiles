# Mango Dotfiles

Arch Linux desktop sources and a one-time installer for MangoWC, with a
coexistence profile beside an existing i3 installation and a definitive
standalone profile for a clean Mango-only system.

The core Mango compositor configuration and Waybar's Minimal/Floating source
configurations are implemented. Mango autostarts one Minimal Waybar instance.
The canonical theme system supports Monochrome, Catppuccin Mocha, Gruvbox Dark,
and Material You through one validated palette schema and one app renderer. The
current installer integrates Mango, Waybar, SwayNC, Rofi, and Kitty. SwayNC
starts only in standalone; coexist remains Dunst-only. Templates for wlogout,
Luciole, and rmpc remain in the repository for later work and are not
installed or rendered yet. No files have been installed to live XDG
locations, and no packages or desktop services have been changed.

## Repository

- `profiles/` — the sole authority for installation and package manifests.
- `config/mango/` — maintained Mango configuration and launch template.
- `config/waybar/` — shared Waybar modules, two profile-rendered layout entry
  points, and common CSS.
- `themes/palettes/` and `themes/templates/apps/` — static canonical palettes
  and the single application adapter tree.
- `scripts/` — the one-time installer, `backup` utility, validators, the
  installed `mango` command and runtime sources, and the developer
  `mango-theme.py` CLI.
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
and the five templates it uses. It does not execute from this Git checkout and
does not use `~/.local/bin` or `~/.local/share`.

Once `~/.config/mango/cli` is on `PATH`:

```sh
mango theme list
mango theme set Monochrome
mango theme set Catppuccin
mango theme set Gruvbox
mango theme set Material-You
mango theme pick
```

Until the planned Fish `PATH` change, invoke the installed path directly:
`~/.config/mango/cli/mango theme ...`. `theme set` uses the profile in
`theme.toml`, renders every application color file, and updates the selection
last. `theme pick` uses the profile's Mango Rofi configuration. Material You
uses the wallpaper path already stored in `theme.toml` and reports an error if
no wallpaper, the image, or Matugen is unavailable. The installed `mango`
command shares its name with the MangoWC executable; keep session startup on the
packaged compositor path.

## Live configuration backup

The separate `scripts/backup` command mirrors selected live configurations into
`backups/live-config/.config/` for review and manual commit. It uses scoped
rsync deletion, skips missing sources, rejects unsafe destinations, and never
commits or pushes:

```sh
scripts/backup --dry-run
scripts/backup
```

Add this function to your own shell startup file to use the plain `backup`
command (the live shell configuration is not modified by this repository):

```zsh
backup() {
  "$HOME/mango-dotfiles/scripts/backup" "$@"
}
```

See [the backup guide](docs/backup.md) for the exact application allowlist,
exclusions, Git pull behaviour, and safety rules.

See [the architecture](docs/architecture.md) and
[the decisions log](docs/decisions.md).

See [Mango configuration notes](docs/mango-config.md) for parser status and
manual session testing steps, and [Waybar notes](docs/waybar.md) for its
layouts, modules, theme adapter, and manual selection commands.
See [the theme-system guide](docs/theme-system.md) for palettes, Matugen, the
renderer, and CLI examples.
