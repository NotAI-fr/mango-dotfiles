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
| Git and help pages | lazygit, tealdeer (`tldr`) |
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
packages/   pacman.txt and aur.txt (what install.sh installs), extras.txt (apps it offers at the end), my-pc.txt (what is on my PC)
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

`dots save` also writes every app I have installed to `packages/my-pc.txt`. That is only a record. `install.sh` reads `pacman.txt` and `aur.txt`, which are edited by hand, so trying an app never adds it to the installer.

A new app needs its own folder in `home/` first.

The reasoning behind most of this is in [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

## Tools

Small commands of my own, in [`home/bin/.local/bin`](home/bin/.local/bin). Run any of them in a terminal; each script starts with a comment that explains it in full. `install.sh` installs everything they need unless the last column says otherwise.

| Command | What it does | Needs anything extra? |
| --- | --- | --- |
| `games` | Searchable list of my Windows games. Installs them from a `setup.exe`, plays them through Proton GE (umu), with MangoHud, gamemode and the Radeon per game. | Proton GE downloads itself on first play. For another PC, see below. |
| `theme NAME` | Switches the whole desktop to one colour theme (`Super+T`). | |
| `wallpaper FILE` | Sets the wallpaper with a short fade (awww); under Material You it recolours everything. | |
| `walls` | Menu to try new walls from `~/Pictures/new-walls`, add the keepers (as numbered JPGs) or remove some. | |
| `bar-layout NAME` | Switches the Waybar layout (`Super+Shift+T`). | |
| `dots` | Saves, undoes and pulls the dotfiles without git (see above). `dots doctor` checks the setup for problems. | |
| `folder-sync` | Makes one folder an exact copy of another (my music onto a USB stick; it asks which one). Saves pairs as presets; `folder-sync backup` copies my School and Documents folders. | |
| `cache-clean` (`cc`) | Frees space from old package downloads and build folders. Asks first; `-n` only shows what would go. | |
| `secrets-backup DIR` | Packs what never goes in git into two archives: logins and keys (Syncthing, Last.fm, VPN), my games list and save files, and my projects with their signing keys. | |
| `vpn` | Proton VPN on and off, and a server menu (the VPN tile in SwayNC). | Free WireGuard files from [account.protonvpn.com](https://account.protonvpn.com) (Downloads > WireGuard), added once with `vpn add FILE`. |
| `buds` | Earbuds ambient sound on and off (the Ambient tile in SwayNC). | Sony earbuds paired, and budslink (AUR, in `aur.txt`). |
| `connect-panel` | The Wi-Fi panel (`connect-panel wifi`: `Super+Shift+W`, the bar's Wi-Fi icon) and the Bluetooth + earbuds panel (`connect-panel bluetooth`: `Super+B`, the bar's Bluetooth icon): networks and devices live, passwords typed in place, earbud controls. `--demo` shows made-up ones. | Earbud controls need budslink (AUR, in `aur.txt`). |
| `mic-mute` | Turns every microphone off and on (the Mic off tile in SwayNC). | |
| `osd` | What the volume, brightness and mic keys run: changes it and shows a small themed pop-up (SwayOSD). | |
| `gpu PROGRAM` | Runs a program on the Radeon instead of the Intel chip. | A laptop with two graphics chips. |
| `pick-file` | Opens the normal "Open file" window from a script (used by `games`). | |
| `music-queue` | A second queue for rmpc. `b` plays the album under the cursor with your shuffle set aside, and the shuffle comes back where it was when the album ends (`B` switches by hand). `f` shuffles with songs not heard lately first. | |
| `ytm` | Tries songs from YouTube Music; Enter gets the song with clean tags, cover and synced lyrics and adds it to the rmpc queue (`Y` in rmpc). Songs are temporary: they go once they leave the queue. `K` in rmpc keeps the playing one in `~/Music/YouTube`. | |
| `mpd-discord-art` | Start, stop or check the Discord "listening to" status with album art. | Built from source by `install.sh` (needs `rust`). |
| `study` | My flashcard app. | My private [Study](https://github.com/NotAI-fr/Study) repo in `~/Study`; `install.sh` clones it after `gh auth login`. |
| `999` | Juice WRLD lyrics. | [juice-lyrics](https://github.com/NotAI-fr/juice-lyrics), installed by `install.sh` with pipx. |

To edit a config, press `Super+,`: every config in this repo, grouped into sections (Desktop, Terminal, Music & video, ...) by app, with icons. Type an app (`kitty`) or a section (`music`), pick an app, then its file. Enter opens it in ox, Alt+Enter in Kate, Esc goes back. Colour files are made by `theme`, so each app lists its colour template instead (marked "(colours)"); run `theme` after editing one.

Fish shortcuts, in [`mango-shortcuts.fish`](home/fish/.config/fish/conf.d/mango-shortcuts.fish):

| | |
| --- | --- |
| `s NAME` | install a package |
| `r NAME` | remove a package and what came with it |
| `sf` | search every package (repos and AUR) and install the picked ones; Ctrl-R shows one repo at a time |
| `rf` | search what I installed and remove the picked ones; Ctrl-R as in `sf` |
| `syu` | update everything |
| `cc` | `cache-clean` |
| `f` | fastfetch with a random picture from [`ASCII/`](home/fastfetch/.config/fastfetch/ASCII) (plain `fastfetch` shows the planet) |
| `c` | clear the terminal |

Two terminal programs worth knowing, installed from `pacman.txt`: `lazygit` (git in a window: see what changed, stage, commit, push, switch branches; `?` lists its keys; colours follow the theme) and `tldr NAME` (a few plain examples of how to use a command, e.g. `tldr tar`; downloads its pages on first use).

### `games` on another PC

`games` works on its own on any Arch Linux PC, without the rest of this setup. Paste these two lines into a terminal as a normal user (they work in fish and bash):

```
curl -fsSL https://raw.githubusercontent.com/NotAI-fr/mango-dotfiles/main/extras/games-install.sh -o /tmp/games-install.sh
bash /tmp/games-install.sh
```

It installs umu-launcher, fzf, gamemode, MangoHud and python-gobject from the official repos and copies `games` and `pick-file` to `~/.local/bin`. "Check for updates" in `games` keeps it current, and the same two lines with ` --remove` at the end of the second take it away again (games and saves stay).

## Keybinds

`Super+K` shows this list on screen (searchable), read straight from [`keybinds.conf`](home/mango/.config/mango/config.d/keybinds.conf), so it's always current.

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
| `Super+V` | clipboard history, with pictures |
| `Super+X` | calculator |
| `Super+K` | keybind cheat sheet |
| `Super+,` | config file menu: search an app, Enter opens its file in ox, Alt+Enter in Kate |
| `Super+B` | Bluetooth |
| `Super+Shift+W` | Wi-Fi |
| `Super+S` | screenshot: drag an area, click a window, or click the empty desktop for the whole screen (copy) |
| `Super+Shift+S` | the same, copied and saved |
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
git clone --depth 1 https://github.com/NotAI-fr/mango-dotfiles ~/mango-dotfiles
cd ~/mango-dotfiles
./install.sh --dry-run
./install.sh
```

`--dry-run` prints every step and changes nothing. The real run installs the packages (and paru if it's missing), links the configs, applies a theme, enables services, and sets up fish and ly. It's safe to run again. Reboot and pick the Mango session in ly.

Leave the repo where you cloned it, since everything in `~` links into it. `--depth 1` downloads only the latest version (about 50 MB); without it you also get every old wallpaper (about 500 MB). `dots save` and `dots pull` work either way.

Logins and keys aren't in the repo. `secrets-backup /path/to/usb` packs up my Syncthing identity, Last.fm login, VPN configs, games list, save files and projects, and this restores them on a new install:

```
./install.sh --secrets /path/to/usb/secrets.tar.gz
```

Without `--secrets`, the installer asks near the end whether to look for the backup on a USB stick. The Ventoy install stick works: files can sit next to the ISOs.

## Credits

- [MangoWC](https://mangowm.github.io)
- [matugen](https://github.com/InioX/matugen) for the Material You colours
- [Catppuccin](https://github.com/catppuccin/catppuccin) and [gruvbox](https://github.com/morhetz/gruvbox) for the palettes
- [ModernZ](https://github.com/Samillion/ModernZ), the mpv controls
- [rofi-bluetooth](https://github.com/nickclyde/rofi-bluetooth) by Nick Clyde, the base of the Bluetooth menu
- The wallpapers belong to whoever made them. If one is yours, open an issue and I'll credit it or take it down.
