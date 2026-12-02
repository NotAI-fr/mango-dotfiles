# Project Context

This file is the single source of truth for the project: where it is going,
what has been decided, what was rejected, and how far along it is. If another
file in the repo disagrees with this one, this one wins.

Last updated: 2026-12-02 (configs and walls imported).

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

- Font: JetBrainsMono Nerd Font everywhere (suggested; FiraMono Nerd Font is
  the alternative).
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
2. Monochrome theme plus the theme switcher skeleton.
3. Install script. It should run stow with `--no-folding` (see the map).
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

### Known loose ends (not broken, just noted)

- **Fonts are mixed:** kitty, rofi and SwayNC use FiraMono Nerd Font;
  Waybar and wlogout use JetBrainsMono. Pick one during the Monochrome theme
  task.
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

## 9. Where things live

Every top-level folder is one **stow package**: a small copy of your home
folder holding only that app's files. Running `stow --no-folding -t ~ kitty`
makes `~/.config/kitty/kitty.conf` a link pointing back into the repo, so
editing either one edits the same file. `--no-folding` links single files, not
whole folders, so files an app writes for itself (mpd's database, state files)
stay out of the repo.

| Package | Ends up at | What it is | Came from |
| --- | --- | --- | --- |
| `mango/` | `~/.config/mango/` | The window manager. `config.conf` only pulls in the files in `config.d/` | `archive/old-design` |
| | `config.d/settings.conf` | Monitor (HDMI-A-2 on, eDP-1 off), colours, gaps, borders, animations | |
| | `config.d/layout.conf` | Five workspaces, dwindle tiling | |
| | `config.d/keybinds.conf` | Window and workspace keys | |
| | `config.d/launch.conf` | Starts SwayNC and Waybar at login; Super+Space rofi, Super+Q kitty, Super+N panel | rebuilt from the old template |
| | `scripts/weather-tui.sh` | Weather window opened by clicking the Waybar weather module | |
| | `cli/night-light` | Night-light on/off and temperature, used by the SwayNC panel | |
| `waybar/` | `~/.config/waybar/` | The top bar | `archive/old-design` |
| | `modules.jsonc` | What every module shows and where it sits (shared by all layouts) | |
| | `colors.css` | Colours (Monochrome for now; the switcher will write this) | |
| | `minimal/config.jsonc`, `minimal/style.css` | The minimal layout's size and look | |
| `swaync/` | `~/.config/swaync/` | Notifications and the quick-settings panel; `colors.css` holds its colours | `archive/old-design` |
| `rofi/` | `~/.config/rofi/` | Launcher look (`config.rasi`, `colors.rasi`, `fonts.rasi`) and the Bluetooth, clipboard and recorder scripts | old `dotfiles` repo |
| `kitty/` | `~/.config/kitty/` | Terminal; `colors.conf` holds its colours | old `dotfiles` repo |
| `starship/` | `~/.config/starship.toml` | Shell prompt | old `dotfiles` repo |
| `ox/` | `~/.oxrc`, `~/.config/ox/` | Ox editor settings and its git plug-in | old `dotfiles` repo |
| `rmpc/` | `~/.config/rmpc/` | Music player; `colors.ron` holds its colours | old `dotfiles` repo |
| `mpd/` | `~/.config/mpd/mpd.conf` | Music server that rmpc talks to (reads `~/Music`) | old `dotfiles` repo |
| `mpv/` | `~/.config/mpv/` | Video player with the ModernZ controls | old `dotfiles` repo |
| `fastfetch/` | `~/.config/fastfetch/config.jsonc` | System info shown in the terminal | old `dotfiles` repo |
| `hypr/` | `~/.config/hypr/` | Lock screen (`hyprlock.conf`), idle timer (`hypridle.conf`), and two small scripts the lock screen shows (weather, now playing) | old `dotfiles` repo |
| `wlogout/` | `~/.config/wlogout/` | Power menu opened from the Waybar power button | old `dotfiles` repo |
| `luciole/` | `~/.config/luciole/config.toml` | File manager settings | `archive/old-design` |
| `portal/` | `~/.config/xdg-desktop-portal/mango-portals.conf` | Tells apps to use Luciole for "Open file" dialogs and wlr for screen sharing | `archive/old-design` |
| `walls/` | `~/Pictures/Walls/{monochrome,catppuccin,gruvbox}/` | Wallpapers (about 200 MB) | old `dotfiles` repo |

Not stowed:

- `themes/palettes/` holds the Monochrome, Catppuccin and Gruvbox colour lists
  from `archive/old-design`, kept for the theme switcher. They are still in the
  old TOML layout and get converted to plain `name = #hex` lines in that task.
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
- Colours sit in one small file per app (`kitty/colors.conf`,
  `rofi/colors.rasi`, `waybar/colors.css`, `swaync/colors.css`,
  `rmpc/colors.ron`, Mango's `settings.conf`). Those are the files the theme
  switcher will swap.
