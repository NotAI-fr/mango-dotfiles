# Project Context

This file is the single source of truth for the project: where it is going,
what has been decided, what was rejected, and how far along it is. If another
file in the repo disagrees with this one, this one wins.

Last updated: 2026-12-02.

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

Open question: the 9 Everforest walls. Everforest is dropped as a theme, so
they either move into another theme's folder or are left behind.

## 6. Remaining work (in order)

1. Bring the pieces above into stow folders (no Python), plus the walls.
2. Monochrome theme plus the theme switcher skeleton.
3. Install script.
4. Waybar minimal layout.
5. SwayNC panel.
6. Wayland tool scripts.
7. Dry-run review of the whole thing.
8. Reinstall Arch.
9. Material You, then Catppuccin, then Gruvbox, then the notch layout.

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
