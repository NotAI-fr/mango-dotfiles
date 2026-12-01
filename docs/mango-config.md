# Mango configuration and profile entrypoints

## Sources and profile output

The maintained files are:

- `config/mango/config.conf` — shared entry point and imports.
- `config/mango/config.d/settings.conf` — small visual baseline.
- `config/mango/config.d/layout.conf` — five tags, each persistent while empty
  and assigned the `dwindle` layout.
- `config/mango/config.d/keybinds.conf` — workspace view/move and launch-file
  imports.
- `config/mango/launch.conf.in` — single maintained profile command template.

`profiles/deployment-map.yaml` is authoritative. Both profiles copy the four
maintained files individually into `xdg_config://mango/`; the launch template is
rendered into `xdg_config://mango/launch.conf`. The same file map renders the
profile-aware application entrypoints from `config/rofi/config.rasi.in` and
`config/kitty/kitty.conf.in`:

- coexist: `rofi/mango.rasi` and `kitty/mango.conf`;
- standalone: `rofi/config.rasi` and `kitty/kitty.conf`.

Coexist command values specify
`rofi -config <resolved-XDG-config>/rofi/mango.rasi` and
`kitty --config <resolved-XDG-config>/kitty/mango.conf`. Standalone uses plain
`rofi -show drun` and `kitty`, leaving normal configuration discovery intact.
Coexist never writes `rofi/config.rasi` or `kitty/kitty.conf`. Its Kitty
entrypoint includes the existing user `kitty.conf` first only when that file
exists at render time, then the generated colour snippet. If the file is
absent, the include is omitted instead of writing a placeholder or leaving a
dangling reference; rerun the installer after creating `kitty.conf` to add the
include. The Mango, Rofi, and Kitty `colors.*.in` snippets are outputs of the
shared theme renderer. The installer renders them during its validation pass
and writes them before the theme selection; `mango theme set` refreshes the
same files later from the installed runtime.

Rendered paths are inserted into Rofi, Kitty, and Mango syntax without shell
quoting. The installer therefore accepts only `[A-Za-z0-9._/+-]` in a rendered
config path and rejects roots containing spaces, quotes, or other metacharacters
during planning, before any write. XDG references in launch values and
placeholder destinations use the same grammar: whitespace or a quote ends the
URI, so author-written quoting around a reference is preserved rather than
swallowed or inserted twice. Installation parsing is static; launching the
rendered Rofi, Kitty, and Mango CLI commands still needs a graphical session.

## Core compositor settings

`config/mango/config.d/settings.conf` contains the output, appearance, and
animation settings. Mango 0.19.5's `monitor_rule` syntax is used with anchored
exact-name regular expressions:

```conf
monitor_rule=name:^HDMI-A-2$,width:1920,height:1080,refresh:60,x:0,y:0,scale:1,primary:1
monitor_rule=name:^eDP-1$,disable:1
```

The external connector is the DRM name `HDMI-A-2` (not the XRandR alias
`HDMI-2`). It runs at 1920×1080, 60 Hz, origin 0,0, scale 1, and is marked the
XWayland/RandR primary. The internal `eDP-1` panel is disabled. To enable it
later, replace its `disable:1` rule with `monitor_rule=name:^eDP-1$,x:1920,y:0,scale:1`
(or add its supported width, height, and refresh after checking with
`wlr-randr`), then reload or restart Mango.

The desktop uses 2-pixel borders, 8-pixel inner gaps, 12-pixel outer gaps, a
near-black root, dark-grey inactive borders, and light-grey focused borders.
Accent, urgent, overlay, split, and drag colors are neutral greys. Blur and
shadows are disabled; corner radius is 3 pixels. Colors use Mango's
`0xRRGGBBAA` format.

Window open, close, move, and tag transitions use short 140–180 ms slide
animations, with fade effects disabled. The setting names and values are present
in the installed `/etc/mango/config.conf` sample and pass the 0.19.5 parser.


Bindings implemented: Super+1 through Super+5 view tags 1–5;
Super+Shift+1 through Super+Shift+5 move the focused window to those tags;
Super+Space opens Rofi; Super+Q launches Kitty; Super+C closes the focused
window; Super+W opens the wallpaper picker and Super+T opens the theme picker.
The picker bindings execute the installed
`$XDG_CONFIG_HOME/mango/cli/mango` command, never a script from the Git
checkout. Super+Tab opens Mango's native workspace overview using the `all`
scope. Super+F toggles fullscreen, and Super+V toggles floating. Super+Arrow
focuses in that direction; Super+Shift+Arrow reorders the focused tiled window.
Super+Shift+R reloads the complete imported config. Super+left-drag moves a
window and Super+right-drag resizes it.

The generated import chain is self-contained. Mango uses the packaged
`/etc/mango/config.conf` sample only as a fallback when no user config exists;
this config exists, so the sample's example Super+N binding to `switch_layout`
is not active. That layout shortcut is therefore not part of this desktop.
Standalone uses Super+N for SwayNC's control centre and starts SwayNC once;
coexist has neither the binding nor the autostart and continues to use Dunst.

## Runtime verification

Inspected on 2026-11-29:

- `pacman -Q mangowm` reports `mangowm 0.19.5-1`; `mango -v` reports
  `mango 0.19.5(release)`. The minimum supported version is **0.19.5**, the
  first version validated for the required overview dispatch in this project.
- `/etc/mango/config.conf` and `/etc/mango/config.toml` exist. Both shipped
  examples pass `mango -c <file> -p`.
- `/usr/share/wayland-sessions/mango.desktop` launches `mango`.
- `/usr/lib/systemd/user/mango-session.target` is bound to
  `graphical-session.target` and ordered after
  `graphical-session-pre.target`.
- `/usr/share/xdg-desktop-portal/mango-portals.conf` selects GTK by default,
  wlr for ScreenCast and Screenshot, and no Inhibit backend. Mango's session
  descriptor declares `DesktopNames=mango;wlroots`, so the maintained user
  override is `~/.config/xdg-desktop-portal/mango-portals.conf`.
- The installed parser accepts the repository config/import chain and both
  rendered profile launch includes. It emits no parser `[ERROR]` lines.
- `config/mango/config.d/keybinds.conf` binds Super+Tab to
  `toggleworkspaceoverview,all`. Upstream documents that `all` previews every
  tag up to `tag_num`, including empty workspaces, and supports workspace/window
  selection and dragging. This is the native workspace overview, not
  `enteroverview` or the ordinary window overview.

The coexist and standalone configuration sources were validated with the
installed parser through their complete relative import chains and rendered
launch includes. This includes the exact output rules, animation settings, and
all new dispatchers and mouse bindings. The validator checks that `mango -v` is
at least 0.19.5; that the exact Super+Tab `all` binding exists once; that
Super+C closes, Super+Q launches the profile Kitty, Super+W/Super+T call the
installed Mango CLI, and Super+Space opens Rofi; that no obsolete
Super+Enter/Super+Q-close/Super+Shift+N/Super+N-layout binding remains; and
that parser output contains no `[ERROR]` or binding-conflict warning for either
profile. It also checks that Super+N is absent in coexist and is the sole
SwayNC toggle in standalone. Mango has historically returned a zero status for
some parser errors, so diagnostics are inspected as well.

## One-time installer

`scripts/install.py` is the only installation command. It reads the explicit
file map, renders all installer and theme files in memory, and then applies the
conflict policy to installer entrypoints: a missing destination is installed,
an identical destination is skipped, and a different existing destination is a
conflict. Any conflict stops the complete install before a write; `--force`
explicitly permits overwriting only the declared installer targets. The four
generated theme files are refreshed on every successful run.

```sh
python scripts/install.py --profile coexist
python scripts/install.py --profile standalone
python scripts/install.py --profile standalone --theme monochrome
python scripts/install.py --profile standalone --dry-run
python scripts/install.py --profile standalone --root /tmp/mango-test
```

`--root` writes only under `<root>/config`, `<root>/data`, `<root>/state`, and
`<root>/cache`; the current installer writes application config only, so
state/data/cache remain absent. Installation order is installer entrypoints
(including the `mango/cli` runtime), then the six generated theme outputs,
then `mango/theme.toml` last. Missing
selection defaults to Monochrome; an existing selection is preserved unless
`--theme` is supplied. Material You needs `--wallpaper` or a previously stored
wallpaper path.

There is no plan/apply/rollback subcommand, transaction ID, ownership hash,
journal, backup folder, rollback archive, or persistent state. Re-running is
safe: unchanged installer files are skipped and generated theme files are
refreshed. A failed run can be fixed and rerun; there is no automatic
cross-file rollback.

The installer resolves XDG roots from `XDG_CONFIG_HOME` with the standard
`$HOME/.config` default, rejects protected `i3`, `polybar`, `picom`, and `dunst`
namespaces, and rejects traversal, symlinked managed destinations or ancestors,
unsupported encodings, unresolved tokens, and paths that cannot be inserted
unquoted. The read-only coexist Kitty user include is the sole exception: a
final symlink to a regular file is accepted, including a dotfiles target
outside the XDG root, while dangling symlinks, directories, and symlinked
ancestors are rejected. The installer never copies whole app directories,
deletes unrelated files, or uses `rsync --delete`.

Disposable validation:

```sh
test_root="$(mktemp -d /tmp/mango-dotfiles-check.XXXXXX)"
python scripts/install.py --profile coexist --root "$test_root" --dry-run
python scripts/install.py --profile coexist --root "$test_root"
rm -rf "$test_root"
```

The test suite creates its own temporary roots and exercises exact coexist and
standalone trees, preservation of foreign i3/Waybar/Rofi/Kitty files, install
and skip behavior, conflict refusal, `--force` scope, dry-run, protected paths,
traversal, symlinked destinations and ancestors, missing/regular/symlinked/
dangling/directory Kitty user configs, missing sources, duplicate destinations,
the six theme outputs, theme preservation and switching, Luciole config and
palette roles, portal policy preservation, package profile roles, and
installed-parser checks. Do not point it at the normal home XDG roots.

## Manual coexist session test

No live files are installed by the project. To test a disposable copy while
keeping the i3 installation intact:

1. From the repository, create a temp root and install the coexist profile as
   above. Inspect `$test_root/config/mango/config.conf`, `launch.conf`,
   `$test_root/config/rofi/mango.rasi`, and
   `$test_root/config/kitty/mango.conf`; do not copy them to `~/.config`.
2. The installer already wrote the six generated colour files,
   `$test_root/config/mango/theme.toml`, and the installed
   `$test_root/config/mango/cli` runtime. Optionally verify a theme refresh
   with:
   ```sh
   XDG_CONFIG_HOME="$test_root/config" XDG_STATE_HOME="$test_root/state" \
   XDG_DATA_HOME="$test_root/data" XDG_CACHE_HOME="$test_root/cache" \
   "$test_root/config/mango/cli/mango" theme set Catppuccin
   ```
   The theme writes ordinary app config files only and creates no ownership
   record, transaction directory, or XDG state. It reads the profile from
   `$test_root/config/mango/theme.toml`.
3. Create a temporary per-user session descriptor at
   `~/.local/share/wayland-sessions/mango-dotfiles-test.desktop` with:

   ```ini
   [Desktop Entry]
   Name=Mango Dotfiles Test
   Comment=Temporary Mango configuration test
   Exec=/usr/bin/mango -c /tmp/REPLACE_WITH_ROOT/config/mango/config.conf
   Type=Application
   ```

   Replace the path with the printed temp root. This is a separate test entry;
   leave the packaged `mango.desktop` and all i3/Dunst files untouched.
4. Save work and log out of i3 normally. At the display manager, choose
   “Mango Dotfiles Test” and log in. Do not launch a nested Mango compositor
   from i3 or start/stop shared user services to simulate a session.
5. Test Super+1…5, Super+Shift+1…5, Super+Space, Super+Q, Super+C, Super+W, and
   Super+T against the rendered Rofi, Kitty, and installed Mango CLI commands.
   Confirm the five numbered tags remain available when empty and dwindle is
   active. In standalone, confirm Super+N toggles SwayNC and SwayNC starts only
   once; in coexist, confirm there is no SwayNC binding or autostart and Dunst
   remains the notification provider. Super+Tab opens the native workspace
   overview; verify all five previews remain visible while empty, and test
   selection and window dragging. If Luciole is installed, also launch it,
   switch Grid/List/Columns and split view, open image/video/text/PDF previews,
   run `luciole config validate ~/.config/luciole/config.toml`, change a theme,
   and confirm `settings.toml` changes survive reinstall and theme refresh. Open
   a portal file dialog and check the screen-capture portal still uses wlr.
6. Log out of Mango normally and select the existing i3 session at the display
   manager. After returning to i3, remove only the temporary session descriptor
   and delete the disposable temp root. There is no installer transaction or
   rollback step.

The current sandbox cannot inspect the active user systemd/D-Bus session; its
read-only `systemctl --user status mango-session.target` probe was denied by
the user-bus sandbox. Static unit/session files were inspected, but actual
session lifecycle remains a manual verification item.
