# Wallpaper manager

The wallpaper command is part of the installed Mango runtime. It manages a
user-owned image library, remembers the current and previous image, and applies
images with `swaybg`. It does not copy, move, or edit images.

## Image library

The library is exactly `~/Pictures/wallpapers` (lowercase). The directory is
created and filled by the user; the installer and runtime never create it.
The legacy `~/Pictures/Walls` directory is unrelated: it is never used as a
fallback, never enumerated, and never renamed or deleted. A missing library is
reported as a clear error naming the expected path.

Supported suffixes are `.jpg`, `.jpeg`, `.png`, `.webp`, and `.bmp`, matched
case-insensitively. Discovery is recursive, skips hidden files and
unsupported files, and sorts absolute paths deterministically. Spaces, Unicode,
and leading dashes in names are valid. Before an image is applied it must be
inside the resolved library and decodable by ImageMagick, so path traversal and
symlink escapes are rejected and corrupt files are reported rather than
passed to `swaybg`.

The picker keeps the old two-stage flow: first choose a category, then choose
an image from a 3 by 3 thumbnail grid. Categories are `Base Folder`,
`Favorites`, `All Images`, and one entry per top-level directory. Nested
folders can be entered and left again with the in-grid `Parent` and `Back`
rows; `All Images` is a flat recursive view. `Favorites` labels each image with
its category so names are unambiguous. When the active theme has a matching
top-level category, the picker opens that category directly.

The picker uses its own [`config/rofi/wallpaper.rasi.in`](../config/rofi/wallpaper.rasi.in)
and never changes the application launcher. It is installed as
`rofi/mango-wallpaper.rasi` in both profiles, with the profile-specific
generated color import. The RASI keeps the launcher typography and palette
roles but uses a translucent 700 by 600 window, 3 columns with 3 visible rows,
15 px spacing and margins, 8 px corners, ~160 px icons, centered filenames, a
hairline selected border, and the in-grid keyboard legend.

## Commands

```sh
mango wallpaper list
mango wallpaper pick
mango wallpaper set PATH
mango wallpaper random [CATEGORY]
mango wallpaper restore
```

- `list` prints the sorted absolute paths discovered in the library.
- `pick` runs the Rofi category/grid picker and prints the applied path.
  Cancelling the picker prints `Wallpaper selection cancelled.` and exits 0
  without changing state.
- `set PATH` accepts an absolute path or a library-relative path. Files outside
  the resolved library, including traversal and symlink escapes, are rejected
  before `swaybg` or the theme pipeline runs.
- `random` chooses among the library (recursively), or only inside an optional
  category path. It avoids the current image when an alternative exists.
- `restore` swaps current and previous. With no recorded previous image it
  reports a clear error instead of guessing.

Successful apply commands print the applied absolute path. Errors are printed
as `mango wallpaper: error: ...` and exit 2. The commands need `swaybg` and
ImageMagick; both are declared in `profiles/packages.yaml` and are never
installed by the runtime.

## State

Wallpaper history lives in its own ordinary config file,
`$XDG_CONFIG_HOME/mango/wallpaper.toml`. It is separate from `theme.toml` so a
static theme selection never gains a Material You wallpaper key. The file is
written atomically and only after the image has been applied successfully:

```toml
schema_version = 1
current = "/home/user/Pictures/wallpapers/night.png"
previous = "/home/user/Pictures/wallpapers/day.png"
favorites = ["/home/user/Pictures/wallpapers/night.png"]

[last_selection]
"" = "/home/user/Pictures/wallpapers/night.png"
"monochrome" = "/home/user/Pictures/wallpapers/night.png"
```

`current`, `previous`, and `favorites` are absolute, validated paths.
`last_selection` optionally remembers the last image per category, so reopening
a category restores its position. Unknown keys are rejected. Favourites are a
small ordinary list in this file; there is no database, daemon, or index.

## Thumbnails

Thumbnails are cached only in
`$XDG_CACHE_HOME/mango/wallpapers/thumbnails`. The cache key is a SHA-256 of
the resolved absolute path plus the file modification time and size, so an
edited or replaced image gets a new thumbnail without a database. Images are
converted once to a 320 by 180 PNG through ImageMagick, written to an adjacent
temporary file, and atomically renamed. A per-key lock prevents duplicate work
under concurrent picker launches; stale locks, expired thumbnails (30 days),
and stale temporary files are pruned opportunistically. Undecodable images are
skipped instead of aborting the picker. The first screen is generated before
Rofi starts; later screens are generated on demand.

The ImageMagick adapter uses `magick` when available and falls back to
`convert`. Missing or failing ImageMagick is reported clearly.

## Application and swaybg

`swaybg` is the single wallpaper process. Before starting a new instance the
runtime terminates the recorded process (verified by its `/proc` start time)
and any registered `swaybg` process, then starts one detached instance with
`-m fill`. The pid is stored in
`$XDG_CACHE_HOME/mango/wallpapers/swaybg.pid`; its log is
`$XDG_CACHE_HOME/mango/wallpapers/swaybg.log`. Unrelated applications and
other wallpaper managers are not scanned or killed. There is no systemd unit,
daemon, or supervisor. A missing binary, immediate exit, or non-zero exit is a
clear error and leaves the state file unchanged.

## Theme interaction

Applying a wallpaper with a static theme (Monochrome, Catppuccin, Gruvbox)
only applies the image and records history. It does not invoke Matugen and
does not rewrite any of the six application color outputs or `theme.toml`.

When the active selection is Material You, applying a wallpaper validates the
image, runs the existing Matugen pipeline, renders all six application outputs
(Mango, Waybar, Rofi, Kitty, SwayNC, Luciole) through the existing single
renderer, applies the image, and commits the outputs before recording state. The
`wallpaper` key in `theme.toml` is updated to the applied path because Material
You requires it; a failure in Matugen or rendering restores the previous
`swaybg` instance and leaves `theme.toml` and `wallpaper.toml` untouched.

`mango theme set Material-You` still accepts a wallpaper already stored in
`theme.toml`. When that key is absent it now falls back to the current image in
`wallpaper.toml`, so switching from a static theme to Material You reuses the
last applied wallpaper without adding a wallpaper key to static selections.

## Deployment

The runtime sources are `scripts/lib/wallpaper.py` and
`scripts/lib/wallpaper_menu.py`; the installer copies them to
`$XDG_CONFIG_HOME/mango/cli/lib/` and the picker RASI into the profile Rofi
directory, as declared in `profiles/deployment-map.yaml`. Everything is an
ordinary installed file: no symlinks, no checkout execution, no `~/.local/bin`,
and no second installer. `wallpaper.toml` is app-owned state and is not part of
the installer manifest.

Tests use temporary XDG roots and mocked `magick`, `swaybg`, `rofi`, and
`matugen` executables. They cover discovery, categories, spaces and Unicode,
thumbnail reuse and pruning, cancellation, favourites, random, restore,
path escapes, swaybg replacement and failure, static palette preservation, the
Material You pipeline and its failure path, state and `theme.toml` sync, and
installer deployment in both profiles. Visual inspection of the picker in a
live Mango session remains a manual check.
