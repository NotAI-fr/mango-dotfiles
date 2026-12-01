# Live configuration backup

`scripts/backup` is a small rsync utility for keeping a reviewable snapshot of
selected live application configurations in Git. It is not part of the
installer's theme/deployment work, does not deploy anything, and does not
maintain an index, log, daemon, or persistent state directory.

The installer copies the maintained source to
`$XDG_CONFIG_HOME/mango/cli/backup` (normally
`~/.config/mango/cli/backup`) with mode `0755`. The Fish `backup` function
invokes that installed copy with `--publish`; it never executes the script
from this Git checkout. The installed helper locates the repository at
`~/mango-dotfiles` by default, or at `MANGO_DOTFILES_REPO` / `--repo` when
explicitly overridden.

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
├── colorschemes/
└── fish/
```

Each directory mirrors its source from `$XDG_CONFIG_HOME` (normally
`~/.config`), including nested files and ordinary generated theme colours.
Whole live directories are copied; they are never written into `config/` or
`themes/`. Only the selected allowlist above is backed up, not all of
`~/.config`.

The required Mango, Waybar, Kitty, Rofi, MPD, rmpc, and Fish configurations are
included. SwayNC, Dunst, Picom, wlogout, fastfetch, mpv, and `colorschemes`
are also included because they are user-maintained desktop configurations
from the previous backup workflow or the current desktop design. The old
workflow's i3 and Polybar trees are intentionally excluded: they are outside
this repository's scope and can contain private scripts or tokens. Wallpapers,
media, shell startup files outside `~/.config/fish`, and `~/.config` itself
are not copied. In particular, Zsh history and Zsh startup files remain
untouched.

## Command

The installed command is:

```sh
~/.config/mango/cli/backup
~/.config/mango/cli/backup --dry-run
~/.config/mango/cli/backup --publish
```

The Fish shortcut, installed with the Fish configuration, is the same thing
with publishing enabled by default:

```sh
backup
```

For development, `scripts/backup` can be run from the checkout. Do not wire a
runtime shortcut to that path.

Options:

- `--publish` stages only `backups/live-config`, commits the snapshot
  changes, and pushes the current branch to its configured upstream.
- `--dry-run` shows the rsync changes and the publish plan without pulling,
  writing files, staging, committing, or pushing.
- `--no-pull` skips the optional fast-forward pull in snapshot-only mode and
  skips fetching/pulling before a publish.
- `--repo PATH` selects the repository root. The default is
  `$HOME/mango-dotfiles`; `MANGO_DOTFILES_REPO` overrides the default.
- `--config-home PATH` selects the source configuration root.
- `--help` prints the command help.

## Snapshot-only behaviour

Without `--publish`, the command mirrors the allowlist, prints the destination,
and prints `git status`. It does not stage, commit, or push. This remains the
default when invoking the helper directly, so inspection and manual review are
always available.

It discovers the repository, stays on the current branch, and never switches
branches. Before the snapshot it may fast-forward when both conditions hold:

- the working tree is clean, including untracked files; and
- the current branch has a usable configured upstream.

It then runs `git pull --ff-only`. If the pull cannot fast-forward because the
branch has diverged, the fetch fails, or the upstream is unusable, it warns and
continues without discarding or merging local work. A dirty tree produces the
same warning and skips the pull. With no upstream, it reports that and skips the
pull. `--no-pull` skips the pull unconditionally, and `--dry-run` never
pulls.

## Publishing behaviour

`--publish` is deliberately stricter than snapshot-only mode. Before writing
the snapshot it checks that:

- a branch is checked out (not a detached HEAD);
- the branch has a configured upstream;
- there are no staged changes;
- there are no unstaged or untracked changes outside
  `backups/live-config`.

If those checks pass, it fetches the upstream. It refuses to continue if the
branch has diverged. If the branch is strictly behind, it fast-forwards with
`git pull --ff-only` before taking the snapshot. If the snapshot itself has
local uncommitted changes, it skips that fetch/pull rather than risking a
conflict, and the later push may fail safely.

After rsync it stages only `backups/live-config` (using path-scoped
`git add`/`git add -u`, never `git add -A`), verifies every staged path is
below that directory, and commits with:

```text
Backup live configuration snapshot
```

If nothing changed, it reports that and does not create an empty commit. If the
branch is already up to date, it reports that there is nothing to push.
Otherwise it pushes the current branch to its configured upstream with terminal
prompts disabled. It never uses force, never switches branches, and never
stages unrelated files.

A push failure is reported as an error and the local snapshot commit is kept,
so the user can resolve the remote state and push manually. A non-backup commit
that is already ahead of the upstream is refused rather than published.

If the worktree becomes dirty with unrelated changes between the preflight
check and staging, the staged-path verification still refuses to commit them.
If the commit fails, the snapshot changes stay staged for inspection.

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
