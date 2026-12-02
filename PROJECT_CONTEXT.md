# Project Context

This file is the single source of truth for the project: where it is going,
what has been decided, what was rejected, and how far along it is. If another
file in the repo disagrees with this one, this one wins.

Last updated: 2026-12-02 (Monochrome theme and theme switcher skeleton).

## 1. Direction

A personal Arch Linux desktop built on the MangoWC compositor. It is for one
person (David) and one machine, not a general-purpose product.

- **Machine:** ThinkPad S440, i5-4200U with Intel graphics plus a Radeon HD
  8670M.
- **Screen:** one external 1080p 60 Hz monitor on `HDMI-A-2`. The laptop
  screen (`eDP-1`) stays off.
- **Goal:** clean, fast, attractive, and easy to understand.

**Plan, in three stages:**

1. Build a minimal set of starter dotfiles.
2. Reinstall Arch with Mango only.
3. Grow the full vision while living in the new desktop.

**Theme order:** Monochrome must work at the reinstall. Material You comes
next, then Catppuccin and Gruvbox.

## 2. Settled decisions

These are agreed. Don't reopen them without new evidence.

### How the repo is built and installed

- **No Python.** The repo holds plain config files and small, readable bash
  scripts.
- **GNU Stow puts configs in place.** The repo holds one folder per app,
  shaped like your home folder. Stow creates links from `~/.config/...` back
  into the repo, so editing a file in the repo edits the live config.
- **One plain bash install script.** It installs the package list and runs
  stow. Nothing else.
- **No i3 coexistence.** After the reinstall the system is Mango only. Until
  then, the current i3 setup stays untouched.

### Mango config

- **Modular.** The main `config.conf` does nothing except pull in smaller
  files: colours, keybinds, startup, animations, layout, monitors, and so on.
  To change keybinds, you open the keybinds file and nothing else.

### Theme system

- **Four themes:** Monochrome, Catppuccin and Gruvbox (fixed colours), plus
  Material You (colours generated from the wallpaper by Matugen).
- **Every app follows the theme**, including GTK3/GTK4 apps and Qt apps
  (qt6ct, plus `kdeglobals` for Kate).
- **How colours reach each app:**
  - *Easy apps* read a separate colours file. Switching theme swaps that file.
  - *Mixed apps* (for example rmpc, whose theme file mixes colours with
    layout) get one template with colour placeholders written in Matugen's
    syntax. For Material You, Matugen fills in the placeholders. For the fixed
    themes, a palette file (a list of `name = #hex` lines) is filled into the
    same placeholders by a small bash/sed step.
- **The theme switcher** writes the colours, then reloads everything it can.
  Some GTK and Qt apps only pick up new colours after you close and reopen
  them.
- **How this was built (2026-12-02):** every app's colours, easy or mixed,
  come from one template in `themes/templates/`, written in Matugen's
  placeholder syntax (`{{colors.primary.default.hex}}`, or `.hex_stripped`
  for the digits without `#`). For an easy app the template is just its small
  colours file; for a mixed app (rmpc) it is the whole theme file. One
  mechanism for both keeps the script tiny, and Material You can later point
  Matugen at the very same templates. The templates folder is shaped like the
  home folder, so a template's path is where its output goes.
- **Palette names are Matugen's** (`primary`, `surface_container_high`,
  `on_surface_variant`, ...). Six extra names (`red`, `green`, `yellow`,
  `blue`, `magenta`, `cyan`) are only for the terminal's 16 colours; under
  Material You they would be Matugen "custom colours".
- **Generated colour files are not in the repo's stow packages.** The
  `theme` script writes them straight into `~/.config` as ordinary files, so a
  theme switch never changes the repo. The flip side: a fresh install must run
  `theme monochrome` once after stow, or apps start without their colours.
- **The active theme** is a one-line text file, `~/.config/current-theme`.

### Wallpapers

- **The walls live in this repo**, in a `walls/` folder with one subfolder
  per theme (about 200 MB). The install script puts them in
  `~/Pictures/Walls/`.

### Wallpaper picker

- A rofi menu that shows `~/Pictures/Walls/<active theme>/`.
- No favourites and no random option. Fast and simple.
- Under Material You, picking a wallpaper re-themes everything.

### Waybar

- **Shared pieces:** `modules.jsonc` (what each module does) and `colors.css`
  (written by the theme switcher).
- **One folder per layout**, each with `config.jsonc` (where modules sit) and
  `style.css` (shape, font, transparency):
  - *minimal:* slim, border underneath, slightly transparent.
  - *notch:* a centred pill attached to the top edge.
  - a third layout is undecided.
- A rofi menu on a keybind switches the layout and restarts Waybar.
- **Media module:** Waybar's built-in MPRIS module, so it works with any
  player (rmpc, Spotify, YouTube). Left click = previous, middle =
  play/pause, right = next.

### Notifications and quick settings

- SwayNC shows notifications and its panel doubles as quick settings:
  volume, night light, Do Not Disturb.

### Wayland tools

| Job | Tool |
| --- | --- |
| Clipboard history | cliphist, with a rofi menu that has a "clear" option |
| Screenshots | grim + slurp |
| Screen recording | wf-recorder, driven by David's rofi recorder script ported to Wayland |
| Night light | wlsunset, with a Waybar button |
| Lock screen | hyprlock (blurred wallpaper + clock) |
| Idle | hypridle, plus a caffeine toggle to stop the screen locking |
| Power menu | wlogout |
| Launcher, Bluetooth, Wi-Fi | rofi (launcher, Bluetooth script, new Wi-Fi menu) |
| Music to USB | a tiny rsync script mirroring `~/Music` to the USB drive, deleting removed files (replaces FolderSync) |

### Reused configs

Take these from David's separate `dotfiles` repo (`~/dotfiles` on his PC) as
they are: fish, ox, rmpc, starship and the rofi scripts.

### Look

- Font: JetBrainsMono Nerd Font everywhere (chosen 2026-12-02 in the
  Monochrome task; FiraMono is gone).
- Corner radius: 10px for windows and panels (Mango windows, rofi, SwayNC,
  notifications, wlogout buttons), 6px for buttons and widgets inside them,
  fully round for sliders and the lock-screen password box.
- Accent: every theme has one `primary` colour that marks the focused window,
  the selected row and active buttons. Monochrome's accent is bright white
  against softer grey text.
- Icons: Papirus-Dark with papirus-folders.
- Cursor: Bibata Modern.

### Apps

kitty, fish, starship, zoxide, fastfetch, btop, ox, kate, rmpc + mpd,
syncthing, gthumb, luciole (main file manager, also used as the file-chooser
dialog through the desktop portal), helium, proton-pass, vesktop, fragments,
budslink, pipewire.

Not migrating: Lutris and games.

## 3. Rejected approaches

Don't bring these back.

- The Python installer and Python theme engine.
- The palette schema validator.
- The deployment manifest (`profiles/deployment-map.yaml` and friends).
- Coexist profiles (running Mango beside i3 from the same repo).
- The transaction / file-ownership design for installs.
- The Everforest theme.

## 4. Audit findings (2026-12-02)

- About 1.5k lines of config are worth keeping.
- About 11k lines of Python, tests and docs are to be removed.
- Visual problems to fix: mixed fonts, corner radii that don't match, and no
  accent colour.

## 5. Fresh start, and where the old work went

On 2026-12-02 the repo started fresh: `main` holds only this file, and
everything is rebuilt from here. Nothing was lost. The old work sits on the
`archive/old-design` branch, a frozen copy you never need to touch. `main` is
the only place that matters.

Pieces to bring back, and where they come from:

| What | Where it comes from |
| --- | --- |
| Mango keybinds, settings, layout | `archive/old-design`, folder `config/mango/` |
| Waybar modules, SwayNC config, Luciole config, portal file | `archive/old-design`, folder `config/` |
| Monochrome, Catppuccin, Gruvbox colour lists | `archive/old-design`, folder `themes/palettes/` |
| ox, rmpc, starship, kitty, rofi scripts | David's old `dotfiles` repo on GitHub |
| Walls: catppuccin, gruvbox, monochrome | David's old `dotfiles` repo, folder `Walls/` |
| Material You walls | Only on David's PC (`~/Pictures/Walls/material-you`); save before the reinstall |
| fish config | Only on David's PC (`~/.config/fish`) |

The 9 Everforest walls are left behind, along with the Everforest theme.

## 6. Remaining work (in order)

1. ~~Bring the pieces above into stow folders (no Python), plus the walls.~~
   Done 2026-12-02, see the "Where things live" map below and the progress log.
2. ~~Monochrome theme plus the theme switcher skeleton.~~ Done 2026-12-02,
   see the progress log. Its live checks are still owed (see "Theme: still to
   check live" below).
3. Install script. It should run stow with `--no-folding` (see the map), stow
   the new `bin`, `gtk` and `qt6ct` packages, install `adw-gtk-theme`,
   `qt6ct`, `ttf-jetbrains-mono-nerd`, `papirus-icon-theme` and
   `bibata-cursor-theme`, and then run `~/.local/bin/theme monochrome` once.
   `~/.local/bin` must be on the PATH (fish: `fish_add_path ~/.local/bin`).
4. Waybar minimal layout.
5. SwayNC panel.
6. Wayland tool scripts, including the ports listed under "Needs Wayland
   porting" below.
7. Dry-run review of the whole thing.
8. Before the reinstall, copy from the PC into the repo: `~/.config/fish`
   (as a `fish/` package) and `~/Pictures/Walls/material-you` (into
   `walls/Pictures/Walls/material-you`).
9. Reinstall Arch.
10. Material You, then Catppuccin, then Gruvbox, then the notch layout.

### Needs Wayland porting (imported as-is, will not work yet)

| File | Problem | Fix planned |
| --- | --- | --- |
| `rofi/.config/rofi/rofi-record.sh` | Records with `ffmpeg -f x11grab` (X11 only) | Rewrite around wf-recorder + slurp |
| `rofi/.config/rofi/clipboard-menu.sh` | Pastes with `xclip` (X11 only) | Swap `xclip -selection clipboard` for `wl-copy`; Mango also needs `exec_once=wl-paste --watch cliphist store` so history gets recorded |
| `wlogout/.config/wlogout/layout` | "Logout" runs `hyprctl dispatch exit` (Hyprland only) | Use Mango's quit command |
| `mango/.config/mango/cli/night-light` | Uses gammastep; the agreed tool is wlsunset | Port when building the SwayNC panel |
| `waybar/.config/waybar/modules.jsonc` | Media module is the `mpd` one; the agreed one is MPRIS (left prev, middle play/pause, right next) | Change when building the Waybar minimal layout |

### Theme: still to check live

Nothing below has been seen on a real screen yet.

- Does each app pick up the new colours the way the table in section 9
  ("How each app gets the new colours") says? Especially the GTK nudge
  (gsettings), the qt6ct touch and the Kate signal, which are best guesses.
- Does Mango accept `env=QT_QPA_PLATFORMTHEME,qt6ct` in `env.conf`, and does
  hyprlock accept `source = ~/.config/hypr/colors.conf` with `$name` colours?
- Does rmpc find its theme at `~/.config/rmpc/colors.ron` (config says
  `theme: "colors"`)? If not, the template moves to
  `themes/templates/.config/rmpc/themes/colors.ron`. This location was
  inherited, not changed.
- Do GTK 3 apps follow `gtk.css` with adw-gtk3-dark, do GTK 4 apps follow it,
  and does Kate follow `kdeglobals` plus qt6ct? (`theme` now sets the GTK
  theme to adw-gtk3-dark and the colour scheme to dark through gsettings.)
- Luciole's `colors.toml` keys come from the old design's research; check
  Luciole actually uses them.
- The look itself: is white-as-accent enough, or does Monochrome want a hint
  of colour? It is one line (`primary`) in `themes/palettes/monochrome.colors`.
- Waybar's style was left alone (its layout task comes later), so its tooltip
  radius is still 8px and its floating radius 17px; bring them onto the
  10/6 rule in that task. wlogout's icons are fixed grey SVGs.

### Known loose ends (not broken, just noted)

- **Not imported on purpose:** the old rofi theme switcher, wallpaper picker,
  bar-layout switcher, system menu and power menu (all X11/Polybar, and all
  being rebuilt), the rofi config menu (points at i3/Polybar files), the
  `cliphist-watch.sh` X11 clipboard watcher, rmpc's `config-cava.ron`, the
  fastfetch GIF folders (30 MB, not used by `config.jsonc`), the old
  `foldersync` script (replaced by the planned rsync music script) and Luciole's
  colour file (comes with the theme switcher).
- **btop:** there is no btop config in the old repo, so btop runs with its
  defaults until one is added.
- **Wayland-only Hyprland files:** only `hypridle.conf`, `hyprlock.conf` and
  the two scripts hyprlock uses were taken. Mango does not start hypridle yet;
  add `exec_once=hypridle` when the lock/idle task comes up.

## 7. Testing rule

Passing tests don't prove the live desktop works. Every task records two
things separately:

- **Checked by Claude:** what was tested in the repo, and how.
- **Verified live by David:** what David saw working on the real desktop.

Anything not yet seen live is listed as unverified.

## 8. Progress log

Add one entry per task: what changed, why, test evidence, what was verified
live, and what is left.

- **2026-12-02:** Fresh start. Created this file and removed everything else
  from `main`. The old work was kept on `archive/old-design`.
  Verified live: nothing (documentation only).
- **2026-12-02:** Imported the proven configs and the walls as stow
  packages (see section 9). Configs were copied as they were, with only these
  changes: Mango's installer template became a plain `config.d/launch.conf`
  (SwayNC now starts with `exec_once=swaync` instead of the old systemd
  target; the wallpaper and theme keys were dropped because they called the
  removed Python CLI); kitty and rofi colour files now hold the Monochrome
  colours directly instead of pointing at the old `~/.config/colorschemes`
  folder; Waybar and SwayNC got a plain `colors.css` with the Monochrome values
  the old Python renderer used to produce; `/home/nobloat/` paths in mpd and
  rmpc became `~/`; stale installer comments were removed.
  Checked by Claude: `stow -n` (dry run) and a real `stow --no-folding` into a
  throwaway home folder linked all 110 files with no conflicts and no broken
  links, and `stow -D` removed them cleanly; stow refuses (and changes
  nothing) when a real file is already in the way; every script passes
  `bash -n`; the Waybar, fastfetch and SwayNC JSON files parse.
  Verified live by David: nothing yet. No config has been run on a real Mango
  session, so whether Mango, Waybar, SwayNC, rofi, hyprlock and the rest
  start and look right is unverified.
  Left: the ports and loose ends listed in section 6, plus fish and the
  Material You walls from the PC.
- **2026-12-02:** Monochrome theme and the theme switcher skeleton.
  Added the `theme` script (`bin/.local/bin/theme`, about 110 lines of bash),
  plain palettes (`themes/palettes/*.colors`, replacing the old TOML ones)
  and one template per app in `themes/templates/` (Mango, Waybar, SwayNC,
  rofi, kitty, Luciole, hyprlock, wlogout, GTK 3, GTK 4, qt6ct, kdeglobals,
  rmpc). The old hand-written colour files left the kitty, rofi, Waybar and
  SwayNC packages; rmpc's theme file moved into the templates. Mango's colour
  lines moved from `settings.conf` to the generated `colors.conf`, and a new
  `env.conf` sets `QT_QPA_PLATFORMTHEME=qt6ct`. New stow packages: `bin`
  (the script), `gtk` (GTK settings: adw-gtk3-dark, Papirus-Dark, Bibata,
  font) and `qt6ct` (Qt settings pointing at the generated palette). Look
  fixes: JetBrainsMono Nerd Font in kitty, rofi, SwayNC, wlogout, hyprlock,
  GTK and Qt; radii brought to 10/6 in Mango, rofi, SwayNC and wlogout;
  Monochrome got a real accent (white over softer grey text, applied to the
  focused border, rofi's selected row, SwayNC toggles, wlogout hover, the
  lock screen ring, rmpc highlights); wlogout and hyprlock now take their
  colours from the theme instead of fixed values. Catppuccin and Gruvbox
  palettes were converted to the new format but are not wired or checked
  beyond the automatic test.
  Why one template per app instead of copying finished files: one mechanism
  for easy and mixed apps, and the same templates serve Material You later.
  Checked by Claude: `bash tests/theme-test.sh` passes (422 checks at the time): it runs
  `theme` for all three palettes against a throwaway home folder with fake
  reload commands, and checks every template is written with no leftover
  placeholder, the active theme is recorded, the right reload commands run
  only for running apps, an unknown theme or a palette missing a colour
  changes nothing, no stow package ships a generated file, and the script
  works through the `~/.local/bin/theme` link that stow makes. shellcheck is
  clean. A full `stow --no-folding` of every package into a throwaway home
  followed by `theme monochrome` and `theme gruvbox` worked, with no broken
  links and no changes to the repo. A planted bad placeholder made the test
  fail, as it should. Luciole's generated `colors.toml` parses as TOML.
  Verified live by David: nothing yet. See "Theme: still to check live" in
  section 6.
  Left: the live checks, the install-script steps in section 6 item 3, the
  rofi theme menu (it only needs to run `theme <name>`), and Material You.
  Same day, after David asked that the switcher reload the apps that need
  it: `theme` now also nudges GTK apps (a gsettings flip and back), touches
  `qt6ct.conf` for Qt apps and sends KDE's "palette changed" signal for Kate;
  rmpc already hot-reloads. Section 9 has a table of how each app gets the
  new colours. The test grew to 428 checks (fake gsettings and dbus-send, so
  your real settings are untouched) and passes; shellcheck is clean. None of
  the reloads has been seen live.

## 9. Where things live

Every top-level folder except `themes/` and `tests/` is one **stow package**: a small copy of your home
folder holding only that app's files. Running `stow --no-folding -t ~ kitty`
makes `~/.config/kitty/kitty.conf` a link pointing back into the repo, so
editing either one edits the same file. `--no-folding` links single files, not
whole folders, so files an app writes for itself (mpd's database, state files)
stay out of the repo.

| Package | Ends up at | What it is | Came from |
| --- | --- | --- | --- |
| `mango/` | `~/.config/mango/` | The window manager. `config.conf` only pulls in the files in `config.d/` | `archive/old-design` |
| | `config.d/settings.conf` | Monitor (HDMI-A-2 on, eDP-1 off), gaps, borders, corner radius, animations | |
| | `config.d/colors.conf` | Window colours. **Not in the repo:** written by `theme` | generated |
| | `config.d/env.conf` | Environment variables for apps (tells Qt apps to use qt6ct) | new |
| | `config.d/layout.conf` | Five workspaces, dwindle tiling | |
| | `config.d/keybinds.conf` | Window and workspace keys | |
| | `config.d/launch.conf` | Starts SwayNC and Waybar at login; Super+Space rofi, Super+Q kitty, Super+N panel | rebuilt from the old template |
| | `scripts/weather-tui.sh` | Weather window opened by clicking the Waybar weather module | |
| | `cli/night-light` | Night-light on/off and temperature, used by the SwayNC panel | |
| `waybar/` | `~/.config/waybar/` | The top bar | `archive/old-design` |
| | `modules.jsonc` | What every module shows and where it sits (shared by all layouts) | |
| | `minimal/config.jsonc`, `minimal/style.css` | The minimal layout's size and look | |
| `swaync/` | `~/.config/swaync/` | Notifications and the quick-settings panel | `archive/old-design` |
| `rofi/` | `~/.config/rofi/` | Launcher look (`config.rasi`, `fonts.rasi`) and the Bluetooth, clipboard and recorder scripts | old `dotfiles` repo |
| `kitty/` | `~/.config/kitty/` | Terminal settings (`kitty.conf`) | old `dotfiles` repo |
| `starship/` | `~/.config/starship.toml` | Shell prompt | old `dotfiles` repo |
| `ox/` | `~/.oxrc`, `~/.config/ox/` | Ox editor settings and its git plug-in | old `dotfiles` repo |
| `rmpc/` | `~/.config/rmpc/config.ron` | Music player settings. Its theme file (layout plus colours) is a template, see below | old `dotfiles` repo |
| `mpd/` | `~/.config/mpd/mpd.conf` | Music server that rmpc talks to (reads `~/Music`) | old `dotfiles` repo |
| `mpv/` | `~/.config/mpv/` | Video player with the ModernZ controls | old `dotfiles` repo |
| `fastfetch/` | `~/.config/fastfetch/config.jsonc` | System info shown in the terminal | old `dotfiles` repo |
| `hypr/` | `~/.config/hypr/` | Lock screen (`hyprlock.conf`), idle timer (`hypridle.conf`), and two small scripts the lock screen shows (weather, now playing) | old `dotfiles` repo |
| `wlogout/` | `~/.config/wlogout/` | Power menu opened from the Waybar power button | old `dotfiles` repo |
| `luciole/` | `~/.config/luciole/config.toml` | File manager settings | `archive/old-design` |
| `portal/` | `~/.config/xdg-desktop-portal/mango-portals.conf` | Tells apps to use Luciole for "Open file" dialogs and wlr for screen sharing | `archive/old-design` |
| `gtk/` | `~/.config/gtk-3.0/settings.ini`, `~/.config/gtk-4.0/settings.ini` | GTK theme (adw-gtk3-dark), icons, cursor, font | new |
| `qt6ct/` | `~/.config/qt6ct/qt6ct.conf` | Qt style, icons, font, and which palette to use. The qt6ct app rewrites this file if you press Apply in it | new |
| `bin/` | `~/.local/bin/theme` | The theme switcher script | new |
| `walls/` | `~/Pictures/Walls/{monochrome,catppuccin,gruvbox}/` | Wallpapers (about 200 MB) | old `dotfiles` repo |

Not stowed:

- `themes/palettes/<name>.colors`: one file per theme, plain `name = #hex`
  lines using Matugen's colour names. Monochrome is finished; Catppuccin and
  Gruvbox are converted but not checked live.
- `themes/templates/`: one template per app, shaped like the home folder.
  `themes/templates/.config/kitty/colors.conf` becomes
  `~/.config/kitty/colors.conf`, and so on for Mango, Waybar, SwayNC, rofi,
  kitty, Luciole (`colors.toml`), hyprlock (`hypr/colors.conf`), wlogout,
  GTK 3 and GTK 4 (`gtk.css`), Qt (`qt6ct/colors/theme.conf`), Kate
  (`kdeglobals`) and rmpc (`rmpc/colors.ron`, its whole theme file). To change
  how an app is coloured, edit its template, then run `theme <name>`.
- `tests/theme-test.sh`: checks the `theme` script against a throwaway home
  folder. Run it with `bash tests/theme-test.sh`.
- `PROJECT_CONTEXT.md` (this file) and `.gitignore`.

How the pieces talk to each other:

- Mango starts **SwayNC** and **Waybar** (`launch.conf`).
- **Waybar** buttons open other things: weather opens `weather-tui.sh` in
  kitty, power opens **wlogout**, the music module talks to **mpd**, network
  and Bluetooth open their settings apps.
- The **SwayNC** night-light button and slider run `mango/cli/night-light`.
- **wlogout**'s lock button runs **hyprlock**; **hypridle** also runs it after
  5 minutes (once Mango starts hypridle).
- **rmpc** is a front end for **mpd**; both read `~/Music`.
- **A theme switch**, `theme monochrome`:
  1. reads `themes/palettes/monochrome.colors`;
  2. fills every template in `themes/templates/` with those colours, and
     only if all of them came out complete, writes them into `~/.config`;
  3. writes `monochrome` into `~/.config/current-theme`;
  4. tells apps to pick up the new colours (table below).

How each app gets the new colours. **None of this has been seen working
live yet**; it is what the script does and what each app is expected to do.

| App | What happens | How |
| --- | --- | --- |
| Mango (window borders) | Live | `mmsg dispatch reload_config` |
| Waybar | Live | signal USR2 (reloads its style) |
| SwayNC | Live | `swaync-client --reload-css` |
| kitty | Live, every open window | signal USR1 (reloads its config) |
| rmpc | Live | rmpc watches its own files (`enable_config_hot_reload: true` in its config) |
| GTK 3 and GTK 4 apps (Luciole, gThumb, Fragments...) | Live, if the nudge works; otherwise on next open | `gsettings` flips the GTK theme and the dark/light setting away and straight back, which makes GTK re-read `gtk.css`. Open windows may flash once. It also leaves the GTK theme at `adw-gtk3-dark` and the colour scheme at dark. |
| Qt apps | Live, if qt6ct notices; otherwise on next open | the script touches `qt6ct.conf`, which qt6ct watches |
| Kate | Live, if Kate listens; otherwise on next open | a `dbus-send` "palette changed" signal, the one KDE apps listen for |
| Luciole's own colours (`colors.toml`) | Next open, unless Luciole watches the file | nothing to send |
| Rofi, wlogout, hyprlock | Next open (they open fresh every time) | nothing needed |
| Browsers and Electron apps (Helium, Vesktop, Proton) | Not themed | they follow only the dark/light setting |

- Each app's own config imports its colours file: kitty `include colors.conf`,
  rofi `@import "colors.rasi"`, Waybar and SwayNC `@import` `colors.css`,
  wlogout `@import url("colors.css")`, hyprlock `source = .../colors.conf`,
  Mango `source=./config.d/colors.conf`, qt6ct `color_scheme_path`, rmpc
  `theme: "colors"`. GTK reads `gtk.css` and Kate reads `kdeglobals` on
  their own.
