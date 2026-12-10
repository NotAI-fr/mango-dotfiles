# Project Context

This file is the single source of truth for the project: where it is going,
what has been decided, what was rejected, and how far along it is. If another
file in the repo disagrees with this one, this one wins.

Last updated: 2026-12-10 (Claude desktop login survives a reboot).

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
- **`dots` looks after the repo (2026-12-02).** Because every config is a
  link, an edit goes straight into the repo; git keeps every saved version,
  and `dots` (`home/bin`) hides the git commands: `dots status`, `dots save`
  (adopts new files, commits, pushes) and `dots undo` (pick files to put back
  as at the last save; fzf when installed, else numbers; `--all` asks first).
  `dots pull` (alias `sync`, 2026-12-04) brings GitHub's changes down; it
  refuses while there are unsaved changes, so it never overwrites work.
  New files are adopted only from folders that already hold a repo file,
  never from `~`, `~/.config`, `~/.local/share` themselves, and never colour
  files `theme` writes, app state (`*.state`, `fish_variables`, mpd's files,
  Luciole's `settings.toml`, GTK `bookmarks`, Waybar's `current-layout`),
  backups, secret-looking names or compiled programs. No background service:
  it only acts when run. The fish `backup` function now just runs `dots save`.
- **One plain bash install script**, `install.sh` at the top of the repo. It
  installs the package lists (`packages/pacman.txt`, `packages/aur.txt`), runs
  stow, and does the few one-off setup steps listed in section 6 item 3
  (first theme, GTK settings, services, shell). `./install.sh --dry-run` shows
  everything it would do and changes nothing. Safe to run again.
- **AUR helper: paru** (installed as `paru-bin`, the ready-made build), the
  most common helper. The `-bin` version avoids a long Rust compile on the
  ThinkPad. Its build-file (PKGBUILD) review is **off** (David, 2026-12-06:
  "turn it off permanently"): `home/paru/.config/paru/paru.conf` sets
  `SkipReview`, so `paru -Syu` no longer opens diffs in a pager.
- **Login screen: ly** (David's choice, 2026-12-03; until then there was
  none). ly runs on the second text screen (`ly@tty2.service`, with
  `getty@tty2` switched off as ly's own instructions say) and starts the
  "Mango" session from `/usr/share/wayland-sessions/mango.desktop`, which
  sets `XDG_CURRENT_DESKTOP` to `mango:wlroots` itself. The old way stays as
  the spare: Ctrl+Alt+F1, log in, and
  `home/fish/.config/fish/conf.d/start-mango.fish` starts Mango (its messages
  then go to `~/.cache/mango.log`). Quitting Mango logs you out.
- **Keyring: gnome-keyring, unlocked by ly (2026-12-05).** Apps keep the
  key that protects their saved logins in a "keyring" (the Secret Service).
  There was none, so Helium, Vesktop and Proton Pass, which do not know
  Mango, fell back to a plain file or to nothing (Proton Pass then forgets
  its login), and KWallet, pulled in by Kate, only ran sometimes. Now
  `gnome-keyring` is installed and ly's own PAM file (`/etc/pam.d/ly`, from
  the ly package, already has the `pam_gnome_keyring.so` lines) unlocks it
  with the login password; no `/etc` edit needed. The three apps are told
  to use it with `--password-store=gnome-libsecret`, in `home/keyring/`
  (Helium's, Vesktop's and the Claude app's flags files, read by their AUR
  launchers, and a
  copy of Proton Pass's launcher, which has no flags file). The tty1 spare
  login does not unlock it (apps then ask for the password once).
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
  (qt6ct, plus a generated KDE colour scheme for Kate and KWrite).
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
  `blue`, `magenta`, `cyan`) are only for the terminal's 16 colours. Under
  Material You (since 2026-12-02) red, green and yellow are Matugen "custom
  colours" (they keep their meaning: error, OK, warning), while blue,
  magenta and cyan are the wallpaper's `primary`, `secondary` and
  `tertiary`: `theme` swaps those names in copies of the templates before
  Matugen fills them. So the prompt (starship's sign is blue), fish
  highlighting, fastfetch (labels use only blue/magenta/cyan), btop (its
  TTY theme) and ox follow the wallpaper. Before, all six were custom
  colours, which Matugen only nudges, so they stayed blue and cyan on an
  orange wallpaper.
- **Generated colour files are not in the repo's stow packages.** The
  `theme` script writes them straight into `~/.config` as ordinary files, so a
  theme switch never changes the repo. The flip side: a fresh install must run
  `theme monochrome` once after stow, or apps start without their colours.
- **The active theme** is a one-line text file, `~/.config/current-theme`.
- **Material You (built 2026-12-02):** `theme material-you` runs Matugen on
  the current wallpaper (dark scheme, the wallpaper's main colour, no
  question asked) and Matugen fills the *same* templates the fixed themes
  use. The script writes Matugen's settings for each run: the fixed part,
  `themes/matugen/config.toml` (the six terminal colours as Matugen "custom
  colours", nudged towards the wallpaper), plus one entry per template, so
  the templates folder stays the only list of what gets coloured. Matugen
  writes into a scratch folder and the usual "all complete, then move into
  place" step follows, so a Matugen failure changes nothing. Reloads are the
  same as for the fixed themes. Material You shows in the theme list only
  when `matugen` is installed.
- **Folder icon colours (2026-12-02):** every theme colours the Papirus
  folders to match its accent: grey when the accent has almost no colour
  (Monochrome), otherwise the Papirus colour whose hue is nearest
  (Catppuccin's lavender gives indigo, Gruvbox's yellow gives yellow,
  Material You follows the wallpaper). `papirus-folders` is no longer used:
  it changes files in `/usr/share/icons` and so needs the password on every
  switch. Instead `theme` keeps a small `~/.local/share/icons/Papirus-Dark`
  folder of links (`folder.svg` -> the chosen colour's icon, and so on);
  icon lookups check the home folder first and use the system Papirus for
  everything else. No password, and Papirus updates can't undo it. GTK/Qt
  apps show the new folders when restarted.

### Wallpapers

- **swaybg draws the wallpaper.** `~/.local/bin/wallpaper FILE` sets it and
  saves the path in `~/.config/current-wallpaper`; Mango runs `wallpaper` at
  login to show it again.
- **The wallpaper follows the theme:** switching theme moves the wallpaper
  to the new theme's folder (its first picture), unless the current one is
  already from there. Re-applying the same theme never changes it.
- **The wallpapers live in this repo**, in a `home/wallpapers/` folder with one subfolder
  per theme (about 200 MB). The install script puts them in
  `~/Pictures/Wallpapers/` (renamed from `Walls` on 2026-12-02 at David's
  request).
- **Every wall is a numbered JPG** (`1.jpg`, `2.jpg` ... in each theme
  folder) since 2026-12-10. The picker and the theme switch sort them as
  numbers (`sort -V`), so 2 comes before 10. If the saved wallpaper is gone
  (renamed or deleted), `wallpaper` at login uses the first picture of the
  same folder and saves that instead of starting with none.
- **One command looks after walls: `walls`** (replaced `walls-add` on
  2026-12-10). It works on the folder of the theme you are on
  (`--theme NAME` for another) and opens an fzf menu, like `rf` and `games`:
  - *Try new walls*: the pictures in `~/Pictures/new-walls`, with a preview
    (kitty draws it); Enter shows one on the desktop, Del throws it away.
    New walls are tried there, never under `~/Pictures/Wallpapers`, because
    `dots save` adopts every file there into the public repo and git keeps
    it forever (on 2026-12-10 history was rewritten with git filter-repo to
    drop 13 test walls pushed by accident to `Wallpapers/new-walls/` on
    2026-12-09, about 94 MB; every clone had to be reset).
  - *Add the new walls* (`walls add`) / *Add a picture …* (the portal file
    window, `pick-file`; or `walls add FILE`): each becomes a JPG (quality
    92; a JPG is kept as it is) named after the highest number, written
    straight into the repo folder and linked with stow. Walls from
    new-walls are moved; a picture from elsewhere is copied.
  - *Remove walls* (`walls remove`): Tab picks several; they are deleted
    and the walls after them move down, so numbers stay 1, 2, 3 with no
    gaps. If the wall on the desktop was removed, the one that takes its
    number is shown (the one before, if it was the last); if it was only
    renamed, just `~/.config/current-wallpaper` is updated (no
    re-colouring). The picker's previews of that folder are deleted, since
    a number can now be another picture. It refuses while the folder holds
    walls not saved yet (real files, not links).
  Add and Remove show the plan, ask once, then run `dots save`. After a
  removal `dots save` lists every renumbered wall as changed: expected, and
  it costs no repo space (git already has those pictures).

### Wallpaper picker

- A rofi menu that shows `~/Pictures/Wallpapers/<active theme>/` as a
  strip (2026-12-07): one row of 5 wide, sharp previews with names; the
  current one has an accent frame and stays in the middle while the row
  slides (Left/Right, mouse wheel; wraps around). Typing filters by name.
  Previews are 640x360 copies cached in `~/.cache/wallpaper-strip`
  (Super+W, `rofi-wallpaper.sh`; was Super+Shift+W until 2026-12-02).
  Turned down on the way (don't bring back): shrinking side cards, one big
  picture with dots (one wall at a time, flickered), a plain grid (boring),
  a big preview over a filmstrip (David: the strip is easier to use).
- No favourites and no random option. Fast and simple.
- Under Material You, picking a wallpaper re-themes everything.

### Theme menu

- A rofi menu listing the themes (Super+T, `rofi-theme.sh`; was Super+Shift+T), the
  active one preselected; it runs `theme <name>` and shows an error as a
  notification. It lists every theme `theme --list` knows: one per palette
  file, plus Material You when Matugen is installed.

### Waybar

- **Shared pieces:** `modules.jsonc` (what each module does) and `colors.css`
  (written by the theme switcher).
- **Four finished bars, no style mixing** (David, 2026-12-03). A style
  switcher (any look on any shape) was built and tried the same evening:
  several mixes looked odd (outlined and blocks turned minimal into
  floating, glass on minimal looked like islands on a background) and he
  liked only a few pairs. So each bar is a fixed preset; Super+Shift+B
  lists the bars, nothing else. Do not bring the style menu back without
  a new request.
  - Each bar is a folder `layouts/<name>/`: `config.jsonc` (where the bar
    is, which modules sit where) and `style.css`, which imports
    `../../colors.css`, one skin `../../skins/<skin>.css` and
    `../../common.css` in that order, then gives the bar's own shape.
  - A **skin** names nine colours from the theme's roles (`@bar_bg
    @bar_line @group_bg @group_line @pill_bg @pill_line @sep_line @fg
    @fg_dim`); shapes use only those names. Two skins: *default* (the
    theme's `surface_container` at 72%, pills 80%: tinted and see-through;
    the old 75% `surface` "often looks like a black bg"; 60% was too faint
    on bright wallpapers, 2026-12-08) and *glass* (`surface` at
    60-65%, was 45-50% until 2026-12-08, with the accent at about half strength for its edge and "|"
    lines; until 2026-12-03 the edge was a faint `on_surface`, which
    looked grey on every wallpaper). Both skins also name `@fg_soft`
    (paused music, muted volume: the accent mixed 45% into the text
    colour) and `@fg_dim` (empty workspaces, stopped music: 80% of the
    accent mixed 40% into the text colour; 60% until 2026-12-08); before, these were `outline`
    and `on_surface_variant`, plain greys.
  - `common.css`: what every bar shares (font, room, "|" lines, workspace
    and state colours, tooltip, a soft text shadow so text reads over
    bright wallpapers). The workspaces open every bar and never
    get a "|" line: named in common.css, and a test checks every layout
    puts them first (the line came back twice).
  - Bars: *minimal* + default (slim strip, accent line underneath;
    modelled on David's old Polybar bar, 36px, 16px bold FiraMono, "|"
    lines, active workspace accent and underlined; "for sure a must"),
    *floating* + glass (minimal with an 8px gap, 10px corners), *notch* +
    glass (one pill hanging from the top middle, 12px bottom corners;
    holds workspaces, music, clock, weather, volume, tray, bell, power),
    *islands* + glass (three pills, 10px corners; on probation: David may
    drop it, which is deleting `layouts/islands` and restowing).
  - Removed after trying: the *bottom* bar, and the solid, outlined,
    blocks and underline looks.
- **Menu:** Super+Shift+B lists the bars, the current one preselected.
  `bar-layout` does the work and remembers the choice in
  `~/.config/waybar/current-layout`; Mango starts Waybar through it at login.
- **Media module:** `custom/music`, run by `waybar/music.sh` (since
  2026-12-02; it was Waybar's built-in MPRIS module, which hides itself when
  a player is stopped). It follows the last-used player through playerctld
  (rmpc via mpd-mpris, Spotify, YouTube) with `playerctl --follow`, shows
  `icon artist - title` (dimmed when paused), and a stop square when
  stopped or when no player is open. Left click = previous, middle =
  play/pause, right = next.

### Notifications and quick settings

- SwayNC shows notifications and its panel (Super+N) doubles as quick
  settings. Top to bottom: six buttons, three per row (Night light,
  Caffeine, Silent = Do Not Disturb, which light up in the accent colour
  while on; Wi-Fi, Bluetooth, Screenshot, which close the panel and open the
  existing rofi menus), a volume slider (SwayNC's own, talks to PipeWire
  through `pipewire-pulse`), the night-light warmth slider, a media player
  (SwayNC's MPRIS widget; hidden when nothing plays), then the notification
  list with "Clear all".
- Proton VPN (2026-12-07, David asked; he is on the free plan): one "VPN"
  tile. Tapping it closes the panel and opens a rofi menu: the server used
  last on top, then the others, then Disconnect (only while connected).
  The tile is lit while a VPN is connected. (First version had two tiles,
  a toggle and "VPN server"; David asked for one, same day.) No Proton app or service: each
  server is a WireGuard file David downloads from his Proton account, which
  `vpn add` saves in `~/.local/share/vpn/` (private, never in git; packed
  by `secrets-backup`) and turns into a NetworkManager connection, which
  never connects by itself at login. "The server used last" is
  `~/.local/state/vpn-last` (until then a Netherlands `NL...` one); `vpn`
  in a terminal still toggles straight to it. Why this
  way: NetworkManager already runs Wi-Fi and has WireGuard built in, so
  nothing new is installed and nothing polls; SwayNC asks `vpn swaync`
  only when the panel opens. SwayNC buttons have no right-click, so one
  tile can only do both jobs through a menu: connecting is two taps.
- Mic off (2026-12-07, David asked: "completely denies mic access the whole
  pc"): a ninth button, so the grid is three full rows. While it is lit,
  every microphone is muted: the laptop's own, Bluetooth earbuds and
  anything in the jack. `~/.local/bin/mic-mute` mutes every PipeWire input
  with `pactl` (screen-recording "monitor" inputs are left alone; they
  record what you hear, not a mic). Mics that appear later (earbuds only
  get a mic once they switch to call mode, a headset plugged in) are caught
  by a guard, `pactl subscribe`: PipeWire tells it the moment an input is
  added or changed and it mutes anything unmuted. That is an event, not a
  timer, and the guard only runs while the button is on. It also undoes an
  app or pavucontrol switching a mic back on. It stays on after a reboot
  (`~/.local/state/mic-mute`; launch.conf runs `mic-mute restore`). The
  second tap stops the guard and unmutes every input, including one that
  was muted before. Muting is not a hard block: a program with root, or
  one that opens the sound card directly instead of through PipeWire,
  could still hear (nothing on this desktop does).
- Earbuds ambient sound (2026-12-07, David asked: he was tired of opening
  budslink just to turn on transparency on his Sony WF-C510): an "Ambient"
  toggle, the tenth and last button, alone on a fourth row (after Mic
  off). Script
  `~/.local/bin/buds`. budslink has no command line, but it has a small
  remote control on the session D-Bus (made for panel widgets): the script
  uses `busctl` (part of systemd, already installed) to press budslink's
  "Noise Control" buttons, 1 = Off, 2 = Ambient. Pressing the tile starts
  budslink with no window if it isn't running (D-Bus starts it), waits up
  to 15 s for it to reach the buds, and asks it to stay up about two
  minutes, after which it quits by itself. The panel's "on or off?" check
  (`buds swaync`) never starts budslink, so opening the panel stays
  instant: if budslink isn't running it shows the last mode set
  (`~/.local/state/buds-ambient`). Why this way: no new package, no
  reverse-engineered Sony protocol to maintain, nothing polls.
  Level fix (2026-12-07, David live: Ambient worked but was quieter than
  he likes): budslink is started fresh per press and resends the level it
  last heard from the buds, which came out low. So `buds on` now also sets
  budslink's "Ambient Level" slider (`box1SliderValue`, 0-100) and its
  "Focus on Voice" box (`box1CheckButton1State`), right after pressing
  Ambient. Defaults are David's choice, 70% with Focus on Voice on;
  `buds level N` and `buds voice on|off` change them
  (`~/.local/state/buds-level`, `buds-voice`).
- The toggle buttons run the same scripts as the Waybar buttons and keys
  (`mango/cli/night-light`, `mango/cli/caffeine`); SwayNC asks each script
  "on or off?" every time the panel opens, so the buttons never drift.
- The panel is glass (2026-12-06, David asked; firmed up the same day
  after he saw it live: "a lil too transparent", edges not defined enough):
  `surface` at 72% with an accent edge at 45%; its cards (buttons, sliders,
  media, notifications) at 88-90% with an accent edge at 30%. Pop-up notifications stay solid. Mango has `blur=0`, so
  it is see-through, not blurred.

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
| Managing walls | `walls`: fzf menu to try new walls (in `~/Pictures/new-walls`), add them (numbered JPGs via ImageMagick, or any picture through the file window), and remove walls (numbers close up, the desktop wall is replaced if it went); add/remove then run `dots save` |
| Installing and removing apps | fish `s NAME...` (paru -S, then new names go into packages/pacman.txt, or aur.txt for AUR ones) and `r NAME...` (paru -Rns, then the names leave those lists). `sf` and `rf` are search lists (fzf) over every repo + AUR package / every package you installed yourself: Tab picks several, Enter hands them to `s` / `r`, then Enter brings the list back; Esc leaves |
| Package caches | `cache-clean` (fish: `cc`): pacman cache via paccache (keeps the newest 2 versions), paru/yay build leftovers, picture previews. Shows space, asks once; `--dry-run` only shows |
| Windows games | `games` (`~/.local/bin/games`): an fzf list in the same style as `rf`/`sf`. Enter plays, Ctrl-E edits (Radeon, gamemode, Proton version, extra settings, launch options, umu fixes id, exe), Ctrl-W winetricks, Ctrl-O opens the folder, Ctrl-D removes. `games install SETUP.exe` makes a prefix in `~/Games/NAME`, runs the installer in it through `umu-run`, then lists only the exes that appeared, biggest first, without uninstallers or redistributables, so the installer is never saved as the game. `games add GAME.exe` adds an unpacked game. Each game is `~/.config/games/NAME.conf` plus `~/.local/share/applications/games-NAME.desktop` (shows in rofi); playtime and logs in `~/.local/state/games`. Neither is in the repo. No background process |
| Folder sync (music to USB and others) | `folder-sync`: an rsync script that makes one folder an exact copy of another, deleting removed files after asking. Pick the two folders each time (Tab completes, plugged-in sticks are listed) and save them as a named preset; presets are plain lines in `~/.config/folder-sync/presets`. Replaces FolderSync and the earlier `music-sync` |

### Reused configs

Take these from David's separate `dotfiles` repo (`~/dotfiles` on his PC) as
they are: fish, ox, rmpc, starship and the rofi scripts.

### Look

- Font: FiraMono Nerd Font everywhere (package `otf-firamono-nerd`).
  Changed back from JetBrainsMono on 2026-12-02 at David's request, after
  the reinstall: FiraMono was his font in i3. Fonts are named only in the
  app configs, never in the theme templates, so a theme switch keeps it.
- Corner radius: 10px for windows and panels (Mango windows, rofi, SwayNC,
  notifications, wlogout buttons), 6px for buttons and widgets inside them,
  fully round for sliders and the lock-screen password box.
- Lock screen (2026-12-06): white text always. The blurred screenshot is
  darkened (`brightness = 0.55`), a dark see-through glass card (`surface`
  at 55%, thin accent edge) sits behind weather, clock and date, the
  password box is the same glass. No text shadows (removed: each costs a
  full-screen blur, which made the lock screen lag on the HD 4400).
  A second glass card holds now playing (or "Nothing playing") and three
  clickable buttons (previous, play/pause, next; hyprlock's `onclick`).
  Every lock goes through `hypr/scripts/lock.sh`: it starts hyprlock and a
  `playerctl --follow` watcher (same idea as Waybar's music.sh), which
  rewrites two tiny files in $XDG_RUNTIME_DIR/lock-media only when the music
  changes and sends hyprlock SIGUSR2 to re-read them. The labels also
  re-read the files once a second (`cmd[update:1000:1] cat ...`), because
  hyprlock drops a nudge that arrives mid-redraw. The player itself is
  never asked on a timer.
  Music and volume keys work while locked (`bindl` in keybinds.conf).
  The weather icon is a Nerd Font icon chosen from wttr.in's condition
  words (wttr's own icons are emoji).
  Reason: on a blurred white web page the white text vanished.
- Light glass (2026-12-06, David: "just a lil" glass so the PC looks
  consistent, no blur, no glassy mess): rofi (every menu) 94% solid with
  a 96% search field (85%/88% until 2026-12-08: washed out over light
  wallpapers); Luciole `background_opacity = 0.95` (0.9 until 2026-12-07; its menus and
  dialogs stay solid). Vesktop stays solid: its glass was tried and
  dropped the same day (no visible change for David, slower to load).
  Same idea as SwayNC (72% panel, 88-90% cards) and the glass bars. Plain
  see-through only: Mango keeps blur=0 (the CPU is weak).
- Accent: every theme has one `primary` colour that marks the focused window,
  the selected row and active buttons. Monochrome's accent is bright white
  against softer grey text.
- Icons: Papirus-Dark, folders coloured by `theme` to match the accent (see
  "Folder icon colours" above; papirus-folders itself is no longer used).
- Cursor: Bibata Modern.

### Apps

kitty, fish, starship, zoxide, fastfetch, btop, ox, kate, rmpc + mpd,
syncthing, qimgv (image viewer and quick editor; replaced gthumb), luciole (main file manager, also used as the file-chooser
dialog through the desktop portal), helium, proton-pass, vesktop, fragments,
budslink, pipewire.

Not migrating: Lutris. Windows games (DRM-free installers such as GOG) run
through umu-launcher, managed by the `games` command (added 2026-12-10 at
David's request; see the Wayland tools table and the progress log).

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
| Wallpapers: catppuccin, gruvbox, monochrome | David's old `dotfiles` repo, folder `Walls/` |
| Material You wallpapers | Only on David's PC (`~/Pictures/Walls/material-you`, the old folder name); save before the reinstall |
| fish config | Only on David's PC (`~/.config/fish`) |

The 9 Everforest wallpapers are left behind, along with the Everforest theme.

## 6. Remaining work (in order)

1. ~~Bring the pieces above into stow folders (no Python), plus the wallpapers.~~
   Done 2026-12-02, see the "Where things live" map below and the progress log.
2. ~~Monochrome theme plus the theme switcher skeleton.~~ Done 2026-12-02,
   see the progress log. Its live checks are still owed (see "Theme: still to
   check live" below).
3. ~~Install script.~~ Done 2026-12-02 (`install.sh`, see the progress
   log). It installs the package lists, installs paru, stows every package
   with `--no-folding`, runs `theme monochrome` (or re-applies the current
   theme on a re-run), sets the GTK theme, dark mode, icons, cursor and font
   through gsettings (GTK on Wayland reads these, not settings.ini) (the
   `theme` run also picks the first wallpaper and colours the Papirus
   folders, since 2026-12-02), turns on Bluetooth, NetworkManager, the sound
   services, mpd and Syncthing, and makes fish the shell. `~/.local/bin` is
   put on the PATH by `home/fish/.config/fish/conf.d/local-bin.fish`. Live checks
   owed (see "Install script: still to check live" below).
4. ~~Waybar minimal layout.~~ Done 2026-12-02, with the layout switcher (see
   the progress log). Its live checks are still owed (see "Waybar: still to
   check live" below).
5. ~~SwayNC panel.~~ Done 2026-12-02 (see the progress log). Live checks
   owed (see "SwayNC panel: still to check live" below).
6. ~~Wayland tool scripts, including the ports.~~ Done 2026-12-02 (see the
   progress log). Their live checks are still owed (see "Wayland tools: still
   to check live" below).
7. Dry-run review of the whole thing: run `./install.sh --dry-run` on the
   current PC (it changes nothing; it will list the i3-era files in the way,
   which is expected there).
8. Work through "Before you reinstall" below.
9. ~~Reinstall Arch.~~ Done 2026-12-02; David now lives in Mango. The
   "still to check live" lists below are being worked through.
10. ~~Material You, the wallpaper picker and the theme menu.~~ Built
    2026-12-02 (see the progress log); live checks owed (see "Material You,
    wallpapers, theme menu: still to check live").
11. Catppuccin, then Gruvbox (their palettes already work and show in the
    theme menu; their look still needs reviewing), then the notch layout.

### Before you reinstall

Do these on the current PC, in order, before wiping anything.

1. ~~**fish config into the repo.**~~ Done 2026-12-02 (commit 47f975f, then
   reviewed). Copy `~/.config/fish/config.fish` and the
   `functions/`, `conf.d/` and `completions/` folders into
   `home/fish/.config/fish/` (keep the two files already in `conf.d/`:
   `local-bin.fish` and `start-mango.fish`). Leave out `fish_variables`:
   fish rewrites that file itself and would break the link. If you set
   abbreviations or colours with `abbr`/`set -U`, they live in
   `fish_variables`; copy the ones you want into `config.fish` as plain
   `abbr -a ...` lines. If `config.fish` starts a desktop (`startx`, i3),
   take that part out: `start-mango.fish` does the job now.
2. ~~**Material You wallpapers into the repo.**~~ Done 2026-12-02. They were
   not in `~/Pictures/Walls`: they had been in `~/Pictures/wallpapers/material_you`,
   which went to the Trash that afternoon. The three pictures were copied from
   the Trash to `home/wallpapers/Pictures/Wallpapers/material-you/`
   (`wall1.jpg`, `wall2.png`, `wall3.jpg`; two had a wrong `.png` ending).
   The three `ryo-vending-machine-*` pictures added to `Walls` on Nov 30 were
   missing from the repo and were added too. Not copied: `Walls/everforest`
   (no Everforest theme is planned); it stays with the `~/Pictures` backup.
3. ~~**Save the package list.**~~ Done 2026-12-02:
   `packages/old-pc-official.txt` (157), `packages/old-pc-aur.txt` (80) and
   `packages/old-pc-flatpak.txt` (3: Eyedropper, OBS, Sober). Reference
   only; the install script doesn't read them. Still for David: look through
   them for apps to add to `packages/pacman.txt` / `aur.txt` (see the
   2026-12-02 log entry for the short list).
4. **Commit and push** all of the above, then check on GitHub that the files
   are there.
5. **Try the script:** `./install.sh --dry-run` from the repo. Look at the
   package names in the summary ("not found"); fix any in
   `packages/aur.txt`. Files "in the way" are expected on the old system.
6. **Personal files** to a USB drive or Syncthing: `~/Documents`,
   `~/Pictures`, `~/Music` (if not already on the stick), `~/Downloads`
   anything worth keeping, `~/.ssh` (keys), `~/.gnupg` if you use GPG.
   (Checked 2026-12-02: `~/.ssh` holds only a `config`, GPG has no private
   keys.)
7. **Syncthing identity and the mpdscribble login:** done 2026-12-02 with
   `secrets-backup`, which wrote `~/secrets-backup/secrets.tar.gz`. Copy that
   file to the USB stick with the personal files. It holds private keys and
   the Last.fm password: never commit it (`.gitignore` blocks the usual
   names). Run `secrets-backup` again if either changes before the wipe.
8. **Logins:** browser bookmarks/profile (Helium can export bookmarks), and
   make sure Proton Pass, Vesktop and the like are logins you know.
9. **Security:** the old public `dotfiles` repo holds PlayStation Network
   tokens; revoke them and make that repo private, if not done yet.
10. **During the Arch install** (archinstall): profile "minimal", audio
    "pipewire", network "NetworkManager", and a user account with sudo
    (administrator). Then: `git clone https://github.com/NotAI-fr/mango-dotfiles
    ~/mango-dotfiles`, `cd ~/mango-dotfiles`, then
    `./install.sh --secrets /path/on/usb/secrets.tar.gz` (copy the file off
    the stick first, or point at the mounted stick), reboot, log in at the ly screen. Keep the repo in that folder: your configs link into it.

### Packages the install script needs

The real lists now live in `packages/pacman.txt` (official) and
`packages/aur.txt` (built by paru); this section explains them. Everything is
in the official Arch repos unless marked AUR.

- Desktop: `mangowm` (AUR or official, see below), `waybar`, `swaync`, `rofi` (Wayland-capable;
  rofi 2.0 or newer), `kitty`, `hyprlock`, `hypridle`, `wlogout` (AUR),
  `xdg-desktop-portal-wlr`, `libnotify` (`notify-send`).
- Theme (from the theme task): `adw-gtk-theme`, `qt6ct`,
  `otf-firamono-nerd` (was `ttf-jetbrains-mono-nerd` until 2026-12-02), `papirus-icon-theme`,
  `bibata-cursor-theme` (AUR).
- Wayland tools (this task): `grim`, `slurp`, `wf-recorder`, `wl-clipboard`
  (`wl-copy`, `wl-paste`), `cliphist`, `wlsunset`, `playerctl`,
  `mpd-mpris` (AUR, lets the Waybar music module see mpd), `networkmanager`
  (`nmcli`), `bluez-utils` (`bluetoothctl`), `bc` (the Bluetooth script uses
  it), `rsync`, `pipewire-pulse` (`pactl`, used by the recorder).
- Music: `mpd`, `rmpc`, `mpdscribble` (Last.fm; its login comes from
  `install.sh --secrets`), `cava` (terminal visualiser). Added 2026-12-02.
- Material You: `matugen` (colours from the wallpaper). Added 2026-12-02.
  Arch packages Matugen 4.2.0; the script was tested against that version.
- Wallpaper: `swaybg`. Added 2026-12-02. `papirus-folders` was removed the
  same day (`theme` colours the folders itself, without a password).
- Install: `stow`.
- Waybar (this task): `pavucontrol` (volume right click); `wpctl` comes with
  `wireplumber`.
- No longer needed (X11 or replaced): `xclip`, `slop`, `xorg-xdpyinfo`,
  `gammastep`, `mpc`.

Added with the install script: `base-devel` and `git` (to build AUR
packages), `xdg-desktop-portal`, `xdg-desktop-portal-gtk` (the portal file's
fallback and the "dark mode" answer for browsers), `xorg-xwayland`,
`qt6-wayland`, `mesa`, `xdg-user-dirs`, `noto-fonts`, `noto-fonts-emoji`,
`gsettings-desktop-schemas`, `bluez`, `curl`, `pipewire`, `wireplumber`,
`mpv`, the apps from section 2 (`fish`, `starship`, `zoxide`, `fastfetch`,
`btop`, `kate`, `syncthing`, `fragments`), and in the AUR list
`qimgv`, `luciole-git`, `ox-bin`, `helium-browser-bin`, `proton-pass-bin`, `vesktop`,
`budslink`. The cursor is `bibata-cursor-theme-bin` (ready-made).

**The names were not checked against Arch or the AUR** (the cloud machine
can't reach them). The script copes: a name pacman doesn't know is handed to
paru (which searches both), and a name nobody knows is listed at the end
instead of stopping the install. David's dry run on his PC (2026-12-02)
found every name except `mangowc`. David's PC has Mango installed as
`mangowm` 0.19.6-1, so the list now says `mangowm`. It sits in `aur.txt`
because paru finds it whether it comes from the AUR or the official repos
(`pacman -Si mangowm` on the PC would tell which).

### Install script: still to check live

Nothing below has run on real Arch. The test (`bash tests/install-test.sh`)
runs the script with fake pacman, paru, sudo, systemctl and so on; only stow
and `theme` are real.

- A real install from a fresh archinstall: do all packages install, which
  names come up "not found", does paru-bin build?
- After reboot: the ly login screen comes up and its "Mango" session
  starts Mango. If not, Ctrl+Alt+F1 and log in there (start-mango.fish
  starts Mango; its messages go to `~/.cache/mango.log`), or Ctrl+Alt+F3
  for a plain login.
- `gsettings` works from the tty before Mango is running (it needs the
  session bus; if it fails the script says so, and running the script again
  from inside Mango fixes it).
- Cursor: Bibata shows in Mango itself (`~/.icons/default/index.theme` plus
  `XCURSOR_THEME` in `env.conf`), in GTK and in Qt apps.
- The portal: screen sharing in a browser and Luciole as the "Open file"
  dialog. This relies on the new first line of `launch.conf`
  (`dbus-update-activation-environment`) and on `XDG_CURRENT_DESKTOP=mango`
  from `start-mango.fish`.
- Sound, Bluetooth, Wi-Fi (NetworkManager), mpd (rmpc plays) and Syncthing
  (http://127.0.0.1:8384) all run after the reboot.

### Wayland tools: still to check live

Nothing below has been run on the real desktop. The automatic test only
proves each script calls the right programs with the right options.

- Recorder (Super+P since 2026-12-02; was Super+R): does wf-recorder record the
  screen under the mouse with each sound choice (region recording was
  removed 2026-12-03), and with libva-intel-driver installed does it use the
  Intel chip (h264_vaapi) and play back fine? "Mic + PC Audio" builds a temporary PipeWire mix
  (`module-null-sink` + two `module-loopback`); check both sounds are heard
  and that pressing Super+P again removes the mix.
- Screenshot (Super+S, one key since 2026-12-02): drag an area; it is saved
  to ~/Pictures/Screenshots and copied at the same time. Escape takes nothing.
- Clipboard (Super+V since 2026-12-02): history fills up as you copy, picking an entry
  pastes it, images too, and "Clear" empties it.
- Wi-Fi menu (SwayNC panel button; no key since 2026-12-02): connect to a saved network, a new one with a
  password, an open one; disconnect and forget; Wi-Fi on/off.
- Night light (Waybar button, Super+Shift+N, SwayNC panel): wlsunset is run
  with a fixed temperature (`-t T -T T+1 -S 06:00 -s 18:00`). Check it
  really stays at that warmth all day, that stopping it puts colours back,
  that the SwayNC slider works, and that it comes back on after logging in.
- Caffeine (Waybar button, Super+Shift+C): stopping hypridle should stop the
  automatic lock; the button turns accent-coloured while on.
- Waybar music module: shows rmpc's song (needs `mpd-mpris` running, started
  from `launch.conf`) and other players; left = previous, middle =
  play/pause, right = next.
- wlogout "Logout" runs `mmsg dispatch quit`.
- Mango keybinds: `$HOME` in `spawn` commands is taken from Mango's own docs, not seen working here.
- folder-sync: with the stick plugged in and opened once in the file
  manager, run `folder-sync -n music` (dry run) and then `folder-sync music`.
  Also try plain `folder-sync`, "Choose two folders", Tab completion, and
  saving a preset.

### SwayNC panel: still to check live

Nothing below has been seen on a real screen. The CSS could not be loaded
by GTK 4 in the cloud, so a typo there would only show up live (SwayNC
prints CSS warnings when started from a terminal: `pkill swaync; swaync`).

- Open the panel (Super+N): nine buttons, three full rows, sliders,
  player, notification list. Do the button labels fit without wrapping?
- Each toggle: Night light, Caffeine and Silent switch and light up; close
  and reopen the panel and check they still show the true state (also after
  using Super+Shift+N / Super+Shift+C instead).
- VPN (after `vpn add ~/Downloads/*.conf`): tapping the tile opens the
  menu with the last server on top; picking it connects (a "Connected to
  NL-..." notification, and a check site shows a Dutch address) and the
  tile is lit next time the panel opens; Disconnect turns it off;
  switching leaves one tunnel (`nmcli connection show --active`), and
  after a reboot the VPN is off. Unknown live: whether SwayNC briefly
  flips the tile's light on tap before the panel closes (harmless; it
  re-reads `vpn swaync` on the next open). Untested
  live: the real `nmcli import` on Proton's files (names, DNS, IPv6).
- Mic off: tap it, it lights up and a "every microphone is muted"
  notification shows; `pactl list sources short` then `wpctl status`
  shows every input muted. With it on: connect the earbuds and start a
  call (Vesktop voice test) so they switch to their mic, then plug in the
  IEMs: each new mic should be muted within a moment. Unmute one in
  pavucontrol: it should flip straight back. Tap again: all mics work. On
  and reboot: still lit, mics still muted. Untested live: real `pactl`
  output on his PC, and whether the guard uses any noticeable CPU (it
  should sit idle: `top` while nothing changes).
- Ambient (earbuds connected, budslink window closed): the tile turns the
  WF-C510's ambient sound on within a few seconds (a notification "Ambient
  sound on"), and off again. `buds status` in a terminal agrees. With the
  buds off, a press says "Earbuds not found" after about 15 s. Untested
  live: all of it, above all that the AUR package installs budslink's D-Bus
  .service file (`ls /usr/share/dbus-1/services/ | grep -i budslink`) and
  that budslink started with no window reaches the buds in time.
- Wi-Fi, Bluetooth, Screenshot: the panel closes and the rofi menu opens;
  the screenshot must not contain the panel.
- Volume slider moves the system volume (needs `pipewire-pulse`; SwayNC's
  volume widget only exists if Arch builds it with PulseAudio support).
- Media player appears with rmpc or a browser playing, buttons work, album
  art looks fine; disappears when nothing plays.
- The look: colours follow `theme`, notifications and pop-ups look right,
  critical ones get a red border.

### Waybar: still to check live

Nothing below has been seen on a real screen. The test only checks the files
parse, every placed module is defined, and `bar-layout` runs the right
commands with fake programs.

- The look as a whole: does it feel like the old Polybar bar? Height (34px),
  font size (15px bold), see-through amount (75%) and the "|" lines (7px
  margin top and bottom) are each one number in
  `home/waybar/.config/waybar/layouts/minimal/style.css`.
- The "|" lines rely on `widget:first-child` CSS to skip the first module of
  each group; check no group starts with a stray line, and what happens when
  the music module or tray is empty.
- Workspace underline (3px, accent colour) on the active number.
- The bell button: opens the SwayNC panel, right click toggles Do Not
  Disturb, and its icon changes when notifications wait (needs SwayNC
  running; `swaync-client --subscribe-waybar`).
- Clicks: Bluetooth opens the rofi Bluetooth menu, volume left click mutes and
  right click opens pavucontrol, scrolling changes the volume.
- Super+Shift+B menu lists `minimal`, switching restarts Waybar without two
  bars stacking, and the choice survives a log-in.

### Theme: still to check live

Nothing below has been seen on a real screen yet.

- Does each app pick up the new colours the way the table in section 9
  ("How each app gets the new colours") says? In particular: does kitty
  reload on USR1, and do rmpc and Luciole really update by themselves?
- Does Mango accept `env=QT_QPA_PLATFORMTHEME,qt6ct` in `env.conf`, and does
  hyprlock accept `source = ~/.config/hypr/colors.conf` with `$name` colours?
- Does rmpc find its theme at `~/.config/rmpc/colors.ron` (config says
  `theme: "colors"`)? If not, the template moves to
  `themes/templates/.config/rmpc/themes/colors.ron`. This location was
  inherited, not changed.
- Do GTK 3 apps follow `gtk.css` with adw-gtk3-dark, do GTK 4 apps follow it,
  and does Kate follow `kdeglobals` plus qt6ct? On Wayland, GTK reads its
  theme and dark mode from gsettings, not settings.ini (see install item 3).
- Luciole's `colors.toml` keys come from the old design's research; check
  Luciole actually uses them.
- The look itself: is white-as-accent enough, or does Monochrome want a hint
  of colour? It is one line (`primary`) in `themes/palettes/monochrome.colors`.
- wlogout's icons are fixed grey SVGs. (Waybar's tooltip now uses the 10px
  panel radius.)

### Material You, wallpapers, theme menu: still to check live

Nothing below has been seen on a real screen. The tests ran `theme
material-you` with the real Matugen 4.2.0 on the three Material You
wallpapers (every file written, no placeholder left), but nobody has looked
at the result.

- At login the wallpaper shows (Mango runs `~/.local/bin/wallpaper`). If not,
  run `wallpaper` in a terminal and read its message.
- Super+W: the strip opens quickly (previews come from the cache; the
  first opening after this change makes them, a few seconds), the
  previews are sharp with the names right under them, the row slides with
  Left/Right without flicker, lists only the active
  theme's folder, the current wallpaper is preselected, and picking one
  changes it without the screen flashing black (the new swaybg starts before
  the old one stops).
- Super+T: the menu lists monochrome, catppuccin, gruvbox and
  material-you; switching changes colours and moves the wallpaper to the new
  theme's folder.
- Material You: David (2026-12-02) finds it good but wants a few fixes; to
  be gone through with him.
- Material You: do the colours look good on each wallpaper? Picking another
  Material You wallpaper should re-colour everything (it takes about a
  second). Are the terminal colours (red, green, ... nudged towards the
  wallpaper) still readable in kitty and rmpc?
- Folder colours: after a theme switch, restart Luciole (or any GTK/Qt app)
  and check the folders took the accent colour. This relies on icon lookups
  merging `~/.local/share/icons/Papirus-Dark` with the system Papirus-Dark,
  as the icon standard says. If folders show as missing or stay the old
  colour, delete `~/.local/share/icons/Papirus-Dark` and tell Claude.
- Kate: its icon cache (`~/.cache/icon-cache.kcache`) is deleted on each
  switch so it looks again; check its folder icons follow.

- `walls` (2026-12-10): run `walls`, check the menu, that the preview
  shows the picture in kitty under *Try* and *Remove*, that *Add a picture*
  opens Luciole's file window, and that removing a wall closes the gap and
  Super+W shows the right previews afterwards. Needs `magick`
  (imagemagick) for adding non-JPGs.

### Known loose ends (not broken, just noted)

- **Not imported on purpose:** the old rofi theme switcher, wallpaper picker
  (both rebuilt 2026-12-02), bar-layout switcher, system menu and power menu (all X11/Polybar, and all
  being rebuilt), the rofi config menu (points at i3/Polybar files), the
  `cliphist-watch.sh` X11 clipboard watcher, rmpc's `config-cava.ron`, the
  fastfetch GIF folders (30 MB, not used by `config.jsonc`), the old
  `foldersync` script (replaced by the planned rsync music script) and Luciole's
  colour file (comes with the theme switcher).
- **btop:** there is no btop config in the old repo, so btop runs with its
  defaults until one is added.
- **Wayland-only Hyprland files:** only `hypridle.conf`, `hyprlock.conf` and
  the two scripts hyprlock uses were taken. Mango now starts hypridle
  (`launch.conf`, added with the caffeine toggle).
- **rofi-bluetooth.sh** was not changed. It is a third-party script and has
  two old shellcheck warnings; it works the same on Wayland.
- **The music module's right click** used to open rmpc. It now means "next"
  as agreed, so rmpc is opened from the launcher or a terminal.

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
  Same day, reloads settled with David: `theme` reloads only the apps that
  do not pick up colours by themselves (Mango, Waybar, SwayNC, and kitty,
  which does not watch its files). rmpc and Luciole update by themselves.
  GTK and Qt apps are deliberately left alone: David restarts them himself
  and nothing should flash on screen. (A GTK/Qt/KDE nudge was tried and
  removed at his request.) Section 9 has the per-app table. The test (424
  checks, passing; shellcheck clean) now also fails if `theme` ever touches
  gsettings, D-Bus or qt6ct.conf. None of the reloads has been seen live.
- **2026-12-02:** Wayland tool scripts and ports.
  Ported: the recorder (`rofi-record.sh`: ffmpeg x11grab + slop became
  wf-recorder + slurp; same two menus; "Mic + PC Audio" now mixes the two
  through a temporary PipeWire mix, because wf-recorder takes one sound
  source; this also fixes an old bug where that choice was caught by the
  "PC Audio" test and recorded PC sound only), the clipboard menu (`xclip`
  became `wl-copy`; Mango starts `wl-paste --watch cliphist store`), wlogout's
  logout (`hyprctl dispatch exit` became `mmsg dispatch quit`), night light
  (`mango/cli/night-light`: gammastep became wlsunset, plus `toggle` with no
  word, `restore` at login and `waybar` output; the SwayNC button and slider
  call it the same way as before) and the Waybar music module (`mpd` became
  `mpris`: left previous, middle play/pause, right next, via playerctl).
  Added: `rofi-screenshot.sh` (grim + slurp; region or full screen, copy or
  save to `~/Pictures/Screenshots`), `rofi-wifi.sh` (nmcli, in the Bluetooth
  script's style), `mango/cli/caffeine` (stops/starts hypridle), Waybar
  buttons for night light and caffeine (accent colour while on, colours from
  the theme's `colors.css`), and `music-sync` (`~/.local/bin`, rsync with
  `--delete`; the stick's path is a variable at the top, and it refuses to
  run unless the stick is actually mounted, so `--delete` can never empty a
  plain folder). Mango now also starts hypridle, night-light restore and
  mpd-mpris (`launch.conf`). All keys now live in `keybinds.conf`, as section
  2 says; the three app keys moved there from `launch.conf`.
  New keys: Super+Shift+S or Print screenshot, Super+R record (again to
  stop), Super+Shift+V clipboard, Super+W Wi-Fi, Super+B Bluetooth,
  Super+Shift+N night light, Super+Shift+C caffeine.
  Why wlsunset gets a fixed temperature: wlsunset is built to follow the sun,
  but the agreed behaviour is a plain on/off with a slider. Giving it the
  same temperature for day and night (it insists the two differ, hence
  T and T+1) turns it into exactly that, with no extra tool.
  Checked by Claude: `bash tests/scripts-test.sh` passes (87 checks). It runs
  every script against a throwaway home folder with fake rofi, grim, slurp,
  wf-recorder, pactl, nmcli, cliphist, wlsunset, hypridle, rsync and so on,
  and checks the commands each one would run; it also checks no X11 tool or
  gammastep/hyprctl is left, modules.jsonc parses with the agreed mpris
  clicks, the Waybar signals match the scripts, every script a keybind
  points at exists, no key is bound twice, and the new files hold no fixed
  colours. Putting `xclip` back into the clipboard script made it fail, as it
  should. shellcheck is clean on every new or changed script.
  `bash tests/theme-test.sh` still passes.
  Verified live by David: nothing yet. See "Wayland tools: still to check
  live" in section 6.
  Left: the live checks, the package list for the install script (section
  6), and setting `usb_mount` in `music-sync`.
- **2026-12-02:** SwayNC quick-settings panel.
  `swaync/config.json` now lays the panel out as section 2 says: six
  buttons (three toggles, three rofi launchers), volume, the night-light
  warmth slider, an MPRIS player that hides when nothing plays, and the
  notification list. The old separate Do Not Disturb switch became the
  "Silent" button so all toggles look alike. `style.css` was rewritten for
  SwayNC 0.12 (GTK 4): it sits on top of SwayNC's built-in style and copies
  its selectors so ours win; every colour comes from the theme's
  `colors.css`, radii 10 (panel, cards) / 6 (buttons), JetBrainsMono.
  `mango/cli/caffeine` learnt `toggle true|false` and `swaync` (prints
  true/false), the same pattern night-light already had; plain `toggle`
  and the Waybar output are unchanged. Commands use `$HOME/.config/...`
  like the keybinds.
  Checked by Claude: `config.json` validates against SwayNC's published
  JSON schema (main branch, version 0.12.7); `bash tests/scripts-test.sh`
  passes (103 checks, shellcheck clean), now also checking the panel's
  widget order, the six buttons, that every script it runs exists, no fixed
  colours in its CSS, and caffeine's new words (pointing a button at a
  missing script made it fail, as it should). `bash tests/theme-test.sh`
  still passes. The CSS was not loaded by GTK 4 (not available here).
  Verified live by David: nothing yet. See "SwayNC panel: still to check
  live" in section 6.
- **2026-12-02:** Waybar minimal layout and layout switcher.
  At David's request the minimal layout copies his old **Polybar** bar
  (`polybar/layouts/minimal.ini` and `modules.ini` in the old `dotfiles`
  repo), not the earlier Waybar config. Taken from Polybar: module order
  (left workspaces, weather, tray; centre music; right Bluetooth, volume,
  temperature, date, power), a flat full-width strip about 75% opaque, bold
  JetBrainsMono, plain text with a dim "|" between modules, the active
  workspace underlined (3px), date as `Mon 15 Jun 20:57`, music as
  `icon artist - title` cut at 40 characters, Bluetooth click opens the rofi
  Bluetooth menu, volume right click opens pavucontrol. Kept from the newer
  work because they fit that style as plain icons: night light and caffeine
  (start of the right side, where Polybar's default layout had night light),
  and a bell that opens the SwayNC panel (next to power, as in the Polybar
  screenshot). Left out: Polybar's "extras" menu (i3/dunst/X11 keyboard
  tools), the PSN module, and network (not in Polybar's minimal; still
  defined in `modules.jsonc`, Super+W opens Wi-Fi). Colours are theme names
  only: text `on_surface`, idle workspaces `on_surface_variant`, accent
  `primary`, lines `outline_variant`.
  Restructure: `modules.jsonc` now only defines modules; each layout's
  `config.jsonc` places them; layouts moved to `layouts/<name>/`. New
  `bar-layout` script (`~/.local/bin`), `rofi-bar-layout.sh` and the
  Super+Shift+B key; Mango starts Waybar through `bar-layout`, so the last
  choice survives a log-in. A missing or half-made layout folder is refused,
  and a saved layout that has gone falls back to minimal.
  Checked by Claude: `bash tests/scripts-test.sh` passes (142 checks with the SwayNC ones, including new
  ones for `bar-layout` and its menu with fake waybar/rofi/pkill). It now also
  checks `modules.jsonc` and every layout's `config.jsonc` parse as JSONC, the
  shared file holds no placement, every module a layout places is defined,
  layouts import `../../colors.css` and hold no fixed colours, and Mango starts
  Waybar through `bar-layout`. shellcheck is clean. `bash tests/theme-test.sh`
  still passes. Waybar itself was not run (not installable here), so the CSS
  has not been parsed by GTK.
  Verified live by David: nothing yet. See "Waybar: still to check live" in
  section 6.

- **2026-12-02:** Install script.
  `install.sh` (about 290 lines, half of them plain-language comments) plus `packages/pacman.txt`
  and `packages/aur.txt`, one package per line. Seven steps: official
  packages (`pacman -Syu --needed`), paru-bin if missing, AUR packages (shown
  first, asks before building, skips what is installed), stow every package
  (`--no-folding --restow`, after a simulated run; if a real file is in the
  way it lists it and stops before linking anything), `theme monochrome` (a
  re-run keeps the current theme), gsettings for GTK theme, dark mode, icons,
  cursor and font, grey Papirus folders (first run only), services
  (Bluetooth now, NetworkManager after the reboot so the install can't lose
  its connection, the PipeWire sockets, mpd and Syncthing as user services),
  and fish as the shell. `--dry-run` only prints the commands that change
  something; checks such as "is this file in the way?" still run, so a dry
  run finds problems. Missing package names are collected and listed at the
  end instead of stopping the install.
  Login: no display manager; new `fish` package with `conf.d/start-mango.fish`
  (starts Mango on tty1) and `conf.d/local-bin.fish` (puts `~/.local/bin` on
  the PATH). For the desktop portal (screen sharing, Luciole file dialog),
  `launch.conf` now first runs `dbus-update-activation-environment --systemd
  WAYLAND_DISPLAY XDG_CURRENT_DESKTOP`; without it the portal can't find
  Mango. Cursor: `gtk/.icons/default/index.theme` and `XCURSOR_THEME`/`SIZE`
  in `env.conf`, so Mango itself and X11 apps use Bibata too.
  Checked by Claude: `bash tests/install-test.sh` passes (68 checks): dry run
  on an empty home changes nothing and prints every step; a full run with
  fakes links every package as single-file links, applies Monochrome,
  installs paru, hands an unknown official name to paru, reports an unknown
  AUR name, and leaves the repo untouched; a re-run keeps a switched theme
  and rebuilds/re-asks nothing; a real file in the way stops the run with the
  file untouched and nothing linked (a dry run reports it and carries on);
  answering "n" builds nothing; root is refused; empty pacman package lists
  stop a real run before it installs anything. Removing `--no-folding` or the
  conflict stop made the test fail, as it should. shellcheck is clean. The
  dry run also ran in an `archlinux:latest` container (real pacman, bash,
  coreutils, no network): it finished, explained it could not check names
  offline, and created nothing. `bash tests/scripts-test.sh` and
  `bash tests/theme-test.sh` still pass.
  Not checked: a real install (no Arch mirrors or AUR reachable from the
  cloud), and every package name. See "Install script: still to check live"
  in section 6.
  Verified live by David: nothing yet.

- **2026-12-02:** Tidier repo layout (no behaviour change).
  All 20 stow packages moved into one `home/` folder, so the top level is
  only `README.md`, `PROJECT_CONTEXT.md`, `install.sh`, `home/`, `packages/`,
  `themes/` and `tests/`. Paths in this file's progress log above are the
  old ones (without `home/`). Scripts now follow one rule: commands you type
  live in `home/bin/`, rofi menus in `home/rofi/`, and helpers for one app
  stay with that app; so Mango's `scripts/weather-tui.sh` joined its `cli/`
  folder (Waybar's weather click updated). `clipboard-menu.sh` became
  `rofi-clipboard.sh` like the other menus (Super+Shift+V updated). New
  `README.md` with the folder tree. At David's request the wallpaper
  package is now `home/wallpapers/` and installs to `~/Pictures/Wallpapers/`
  (was `walls/` and `~/Pictures/Walls/`); no script used the old path yet.
  `install.sh` stows from `home/`, the
  `theme` script finds the repo one folder further up, `.gitignore` and the
  tests follow the new paths.
  Checked by Claude: all three test scripts pass (install 69, scripts 142,
  theme 411; theme has fewer checks only because it loops over 20 packages
  instead of 23 top-level folders), shellcheck is clean, and the install
  test's full stow + theme run into a throwaway home still links every file
  and leaves the repo untouched.
  Verified live by David: nothing (nothing is installed on the PC yet, so no
  existing links need redoing).

- **2026-12-02:** Install script fixes after David's first dry run on his
  PC. `mangowc` was not found; the list now says `mangowm`, the name
  installed on David's PC. The lone
  `pacman -Sy` (refreshing package lists without updating risks a half-updated
  system) became a full `pacman -Syu` first, then `pacman -S --needed` for the
  list. chsh now uses fish's path as `/etc/shells` lists it (`/usr/bin/fish`);
  before, it took `/usr/sbin/fish`, which chsh would refuse. The AUR step no
  longer says "everything is installed" when a name was not found.
  papirus-folders and the Bibata cursor were already in `packages/aur.txt`
  (the dry run found both installed on the PC).
  Checked by Claude: `bash tests/install-test.sh` passes (72 checks, new ones
  for the order of pacman commands, the fish path and the "not found"
  message); shellcheck clean. Verified live by David: the dry run itself
  (all other names found, NetworkManager already on).

- **2026-12-02:** David's fish config reviewed (he committed it as
  47f975f). No secrets in it. Changes, keeping his behaviour:
  `conf.d/termplay.env.fish` sourced `~/.cargo/env.fish` without checking,
  which would print an error on every new shell until Rust is installed; it
  now checks first. `config.fish` had a stale comment about a `mango` command
  in `mango/cli` shadowing the real Mango (that was the old Python CLI; the
  folder now only holds night-light, caffeine and the weather script, which
  stay on the PATH), and added `~/.local/bin` a second time
  (`conf.d/local-bin.fish` does it); both tidied. `functions/backup.fish`
  called `~/.config/mango/cli/backup --publish`, the old design's helper,
  which no longer exists; with stow the repo *is* the live config, so
  `backup` now shows what changed in `~/mango-dotfiles`, asks, then commits
  and pushes (`backup "message"` sets the message). `pacman-contrib`
  (paccache, used by `p`) added to `packages/pacman.txt`.
  How it fits `start-mango.fish`: fish reads `conf.d/` before `config.fish`,
  and `start-mango.fish` replaces the login shell with Mango, so Mango (and
  apps it starts) get the PATH from `local-bin.fish` but not cargo or
  `mango/cli`; terminals opened inside Mango run the whole config as usual.
  Checked by Claude: `fish -n` on every file; `termplay.env.fish` runs
  without error when Rust is missing; `backup` tried against a throwaway
  repo and remote (commits and pushes on "y", nothing on "nothing
  changed"). The other tests still pass. Not checked: anything on the PC.
  Left: the Material You wallpapers (see "Before you reinstall").
- **2026-12-02:** Pre-reinstall sweep of the old PC (Claude, on the PC).
  Material You wallpapers found in the Trash and added, plus three missing
  `ryo-vending-machine` pictures. Package lists exported to `packages/old-pc-*.txt`.
  Every repo config was compared with the live file: ox, rmpc, mpv,
  fastfetch, luciole, starship match; kitty, mpd, qt6ct and gtk differ only
  where the repo was rewritten on purpose (fonts, `~` paths, theme includes).
  Extra live files (rmpc `config-cava.ron`, fastfetch GIFs, luciole colours)
  stay out, as already decided. Not in the repo on purpose: `~/.ssh` (only a
  `config`, no keys), `~/.gnupg` (no secret keys), Syncthing identity
  (`~/.local/state/syncthing`), mpdscribble's config (holds a login).
  Installed but not in the new package lists, worth a look: matugen (needed
  for Material You), mpdscribble, mpd-discord-rpc-git, cava,
  vesktop-bin, localsend-bin, freetube-bin, onlyoffice-bin, upscayl-bin,
  losslesscut-bin, yt-dlp, uv, python-pipx, docker, lutris, prismlauncher,
  mangohud, proton-vpn-gtk-app, papirus-icon-theme-git. Not checked: nothing
  was run on the live desktop; install.sh was not run.
- **2026-12-02:** Secrets backup and restore (Claude, on the old PC).
  David wants Syncthing's identity and his mpdscribble (Last.fm) login carried
  over by the install, but both are secrets, so they never go in git.
  `secrets-backup [DIR]` packs exactly six files (Syncthing's `cert.pem`,
  `key.pem`, `https-cert.pem`, `https-key.pem`, `config.xml`, and
  `mpdscribble.conf`) into `DIR/secrets.tar.gz` (default `~/secrets-backup`),
  readable only by David. Syncthing's 27 MB file index is left out; it
  rebuilds. `install.sh --secrets FILE` puts them back at the start of step 6,
  before Syncthing starts (so it comes up as the same device): it refuses an
  archive holding any other path, never overwrites a file already there, and
  sets the folders to 700 and the files to 600. mpdscribble's user service is
  turned on only when its config exists. Without `--secrets` it says so and
  skips. Added `matugen`, `mpdscribble` and `cava` to `packages/pacman.txt`
  (vesktop was already in `aur.txt`); David doesn't want the other apps from
  the old-PC lists. Ran the backup on the PC: 6 files in
  `~/secrets-backup/secrets.tar.gz`, outside the repo.
  Also fixed: `music-sync --dry-run` created the Music folder on the stick
  (a dry run now changes nothing); this was also why two music-sync tests
  failed on the PC. `tests/install-test.sh` now hides a real paru/yay from the
  script it tests (on the PC it was calling the real paru) and no longer
  trips on `/usr/sbin/fish`; it ran here with a stow copied into a temporary
  folder (stow isn't installed on the old PC).
  Tests: install 93 passed, scripts 141 passed, theme 407 passed, 0 failed.
  Not checked: a real restore on the new install (does Syncthing show the old
  device ID, does mpdscribble log in). Noticed, not changed: mpdscribble's
  config writes its offline journal to `/var/cache/mpdscribble/`, which it
  can't write to as David's user (the log shows "Permission denied" every 10
  minutes), so scrobbles made while offline are lost. Fix: point `journal =`
  at a folder in his home, e.g. `~/.cache/mpdscribble/lastfm.journal` with
  the full path written out. Done the same evening at David's request: his
  config now says `journal = /home/nobloat/.cache/mpdscribble/lastfm.journal`
  (old file kept as `mpdscribble.conf.bak-20261202`), mpdscribble restarted
  and wrote the journal there with no error, `secrets-backup` re-run, and
  `install.sh --secrets` now creates `~/.cache/mpdscribble`.

- **2026-12-02:** Material You, wallpaper picker, theme menu, folder colours.
  `theme material-you` (Matugen on the current wallpaper; see section 2,
  "Material You") fills the same templates as the fixed themes. New
  `themes/matugen/config.toml` (the six terminal colours as Matugen custom
  colours). `theme` learnt `--list` and `--current`, moves the wallpaper to
  the new theme's folder on a theme change, and colours the Papirus folders
  to match the accent without a password (section 2, "Folder icon
  colours"). New `wallpaper` command (`home/bin`, swaybg; Mango runs it at
  login), `rofi-wallpaper.sh` (Super+Shift+W: grid of previews of the active
  theme's folder) and `rofi-theme.sh` (Super+Shift+T). `swaybg` added to the
  packages; `papirus-folders` removed, and `install.sh` no longer runs it
  with sudo (the `theme` run in step 5 now sets the folders and the first
  wallpaper).
  Why Matugen's template list is written by the script instead of kept in
  `config.toml`: one list (the templates folder) can't drift, and Matugen
  writes into the scratch folder, so a failure changes nothing.
  Why links in `~/.local/share/icons` instead of papirus-folders: no password
  prompt on every switch, and Arch updates of Papirus can't reset it.
  Checked by Claude: Matugen 4.2.0 (the version Arch ships) was built from
  source in the cloud, and `bash tests/theme-test.sh` (580 checks) now also
  runs `theme material-you` with it on all three Material You wallpapers
  (every file written, nothing left unfilled), plus a fake Matugen to check
  the options (`--mode dark --source-color-index 0`), that every template is
  listed once, that a failing Matugen or a missing wallpaper changes nothing,
  that every placeholder the templates use is a name Matugen makes (an
  unknown placeholder made it fail, as it should), the wallpaper-follows-theme
  rule (including links like the ones stow makes, which caught a real bug),
  the folder links for each theme with a fake Papirus, and that a
  `Papirus-Dark` folder `theme` didn't make is left alone.
  `bash tests/scripts-test.sh` (170) checks `wallpaper`, the picker and the
  theme menu with fake rofi/swaybg; `bash tests/install-test.sh` (94) checks
  the install no longer calls papirus-folders and picks a first wallpaper.
  shellcheck is clean.
  Verified live by David: nothing yet. See "Material You, wallpapers, theme
  menu: still to check live" in section 6.

- **2026-12-02:** First live session after the reinstall (Claude, on the PC).
  David's own edits (faster animations, wider horizontal gaps, cursor 20,
  Vesktop at login) committed as they were, in their own commit.
  Reload: Super+Shift+R runs the new `mango/cli/reload` instead of Mango's
  plain `reload_config`, because Mango's reload only re-reads Mango's files;
  it also restarts Waybar through `bar-layout` and reloads SwayNC's config
  and style. Keys David asked for: Super+E Luciole, Super+R Helium, Super+T
  theme menu, Super+W wallpapers, Super+V clipboard, Super+L hyprlock,
  Super+Esc wlogout. One screenshot key, Super+S as in his i3 (drag an area,
  saved and copied, like his old `maim | tee | xclip` line): new
  `mango/cli/screenshot`; `rofi-screenshot.sh`, Print and Super+Shift+S are
  gone and the SwayNC button runs the new script. Moved off the keys David
  took, to their i3 keys: floating to Super+Shift+F, recording to Super+P.
  Wi-Fi lost its key (the SwayNC panel button stays). The Super+Shift+T/W/V
  duplicates were removed. A table comparing his old i3 keys (media keys,
  volume keys, scratchpad, calculator, arrows) was sent to David for him to
  choose; nothing there is changed until he answers.
  Font: back to FiraMono Nerd Font (`otf-firamono-nerd`) in every config
  that names one; see section 2, "Look".
  Rofi: `icon-theme: "Papirus-Dark"` set, so rofi looks up icons in Papirus
  instead of its fallback themes first (suspected cause of the slow opening;
  not measured, because measuring means opening rofi on David's screen).
  RAM at the time (rough, RSS counts shared memory more than once): Helium
  about 2 GB, Claude desktop 1.9 GB, Vesktop 1.3 GB, Proton Pass 1 GB; the
  desktop itself is small (SwayNC 220 MB, kitty 200 MB, Mango 90 MB, Waybar
  60 MB). 7.7 GB total, 3.4 GB available, swap unused.
  Also fixed: `tests/theme-test.sh` hid matugen by dropping its PATH folder,
  which on Arch is `/usr/bin`, taking bash with it (96 failures on the PC,
  none in the cloud). It now uses a copy of that folder without matugen.
  Checked by Claude: `bash tests/scripts-test.sh` 148 passed (new checks for
  the screenshot and reload scripts), `tests/theme-test.sh` 579 passed with
  the real Matugen, `tests/install-test.sh` 94 passed; shellcheck and jq are
  not installed on the PC, so those checks were skipped. Ran
  `mango/cli/reload` live: Mango answered `success`, Waybar came back with a
  new process, SwayNC kept running.
  Verified live by David: nothing yet from this session (the new keys, the
  screenshot, the font once installed, rofi's speed).
  Same evening: the wallpaper "sometimes switching to a gruvbox one" was the
  tests. `tests/install-test.sh` ran `theme` and `wallpaper` with the real
  `WAYLAND_DISPLAY` and no fake swaybg, so every run started real swaybg
  processes (22 were running, some showing `gruvbox/bears-oil-painting.png`
  from a throwaway home) on David's screen. They were stopped; the install
  and theme tests now unset `WAYLAND_DISPLAY`, and the install test fakes
  swaybg. All three tests run with exactly one swaybg before and after.
  GTK font set to FiraMono with gsettings (David said "install font"); the
  package itself needs his password (`sudo pacman -S otf-firamono-nerd`).
  Material You: David says it is good but needs a few fixes, to go over with
  him later (not listed yet).
  Key table answered by David: keep Super+Shift+F floating, Super+P
  recording, Super+arrows focus with Shift to move, caffeine on
  Super+Shift+C; Wi-Fi only in the SwayNC panel; drop brightness, Super+D,
  Super+A, Super+Shift+E. Added: Super+Alt+Left/Right/Space previous/next/
  play-pause (playerctl); the keyboard's volume keys (wpctl) and media keys; Super+X calculator (`rofi-calc`, added to the packages);
  Super+minus, one key that hides the focused window and brings it back
  (`mango/cli/scratchpad`: restores a minimised window if there is one,
  otherwise minimises the focused one; Mango has no single built-in toggle
  for this). Reloaded live; tests: scripts 151, install 94, theme 579.
  Verified live by David: not yet (these keys).
  Volume, at David's request: every control stops at 100% (volume keys
  `wpctl set-volume -l 1.0`, Waybar `"max-volume": 100`; SwayNC's slider
  already ends at 100), and scrolling on the Waybar volume steps by 5%
  (`"scroll-step": 5`). pavucontrol can still go past 100% on purpose.

- **2026-12-02:** David's second round of live feedback (Claude, on the PC).
  Folders: `theme` linked folder icons only at 22-64px; Luciole's 80px grid
  uses Papirus's 96x96 ones, so it showed the default colour. It now links
  every size Papirus has (16x16 to 128x128 and the @2x ones).
  Terminal colours under Material You: see section 2, "Palette names".
  KDE: Kate remembers its own colour scheme (it had Breeze Dark, not
  installed), so kdeglobals alone did not reach it. `theme` now writes a
  `Mango` scheme to `~/.local/share/color-schemes/Mango.colors`, kdeglobals
  says `ColorScheme=Mango`, and David's `~/.config/katerc` was switched from
  BreezeDark to Mango (old file kept as `katerc.bak-20261202`). KWrite has
  no settings file yet; if it isn't themed, pick Mango in its Settings >
  Window Color Scheme.
  GTK: the colour files now also define the older `theme_*` names that GTK
  apps without libadwaita read. Which GTK apps were unthemed is not known
  yet (Fragments, libadwaita, was fine); asked David.
  Waybar: see section 2, "Waybar" (taller, accent "|" lines, no night
  light/caffeine, `custom/music` with a stop square). Rofi: app names bold.
  Scrobbling after stop: mpd really stops (`state: stop`) and mpd-mpris
  reports Stopped; mpdscribble tells Last.fm "now playing" when a song
  starts, and Last.fm has no way to cancel that, so the profile keeps
  showing the song as "scrobbling now" until its length runs out. Nothing
  is scrobbled for it unless it was played long enough (half the song or 4
  minutes). Not changed.
  Left as it was: David's `qt6ct.conf` rewrite (the qt6ct app saved it, same
  settings, comments gone), uncommitted.
  Checked by Claude: scripts 160, theme 620 (real Matugen: terminal blue
  equals the wallpaper's accent on all three Material You walls), install 94
  passed. Live on the PC: `theme material-you` rerun (kitty: blue #ffb596 =
  the accent, magenta and cyan warm too), Waybar restarted and looked at in a
  screenshot (taller, orange "|" lines, stop square in the middle).
  Not checked: Kate, KWrite and GTK apps opened; Luciole's folders; btop,
  fastfetch, ox, starship and fish by eye.
  Verified live by David: not yet.

- **2026-12-02:** Third round of live feedback (Claude, on the PC).
  Vesktop: the old i3 setup copied a per-theme `colors.css` into
  `~/.config/vesktop/themes/`; it was never brought into this repo, so the
  reinstall lost it. Now a template, `themes/templates/.config/vesktop/themes/mango.theme.css`
  (the old Monochrome file, every colour a palette role), so it follows
  every theme. Vesktop watches that folder; it has to be switched on once in
  Vesktop's Settings > Themes ("Mango").
  btop: it used its TTY theme, whose graphs are the terminal's fixed red,
  yellow and green. `theme` now writes `~/.config/btop/themes/mango.theme`
  (graphs secondary -> primary -> tertiary; temperature ends in error) and
  sends btop USR2 to reload. New stow package `home/btop/` holds David's
  `btop.conf` with `color_theme = "mango"` (btop writes its settings back
  into that file, i.e. into the repo, like the other linked configs).
  Kate: the editing area uses KTextEditor's own colour theme, which Kate
  picked automatically (Breeze Dark). `theme` now writes a "Mango"
  syntax-highlighting theme to
  `~/.local/share/org.kde.syntax-highlighting/themes/mango.theme`, and
  `~/.config/katerc` was set to `Auto Color Theme Selection=false`,
  `Color Theme=Mango`. The window scheme is one step lighter.
  Waybar: its `colors.css` never defined `@outline`, which `style.css`
  uses, so GTK dropped those rules (empty workspaces not dimmed, the new
  bottom line missing). Defined now; `tests/scripts-test.sh` fails if a
  layout uses a colour `colors.css` lacks (checked: it failed without the
  fix). See section 2 for the new bar look.
  Checked by Claude: scripts 168, theme 749 (real Matugen), install 94
  passed. Live: Waybar screenshots (workspaces 1,2,5 with windows bright,
  3,4 empty dim, 5 active accent and underlined; no "|" before the
  workspaces); `ksyntaxhighlighter6 --list-themes` lists Mango and renders a
  script with the palette's colours; the Vesktop and btop files are
  written with no placeholder left.
  Not checked: Vesktop, btop and Kate opened by eye.
  Verified live by David: not yet.

- **2026-12-02:** `dots` (David asked for save and selective undo without
  learning git, and for new files to be added without a command each).
  `home/bin/.local/bin/dots`, about 190 lines; `fzf` added to the
  packages for the undo picker; `backup.fish` now calls `dots save`; README
  has a 4-line "how to use".
  Checked by Claude: `bash tests/dots-test.sh` (34 checks, real git and
  stow, a throwaway home, repo and bare "GitHub"): adopts a new config,
  script and wallpaper as links; skips theme colour files, backups,
  secret-looking names, compiled programs, unmanaged folders and
  `~/.config` itself; "n" changes nothing; saves with a message and pushes;
  undo by number restores only the picked file; `undo --all` asks, restores
  changed and deleted files and their links; offline save commits and says
  the upload failed. On the PC, `dots status` listed only real changes and
  wanted to adopt only `~/.local/bin/mpd-discord-art` (David's new script;
  the compiled `mpd-discord-rpc`, `night-light.state` and mpd's log were
  skipped). `dots save` was not run on the PC.
  Verified live by David: not yet.

- **2026-12-02:** Rofi's background was `surface`, which is near-black in
  every palette; it is now `surface_container` (95% opaque), with
  `surface_container_highest` for the input bar and selected row and an
  `outline` border, so each theme's tint shows. Not applied live yet:
  `theme material-you` refused to run because `~/.config/current-wallpaper`
  still names `wall2.png`, which David removed with the other old Material
  You wallpapers. His four new ones were linked into
  `~/Pictures/Wallpapers/material-you/` (restow); picking one with Super+W
  re-themes everything. `dots save` now also re-links files put straight
  into the repo (that is how the new wallpapers were added), and uses fzf
  only at a terminal. Tests: dots 35, scripts 168, theme 785, install 94.
  rmpc: the cursor row was `surface_container_highest` (a grey) with accent
  text; it is now `primary_container` with `on_primary_container` text, the
  accent's tinted container (Monochrome's stays grey and white, Gruvbox
  dark with yellow text, Catppuccin blue-grey). Applied live with Material
  You on `pink-whale.jpg` (rmpc reloads its theme by itself).

- **2026-12-02:** Faster Material You, accent bar line, calmer wallpaper
  picker (David: the picker felt "too tight" and he could not tell which
  way it scrolled; the bar's bottom line was near-grey; the bar was slow to
  change colour after a wallpaper change).
  Speed: traced `theme material-you` with timestamps. About 6.5s in all,
  and 5s of it was `color_folders` starting about 3,000 small programs
  (one `mkdir`, `readlink -f` and `ln` per Papirus folder icon). Waybar
  itself already reloads in place (USR2), and Matugen takes 0.6-0.9s on
  a 3070x2328 picture. Now `color_folders` skips everything when the
  folder colour is the same as last time (it writes the colour into
  `.made-by-theme`), otherwise makes each size's folder once and looks up
  the real places folder once per size; it also runs after the reloads,
  so the bar changes first. `wallpaper` stops the old swaybg in the
  background instead of waiting 0.5s. Measured live: a whole wallpaper
  change (`wallpaper pink-whale.jpg`) 4.4s -> 1.4s; `theme material-you`
  with the same folder colour 1.7s, of which Matugen is about 0.9s.
  Rejected: running Matugen on a shrunk copy (ffmpeg, 0.4s instead of
  0.9s) gave a different accent on 2 of the 11 Material You wallpapers
  (flower-girl teal instead of green-cyan, pink-and-orange-clouds purple
  instead of pink), so the colours would no longer match the picture.
  Bar: `window#waybar` bottom line is now `@primary` (was `@outline`).
  Picker (`rofi-wallpaper.sh`): 1240px wide with 20px padding; a title
  "Wallpapers · <theme>" and "n / total" above the filter (config.rasi's
  input bar had no prompt, so `-p` never showed); 4 columns filled left
  to right, 2 rows visible, scrolling one row at a time
  (`-scroll-method 1`) with a scrollbar in the accent on the right;
  14px between pictures; the picture you are on gets an accent frame and
  tinted background; names shown without dashes or extension; rofi now
  answers with the list position (`-format i`), so names can be pretty.
  Checked by Claude: all tests pass (dots 35, install 94, scripts 170,
  theme 1037); a screenshot of the picker open on the PC showed the grid,
  title, count, scrollbar and the current wallpaper framed; the bar line
  showed pink on Material You.
  Picker previews: rofi loaded every full-size picture, so it took a few
  seconds to open. Now each picture gets a 520px-wide JPEG preview in
  `~/.cache/wallpaper-thumbs` (ffmpeg, already installed as a dependency of
  mpd and mpv; all missing ones made at the same time), made again only
  when the picture is newer than its preview; without ffmpeg, or for a
  picture it cannot read, the picture itself is shown. Measured live: rofi
  started 3.4s after the first open (making 14 previews, 524K in all),
  0.12s after the second. Tests: scripts 175 (preview made, shown, made
  again for a newer picture, kept otherwise). Not seen by eye after this
  change: the second screenshot caught David's browser, not the picker.

- **2026-12-03:** Plain folders stayed blue (David's Luciole screenshot:
  Desktop, Documents, Music and the other special folders were pink on
  Material You; mango-dotfiles, Projects, .config and Public were blue).
  File managers ask for `inode-directory` for a plain folder, and Papirus
  has that only as a link, `inode-directory.svg -> folder.svg ->
  folder-blue.svg`, inside its own folder; we never made those other names,
  so the lookup fell through to Papirus's blue ones. Same for
  `folder-public`/`folder-publicshare -> folder-image-people`,
  `gtk-directory`, `folder_open` and about 200 more per size.
  `color_folders` now copies every such link (relative target, one `find`
  per size) whose target we have made, a few rounds for links to links.
  Checked by Claude: theme tests 1146 (new check: `inode-directory` ends
  at the chosen colour through two links); live, `theme material-you`
  rebuilt 1401 links and `inode-directory`, `gtk-directory`,
  `folder-public`, `folder-open` and `user-home` all resolve to the pink
  files at 96x96. A colour change now takes about 4.7s (the same colour
  still skips it). Not checked by eye: Luciole needs reopening.
  Verified live by David: not yet.

- **2026-12-03:** Waybar notch and islands layouts (David: "that notch
  layout i wanted", plus another idea). Two new folders in
  `home/waybar/.config/waybar/layouts/`; nothing else needed changing:
  `bar-layout --list` and the Super+Shift+B menu list all three by
  themselves. Both are 34px tall, see-through, and the exclusive zone is
  only the bar's height (islands: plus its 8px top margin). Only the
  pills are drawn (`.modules-center` / all three groups with a background,
  2px `@primary` border, 16px radius). Windows still start below the
  bar's full width; Waybar cannot reserve space only under the pill.
  Checked by Claude: tests (scripts 183, theme 1146, dots 35, install 94);
  switched live to each layout with `bar-layout` and screenshotted the
  top of the screen: notch centred with the pill shape, islands three
  pills with no stray "|" before the tray (fixed after the first
  screenshot); put back to minimal afterwards (David had not saved a
  choice, so minimal was his).
  Verified live by David: not yet.

- **2026-12-03:** Recording dot, updates button, performance profile
  (David: a recording dot "could be useful"; updates only if light, in the
  control centre; power profile always at max; no sidebar or auto-hide).
  Recording: `custom/recording` in `modules.jsonc`, on all three layouts
  (minimal after the tray, notch after the workspaces, islands at the end
  of the left pill): a red `@error` dot while `wf-recorder` runs, nothing
  otherwise; click runs `rofi-record.sh`, which stops a running recording.
  `rofi-record.sh` sends Waybar signal 10 when it starts and stops, so the
  dot is immediate; a `pgrep` every 10s catches a recording that ended by
  itself. Updates: a seventh SwayNC button ran `paru -Syu` in kitty;
  removed the same evening at David's request. Power: `launch.conf` sets `performance` at login with
  `busctl` (`powerprofilesctl` fails: it needs python-gobject, not
  installed); set live too. Also fixed the copied comment above
  `exec_once=vesktop` in `launch.conf`.
  Checked by Claude: tests pass (scripts 183, theme 1146, dots 35,
  install 94); the profile reads `performance` over D-Bus; a test
  `wf-recorder` plus signal 10 showed the dot on the live bar and it went
  away after the recorder stopped (screenshots); SwayNC config parses and
  was reloaded. Not checked: the Updates button pressed, and the dot's
  click (it runs the same stop path as the Super+P key).
  Fullscreen recording: two screens are plugged in, but `settings.conf`
  switches eDP-1 off (`monitor_rule=name:^eDP-1$,disable:1`) and `mmsg
  get all-monitors` shows it `"active":false`; only HDMI-A-2 is used. A
  first test `wf-recorder` (default encoder, no `-c`) did not stop on
  Ctrl+C. With the recorder's own options (`-c libx264 -p preset=ultrafast
  ...`) it stopped within a second and wrote a playable file, with or
  without `-o`, so the recorder was not hanging. To be safe, "Capture
  Fullscreen" now passes `-o <screen>` taken from `mmsg get cursorpos`
  (the screen the mouse is on); if that fails it records as before.
  Screenshots are always a dragged area (`slurp`), so no change there.
  Tests: scripts 184 (fullscreen records `-o HDMI-A-2` from a fake mmsg).

- **2026-12-03:** "bottom" Waybar layout (David: "bottom could work"):
  `layouts/bottom/`, minimal's config with `"position": "bottom"` and its
  style with the 2px `@primary` line on top. Switched to live: the pixel
  rows at the bar's top edge are exactly the theme's primary (#b6d086);
  then put back to David's chosen layout (notch). Updates button removed
  from SwayNC (config still parses; reloaded).
  Verified live by David: not yet.

- **2026-12-03:** The workspace you are on lost its accent and underline
  when it was empty (David). Mango marks it both `.active` and `.empty`,
  and the `.empty` rule came later in minimal's `style.css`, so it won.
  The `.active` rule now comes after `.empty` and also names
  `button.active.empty`; every layout imports it. Checked live: switched
  to empty workspace 4 for a moment on the notch layout; 4 showed in the
  accent with the underline (screenshot), then switched back to 2.

- **2026-12-03:** Bar style switcher (David: "id like to see or test all of
  them maybe i could have a seperate styling switcher"). Split each
  layout's `style.css` into `common.css` (shared), a geometry-only
  `layouts/<name>/layout.css`, and six `styles/*.css`; new *floating*
  layout; `bar-layout --style/--styles/--current-style`; two-step menu.
  See "Layout and style are separate choices" above.
  Checked by Claude: tests (scripts 298: active.css import order, style
  switch reloads with USR2 and never restarts, choices kept across layout
  changes, fallbacks, refusals, every style defines all nine names, layouts
  name no theme colour, no CSS uses an undefined colour; theme 1146, dots
  35, install 94). Live: Waybar runs on `active.css`; screenshots of all
  six styles on minimal and on notch, and default and glass on islands,
  floating and bottom; the first menu step showed "Layout: notch / Style:
  default". Fixed after the screenshots: a "|" line before the tray when
  it opens islands' right pill. Put back to notch / default.
  Verified live by David: not yet.

- **2026-12-03:** Style switcher replaced by four fixed bars (David tried
  everything: bottom "can go", minimal is a must but odd with some looks,
  underline and solid bad, glass good on notch, default "too dark",
  islands "kinda meh", floating too rounded). See "Four finished bars"
  above. `bar-layout` and its menu are back to one list; `styles/` became
  `skins/` with default and glass only; each layout's shape and skin are
  in its own `style.css` again. The "|" line before the workspaces (and
  before the music in the middle) came back because those modules are not
  wrapped the way the generic first-child rule expects; both are now
  named in `common.css` (notch gives the music its line back). Tests:
  scripts 222 (every bar imports colours, an existing skin and common in
  order, picks no theme colour itself, puts the workspaces first, and
  common.css names the workspaces), theme 1146, dots 35, install 94.
  Live: screenshots of all four bars, no line before the workspaces or
  the music; put back to notch. Removed the leftover `styles/` and
  `layouts/bottom` links from `~/.config/waybar`.
  Verified live by David: not yet.

- **2026-12-03:** Rofi brought in line with the rest (David: rofi "looks a
  bit out of place", could not say why). Compared with the bar, SwayNC and
  the windows: rofi had a grey (`outline`) border where the focused window
  and the bar use the accent; full-width rows with a hairline under each
  (nothing else on the desktop has divider lines); a square grey slab for
  the selected row, where SwayNC rounds its buttons (6px) and the bar
  marks the active thing in the accent; and the search field flush against
  the edges. Now (`config.rasi`, `colors.rasi`): 2px accent border, 10px
  panel radius with 10px inner padding; search field a 6px-round
  `surface_container_highest` box with an accent search icon; rows 6px
  round with no dividers; the selected row the accent at 18%
  (`accent-soft`) with accent text; 28px icons; matches bold and
  underlined; 98% opaque (88% let the window behind show through too
  much). The wallpaper picker uses the same field and the same selected
  tint. Checked live: screenshots of the app launcher and the wallpaper
  picker; tests unchanged and passing.
  Verified live by David: not yet.

- **2026-12-03:** Bar colours from the palette instead of grey (David:
  the glass bars' border and "|" lines were grey "no matter the
  wallpaper", paused music and muted volume turned grey, empty workspaces
  a little too dark). Glass: edge and pill lines `alpha(@primary, 0.55)`,
  "|" lines `alpha(@primary, 0.5)`. Both skins: new `@fg_soft` =
  `mix(@primary, @on_surface, 0.55)` for paused and muted; `@fg_dim` =
  `alpha(mix(@primary, @on_surface, 0.4), 0.6)` for empty workspaces,
  stopped music, Bluetooth off, do-not-disturb (was `@outline`). Minimal
  changes only in those two text colours.
  Checked: tests (scripts 222: every skin defines all ten names); live
  screenshots of all four bars on David's Material You wallpaper and on
  Gruvbox, with his music paused and volume muted at the time, both shown
  in the tinted colour; then put back to Material You on his wallpaper
  and his minimal bar.
  Verified live by David: not yet.

- **2026-12-03:** Restore audit (David: is `dots save` all the upkeep a
  new PC needs, and what is missing?). Compared the live PC with the repo
  (`~/.config`, `~/.local/bin`, `~/.local/share`, `~/.local/libexec`, user
  services, `pacman -Qqen` / `-Qqem` against `packages/`).
  Added: `home/discord-rpc/` (David's mpd-discord-rpc album-art setup:
  `~/.config/discord-rpc/config.toml`, the service drop-in, now with `%h`
  instead of `/home/nobloat`, and the supervisor, art server and source
  patch in `~/.local/libexec/mpd-discord-rpc-embedded-art/`); `home/xdg/`
  (`~/.config/mimeapps.list`, default apps). Packages: power-profiles-
  daemon, python-pipx, rust, cloudflared, pipewire-alsa, pipewire-jack,
  gst-plugin-pipewire, libpulse, ttf-jetbrains-mono-nerd; AUR: vesktop
  became vesktop-bin (what is installed), mpd-discord-rpc, claude-desktop,
  wttr-bin. install.sh: Kate's three colour settings with kwriteconfig6
  (not the whole katerc, which Kate rewrites with sessions and sizes);
  power-profiles-daemon enabled; juice-lyrics with pipx from
  NotAI-fr/juice-lyrics v2.0.0b3; the patched mpd-discord-rpc built from
  upstream v1.11.0 (the release the PC's copy is built from) into
  `~/.local/bin`, then its service enabled. README: what `dots save` does
  not cover (new packages, a new app's config folder, secrets).
  Skipped on purpose: caches and app state (fish_variables, zoxide,
  gvfs, Trash, recently-used, Fragments, gthumb, qalculate, Helium,
  Proton Pass, Vesktop's own files, dconf), Kate's katerc and session
  files, `user-dirs.*` (made by xdg-user-dirs), Claude's own files, the
  Arch base system (base, linux, firmware, efibootmgr, intel-ucode,
  mkinitcpio, sudo, wpa_supplicant, zram-generator: set up by the Arch
  install), paru-bin (install.sh builds it). Secrets stay on USB via
  `secrets-backup`: mpdscribble's login, Syncthing's keys, and `gh`'s
  login (`~/.config/gh`, not in secrets-backup: just run `gh auth login`
  again).
  Checked: tests (install 100: Kate settings, power profiles, pipx,
  RPC fetch at v1.11.0, a failed build is reported and its service not
  enabled; theme 1180, scripts 222, dots 35); `install.sh --dry-run` on
  the PC lists the new steps and says juice-lyrics and the RPC are
  already there; the live files are links into the repo now and
  `mpd-discord-rpc.service` restarted with the `%h` drop-in and came up
  (cloudflared tunnel registered). Not checked: a real fresh install.
  David's answers: the weather town in `modules.jsonc` stays as it is.
  budslink (his Sony WF-C510 earbuds app: EQ, controls, transparency) is
  `budslink-git` in the AUR (the name on the old PC; `budslink` alone does
  not exist); aur.txt fixed, so the dry run now finds every name. It is
  not installed on this PC yet: the next `install.sh` (or `paru -S
  budslink-git`) installs it.
  Verified live by David: not yet.
- **2026-12-03:** Lighter on a small CPU (David: RAM use is "a good amount",
  and on his dual-core anything that polls "just kills it"; the i5-4200U
  is 2 cores, 4 threads). Measured first, on the running PC:
  - **CPU over 60 s, per background program** (music playing on
    Bluetooth earbuds): WirePlumber 7% of one core (its audio thread; it
    encodes the sound for the earbuds, so this is the price of Bluetooth
    audio while music plays, not a fault), mpd 1.9% (decoding the music),
    everything else 0.1% or less: Syncthing, cloudflared, SwayNC,
    mpd-mpris, Waybar, the Discord RPC, Mango itself. Nothing in the
    desktop is busy while idle; the browser and Claude's own app are what
    use the CPU.
  - **Polls**: the only things that wake up on a timer are in Waybar.
    Placed in the bars: recording dot (started a shell and pgrep every
    10 s), temperature (every 10 s, but Waybar reads one file itself,
    no new process), clock (60 s, in Waybar), weather (curl every 15 min,
    kept as David wants it). cpu, memory and battery are defined in
    `modules.jsonc` but in no bar, so they cost nothing. No user timers,
    no sleep loops (caffeine, wallpaper, bar-layout only sleep briefly
    when used). Running services are all ones David uses.
  - **Memory (PSS, the real share)**: Claude desktop about 1 GB and
    Vesktop about 640 MB (apps David chose, left alone), SwayNC 131 MB,
    kitty 86, Syncthing 75, mpd 50, cloudflared 42, Mango 34, Waybar 26.
  Found and fixed:
  - **music.sh left a playerctl behind every time Waybar restarted**
    (78 of them after a day). playerctl only notices its reader is gone
    at the next song change, so a script stopped by Waybar left it
    running. music.sh now keeps playerctl's process id and stops it on
    exit. Honest size: `ps` showed about 640 MB for the 78, but that
    counts shared libraries again for each; the real total was small
    (`free` moved by a few MB when they were killed). Still a leak that
    grows with every restart and layout switch.
  - **Recording dot checks once a minute instead of every 10 s.** The
    signal from rofi-record.sh already shows and hides it at once; the
    timer only catches a recording that stopped by itself.
  - **SwayNC starts with `GSK_RENDERER=cairo`** (launch.conf), so GTK4
    draws the panel with the CPU instead of loading the graphics driver
    into it. Measured with a throwaway SwayNC on its own D-Bus, panel
    opened once: 82 MB with the driver, 50 MB with cairo. The live one is
    131 MB after a day (the rest is notifications and album art it holds).
  Left alone (David's features, or too small to matter): temperature at
  10 s, clock, weather, Syncthing, the Discord art tunnel, mpd-mpris.
  Checked: tests (scripts 224, new: stopping music.sh stops its
  playerctl, and the old music.sh fails that check; theme 1180, install
  100, dots 35); live, 3 Waybar restarts leave exactly 1 playerctl. Not
  checked live: SwayNC with cairo (takes effect at the next log-in; the
  running SwayNC was not restarted because it held a notification), so
  how the panel looks and opens with it is for David to see.
  Verified live by David: not yet.
- **2026-12-03 (same PR):** SwayNC panel lined up with the windows (David:
  it "shows up too low"; his screenshot had windows starting at y≈47 and
  the panel at y≈78). SwayNC is placed below the bar already (the bar
  reserves its space), so its margin was counted twice: 44 below a 34 px
  bar. Margins are now Mango's outer gap, 12 top and 12 right
  (`gap_outer_*` in settings.conf), so the panel's corner sits where a
  tiled window's corner does, on every bar layout without per-layout
  numbers. Checked live: reloaded with `swaync-client -R`, panel opened,
  screenshot shows its top at y≈46 and right edge at x≈1908, the same as
  the window edges. If the gaps in settings.conf change, change these two.
- **2026-12-03 (same PR):** ly as the login screen (David: "do i have a
  login manager? if not i normally just use ly"). There was none (a
  settled choice from before the reinstall, changed now by David).
  Added: `ly` in pacman.txt; install.sh switches off getty on tty2 and
  enables `ly@tty2.service` (not started mid-install); the tty1 auto-start
  stays as the spare. Checked: install tests 103 (ly enabled, getty@tty2
  off, ly not started with --now), the dry run on the PC lists both
  commands. Not checked live: ly is not installed on the PC yet (no
  passwordless sudo); David runs the three commands, then reboots. Not
  known until then: that ly comes up on screen at boot, and that the
  Mango session from ly behaves the same (portal, screen sharing).
  Verified live by David: not yet.
- **2026-12-03:** Recorder and fastfetch (David: recordings are "a bit too
  low in quality", he will "never use region record", and fastfetch should
  fit a smaller window, with custom logo ideas).
  - **Recorder:** the region choice and slurp are gone from
    `rofi-record.sh`; Super+P asks only for the sound, then records the
    screen under the mouse. Quality: it now tries the Intel chip first
    (`h264_vaapi` on the Intel render node, quality 20) when Haswell's video
    driver `libva-intel-driver` (i965) is installed (added to pacman.txt),
    and falls back to x264 if the driver is missing or wf-recorder stops in
    its first second. The Radeon 8670M can't encode (VA-API device creation
    fails on it, tried with ffmpeg). x264 is now `ultrafast` at crf 16
    (was 22): same speed setting, so the same CPU, with far more bits.
    Measured live, 10 s of a fairly still screen: crf 22 took 0.63 of a
    core and 1.5 MB; crf 16 took 0.82 of a core (more frames that time:
    217 vs 144, so about the same per frame) and 2.6 MB. Most of that CPU
    is capturing and converting the picture, not x264, so only the Intel
    chip really lightens it. Synthetic 1080p30 motion: ultrafast ~0.75
    core, superfast ~1.4, veryfast ~1.8; superfast and slower are too much
    for this CPU while recording. Not checked live: the Intel path (the
    driver isn't installed yet; David installs it), and how the new
    recordings look to David.
  - **fastfetch:** small Arch logo (`arch_small`), padding 2/3, user and
    host on one line, no empty line, shorter cpu/disk/memory/network values:
    59 columns by 16 lines (was 109 by 18). Labels keep the theme's
    blue/magenta/cyan. Custom logos were tried
    and dropped: small ones, tall ones, a Reze flower, eyes, vinyl/moon/
    cassette in braille dots, and a picture-to-braille converter. None
    worked for David ("none of these are rly good"), so all of it was
    removed and fastfetch keeps the small Arch logo.
  Checked: scripts tests 227 (one sound menu only, no slurp, crf 16, Intel
  tried first and x264 after it fails, no Intel try without the driver),
  dots 35, install 103, theme 1180; fastfetch run on the PC.
  Verified live by David: not yet.
- **2026-12-03 (same PR):** Graphics (David: the laptop's Radeon "has
  always been weird", MangoHud never showed its stats; he wants the newer
  driver). The laptop is a Lenovo ThinkPad S440 (20AY0050AT): Intel HD
  4400 drives the screen; the Radeon HD 8670M is a "Hainan" chip with no
  screen outputs and no video encoder, so it only draws for a program and
  hands the picture to the Intel chip (PRIME offload). Found: it already
  runs on **amdgpu**, the newer driver: the kernel log says "SI support
  provided by amdgpu", so no boot options (`radeon.si_support=0
  amdgpu.si_support=1`) are needed on kernel 7.3, and none were added.
  Programs only use it when asked (`DRI_PRIME=1`), and it powers itself
  off when idle (runtime status "suspended"; reading its load then says
  "busy"), which is why tools showed nothing. Added: `~/.local/bin/gpu`
  (runs a program with `DRI_PRIME=1`), and in pacman.txt vulkan-intel,
  vulkan-radeon, mesa-utils (glxinfo) and mangohud (all missing on the
  PC). Checked: scripts tests 230 (gpu sets DRI_PRIME=1, needs a
  program), install 103. Not checked: anything running on the Radeon,
  Vulkan on it, or MangoHud's numbers for it: the packages aren't
  installed yet (David runs the pacman line), then `gpu glxinfo -B` should
  name the AMD chip.
  Verified live by David: not yet.
- **2026-12-03 (same PR):** `dots save` and deleted files (David: it
  "makes symlinks for new files but doesnt remove old ones"). Found: his
  5 deleted wallpapers left links in `~/Pictures/Wallpapers` pointing at
  nothing, plus 2 older ones (red-abstract, tori-gate-blue-landscape);
  stow only re-links packages that changed and doesn't always clear such
  links. Now `dots status` and `dots save` also look for (a) **dead links**:
  links in the folders the repo looks after (now and at the last save)
  that point into the repo at a file that is gone; save removes them and
  lists each; links pointing anywhere else are never touched; and (b)
  **files deleted in ~**: saved repo files whose link you deleted, only
  for packages that are linked here; save asks separately (default no)
  whether to delete them from the repo too, and "no" links them back,
  because a missing link can also mean the repo was updated and not
  linked yet. A file just put into the repo (not saved yet) never counts.
  A save that ends up with nothing to commit now says "Nothing else to
  save." instead of an error. Checked: dots tests 48 (deleted in ~ goes
  from the repo and is committed, dead link removed and reported, a link
  to elsewhere kept, an unlinked package not taken for deletions, "no"
  links back, no error), `dots status` on the PC lists the 7 dead links.
  Not run live: `dots save` itself (it would commit David's own changes;
  he runs it after the merge).
  Verified live by David: not yet.
- **2026-12-03:** `r` removes leftovers (David: is `r` "the smart version
  that removes leftovers"?). It was `paru -Rs` (the package and the
  dependencies nothing else needs). Now `paru -Rns`: also deletes the
  package's saved system settings (pacman keeps `.pacsave` copies of
  changed files in /etc otherwise). After a successful removal the names
  also leave `packages/pacman.txt` / `aur.txt` (exact names only), so a
  reinstall doesn't bring them back; `dots save` uploads that. Not
  removed, by any package manager: your own settings in `~/.config/APP`
  and caches in `~/.cache`; those stay until deleted by hand. Checked:
  scripts tests (fake paru: -Rns, exact names removed from both lists,
  foobar kept when removing foo, a failed removal edits nothing), and the
  same by hand with fish. Not run live with real paru.
  Verified live by David: not yet.
- **2026-12-03:** Glass bars' edge in full accent (David: on the notch bar
  "the border is still very near dark gray"). The glass skin (notch,
  floating, islands) drew the edge as the accent at 55% over a half
  see-through pill, which on a blue wallpaper with a pale blue accent
  came out grey. Now `bar_line` and `pill_line` are `@primary` itself and
  the "|" lines 80% (was 50%). Checked live with screenshots: on his
  wallpaper (anime-girl-snow-coat, accent #a0cafd) the edge went from
  grey-blue to clear light blue; on csm-flower it is clearly teal. His
  wallpaper was put back after. Tests: scripts 235.
  Verified live by David: not yet.
- **2026-12-03:** Theming pass on the static themes (David: after seeing
  Material You, "some of my static themes had imperfections"; also
  "dont forget vesktop"). Compared each palette with how Material You
  builds its roles, and checked contrast of the main pairs. Fixed:
  - **Catppuccin and Gruvbox `primary_container`** was a plain grey
    surface (#313244, #3C3836); Material You's is the accent tinted into
    the background. Now a quarter accent over the background (#444662,
    #5C4D2A), so selections in Kate, rmpc's current song and btop's
    selected row read as the accent, not grey.
  - **Gruvbox `secondary`** was the grey #A89984, so btop's graphs,
    Kate's types, kitty's links, rofi's "active" rows and Mango's
    scratchpad border were grey. Now Gruvbox orange #FE8019, a warm
    neighbour of the yellow accent, the way Material You's secondary
    relates to its primary.
  - **Monochrome `outline_variant`** #333333 was 1.5:1 on the background
    (faint lines barely showed; Material You's is about 2:1): now #404040.
  - **Vesktop:** danger buttons (leave, delete) turned grey or took the
    accent on hover; they now stay the theme's error colour.
  - The palette headers no longer say "not wired up or checked live".
  Checked: theme tests 1036 (the count is lower than before only because
  David removed wallpapers it loops over); every theme switched live for
  a screenshot of the bar and the launcher (then Material You and his
  wallpaper put back): bars and rofi follow each accent. Not checked by
  eye: Vesktop (it was not on screen), Kate, btop, rmpc, wlogout and the
  lock screen under the static themes.
  Verified live by David: not yet.
- **2026-12-05:** `cache-clean` (fish shortcut `cc`) frees space taken by
  package caches (David: "help clear up space taken by caches such as
  pacman, yay and paru cache... idk how much u can delete"). One script,
  `home/bin/.local/bin/cache-clean`; `cc` is a fish function in
  `mango-shortcuts.fish`. It shows free disk space and what each part would
  free, asks once, then cleans; `--dry-run` (`cc -n`) only shows.
  - **pacman cache:** `paccache` keeps the newest 2 versions of each
    installed package (so one update can be rolled back) and removes all
    versions of uninstalled ones. Needs sudo; asked before.
  - **paru / yay:** each AUR package is a small git folder of its build
    recipe plus downloaded sources and built files. Only the leftovers go
    (`git clean -fdx`); the recipe folders stay, so paru can still show
    what changed in a recipe before an update. `~/.cache/yay` is handled
    only if it exists.
  - **`~/.cache/thumbnails`** emptied (picture previews, rebuilt on demand).
  - The rest of `~/.cache` is only listed (biggest 5): apps keep logins
    there, so it is not emptied blindly.
  - No timer or background job (weak dual-core); it runs only when typed.
  - `cc` hides the C compiler's name in David's own fish terminal only;
    makepkg and paru builds call the real compiler, so AUR builds are not
    affected. `pacman-contrib` was already in `packages/pacman.txt`.
  - The older fish function `p` (from the old PC, paccache keeping 3)
    did only the pacman part; removed in a follow-up PR on David's yes
    ("yes please", 2026-12-05). `dots pull` removes its link.
  Tests: scripts 317 pass (25 new: dry run and "no" delete nothing and use
  no sudo; "yes" runs `sudo paccache -r -k2` and `-r -u -k0`, removes
  sources and built packages in paru and yay folders but keeps PKGBUILDs,
  empties previews, keeps other caches; unknown option refused). The one
  failure is the known shellcheck-version one on old test lines.
  Not tested: anything on the PC; paccache's real output wording.
  Verified live by David: not yet. Try `cc -n` first, then `cc`.
- **2026-12-05:** `dots pull` printed "error: cannot run less" (seen by
  David on his PC under "New on GitHub"). In a real terminal git sends long
  output through a pager, `less`, which isn't installed. `dots` now runs
  every git command with `--no-pager`, so output goes straight to the
  terminal; `less` added to `packages/pacman.txt` anyway (git and man use
  it). Tests: dots 80 pass, 2 new: `dots pull` run in a pretend terminal
  (`script`) with a missing pager starts no pager and still lists the
  commit (it failed before the fix). Verified live by David: not yet.

- **2026-12-06:** paru's build-file review turned off (David: "turn it off
  permanently", after `paru -Syu` kept showing PKGBUILD diffs in `less`).
  New stow package `home/paru/` links `~/.config/paru/paru.conf` with
  `SkipReview` under `[options]`, plus paru's four defaults from
  `/etc/paru.conf` (PgpFetch, Devel, Provides, DevelSuffixes) so nothing
  else changes on paru versions that read only one file. Trade-off: AUR
  recipes, written by other users, are no longer shown before building;
  delete the `SkipReview` line to get the review back. On a brand-new
  install the AUR step (3) runs before stow (4), so that first build still
  shows the review; `install.sh` now says so. Tests: install 105 (two new:
  paru.conf is linked and has `SkipReview`), dots 71, scripts 280, theme
  785. Not checked: a real `paru -Syu` on the PC, and whether a
  `~/.config/paru/paru.conf` already existed there (if one did, `dots pull`
  will report it in the way instead of linking).
  Verified live by David: not yet.

- **2026-12-06:** Lock screen readable over bright windows, SwayNC panel
  glassy (David: white text vanished over a blurred white page; panel "just
  opaque"). hyprlock: background `brightness = 0.55`, a `shape` glass card
  behind weather/clock/date (`$glass`, `$glass_edge` from the hypr colours
  template, so all four themes), glass password box, `shadow_*` on labels,
  text and field at `zindex = 1` above the card. SwayNC: `alpha()` on the
  panel and its cards; pop-ups unchanged. Option names checked against
  hyprlock's source (ConfigManager.cpp). Tests: scripts 317, theme 821,
  dots and install pass (stow missing here, so partly skipped).
  Not checked: the look on the PC (card size/position around the clock,
  how dark 0.55 feels, whether 60% is too see-through over busy windows).
  Tune: `brightness` and the `8C` in `$glass` (hypr colours template);
  the `0.6`/`0.75` numbers in swaync style.css.
  Verified live by David: yes, look approved; asked for the follow-up below.

- **2026-12-06 (follow-up):** David's live feedback: SwayNC "a lil too
  transparent", borders and buttons not defined enough; lock screen media
  line had no box; weather icon was an emoji; wanted player controls.
  SwayNC: panel 60%→72% with an accent edge, cards 75-80%→88-90% with
  accent edges. hyprlock: glass card for the media line, three clickable
  buttons (`onclick`, present in hyprlock's config source), play/pause icon
  follows the player (`media.sh button`). Mango: music keys and volume keys
  are `bindl` (work while locked, per mangowm's bind docs). weather.sh maps
  wttr.in's condition text to Nerd Font weather icons (moon at night when
  clear). Tests: scripts and theme suites pass; duplicate-keybind check now
  covers `bindl`. Scripts tried with a fake playerctl and curl.
  Not checked: clicking on the lock screen, `bindl` live, icon glyphs in
  FiraMono, the new panel strength.
  Verified live by David: buttons worked but lock screen lagged (below).

- **2026-12-06 (lag fix):** David: lock screen "laggy and slow all of a
  sudden", buttons delayed; wanted it "light and instant like my waybar".
  Causes found in hyprlock's source: every `shadow_passes` label keeps its
  own full-screen framebuffer and re-blurs it whenever its text changes
  (7 of them, two re-blurring every 1-2 s), and the media labels ran
  playerctl three times every 1-2 s, so a click showed only at the next
  poll. Fix: shadows removed; new `lock.sh` (watcher + SIGUSR2 nudge, see
  Look); media.sh deleted; Super+L, wlogout and hypridle all use lock.sh
  (hypridle's timeout now calls `loginctl lock-session`). The watcher waits
  1 s after starting hyprlock before nudging, because SIGUSR2 would close
  hyprlock before it sets up its handler. Tests: scripts 327 (lock.sh
  with fake hyprlock/playerctl: current song shown at start, nudges on
  play and pause, playerctl stopped after unlock, no-op when already
  locked; no shadows; no polling media label; nothing calls hyprlock
  directly), theme 821.
  Not checked: the real feel on the PC, wlogout's lock button, hypridle.
  Verified live by David: not yet.

- **2026-12-06 (notch weather):** David: "the notch layout should also
  have the weather module". `custom/weather` added to the notch pill,
  right after the clock (`layouts/notch/config.jsonc`); same module
  definition and look as the other bars (`modules.jsonc`, `common.css`),
  so no new script or polling: only one bar runs at a time, and the
  module still asks wttr.in once every 15 minutes. Tests: scripts suite
  passes (the module is placed and defined; workspaces still first).
  Not checked: how the wider pill looks on the PC, and the "|" line
  before the weather.
  Verified live by David: not yet.

- **2026-12-06 (carousel picker + light glass):** David wanted the
  wallpaper picker as a carousel "like all the fancy ones", and a little
  glass on rofi, Luciole and Vesktop to match the bars and SwayNC ("no
  heavy blur ... just what we've been doing so far").
  Picker, first try: one row of 7 tall cards, neighbours shrunk. David
  (previews): side cards too visible, not enough focus on the middle, and
  the narrow cards barely showed the wallpaper. Rejected.
  Picker, final: a big 964x542 preview + dots. rofi loads a picture no
  wider than the height its box asks for (`rofi_icon_fetcher_query`,
  `icon_get_desired_height`), which is why wide cards come out small or
  blurry. The preview asks for 964px (`size`), and `expand: true` in a
  fixed-height window (684px) gives it only the space left over, so the
  picture is loaded at full width and fills its box exactly, on rofi 2.0
  (draws at size) and 2.1 (fits to the box). Dots: `columns` = number of
  pictures (max 30), centred with side padding the script works out;
  `element-icon`/`element-text` disabled, so rofi loads only the one big
  picture per move.
  Glass: rofi colours `background` FA→D9, `background-alt` solid→E0;
  Luciole `background_opacity` 1.0→0.9; Vesktop base layers + legacy
  backgrounds D9, `html`/`body`/`#app-mount` transparent.
  Tests: theme 827 passed (glass values land in the generated files,
  Vesktop menus stay solid, Luciole 0.9), scripts 334 passed (big preview,
  one dot per picture, 1280x720 preview made and re-made); shellcheck
  clean on the picker.
  The suite's own shellcheck step failed here only on 4 old warnings in
  tests/scripts-test.sh (lines not touched; cloud has shellcheck 0.9).
  Previews: the real picker script run with rofi 1.7.5 under Xvfb (the
  only rofi available in the cloud); only its dot paging differs from rofi
  2.x, so the render used page scrolling.
  Not checked: rofi 2.x on the PC (preview size and sharpness), Luciole
  and Vesktop transparency (not renderable here; Vesktop's layering may
  stack two 85% layers and look almost solid, tune the D9s), Material You
  (no matugen here; same templates).
  Verified live by David: not yet.

- **2026-12-06 (Vesktop glass dropped):** David switched on Vencord's
  window transparency and restarted Vesktop: no visible glass, slower to
  load, theme maybe slightly worse. Vesktop's theme is back to the solid
  version from before PR 39, and he switches the transparency setting off
  again. Tests: theme suite passes (Vesktop base layer solid).
  Verified live by David: not yet.

- **2026-12-07 (Proton VPN in SwayNC):** David wanted a VPN switch in the
  quick settings; he uses Proton VPN (free plan) to avoid UK online
  verification and doesn't care about servers, only switching when one
  misbehaves. New `vpn` script (`home/bin/.local/bin/vpn`), SwayNC "VPN"
  toggle and "VPN server" button, `secrets-backup` packs
  `~/.local/share/vpn/*.conf`, `install.sh --secrets` accepts and restores
  them (folder 700, files 600); the first `vpn on` after a reinstall
  re-imports them into NetworkManager. No package added (NetworkManager
  has WireGuard built in).
  Tests: scripts 364 passed with a fake NetworkManager (add cleans names
  to 15 characters, skips non-WireGuard and duplicate files, undoes the
  import's auto-connect, Netherlands first, last-used remembered, one
  tunnel at a time, failed connect not remembered, re-import after
  reinstall, no `PrivateKey` anywhere in the repo); its shellcheck step
  failed only on the same 4 old notes in untouched lines (shellcheck
  0.11 here). install 108 passed as a normal user (VPN file backed up and
  restored private). dots 80, theme 826 passed.
  Not checked: everything live, above all the real `nmcli` import of
  Proton's files and whether the free plan's servers keep working from a
  downloaded file. If the Proton app is also installed, use one or the
  other, not both at once.
  Verified live by David: not yet.

- **2026-12-07 (Earbuds ambient sound in SwayNC):** David wanted
  transparency on his WF-C510 without opening budslink each time. Read
  budslink's source (github.com/maniacx/BudsLink, `src/lib/dbusService.js`):
  no CLI, but a D-Bus service `io.github.maniacx.BudsLink` with
  `DeviceManager.HoldService/ListDevices` and `Device.UiAction(name, value)`
  plus a `State` property (JSON); for Sony, `toggle1State` 1 = Off,
  2 = Ambient. New `buds` script and an "Ambient" toggle (last button).
  No package added. Tests: scripts 381 passed (405 after merging the mic button) with a fake `busctl` (not
  installed, buds not connected, panel check never starts budslink, on/off
  press the right button, plain flip reads the buds first, last mode shown
  when budslink is closed); shellcheck step failed only on the same 4 old
  notes in untouched lines. theme 825 passed; dots and install skipped
  (no stow here).
  Not checked: everything live (see SwayNC live checks).
  Verified live by David: the tile switches Ambient on (2026-12-07), but
  quieter than he likes; fixed below.

- **2026-12-07 (Earbuds ambient level and Focus on Voice):** `buds on`
  now sets level 70 and Focus on Voice on after pressing Ambient (read in
  budslink's `sonyDevice.js`: the slider and check box go through the same
  `UiAction`; the slider only sends when its value changes, so it is sent
  after the mode). New `buds level`, `buds voice`. Tests: scripts 417
  passed (fake busctl: defaults, order, level applied while on, choices
  remembered, bad input refused); shellcheck step only the same 4 old notes.
  Not checked live: that 70 on budslink's slider sounds like 70 in the app,
  and that Focus on Voice really switches on.
  Verified live by David: not yet.

- **2026-12-07 (Luciole a little more solid):** David: Luciole "just a lil
  too much transparency", wanted better visibility. `background_opacity`
  0.9 → 0.95; rofi unchanged. Tests: theme suite passes.
  Verified live by David: not yet.

- **2026-12-07 (Mic off button in SwayNC):** David wanted one button that
  denies mic access to the whole PC, whatever the mic (laptop, WF-C510
  earbuds, wired IEMs). Added `~/.local/bin/mic-mute` and a ninth SwayNC
  toggle "Mic off" (lit = mics muted), plus `mic-mute restore` in
  launch.conf. Why this way: muting each PipeWire input is what every app
  goes through, needs nothing new installed (`pactl` comes with
  `libpulse`), and the new-mic guard listens for PipeWire events instead of
  checking on a timer (weak CPU). It only runs while the button is on.
  `LC_ALL=C` because pactl translates its output otherwise.
  Tests: scripts 388 pass; the one failure is the same shellcheck-version
  info notes on older lines as on main (main: 364 pass, 1 fail). New
  checks use a fake `pactl`: on mutes inputs but not monitors, the guard
  mutes earbuds that turn up and a mic switched back on, off stops the
  guard and unmutes all, restore at login, nine buttons. Not tested: real
  PipeWire, the earbuds' call-mode mic, the jack, the guard's CPU use, the
  button on screen. See "SwayNC panel: still to check live".
  Verified live by David: not yet.

- **2026-12-07 (one VPN tile):** David asked for one VPN tile instead of
  two. The "VPN server" tile is gone; the "VPN" tile now opens `vpn pick`
  (last server on top, then the others, then Disconnect) and stays lit
  from `vpn swaync`. Grid: nine buttons in three full rows.
  Tests: scripts 409 passed (menu order, one VPN tile, nine buttons); its
  shellcheck step failed only on the same 4 old notes in untouched lines.
  Not checked live: everything, as above.
  Verified live by David: not yet.

- **2026-12-07 (qimgv replaces gThumb):** David: gThumb looks nice but
  "takes ages to open", which an image viewer shouldn't; he still needs
  rename, compress, resize and crop, in one app. Weighed swayimg (instant
  but view-only; a swayimg + "E opens gThumb" version was built, then
  dropped), Loupe (GTK 4, slower start), imv (bare), nomacs (bigger, slower
  start) and qimgv; David picked qimgv. It is a small Qt 6 viewer with crop
  (X), resize (R), rename (F2), save (Ctrl+S, JPEG quality 85 so saving
  also compresses; change it under Settings, P) and a folder grid.
  AUR `qimgv` (the tagged 1.0.3-alpha release: fewest dependencies, no mpv
  or OpenCV), not `qimgv-git`. Theme: `useSystemColorScheme=true` in
  `home/qimgv/.config/qimgv/qimgv.conf` makes it take the Qt palette that
  qt6ct gets from the theme, so no new template. qimgv rewrites that file
  (through the stow link, like qt6ct.conf) when settings change; its
  `savedState.conf` (window size, last folder) is skipped by `dots`.
  `mimeapps.list` sends png, jpeg, webp, gif, bmp, tiff, avif and svg to
  `qimgv.desktop`. gthumb is out of pacman.txt; it stays installed on the
  PC until removed by hand (`sudo pacman -Rns gthumb`).
  Tests: theme 850 passed (new: qimgv uses the system colours, every image
  type opens in qimgv); dots 81 passed (new: savedState.conf not adopted);
  scripts and install have the same failures as on main in this container
  (shellcheck-version notes; install-test's AUR fakes).
  Not checked live: the AUR build, startup speed on the PC, whether the
  qt6ct colours reach qimgv in all 4 themes, the edit tools, the
  defaults in Luciole.
  Verified live by David: not yet.

- **2026-12-07 (strip picker):** David, live: the big-picture-with-dots
  carousel flickered between walls, and seeing one at a time was slow and
  left him "in the dark" about his walls. A plain grid was "what I had
  before ... a bit boring". Previews of two options: a big preview over a
  filmstrip of 6, and one row of 5 wide cards; he chose the row ("may not
  look as fancy but it'll be better to use"). No big preview means every
  picture loads once when the menu opens: no flicker. Previews are sharp
  because each box asks for 266px (rofi loads a picture no wider than
  that) and a negative gap (`spacing: -111px`, accepted by rofi's theme
  parser) pulls the name up into the empty part of the box. Old caches
  (`wallpaper-cards`, `wallpaper-previews`) are no longer used.
  Tests: scripts 416 passed (row of 5, no big preview, 640x360 preview
  made and re-made; the shellcheck step fails only on the same 4 old
  warnings); previews rendered by running the script with rofi 1.7.5 under
  Xvfb, fed the 5 pictures around the current one (rofi 2.x centres, 1.7.5
  does not).
  Not checked: the negative gap on rofi 2.x, the look on the PC.
  Verified live by David: not yet.

- **2026-12-07 (README):** David wanted a proper front page that does not
  read as AI-written. `README.md` rewritten; seven of his screenshots added
  in `screenshots/` as JPEGs (2.4 MB in all), each checked for private info.
  The key table was written from `keybinds.conf`. Docs only, no tests run.
  Noted, not changed: comments in `keybinds.conf` and `launch.conf` (and
  section 2 here) still say Super+Shift+B for the bar menu and Super+Shift+V
  for the clipboard; the real keys are Super+Shift+T and Super+V.

- **2026-12-08 (rofi easier to see):** David: rofi "a bit too transparent
  on lighter backgrounds i cant rly see it". Rofi colours: `background`
  D9 → F0 (85% → 94%), `background-alt` E0 → F5 (88% → 96%); accent
  border, text and selected row unchanged, so the look stays the same,
  just less of the wallpaper shows through. Applies to every rofi menu
  (launcher, wallpaper picker, Wi-Fi, ...) in all four themes (one
  template). Luciole (95%) left alone. Tests: theme suite passes (new
  values land in the generated file). Before/after rendered with rofi
  1.7.5 under Xvfb over the lightest wallpaper of monochrome, catppuccin
  and gruvbox.
  Not checked: Material You (no matugen here), the PC itself.

- **2026-12-08 (bars easier to see):** David: the bars and other parts are
  "not visible or defined enough", but he did not want the look ruined.
  Over a bright wallpaper the see-through backgrounds turned washed-out
  grey, empty workspace numbers were drawn at 60%, and text had nothing
  lifting it off the background. Mockups (Now / A / B, every theme and bar,
  light and dark wallpapers) in the project's `visibility-preview/`; David
  was offered A (a touch firmer, recommended) or B (firmer). Applied A:
  default skin bar 60% -> 72% and pills 70% -> 80%; glass skin bar 45% ->
  60% and pills 50% -> 65%; empty workspaces 60% -> 80% in both; a soft
  `text-shadow` (the theme's `shadow` colour at 60%, 1px down, 2px soft)
  on all bar text in `common.css` (Waybar draws it only when text changes,
  so no idle cost). Waybar's colour template now also writes `shadow`.
  Colours, shapes, borders and "|" lines unchanged. On dark wallpapers it
  looks almost the same as before.
  Tests: theme 846, scripts 417 pass; dots and install skip in the cloud
  (no stow). Not tested: Waybar itself is not in the cloud, so the CSS was
  not loaded by a real Waybar; the mockups are HTML with a stand-in font.
  Verified live by David: not yet.

- **2026-12-10 (walls-add):** David agreed to stop naming walls (the picker
  shows pictures, not names) and to a small command that adds keepers from
  the test folder. New `home/bin/.local/bin/walls-add`: takes every picture
  (jpg, jpeg, png, webp, avif, jxl, gif, bmp, tif, tiff) directly in
  `~/Pictures/new-walls`, finds the highest `N.ext` in
  `~/Pictures/Wallpapers/material-you` (any extension counts), and gives
  each the next number as `N.jpg`. Non-JPGs go through `magick FILE[0]
  -auto-orient -quality 92` (first frame only, so a GIF makes one
  picture), written under a hidden temporary name and renamed when
  complete; JPGs are moved unchanged, since re-encoding a JPG only loses
  quality. The original is deleted only once its JPG exists; a failed
  conversion leaves the original in the test folder and makes the command
  exit with an error. It never overwrites an existing number. Shows the
  plan, asks once, then runs `dots save "Material You: N new walls"`;
  `-n`/`--dry-run` only shows the plan. No timer, nothing in the
  background. `imagemagick` added to `packages/pacman.txt`.
  Tests: scripts suite gains 28 walls-add checks with fake `magick` and
  `dots` (numbering after 23 with gaps and a named wall present, dry run and
  "no" change nothing, spaces in names, JPG not re-encoded, failure keeps
  the original and leaves no half-written file, second run continues the
  numbering), plus 2 checks that run the real ImageMagick when the PC has
  it (in the cloud they ran through ImageMagick 6's `convert` as a stand-in
  and wrote a real JPEG). Scripts 446 pass; one existing failure,
  "shellcheck found problems", comes from 4 notes in older test lines that
  the newer shellcheck (0.11) installed here reports; `walls-add` itself is
  clean. Theme 847 pass; dots and install skip in the cloud (no stow).
  Not tested: the real `magick` 7 on the PC, and the real `dots save`
  adopting the new files (its adoption of new walls in theme folders is
  tested in the dots suite). Verified live by David: not yet.

- **2026-12-10 (all walls renumbered):** David: "make me a one time command
  that renumbers and changes the type of all my walls in every folder".
  Done once in the repo rather than as a command: in each theme folder,
  walls already numbered keep their order first, named walls follow
  alphabetically, and all become `1.jpg`, `2.jpg` ... JPGs were renamed
  with `git mv` (unchanged); PNGs went through ImageMagick (`-auto-orient
  -quality 92`, first frame) and were deleted only once the JPG existed.
  82 walls: catppuccin 12, gruvbox 11, material-you 37, monochrome 15. The
  folders shrank from about 252 MB to 128 MB (the old files stay in git
  history). Every file checked to start with the JPEG signature; sizes
  kept (e.g. 4096x2160). To go with it: the picker (`rofi-wallpaper.sh`)
  and `theme`'s "first picture" now sort numbers as numbers (`sort -V`),
  and `wallpaper` at login falls back to the first picture of the saved
  wallpaper's folder when the saved file is gone, so `dots pull` can't
  leave the desktop without a wallpaper.
  Tests: scripts 450 pass (4 new checks for the fallback); the one
  "shellcheck found problems" failure is the same 4 older test-line notes
  as in the walls-add entry; theme 847 pass. Not checked live: `dots pull`
  on the PC swapping the links, previews being remade (they should be,
  since every changed file gets a new date on pull), and the order in
  Super+W. Verified live by David: not yet.
- **2026-12-10 (rf):** David wanted a search screen over every package he
  installed himself, removing the picked ones "using the same logic as r".
  New fish function `rf` ("remove, find") next to `r` in
  `home/fish/.config/fish/conf.d/mango-shortcuts.fish`: `pacman -Qqe`
  (official and AUR, without the dependencies they pulled in) goes into
  fzf with `--multi` (Tab picks several) and a `pacman -Qi` preview; the
  picked names go straight to `r`, so the removal (`paru -Rns`) and the
  package-list cleanup are not repeated anywhere. `rf WORD` starts with
  WORD typed in. Esc or no pick removes nothing, and paru still lists the
  packages and asks [Y/n]. No new dependency (fzf is already in
  pacman.txt for `dots undo`). Taking removed apps out of pacman.txt /
  aur.txt needed no new work: `r` already does it.
  Tests: scripts 463 pass (8 new `rf` checks with fake pacman/fzf/paru;
  fish 3.7 in the cloud test box). Not checked live: the fzf screen
  itself, the preview pane's look, and a real removal. Verified live by
  David: not yet. Try `rf`, press Esc to leave without removing.
- **2026-12-10 (sf, list stays open):** David liked `rf`'s look and speed
  and asked for the same for installing (official repos and AUR), with the
  password asked inside the program and the program not closing after.
  - `sf` ("search, find"): `paru -Sl` (repo, name, version, [installed])
    into fzf, preview `paru -Si`, picked names (2nd column) go to `s`.
  - `s` now adds each newly installed name to a package list, the mirror
    of `r`: `pacman -Qqm` says AUR → aur.txt, else pacman.txt. Skips flags,
    names already in either list, and names that aren't an installed
    package (groups). Only after paru succeeds.
  - `rf` and `sf` loop: after r/s runs, "Press Enter to go back to the
    list" and the list reopens, refreshed. Esc leaves.
  - What fzf can't do: show a password box itself. paru's sudo prompt
    appears in the same terminal window between list views; sudo then
    remembers the password for about 5 minutes. An fzf `execute()` binding
    would look the same (fzf also steps aside while the command runs), so
    the plain loop was kept.
  Tests: scripts 478 pass (new checks for s's list step, sf, and both
  lists reopening; a read-only `_` variable bug was caught by them).
  Not checked live: the real `paru -Sl` output and speed on the dual-core
  (about 100k names), the AUR preview (a network call), the sudo prompt
  between views. Verified live by David: not yet.

- **2026-12-10 (Radeon stays on):** David asked why the Radeon did
  nothing (Balatro via umu drew on Intel despite `DRI_PRIME=1`). Found on
  the PC: `gpu glxinfo -B` named the Intel HD 4400, the same as plain
  `glxinfo -B`. Mesa did pick the Radeon (`LIBGL_DEBUG=verbose` says
  renderD129 selected) but the card failed to wake from its idle power-off
  (kernel: "ring gfx test failed (-110)", "amdgpu_device_ip_resume failed",
  17 times since 15:19; the first wake-ups after boot at 15:07 and 15:10
  worked), so Mesa quietly fell back to Intel. David chose "keep it always
  on". Change: `system/modprobe.d/amdgpu.conf` (`options amdgpu runpm=0`,
  with the why in the file), and install.sh step 6 copies it to
  `/etc/modprobe.d/` and runs `mkinitcpio -P` (amdgpu loads from the boot
  image through the kms hook), both only when the file is new or changed.
  `system/` is the first folder for files that go outside the home folder;
  they are copied, not stowed. Cost: the Radeon draws power even when
  idle. Undo: delete the /etc file, `sudo mkinitcpio -P`, reboot.
  Tests: install 110 pass (copy and rebuild logged with fake `install` and
  `mkinitcpio`; skipped when /etc already matches; dry run still changes
  nothing). shellcheck not installed here, not run. Not checked live: the
  copy, the rebuild, and after a reboot that `gpu glxinfo -B` names the AMD
  chip and the kernel log has no ring test failures.
  Verified live by David: not yet.

## 9. Where things live

Every folder inside `home/` is one **stow package**: a small copy of your home
folder holding only that app's files. Running `stow --no-folding -d home -t ~ kitty`
makes `~/.config/kitty/kitty.conf` a link pointing back into the repo, so
editing either one edits the same file. `--no-folding` links single files, not
whole folders, so files an app writes for itself (mpd's database, state files)
stay out of the repo.

`system/` holds the few files that belong outside the home folder. They are
not stowed: install.sh copies them with sudo. Only
`system/modprobe.d/amdgpu.conf` so far (keeps the Radeon powered on; goes to
`/etc/modprobe.d/`).

| Package | Ends up at | What it is | Came from |
| --- | --- | --- | --- |
| `home/mango/` | `~/.config/mango/` | The window manager. `config.conf` only pulls in the files in `config.d/` | `archive/old-design` |
| | `config.d/settings.conf` | Monitor (HDMI-A-2 on, eDP-1 off), gaps, borders, corner radius, animations | |
| | `config.d/colors.conf` | Window colours. **Not in the repo:** written by `theme` | generated |
| | `config.d/env.conf` | Environment variables for apps (tells Qt apps to use qt6ct; cursor theme and size) | new |
| | `config.d/layout.conf` | Five workspaces, dwindle tiling | |
| | `config.d/keybinds.conf` | Every key: windows, workspaces, apps, rofi menus, toggles | |
| | `config.d/launch.conf` | What starts at login: tells the desktop portal about Mango's screen, then the wallpaper, SwayNC, Waybar, the clipboard watcher, hypridle, night-light restore, mpd-mpris | rebuilt from the old template |
| | `cli/weather-tui.sh` | Weather window opened by clicking the Waybar weather module | |
| | `cli/night-light` | Night light on/off and temperature (runs wlsunset), used by the Waybar button, Super+Shift+N and the SwayNC panel | gammastep version ported 2026-12-02 |
| | `cli/caffeine` | Stops/starts hypridle so the screen does not lock; Waybar button, Super+Shift+C and the SwayNC panel | new |
| | `cli/screenshot` | Screenshot of a dragged area, saved to `~/Pictures/Screenshots` and copied (Super+S and the SwayNC button) | new 2026-12-02 |
| | `cli/reload` | Super+Shift+R: reloads Mango, restarts Waybar (through `bar-layout`), reloads SwayNC's config and style | new 2026-12-02 |
| | `cli/scratchpad` | Super+minus: hides the focused window, or brings a hidden one back | new 2026-12-02 |
| `home/waybar/` | `~/.config/waybar/` | The top bar | `archive/old-design` |
| | `modules.jsonc` | What every module shows and what clicking it does (shared by all layouts; no placement) | |
| | `layouts/minimal/config.jsonc` | Where the minimal layout puts each module | modelled on the old Polybar |
| | `layouts/minimal/style.css` | The minimal layout's look | modelled on the old Polybar |
| | `current-layout` | **Not in the repo:** the layout picked last, written by `bar-layout` | generated |
| `home/qimgv/` | `~/.config/qimgv/qimgv.conf` | Image viewer settings: Qt (qt6ct) colours, JPEG save quality. qimgv rewrites it when you change settings | new 2026-12-07 |
| `home/swaync/` | `~/.config/swaync/` | Notifications and the quick-settings panel: `config.json` (what is in the panel and what each button runs), `style.css` (the look; colours from `colors.css`, written by `theme`) | rebuilt 2026-12-02 |
| `home/rofi/` | `~/.config/rofi/` | Launcher look (`config.rasi`, `fonts.rasi`) and the menus: `rofi-bluetooth.sh`, `rofi-wifi.sh` (new), `rofi-clipboard.sh`, `rofi-record.sh`, `rofi-bar-layout.sh` (new), `rofi-wallpaper.sh` and `rofi-theme.sh` (new) | old `dotfiles` repo |
| `home/kitty/` | `~/.config/kitty/` | Terminal settings (`kitty.conf`) | old `dotfiles` repo |
| `home/starship/` | `~/.config/starship.toml` | Shell prompt | old `dotfiles` repo |
| `home/ox/` | `~/.oxrc`, `~/.config/ox/` | Ox editor settings and its git plug-in | old `dotfiles` repo |
| `home/paru/` | `~/.config/paru/paru.conf` | AUR helper settings: paru's defaults plus `SkipReview` (no PKGBUILD diff review) | new 2026-12-06 |
| `home/rmpc/` | `~/.config/rmpc/config.ron` | Music player settings. Its theme file (layout plus colours) is a template, see below | old `dotfiles` repo |
| `home/mpd/` | `~/.config/mpd/mpd.conf` | Music server that rmpc talks to (reads `~/Music`) | old `dotfiles` repo |
| `home/mpv/` | `~/.config/mpv/` | Video player with the ModernZ controls | old `dotfiles` repo |
| `home/fastfetch/` | `~/.config/fastfetch/config.jsonc` | System info shown in the terminal | old `dotfiles` repo |
| `home/hypr/` | `~/.config/hypr/` | Lock screen (`hyprlock.conf`), idle timer (`hypridle.conf`), and two small scripts the lock screen shows (weather, now playing) | old `dotfiles` repo |
| `home/wlogout/` | `~/.config/wlogout/` | Power menu opened from the Waybar power button | old `dotfiles` repo |
| `home/luciole/` | `~/.config/luciole/config.toml` | File manager settings | `archive/old-design` |
| `home/portal/` | `~/.config/xdg-desktop-portal/mango-portals.conf` | Tells apps to use Luciole for "Open file" dialogs and wlr for screen sharing | `archive/old-design` |
| `home/gtk/` | `~/.config/gtk-3.0/settings.ini`, `~/.config/gtk-4.0/settings.ini`, `~/.icons/default/index.theme` | GTK theme (adw-gtk3-dark), icons, cursor, font; the default cursor for everything else | new |
| `home/fish/` | `~/.config/fish/conf.d/` | `config.fish` (prompt, zoxide, PATH), `conf.d/`: `start-mango.fish` (logging in on tty1 starts Mango, the spare to ly), `local-bin.fish` (`~/.local/bin` on the PATH), `mango-shortcuts.fish` (f, s, ss, syu, r, c, cc), `termplay.env.fish` (Rust tools, if installed); `functions/`: `backup` (commit and push the repo) | David's PC, plus new |
| `home/btop/` | `~/.config/btop/btop.conf` | btop settings (colours: `color_theme = "mango"`, the file `theme` writes) | David's PC, 2026-12-02 |
| `home/qt6ct/` | `~/.config/qt6ct/qt6ct.conf` | Qt style, icons, font, and which palette to use. The qt6ct app rewrites this file if you press Apply in it | new |
| `home/bin/` | `~/.local/bin/dots`, `~/.local/bin/theme`, `~/.local/bin/wallpaper`, `~/.local/bin/folder-sync`, `~/.local/bin/bar-layout`, `~/.local/bin/secrets-backup`, `~/.local/bin/cache-clean`, `~/.local/bin/walls`, `~/.local/bin/games`, `~/.local/bin/pick-file`, `~/.local/bin/vpn`, `~/.local/bin/mic-mute`, `~/.local/bin/buds` | `dots` (status, save, undo, pull for this repo), the theme switcher, the wallpaper setter, the folder sync script (music to USB and other presets), the Waybar layout switcher, and the script that packs Syncthing's identity and the mpdscribble login into one archive for `install.sh --secrets`, the package-cache cleaner (`cc`), `walls` (try, add and remove walls; numbers stay 1, 2, 3), `games` (the umu game manager), `pick-file` (opens the desktop's "Open file" window through the XDG portal and prints the chosen path), `vpn` (Proton VPN on/off and server switching through NetworkManager; its WireGuard files live in `~/.local/share/vpn/`, outside the repo), `mic-mute` (the SwayNC "Mic off" button: mutes every microphone, with a `pactl subscribe` guard for mics that appear later), and `buds` (earbuds ambient sound on/off through budslink's D-Bus remote control) | new |
| `home/folder-sync/` | `~/.config/folder-sync/presets` | Saved folder-sync presets, one per line: `name | copy from | copy to`. `folder-sync add` and saving after choosing folders write here, so `dots save` backs them up | new |
| `home/keyring/` | `~/.config/helium-browser-flags.conf`, `~/.config/vesktop-flags.conf`, `~/.config/claude-desktop-flags.conf`, `~/.local/share/applications/proton-pass.desktop` | Tell Helium, Vesktop, the Claude app and Proton Pass to keep their login keys in gnome-keyring (`--password-store=gnome-libsecret`), so logins survive a reboot. `dots save` never adopts other launchers apps drop in that folder | new 2026-12-05 |
| `home/wallpapers/` | `~/Pictures/Wallpapers/{monochrome,catppuccin,gruvbox,material-you}/` | Wallpapers (about 200 MB) | old `dotfiles` repo, David's PC |

Not stowed:

- `themes/palettes/<name>.colors`: one file per theme, plain `name = #hex`
  lines using Matugen's colour names. Monochrome is finished; Catppuccin and
  Gruvbox are converted but not checked live.
- `themes/templates/`: one template per app, shaped like the home folder.
  `themes/templates/.config/kitty/colors.conf` becomes
  `~/.config/kitty/colors.conf`, and so on for Mango, Waybar, SwayNC, rofi,
  kitty, Luciole (`colors.toml`), hyprlock (`hypr/colors.conf`), wlogout,
  GTK 3 and GTK 4 (`gtk.css`), Qt (`qt6ct/colors/theme.conf`), Kate
  (`kdeglobals` and `~/.local/share/color-schemes/Mango.colors`) and rmpc (`rmpc/colors.ron`, its whole theme file). To change
  how an app is coloured, edit its template, then run `theme <name>`.
- `themes/matugen/config.toml`: Matugen's settings for Material You (the six
  terminal colours). `theme` adds the template list itself.
- `README.md`: the GitHub front page (showcase, themes, bars, keybinds,
  install). `screenshots/`: its pictures. A changed key in `keybinds.conf`
  needs the README's table changed too.
- `install.sh`: the install script (see section 2 and section 6 item 3).
  Run `./install.sh --dry-run` to see what it would do.
- `packages/pacman.txt`, `packages/aur.txt`: the packages it installs, one
  per line.
- `tests/install-test.sh`: checks `install.sh` with fake pacman, paru, sudo
  and so on against a throwaway home folder. Run it with
  `bash tests/install-test.sh`.
- `tests/theme-test.sh`: checks the `theme` script against a throwaway home
  folder. Run it with `bash tests/theme-test.sh`.
- `tests/scripts-test.sh`: checks the Wayland tool scripts with fake
  programs, plus the keybinds and Waybar entries that call them. Run it with
  `bash tests/scripts-test.sh`.
- `PROJECT_CONTEXT.md` (this file) and `.gitignore`.

How the pieces talk to each other:

- **Logging in:** ly (tty2) starts the Mango session from its `.desktop`
  file. The spare way: on tty1, fish reads `conf.d/start-mango.fish`, which
  sets `XDG_CURRENT_DESKTOP=mango` and replaces the shell with Mango. Mango's first
  `launch.conf` line passes its screen name (`WAYLAND_DISPLAY`) to the
  background services, so the desktop portal (screen sharing, file dialogs)
  can find it; the portal then reads `mango-portals.conf` because of that
  desktop name.

- **Waybar** is started by `~/.local/bin/bar-layout`, which runs
  `waybar -c ~/.config/waybar/layouts/<name>/config.jsonc -s ~/.config/waybar/active.css`
  for the saved layout. Each layout's `config.jsonc` pulls in the shared
  `modules.jsonc` (`"include"`) and its `style.css` pulls in the theme's
  `colors.css` (`@import "../../colors.css"`). Super+Shift+B opens
  `rofi-bar-layout.sh`, which lists the layout folders and calls
  `bar-layout <name>`: it saves the name, stops Waybar and starts it again.
- Mango starts **SwayNC**, **Waybar** (through `bar-layout`), the clipboard watcher
  (`wl-paste --watch cliphist store`: every copy goes into cliphist's
  history), **hypridle**, `night-light restore` and **mpd-mpris**
  (`launch.conf`).
- **Waybar** buttons open other things: weather opens `weather-tui.sh` in
  kitty, power opens **wlogout**, Bluetooth opens the rofi Bluetooth menu,
  volume mutes (right click: pavucontrol), and the bell opens the **SwayNC**
  panel (right click: Do Not Disturb; it learns the notification count from
  `swaync-client --subscribe-waybar`). The night-light and caffeine buttons run `mango/cli/night-light` and
  `mango/cli/caffeine`; after a change those scripts send Waybar a signal
  (RTMIN+8 and RTMIN+9) so the button redraws at once.
- The **music module** (`waybar/music.sh`) uses MPRIS, the standard way
  Linux players announce what they play, through `playerctl --follow`. Any player shows up (Spotify, a browser); mpd does not speak
  MPRIS itself, so **mpd-mpris** translates for it. Clicks run `playerctl`.
- The **SwayNC** night-light button and slider run `mango/cli/night-light`,
  which starts or stops **wlsunset** (the program that warms the colours).
- The **SwayNC panel**'s buttons run shell commands from `config.json`:
  the night-light and caffeine scripts (with `toggle true|false`, and
  `night-light status` / `caffeine swaync` to ask the current state each
  time the panel opens), `swaync-client --toggle-dnd` for Silent, and
  `swaync-client --close-panel` followed by the rofi Wi-Fi, Bluetooth or
  screenshot menu. The volume slider and media player are SwayNC's own
  widgets: volume talks to PipeWire through its PulseAudio layer, the player
  reads MPRIS like the Waybar music module.
- **Caffeine** works by stopping hypridle (nothing then locks the screen by
  itself) and starting it again when switched off.
- The **rofi menus** are opened by keys in `keybinds.conf`. The recorder
  runs **wf-recorder** on the whole screen under the mouse (encoded by the
  Intel chip through VA-API when libva-intel-driver is there, else x264);
  screenshots use **grim** and **slurp** to drag a region; the clipboard menu reads **cliphist** and copies with **wl-copy**;
  the Wi-Fi menu talks to NetworkManager with **nmcli**.
- **wlogout**'s lock button runs **hyprlock**; **hypridle** also runs it after
  5 minutes (once Mango starts hypridle).
- **rmpc** is a front end for **mpd**; both read `~/Music`.
- **A theme switch**, `theme monochrome` (Super+T opens a menu for it):
  1. picks the wallpaper: on a change of theme, the first picture in
     `~/Pictures/Wallpapers/monochrome/` unless the current one is from there;
  2. reads `themes/palettes/monochrome.colors` and fills every template in
     `themes/templates/` with those colours (for `material-you`, Matugen
     reads the wallpaper and fills the same templates instead), and only if
     all of them came out complete, writes them into `~/.config`;
  3. points the folder icons in `~/.local/share/icons/Papirus-Dark` at the
     Papirus colour nearest the accent;
  4. writes `monochrome` into `~/.config/current-theme`, the wallpaper into
     `~/.config/current-wallpaper` (and shows it through `wallpaper`);
  5. tells apps to pick up the new colours (table below).
- **The wallpaper picker** (Super+W, `rofi-wallpaper.sh`) asks
  `theme --current` which folder to show and hands the pick to `wallpaper
  FILE`, which saves it, starts a new **swaybg** and stops the old one, and,
  if the theme is Material You, runs `theme material-you` again.

How each app gets the new colours. **None of this has been seen working
live yet**; it is what the script does and what each app is expected to do.

| App | What happens | How |
| --- | --- | --- |
| Mango (window borders) | Reloaded by `theme` | `mmsg dispatch reload_config` |
| Waybar | Reloaded by `theme` | signal USR2 (reloads its style) |
| SwayNC | Reloaded by `theme` | `swaync-client --reload-css` |
| kitty | Reloaded by `theme`, every open window | signal USR1. kitty does not watch its config files, so without the signal open windows keep the old colours until ctrl+shift+F5 |
| rmpc | Updates by itself | it watches its own files (`enable_config_hot_reload: true` in its config) |
| Luciole | Updates by itself (David says it themes live) | it is expected to watch its `colors.toml` |
| Rofi, wlogout, hyprlock | Next open (they open fresh every time) | nothing needed |
| GTK and Qt apps, Kate | When David restarts them | left alone on purpose, so nothing flashes on screen |
| Browsers and Electron apps (Helium, Vesktop, Proton) | Not themed | they follow only the dark/light setting |

- Each app's own config imports its colours file: kitty `include colors.conf`,
  rofi `@import "colors.rasi"`, Waybar and SwayNC `@import` `colors.css`,
  wlogout `@import url("colors.css")`, hyprlock `source = .../colors.conf`,
  Mango `source=./config.d/colors.conf`, qt6ct `color_scheme_path`, rmpc
  `theme: "colors"`. GTK reads `gtk.css` and Kate reads `kdeglobals` on
  their own.
- **2026-12-03/04:** cava follows the theme (David: "i just need one thing for
  cava to be themed too"). New stow package `home/cava` (config sets only
  `theme = 'mango'`; everything else stays cava's default) and template
  `themes/templates/.config/cava/themes/mango`: a bottom-to-top gradient
  primary_container, primary, tertiary, with the terminal's own background.
  `theme` sends USR2 to a running cava, which re-reads its colours. cava's
  first-run default config was replaced by the link (a copy was kept in the
  session scratchpad).
  First version was flat white on David's screen: cava only reads keys under
  a `[color]` header in a theme file, and it had none. Also the first roles
  (tertiary, primary, secondary) are all pale under Material You, so the
  bottom is now the dark accent tint (primary_container).
  Checked: theme, install and scripts tests pass; cava screenshotted live in
  all four themes, switched while it was open (no restart): Material You
  deep blue to lilac, Catppuccin dim lavender to pink, Gruvbox brown to
  yellow, Monochrome grey to white. Theme and wallpaper restored after.
  Verified live by David: not yet.
- **2026-12-04:** Static themes closer to Material You (David asked for an
  audit, then picked changes 2, 3 and 4: "yes go ahead with 2 3 and 4";
  1, an accent picked from the wallpaper, was not taken). Material You's own
  scheme for each accent (`matugen color hex`) was the reference.
  - **Catppuccin:** primary_container #444662 to a deep lavender #394379
    (Material You's tone), on_primary_container #DEE0FF. Blue and Pink stay
    as second and third colours: Material You's scheme for Lavender puts a
    muted lavender and a pink there too.
  - **Gruvbox:** one colour family instead of three loud ones: secondary
    orange #FE8019 to deeper gold #D79921, tertiary acid green #B8BB26 to
    soft aqua #8EC07C (Material You's tertiary for this yellow is a soft
    green). primary_container to a deep yellow-brown #5D4200.
  - **Monochrome:** primary_container #3A3A3A to #4A4A4A; terminal red,
    green and yellow muted but readable (#C97B7B, #9CB98F, #CDBB8A; they were
    near grey, so errors and OK looked the same).
  - **Vesktop:** Discord's "white" is now the text colour (was the accent);
    accent buttons darken a little on hover (were grey). Links stay the text
    colour: making them the accent turned the whole sidebar yellow (DMs and
    Friends are links), seen in the live screenshots and reverted.
  Contrast checked: every new text-on-colour pair is 4.5:1 or more.
  Checked live: Vesktop and rmpc in all three themes before and after, and
  btop in Gruvbox before and after (screenshots sent to David); Material
  You and his wallpaper put back after. Not checked by eye: Kate, rofi,
  SwayNC, wlogout and the lock screen with the new colours.
  Verified live by David: not yet.
- **2026-12-04:** Gruvbox accent follows the wallpaper; a little more
  Catppuccin colour (David: "yes i want both but ... i dont want my
  catppuccin to go full rainbow vomit ... i jsut dont wanna see the whole
  rainbow in my bar also show me how the gruvbox thing works").
  - **How the Gruvbox pick works:** `themes/palettes/gruvbox.accents` lists
    accent families (yellow, orange, green, aqua, blue, purple; primary,
    secondary, tertiary, primary_container, on_primary_container), all
    Gruvbox colours plus Material You's deep and light shades for
    selections. When `theme gruvbox` runs, `pick_accent` in
    `home/bin/.local/bin/theme` asks Matugen (dry run, nothing written) for
    the wallpaper's main colour, takes its hue, and picks the family whose
    primary is nearest; those five colours replace gruvbox.colors' accent.
    Red pictures get orange (red is the error colour; `hue=4` line). A grey
    main colour, no wallpaper or no Matugen keeps gruvbox.colors' yellow.
    `wallpaper FILE` re-runs `theme` for any theme with a `.accents` file,
    so it happens on theme or wallpaper change only. Any other fixed theme
    could get one by adding `<name>.accents`. Matugen is used for the
    main colour (the coordinator suggested without): it is already a
    dependency and picks the colour people notice; a plain average gave the
    dark background grey for most of these pictures. Takes about 0.3 s.
  - `hue_of` (hue from hex) was taken out of `folder_color` so both share it.
  - **Catppuccin:** secondary Blue to Mauve (#CBA6F7), next to Lavender on the
    purple side, with Pink still third. Seen in btop, rofi's active rows,
    Kate's types, kitty's links, Mango's scratchpad border. The bar only
    uses the accent, so it stays Lavender.
  Tests: scripts 236 (a wallpaper change re-colours Gruvbox), theme 1150
  (teal picture gives blue, red gives orange, grey or no Matugen keeps
  yellow, Catppuccin never asks Matugen, every .accents colour valid).
  Checked live: Gruvbox on five wallpapers (kita green, Ferrari aqua,
  firework blue, nvision orange, mountain yellow) and Catppuccin btop and
  rofi before and after (Mauve visible in btop; the rofi list had no
  active rows, so no change there). David's theme and wallpaper put back.
  The demo restored Material You first by mistake: he had switched to
  Monochrome with black-hole-mono.jpg, which was put back a minute later.
  Verified live by David: not yet.
- **2026-12-04:** `dots pull` (David: "a dots pull or dots sync command so
  if i make changes somewhere else like github i can pull or sync them to
  my laptop"). Lives in `home/bin/.local/bin/dots` (`cmd_pull`); `dots
  sync` is the same command. Steps: (1) any unsaved change (anything `git
  status` shows) and it stops, lists them, says "save or undo first", and
  changes nothing; no stash, because a stash is one more hidden place for
  work to sit. (2) Fetches from GitHub; nothing new says so (and uploads
  any earlier saves that never went up). (3) Lists the incoming saves by
  their messages, then joins them: a plain fast-forward when this PC has
  nothing GitHub lacks, otherwise a merge; if the same lines were changed
  in both places the merge is abandoned and the repo put back exactly as
  it was, with a plain message. (4) Lists the files as new / changed /
  deleted under their `~` paths. (5) Re-links (stow `--restow`) every
  package that gained or changed files, including a brand-new package,
  and removes links in ~ left pointing at files deleted on GitHub. (6)
  Uploads this PC's own saves if there were any. (7) Cheap follow-ups:
  `themes/` changed re-runs `theme <current>`; `home/mango`, `waybar` or
  `swaync` changed runs `~/.config/mango/cli/reload` (the Super+Shift+R
  script; only inside the desktop); new names in `packages/*.txt` print a
  `paru -S --needed ...` line to run (it never installs by itself, since
  that needs sudo). `dots save` now also says when its upload failed
  because GitHub is ahead, and points to `dots pull`.
  Tests: dots 71 (was 48): nothing new; unsaved edit refused with HEAD and
  the edit untouched; a GitHub edit, a new file, a deleted wallpaper, a
  new package and a package-list line all come down, link, unlink and
  print the install line, links stay links; a save behind GitHub points to
  pull, and pull joins both and uploads; a same-line clash leaves HEAD,
  the files and the working tree untouched. shellcheck clean (file-wide
  SC2088/SC2001 off: "~/" in messages is display text). Not tested: the
  theme re-apply and desktop reload steps (the test home has neither),
  and nothing run on the PC.
  Verified live by David: not yet.
- **2026-12-04:** Folder sync with presets (David: "remember folder sync
  yea i dont have it. also can we add a preset feature where u can set a
  source and copy location that u can then use with one option every time
  the script is ran?", then "it doesnt find my usb stick can u make it so
  u can pick the destination and source but allow me to make a preset").
  `music-sync` was on his PC but under a name he didn't recognise, and its
  fixed stick path (`/run/media/$USER/USB`) was wrong: his stick mounts at
  `/run/media/nobloat/FFFF-F0F9` (FAT sticks are named by their volume id;
  it holds `Android/` and `Music/`). Renamed to `folder-sync` (the name he
  uses) in `home/bin/.local/bin/`, with presets in a new stow package
  `home/folder-sync/` (`~/.config/folder-sync/presets`), a plain text file:
  `name | copy from | copy to`, `~` and `$USER` allowed, nothing else
  expanded (a preset can't run a command). Shipped preset: `music | ~/Music
  | /run/media/$USER/FFFF-F0F9/Music`. Usage: `folder-sync` shows a
  numbered menu of presets plus "Choose two folders" (asks for the two
  folders with Tab completion, lists plugged-in disks under /run/media and
  pre-fills the first, then offers to save them as a preset by name before
  syncing); `folder-sync NAME`; `folder-sync FROM TO`; `-n` dry run; `list`,
  `add`, `remove`. Plain bash, no background process, no new package
  (bash's own `select` and `read -e`, not fzf or rofi). Safety kept and
  widened: a "copy to" on a removable disk (/run/media, /media, /mnt) must
  be mounted; an empty "copy from" is refused (with --delete it would empty
  the copy); one folder inside the other is refused; a real run first does
  a quick dry run and, if anything would be deleted, lists up to 15 and
  asks y/N (`-y` skips the question). Same rsync options as before (-rt
  --modify-window=1 --delete, no -a: sticks can't hold Linux permissions,
  so a copy to a Linux disk loses permission bits too).
  Tests: scripts 298 (was 281): section 9 rewritten with the fakes (no
  stick refused, dry run only, mirror command, unknown preset, list, add
  with ~, bad names, empty source, folder inside folder) plus real-rsync
  checks on real files (choose folders and save a preset, the deletion
  question with no and yes, menu by number, remove). shellcheck clean on
  `folder-sync`. On this machine the scripts suite's shellcheck check and
  46 install checks fail the same way on main before this change (older
  shellcheck notes, no pacman); not caused by it. Not tested: anything on
  the PC, Tab completion and the pre-filled path (need a real terminal),
  the real stick.
  Verified live by David: not yet.
- **2026-12-04:** `dots pull` no longer leaves new files unlinked. Seen on
  David's PC right after PR 27: `~/.local/bin/mpd-discord-art` (and the
  discord-rpc helper scripts) had become real files instead of links, so
  stow refused to re-link the whole `bin` package during the pull and the
  new `folder-sync` never got its link ("Unknown command"). The next `dots
  save` then listed `folder-sync` as "deleted in ~" and offered to delete it
  from the repo. Fix in `home/bin/.local/bin/dots`: `dots pull` now treats
  anything `dots status` shows (git changes, real files where links belong,
  missing links) as unsaved work and refuses until `dots save` has run, so
  stow can always link what comes in. The status heading is now "Missing in
  ~: deleted by you, or not linked yet", telling him to answer no unless he
  deleted them, and a failed link during pull says to ask before saving.
  Tests: dots 77 (was 71); the new case (a real file over a link, then a
  new file from GitHub in the same folder) fails 3 checks on the old `dots`.
  Not run on the PC.
  Verified live by David: not yet.
- **2026-12-05:** Logins that survive a reboot (David: "sometimes after
  restarting i get logged out of stuff i suspect i need like gnome keyring").
  Found on his PC (read only): no gnome-keyring; KWallet 6 is there
  (`kwalletd6`, `ksecretd`, pulled in by Kate's KDE libraries) but never set
  up or started at login; `/etc/pam.d/ly` already has `-auth optional
  pam_gnome_keyring.so` and `-session optional pam_gnome_keyring.so
  auto_start` (the leading `-` means "skip if not installed", so they did
  nothing). Chromium and Electron pick the keyring by desktop name and treat
  Mango as unknown (Electron's docs: `basic_text` "when the desktop
  environment is not recognised"). Change: `gnome-keyring` and `libsecret`
  in `packages/pacman.txt`; new stow package `home/keyring/` with
  `--password-store=gnome-libsecret` for Helium (the AUR `helium-browser`
  launcher reads `~/.config/helium-browser-flags.conf`), Vesktop (the AUR
  launcher reads `~/.config/vesktop-flags.conf`) and Proton Pass (its own
  launcher copy in `~/.local/share/applications`; `/usr/bin/proton-pass` is
  the bare Electron program and reads no flags file). `dots` no longer
  adopts new files in `~/.local/share/applications` (apps drop web-app
  launchers there). Also: when `dots save` cannot upload (offline) it now
  says to run `dots pull` later, which uploads earlier saves; the old advice,
  `dots save` again, only answered "Nothing to save" and uploaded nothing.
  Why the logouts happened is partly inferred: not seen
  in app logs.
  Tests: dots 78 (the new "app launcher not adopted" check fails on the old
  `dots`); theme 807 pass; scripts and install unchanged from main (the
  same shellcheck-version and no-pacman failures in the cloud). Not tested:
  anything on the PC.
  For David: `sudo pacman -S --needed gnome-keyring libsecret`, `dots pull`,
  then reboot and log in through ly. Each app may need one last login.
  Check: `busctl --user status org.freedesktop.secrets` names
  gnome-keyring-daemon; after a reboot Helium, Vesktop and Proton Pass are
  still logged in. If KWallet ever pops up asking to create a wallet, say
  so: it can be switched off in `~/.config/kwalletrc`.
  Verified live by David: not yet.

- **2026-12-06 (reliability):** David: lock-screen media "often gets hung
  up", title and button out of sync. Cause, from hyprlock's Label.cpp: a
  label skips any update that arrives while its previous one is still
  being drawn ("resource still pending"), and one song change makes
  playerctl print several lines, so several nudges arrive together; the
  later ones were dropped, and the title and button labels dropped
  different ones. Also the files were overwritten in place, so a label
  could read one half-written. Fix: labels re-read their files once a
  second (a `cat`, no player call) so a dropped nudge heals within a
  second; files written to a temp name and renamed. Tests: scripts 329.
  Not checked: on the PC. If it is still unreliable, fallback is title
  only, no buttons (media keys still work while locked).
  Verified live by David: not yet.
- **2026-12-10 (games):** David asked for a game manager for umu-launcher
  (Windows games through Proton, no Steam), after Lutris saved a GOG
  installer as the game itself. He approved this design: an fzf script in
  the `rf`/`sf` style, each game a small text file.
  - New script `home/bin/.local/bin/games` (bash). `games` opens the list
    (games by name, plus "Install a game from its setup.exe" and "Add a
    game that is already unpacked"); the preview shows playtime, last
    played, Radeon/gamemode, Proton, the exe as Windows sees it, and the
    prefix. After each action "Press Enter to go back to the list".
  - Install: asks a name, makes `~/Games/SLUG`, notes the exes already
    there, runs `WINEPREFIX=... GAMEID=umu-default PROTONPATH=GE-Proton
    umu-run setup.exe`, then offers only exes that appeared, biggest
    first. Hidden (with a count): Windows' own folders, Internet
    Explorer/Media Player/Wordpad, Proton's Steam folder, and names like
    unins*, *install*, setup*, *redist*, vc_*, dxsetup, dotnet, physx,
    *crash*, *updater*. Fallbacks in the same list: show every exe, look
    again (if the installer was still running), type a path. Esc saves
    nothing and asks whether to delete the half-made prefix. The exe is
    stored relative to the prefix.
  - Add: picks a name from the exe's folder; an exe already inside a
    prefix (`.../drive_c/...`, e.g. one Lutris made) keeps that prefix,
    otherwise it gets a fresh `~/Games/SLUG`.
  - Play: runs in the exe's folder; Radeon = `DRI_PRIME=1` (what `gpu`
    sets), gamemode = `gamemoderun` if installed. `env` words must look
    like NAME=value (others are skipped); nothing in a .conf is run as a
    command. Playtime = wall time until umu-run returns.
  - Proton: GE-Proton by default (umu fetches the newest itself, so there
    is no separate update step); UMU-Proton or any version folder in
    `~/.local/share/Steam/compatibilitytools.d` can be pinned per game.
  - Remove: asks, deletes the .conf, launcher file, playtime and logs,
    then asks before deleting the prefix (saves are often there). Only
    folders inside `~/Games` are ever deleted; a game's own folder outside
    the prefix is never touched.
  - Packages: `umu-launcher` and `gamemode` added to pacman.txt (both in
    the official repos). Install now with `s umu-launcher gamemode`.
  - Not in the repo on purpose: the game list (`~/.config/games` has no
    stow package, and `dots save` skips `.local/share/applications`), so
    the public repo doesn't list his games.
  Tests: new `tests/games-test.sh`, 88 pass, with fake umu-run (it
  "installs" a pretend GOG game with an uninstaller, a redist and
  Windows' files), fzf, gamemoderun and xdg-open; shellcheck clean.
  Not checked live (umu and Proton can't run in the cloud): a real GOG
  installer under umu, whether umu-run waits for installers that restart
  themselves (the "look again" row is there for that), the first-run
  Proton download, DRI_PRIME reaching the game inside umu's container,
  the fzf screens' look, and rofi listing the games. Known gap: 32-bit
  games need the multilib repo with lib32-mesa and lib32-vulkan-radeon,
  which this install doesn't enable yet. No icons (generic game icon).
  Verified live by David: not yet.
- **2026-12-10 (games, first live look):** David's screenshot: the list's
  key help was cut off at Ctrl-D, and the "+" before Install/Add showed as
  empty boxes (it was a full-width ＋, which FiraMono doesn't have). Now
  `games` uses plain ASCII only (`+`, `-`, "Saved", "Warning:"), and every
  fzf header in `games`, `rf` and `sf` is two short lines (what the list is
  / its keys), so it fits beside the preview pane. Tests: games 90 pass
  (new: no non-ASCII characters in the script, header on two lines).
  Not checked: the fish header strings in a real fish (no fish in this
  cloud box). Verified live by David: not yet.
- **2026-12-10 (games: file window):** David wanted every "where is the
  file" step to open the desktop's file chooser (Luciole answers the
  portal's FileChooser on his PC; we don't choose the picker, we only call
  the standard portal). New `home/bin/.local/bin/pick-file` (python, Gio):
  calls `org.freedesktop.portal.FileChooser.OpenFile` on the session bus,
  waits for the Request's Response signal, prints the path. Options:
  `--title`, `--folder` (start folder), `--filter "Name:*.exe"` (lower and
  upper case both added, plus "All files"), `--directory`. Exit 0 chosen, 1
  cancelled, 2 no portal/session. Python rather than `gdbus call` because
  the answer arrives later as a signal on the caller's own connection;
  rather than zenity because zenity's GTK dialog only goes through the
  portal when forced. New package: `python-gobject` (pacman.txt).
  `games` uses it for: the installer (starts in ~/Downloads; the fzf list of
  Downloads is gone), `games add` with no path (starts in ~), "Choose the
  exe in the file window" in the exe list (starts in the prefix's drive_c),
  and another Proton folder (folder mode). Without a desktop or pick-file
  it asks in the terminal (bash readline: Tab completes paths like after
  cd; fish's own completion can't be borrowed by a bash script); quotes,
  file:// and ~ are accepted, a wrong path asks again, Enter cancels.
  Tests: games 103 pass (fake pick-file: chosen, cancelled, no desktop,
  not installed), new `tests/pick-file-test.sh` 13 pass against a fake
  portal on a private D-Bus (title, start folder, filters, folder mode,
  %20 in the returned URI, cancel, no portal, no bus). Scripts suite
  unchanged (450 pass, the same 1 old shellcheck failure as on main).
  Not checked live: Luciole opening as the dialog, and whether it honours
  the start folder and the .exe filter. Verified live by David: not yet.
- **2026-12-10 (games: MangoHud, gamemode):** David wants MangoHud on in
  games with its horizontal layout, and gamemode on by default. He
  declined the 32-bit drivers (multilib) for now: "what games will i play
  that are that old?" So 32-bit-only games won't run; revisit if one does.
  - New stow package `home/mangohud/` → `~/.config/MangoHud/MangoHud.conf`:
    `preset=2` (MangoHud's horizontal view: one strip with FPS, frame-time
    graph, CPU/GPU load and power, RAM, VRAM, battery), top-centre,
    numbers updated twice a second (the default, light), Right Shift+F12
    hides it. Applies to anything run with MangoHud, not only games.
  - `games`: new games get `flags = ... mangohud`, which sets MANGOHUD=1
    (Vulkan layer: DXVK/VKD3D games; old OpenGL-only games through wined3d
    won't show it). On/off per game in `games edit`. The gamemode question
    now defaults to yes ([Y/n]). mangohud was already in pacman.txt.
  Tests: games 108 pass, shellcheck clean (new: MangoHud flag and env, gamemode default,
  the preset). Not checked live: the HUD's look, MangoHud inside umu's
  container. Verified live by David: not yet.
- **2026-12-10 (MangoHud shows the right chip):** David asked what the
  strip shows and whether it reports the right GPU. Checked MangoHud's
  source (gpu.cpp/gpu.h): with no `pci_dev`/`gpu_list` it lists every
  chip (GPU0 Intel, GPU1 Radeon). Now `games` adds
  `MANGOHUD_CONFIG=read_cfg,pci_dev=ADDRESS` (read_cfg keeps the config
  file) with the address of the chip the game runs on: the Radeon (vendor
  0x1002 in /sys/class/drm) when the gpu flag is on, else Intel (0x8086).
  The config no longer uses `preset=2`: it lists the same horizontal
  strip by hand (FPS, frame-time graph, CPU and GPU load, RAM, VRAM,
  battery) without the CPU/GPU power readings (RAPL isn't readable for
  normal users, so they'd show 0 W) and with CPU/GPU temperatures.
  Tests: games 111 pass (pretend /sys/class/drm with both chips).
  Not checked live: the strip itself, and the Radeon's load/temperature
  readings on amdgpu for this SI chip. Verified live by David: not yet.
- **2026-12-10 (first live game: Balatro):** David added Balatro (unpacked
  to ~/Games/Balatro) and it opened and played. umu fetched GE-Proton11-17
  and steamrt4 by itself. His log showed three problems, now fixed:
  - MangoHud: `MANGOHUD_CONFIG=read_cfg,pci_dev=0000:06:00.0` was split at
    the colons ("Unknown option '06'", "Failed to parse PCI device ID"), so
    the chip pin did nothing. Now `games` writes
    `~/.local/state/games/mangohud.conf` (a copy of MangoHud.conf plus
    `pci_dev=...`) and points `MANGOHUD_CONFIGFILE` at it; the config file
    reader doesn't split on colons. It also starts the game with the
    `mangohud` command instead of MANGOHUD=1, because MANGOHUD=1 only
    reaches Vulkan games and Balatro (LOVE engine) draws with OpenGL; this
    is the same as Steam's `mangohud %command%`. `gpu_name` added to the
    strip so it says which chip the numbers are for.
  - gamemode: `gamemoderun` preloads libgamemodeauto into every process,
    and inside umu's steamrt4 container it can't load libgamemode.so (the
    log filled with "gamemodeauto: dlopen failed"). Now `games` runs
    `gamemoded -r` (asks the gamemode service directly, outside the
    container) for as long as the game runs, then stops it.
  - Prefix next to the game: adding an exe unpacked to ~/Games/Balatro made
    the prefix ~/Games/balatro, a look-alike folder (and an exe in
    ~/Games/balatro itself would have put the fake Windows among the game's
    files). New games whose folder is ~/Games/SLUG (any case) get
    ~/Games/SLUG-prefix. His existing Balatro entry keeps ~/Games/balatro;
    it works as is.
  Harmless log lines, left alone: "MESA-INTEL: Haswell Vulkan support is
  incomplete" (every Vulkan program loads both chips' drivers, DRI_PRIME=1
  still puts the Radeon first), "unable to use parent for game drive"
  (Proton's note for an exe outside the prefix), "Game title not found"
  (no umu fixes id).
  Tests: games 120 pass. Not checked live: the HUD in Balatro, gamemoded
  -r on his PC (`gamemoded -s` while playing should say active), and
  whether the GPU number moves (the proof it runs on the Radeon).
- **2026-12-10 (Claude app keeps its login):** David: the Claude desktop
  app asks "Approve Claude on this computer" after every reboot. Seen on
  his PC (read only): the app's own log (`~/.config/Claude/logs/main.log`)
  says at every start `isEncryptionAvailable=false ... (backend=basic_text)
  — session will not persist` and `tokens will not persist`. Same cause as
  2026-12-05: Electron doesn't know the desktop name `mango`, so it never
  asks the keyring. The keyring itself is fine (gnome-keyring running,
  org.freedesktop.secrets on the bus, unlocked). The AUR `claude-desktop`
  launcher (`/usr/bin/claude-desktop`) reads
  `~/.config/claude-desktop-flags.conf`, which didn't exist. Change: that
  file in `home/keyring/` with `--password-store=gnome-libsecret`.
  Tests: none run (one config file; no script changed). Not checked live:
  that the flag fixes it. For David: `dots pull`, quit the Claude app fully,
  open it, approve once, reboot; it should open signed in, and main.log
  should no longer say `backend=basic_text`. Fallback if not: start the app
  with `XDG_CURRENT_DESKTOP=GNOME`. Note: `~/.local/share/applications`
  has its own `com.anthropic.Claude.desktop` (not in the repo); if its
  Exec skips `claude-desktop`, the flag is skipped too.
  Verified live by David: not yet.

- **2026-12-10 (walls):** David found the wall tools convoluted ("what if
  i remove a wall … a single update command that does everything"). New
  `home/bin/.local/bin/walls` replaces `walls-add` (deleted): one fzf menu
  with Try (new-walls, preview, Enter shows, Del throws away), Add (from
  new-walls, or any picture through `pick-file`, or `walls add FILE`) and
  Remove (multi-pick, renumber down, fix the current wallpaper), working
  on the current theme's folder (`--theme NAME` for another). Unlike
  `walls-add` it writes into the repo folder and re-links with `stow
  --no-folding --restow wallpapers` at once, so the picker is right even if
  `dots save` is declined, and it deletes that folder's cached previews
  (renumbered files keep old dates, so the picker would have kept stale
  previews; new files are also touched). Previews in fzf use `kitten icat`
  when running in kitty, else name and size. `imagemagick` comment in
  pacman.txt updated.
  Tests: new `tests/walls-test.sh`, 60 checks with fake fzf, stow, magick,
  dots, wallpaper and pick-file (renumbering, current wall renamed vs
  removed vs last, Esc and "no" change nothing, unsaved walls refused,
  other themes untouched, add numbering/conversion/failure, copy vs move,
  menu and try loop). The walls-add checks left `tests/scripts-test.sh`
  (422 pass); dots 81 pass. Also run once against a clone of the real repo
  with real stow 2.3 and the real `dots`: removing 3 and 37 of 38
  material-you walls left 1-36 linked with no dead links, the current wall
  (37) became the old 38 now called 36, and `dots save` listed the moves.
  shellcheck clean. Not checked live: fzf 0.44 here vs Arch's newer fzf,
  kitty image previews, the portal window, real `magick` 7.
  Verified live by David: not yet.
