# Mango Dotfiles

Arch Linux desktop sources and deployment manifests for MangoWC, with a
coexistence profile beside an existing i3 installation and a definitive
standalone profile for a clean Mango-only system.

The core Mango compositor configuration and Waybar's Minimal/Floating source
configurations are implemented. Mango autostarts one Minimal Waybar instance.
The canonical theme system now supports Monochrome, Catppuccin Mocha, Gruvbox
Dark, and Material You through one validated palette schema and one app
renderer. No files have been deployed to live XDG locations, and no packages
or desktop services have been changed.

## Repository

- `profiles/` — the sole authority for deployment and package manifests.
- `config/mango/` — maintained Mango configuration and launch template.
- `config/waybar/` — shared Waybar modules, two profile-rendered layout entry
  points, and common CSS.
- `themes/palettes/` and `themes/templates/apps/` — static canonical palettes
  and the single application adapter tree.
- `scripts/` — the scoped deployment prototype, validators, and
  `mango-theme.py` renderer CLI.
- `tests/` — non-destructive checks using temporary roots.
- `docs/` — architecture, decisions, and research/verification notes.
- `AGENTS.md` — repository safety and workflow requirements.
- `MANGOWC_PLAN.md` — project requirements and milestone sequence.

Future application sources belong under `config/<app>/`; theme sources belong
under `themes/`. Do not add speculative empty configuration files.

## Deployment safety

Maintained sources are copied as explicitly listed files into real application
config directories. Whole-directory symlinks are not used. Generated theme
outputs remain outside Git and are written only to explicit app config
`theme_output` destinations. The active theme preference is the ordinary
`~/.config/mango/theme.toml`; there is no theme ownership index, transaction
history, rollback archive, or XDG state directory. The installer prototype
detects user edits by hashes and never silently overwrites them. The full
installer is not implemented. `scripts/mango-deploy.py` only permits mutating
operations in a dedicated child of the system temporary directory. It does not
install/remove packages, change services, or deploy to live paths.

See [the architecture](docs/architecture.md) and
[the decisions log](docs/decisions.md).

See [Mango configuration notes](docs/mango-config.md) for parser status and
manual session testing steps, and [Waybar notes](docs/waybar.md) for its
layouts, modules, theme adapter, and manual selection commands.
See [the theme-system guide](docs/theme-system.md) for palettes, Matugen, the
renderer, and CLI examples.
