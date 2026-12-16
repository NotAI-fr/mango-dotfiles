# mango-dotfiles

My Arch desktop on [MangoWC](https://mangowm.github.io), running on a ThinkPad S440 (i5-4200U, 8 GB of RAM) plugged into a 1080p monitor.

![Luciole, rofi and the SwayNC panel](screenshots/panel.jpg)

| | |
| --- | --- |
| ![floating bar, monochrome](screenshots/floating-mono.jpg) | ![minimal bar, Material You](screenshots/minimal-red.jpg) |
| ![notch bar, Material You](screenshots/notch-blue.jpg) | ![islands bar, Material You](screenshots/islands-green.jpg) |
| ![floating bar, Material You](screenshots/floating-teal.jpg) | ![notch bar, Material You](screenshots/notch-green.jpg) |

The grey one is monochrome. The rest are Material You on different wallpapers.

| | |
| --- | --- |
| Bar | Waybar |
| Launcher and menus | rofi |
| Notifications, quick settings | SwayNC |
| Lock, idle, power menu | hyprlock, hypridle, wlogout |
| Terminal | kitty, fish, starship |
| Files | Luciole |
| Editors | Ox, Kate |
| Music and video | mpd, rmpc, cava, mpv |
| Browser | Helium |
| Login | ly |
| Font, icons, cursor | FiraMono Nerd Font, Papirus, Bibata |

## Themes

`Super+T` picks one, or run `theme <name>`:

- `monochrome`
- `catppuccin`
- `gruvbox`, whose accent shifts to whichever gruvbox colour is closest to the wallpaper
- `material-you`, where every colour comes from the wallpaper

Each theme has its own wallpaper folder. GTK, Qt, Discord and even the folder icons follow the theme, though some GTK and Qt apps need reopening first.

## Bars

`Super+Shift+T` switches between them:

- `minimal`: flat strip with a line under it, copied from my old Polybar
- `floating`: the same bar with a gap around it
- `notch`: one pill hanging from the top of the screen
- `islands`: three separate pills

They all share `modules.jsonc`. A bar's own folder only sets where modules go and what shape it is.

## How it fits together

```
home/       one folder per app, symlinked into ~ with GNU Stow
themes/     palettes, one colour template per app, matugen config
packages/   pacman.txt and aur.txt
tests/      bash tests for the scripts
install.sh
```

Files in `home/<app>/` sit at the path they get in `~`, so `home/kitty/.config/kitty/kitty.conf` is linked to `~/.config/kitty/kitty.conf`. Editing one edits the other.

Theme colours stay out of the configs. `theme` fills the templates in `themes/templates/` and reloads whatever is running. The fixed themes get their colours from a palette file through `sed`, and Material You sends the same templates through matugen. To recolour an app, edit its template and run `theme` again.

`dots` is a small wrapper around git, so I don't have to think about the repo:

```
dots status   what changed since the last save
dots save     pick up new files, commit, push
dots undo     put files back to the last save
dots pull     get changes from GitHub, relink, reload
```

It doesn't track installed packages (those go in `packages/` by hand), and a new app needs its own folder in `home/` first.

The reasoning behind most of this is in [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

## Keybinds

| Keys | |
| --- | --- |
| `Super+Space` | app launcher |
| `Super+Q` | kitty |
| `Super+E` | Luciole |
| `Super+R` | Helium |
| `Super+N` | SwayNC panel |
| `Super+C` | close window |
| `Super+F` | fullscreen |
| `Super+Shift+F` | float |
| `Super+Arrows` | move focus |
| `Super+Shift+Arrows` | move window |
| `Super+Left/right mouse` | drag / resize window |
| `Super+1`–`5` | go to workspace |
| `Super+Shift+1`–`5` | send window to workspace |
| `Super+Tab` | workspace overview |
| `Super+-` | scratchpad |
| `Super+T` | theme |
| `Super+W` | wallpaper |
| `Super+Shift+T` | bar |
| `Super+V` | clipboard history |
| `Super+X` | calculator |
| `Super+B` | Bluetooth |
| `Super+Shift+W` | Wi-Fi |
| `Super+S` | screenshot an area (copy) |
| `Super+Shift+S` | screenshot an area (copy and save) |
| `Super+P` | start / stop recording |
| `Super+Shift+N` | night light |
| `Super+Shift+C` | caffeine (no auto-lock) |
| `Super+Alt+Left/Right` | previous / next track |
| `Super+Alt+Space` | play / pause |
| `Super+L` | lock |
| `Super+Escape` | power menu |
| `Super+Shift+R` | reload Mango, Waybar and SwayNC |

They live in [`keybinds.conf`](home/mango/.config/mango/config.d/keybinds.conf).

## Install

This is built for my machine, so read it before you run it. The monitor setup in [`settings.conf`](home/mango/.config/mango/config.d/settings.conf) turns the laptop screen off and expects a monitor on `HDMI-A-2`. Change that first or you may boot to a black screen. The package lists also include my own apps, so trim those too.

On a minimal Arch install, as a normal user with sudo:

```
git clone https://github.com/NotAI-fr/mango-dotfiles ~/mango-dotfiles
cd ~/mango-dotfiles
./install.sh --dry-run
./install.sh
```

`--dry-run` prints every step and changes nothing. The real run installs the packages (and paru if it's missing), links the configs, applies a theme, enables services, and sets up fish and ly. It's safe to run again. Reboot and pick the Mango session in ly.

Leave the repo where you cloned it, since everything in `~` links into it. The wallpapers make it a big clone.

Logins and keys aren't in the repo. `secrets-backup /path/to/usb` packs up my Syncthing identity, Last.fm login and VPN configs, and this restores them on a new install:

```
./install.sh --secrets /path/to/usb/secrets.tar.gz
```

## Credits

- [MangoWC](https://mangowm.github.io)
- [matugen](https://github.com/InioX/matugen) for the Material You colours
- [Catppuccin](https://github.com/catppuccin/catppuccin) and [gruvbox](https://github.com/morhetz/gruvbox) for the palettes
- [ModernZ](https://github.com/Samillion/ModernZ), the mpv controls
- [rofi-bluetooth](https://github.com/nickclyde/rofi-bluetooth) by Nick Clyde, the base of the Bluetooth menu
- The wallpapers belong to whoever made them. If one is yours, open an issue and I'll credit it or take it down.
