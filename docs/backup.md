# Live configuration backup

`scripts/backup` is a small rsync utility for keeping a reviewable snapshot of
selected live application configurations in Git. It is not part of the
installer, does not deploy anything, and does not maintain an index or
background service.

## Destination

The snapshot is always written below the repository:

```text
backups/live-config/.config/
├── mango/
├── waybar/
├── kitty/
├── rofi/
├── mpd/
├── rmpc/
├── swaync/
├── dunst/
├── picom/
├── wlogout/
├── fastfetch/
├── mpv/
└── colorschemes/
```

Each directory mirrors its source from `$XDG_CONFIG_HOME` (normally
`~/.config`), including nested files and ordinary generated theme colours.
Whole live directories are copied; they are never written into `config/` or
`themes/`. Only the selected allowlist above is backed up, not all of
`~/.config`.

The required Mango, Waybar, Kitty, Rofi, MPD, and rmpc configurations are
included. SwayNC, Dunst, Picom, wlogout, fastfetch, mpv, and `colorschemes`
are also included because they are user-maintained desktop configurations
from the previous backup workflow or the current desktop design. The old
workflow's i3 and Polybar trees are intentionally excluded: they are outside
this repository's scope and can contain private scripts or tokens. Wallpapers,
media, shell startup files, and `~/.config` itself are not copied.

## Command

```sh
scripts/backup
scripts/backup --dry-run
scripts/backup --repo /path/to/mango-dotfiles
scripts/backup --config-home /path/to/config
```

`--repo` defaults to the repository containing the script. It can also be set
with `MANGO_DOTFILES_REPO` for a wrapper or alternate checkout. `--config-home`
defaults to `$XDG_CONFIG_HOME`, or `$HOME/.config` when that variable is unset.

Options:

- `--dry-run` shows what rsync would change and writes nothing.
- `--no-pull` skips the optional Git fast-forward pull.
- `--repo PATH` selects the repository root.
- `--config-home PATH` selects the source configuration root.

## Shell function

Add a function to the shell startup file so the command is available as
`backup`. This has not been added to the live shell configuration
automatically:

```zsh
backup() {
  "$HOME/mango-dotfiles/scripts/backup" "$@"
}
```

The same function works in Bash. It accepts the options above. Replace any
older `backup` alias that points at a previous dotfiles checkout.

## Git behaviour

The script discovers or accepts the repository root, stays on the current
branch, and never switches branches. Automatic pulling happens only when both
conditions are true:

- the working tree is clean, including untracked files; and
- the current branch has a usable configured upstream.

When both hold, the script runs `git pull --ff-only` before rsync. If the pull
cannot fast-forward because the branch has diverged, the fetch fails, or the
upstream is unusable, the script warns and continues the backup without
discarding or merging local work. A dirty tree produces the same warning and
skips the pull. With no upstream, it reports that and skips the pull.
`--no-pull` skips the pull unconditionally, and `--dry-run` never pulls.

After rsync it prints `git status`. It does not stage, commit, or push. Review
the snapshot and commit it yourself.

## Copy and deletion safety

rsync runs once per selected application with `--archive`, `--checksum`,
`--delete`, `--delete-excluded`, `--safe-links`, and transient-file excludes.
The trailing slashes mirror each source directory into the corresponding
snapshot directory. The scoped deletion removes files only inside that one
snapshot application directory, so removed live files are also removed from
the snapshot. `--delete-excluded` also removes an old snapshot file when it now
matches an exclusion rule instead of preserving that stale copy.

If a source directory is missing or is a symlink, that application is skipped
without deleting its existing snapshot. A nested symlink is not followed; an
unsafe link that points outside the copied tree is ignored. Destination
ancestors are rejected if they are symlinks, and the destination must resolve
inside the repository. Paths are quoted, so spaces are supported.

MPD database, log, pid, state, and sticker files are excluded. Common sockets,
runtime files, logs, locks, temporary/editor files, caches, bytecode, and
nested `.git` directories are excluded. Generated colours and
`mango/theme.toml` are not excluded.

There is no restore command, scheduled job, daemon, log, state directory, or
metadata file. Use normal Git history and normal file copies to restore a
snapshot.
