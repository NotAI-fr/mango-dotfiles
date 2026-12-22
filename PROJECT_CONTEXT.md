# Project Context

This file is the single source of truth for the project: where it is going,
what has been decided, what was rejected, where things live and what is
still open. If another file in the repo disagrees with this one, this one
wins.

Last updated: 2026-12-19; structure from 2026-12-10 (tidy-up: the day-by-day log was replaced by this
current-state summary; the old log is in git history, see section 8).

## 1. Direction

A personal Arch Linux desktop built on the MangoWC compositor, for one
person (David) and one machine. Not a general-purpose product.

- **Machine:** ThinkPad S440 (20AY0050AT), i5-4200U (2 cores, 4 threads).
  Intel HD 4400 drives the screen; the Radeon HD 8670M is render-only
  (PRIME offload, see "Graphics").
- **Screen:** one external 1080p 60 Hz monitor on `HDMI-A-2`. The laptop
  screen (`eDP-1`) is switched off in `settings.conf`.
- **Goal:** clean, fast, attractive, easy to understand, easy to maintain.
  The CPU is weak: nothing may poll on a timer unless there is no other way.
- **Status:** Arch was reinstalled on 2026-12-02 and David lives in Mango.
  Remaining work is live polish (section 5).

## 2. Settled decisions

These are agreed. Don't reopen them without new evidence.

### How the repo is built and installed

- **No Python** for the setup itself: plain config files and small bash
  scripts. (The one exception is `pick-file`, which needs Gio to wait for
  a D-Bus signal, and the mpd-discord-rpc helpers David already had.)
- **GNU Stow puts configs in place.** Each folder in `home/` is one stow
  package shaped like the home folder; `stow --no-folding` links single
  files from `~` back into the repo, so editing the live config edits the
  repo. `--no-folding` keeps files apps write (mpd's database, state files)
  out of the repo.
- **`dots` looks after the repo** (`home/bin`), hiding git:
  - `dots status`: what changed, real files where links belong, missing
    links, dead links.
  - `dots save`: adopts new files in folders that already hold a repo file
    (never from `~`, `~/.config` or `~/.local/share` themselves, never theme
    colour files, app state, backups, secret-looking names, compiled
    programs or launchers in `~/.local/share/applications`), takes back
    repo files an app replaced with its own copy (choosing a default app does
    that to `~/.config/mimeapps.list`), removes dead links into the repo, asks (default no) before deleting repo files whose
    link you deleted, commits and pushes. A package folder deleted whole
    in the repo just loses its links (it used to stop the save). Names
    with spaces or accents work everywhere (`dots undo` failed on them
    before 2026-12-19).
  - `dots undo`: pick files to put back as at the last save (fzf);
    `--all` asks first.
  - `dots pull` (alias `sync`): refuses while `dots status` shows anything,
    merges GitHub's changes (abandons cleanly on a clash), re-links, removes
    links to deleted files, re-runs `theme` or reloads the desktop if those
    files changed, and prints a `paru -S` line for new package names. It
    never installs packages itself. Then it brings `~/Study` (the private
    flashcard repo) up to date, but only by fast-forward: with unsaved
    changes there, or results GitHub doesn't have yet, it leaves Study
    alone and says so (the `study` app syncs itself when opened and quit).
    It never commits, merges, pushes or edits files in Study, and it reports
    (never fixes) a missing `~/Study/study.py`.
  - `dots doctor`: a read-only check-up in one go: every repo file linked
    into `~` (missing, real file in the way, link elsewhere, whole package
    unlinked, dead links), every name in `pacman.txt`/`aur.txt` installed
    (`pacman -T`, so "provides" count), the active theme valid and every
    template's colour file in `~` present and filled (no `{{`), and
    `~/Study` cloned with its `study.py`. Each problem gets a
    `fix:` line; it exits 1 if anything is wrong and never changes a file
    (it only reads `~/Study`, never runs git there).
  No background service: it only acts when run.
- **One bash install script**, `install.sh`. It installs
  `packages/pacman.txt` and `packages/aur.txt` (unknown names are listed at
  the end, never fatal), builds paru, stows every package, runs `theme`,
  writes GTK settings with gsettings and Kate's colour settings with
  kwriteconfig6, enables Bluetooth, NetworkManager, sound, mpd, Syncthing,
  power-profiles-daemon and ly, makes fish the shell, installs juice-lyrics
  (pipx) and builds the patched mpd-discord-rpc (album art). `--dry-run`
  changes nothing; `--secrets FILE` restores the `secrets-backup` archive
  (Syncthing identity, mpdscribble login, VPN files, games list and saves). Safe to run again.
- **Two kinds of package list** (David, 2026-12-21, so trying apps doesn't
  bloat the installer). `packages/pacman.txt` and `aur.txt` are what
  `install.sh` installs; they change only when David and Claude decide.
  `packages/extras.txt` holds apps nothing on the desktop needs:
  `install.sh` lists them at the end and David picks by number (2026-12-22).
  `packages/my-pc.txt` is a record of what is installed on his PC
  (`pacman -Qqe`), rewritten by every `dots save`; the installer never reads
  it. fish `s` / `r` no longer edit any list. A brand-new app's config needs its own
  folder in `home/`.
- **AUR helper: paru** (`paru-bin`, no Rust compile). PKGBUILD review is off
  (`SkipReview` in `home/paru/`, David 2026-12-06).
- **Login: ly** on tty2 (`ly@tty2`, `getty@tty2` off), starting the Mango
  session. Spare: log in on tty1 and `start-mango.fish` starts Mango (log in
  `~/.cache/mango.log`).
- **Keyring: gnome-keyring**, unlocked by ly's PAM file at login. Electron
  and Chromium apps don't recognise Mango, so Helium, Vesktop, the Claude
  app and Proton Pass are told `--password-store=gnome-libsecret` in
  `home/keyring/` (flags files their AUR launchers read; a launcher copy for
  Proton Pass). Without it they forget their logins after a reboot.
- **Secrets are never in git.** `secrets-backup` packs them for a USB stick.
  Since 2026-12-21 also the games list and save files (never the games).
  `games saves` finds saves: the prefix's `C:/users`, and folders named like
  `Saves` next to the exe (ULTRAKILL). Registry saves are not found.
  `install.sh --secrets` puts them back; then installing or adding a game
  under the same name keeps its old settings, prefix and saves.
- **Mango only.** No i3 coexistence.

### Mango config

- **Modular:** `config.conf` only pulls in `config.d/` files (settings,
  env, layout, keybinds, launch, colours). To change keys, open
  `keybinds.conf` and nothing else; the README's key table follows it.
- **Keybind cheat sheet** (Super+K, `rofi/rofi-keys.sh`): a searchable rofi
  list read from `keybinds.conf` each time it opens, so it can't go stale.
  `describe()` in the script gives each bind a plain name and a section
  (Apps, Menus, Windows, Workspaces, Screenshots and recording, Music and
  sound, System; unknown binds go under Other with their command). Section
  header rows use the shared `list.rasi` look (accent heading with a line,
  skipped by the arrow keys); a search keeps the headers of what it finds.
  Super+1-5 and arrow-key runs fold into one row. Look only (Enter closes).
- **Startup** (`launch.conf`): portal environment, wallpaper, SwayNC (with
  `GSK_RENDERER=cairo`, about 30 MB lighter), Waybar via `bar-layout`, the
  clipboard watcher, hypridle, `night-light restore`, `mic-mute restore`,
  mpd-mpris, Vesktop (15 seconds later, so the bar and wallpaper get the
  dual-core first), and the `performance` power profile (through
  `busctl`; not on the bar).
- **Background load** (speed check, 2026-12-19): the only always-on
  polling is the Discord album-art supervisor; it now looks at its
  programs every 5 s (was 0.5 s) and tests the tunnel over the internet
  every 5 min (was 30 s). A dropped tunnel is still caught within 5 s from
  cloudflared's log. fish saves the starship/zoxide setup in
  `~/.cache/fish/` and remakes it only when the program is updated.
  Dropping the art tunnel entirely was offered and not chosen.
- **Volume** is capped at 100% everywhere; Waybar scroll steps 5%.

### Keys (Super + ...)

Space launcher, Q kitty, E Luciole, R Helium, C close, F fullscreen,
Shift+F floating, arrows focus, Shift+arrows move, minus hide/restore
(scratchpad), N SwayNC panel, L lock, Esc wlogout, S area screenshot (copied
only), Shift+S area screenshot (copied and saved to `~/Pictures/Screenshots`), P record (press again to stop), V
clipboard, B Bluetooth and earbuds panel, X calculator (rofi-calc), T theme menu, W wallpaper
picker, Shift+T bar menu, Comma config file menu, Shift+W Wi-Fi panel, Shift+N night light, Shift+C
caffeine, Shift+R reload Mango, Waybar and SwayNC. Media: Super+Alt+Left /
Right / Space and the media keys (work while locked, `bindl`). Volume,
mute, mic-mute and brightness keys run `osd`, which shows a SwayOSD pop-up.

### Theme system

- **Four themes:** Monochrome, Catppuccin, Gruvbox (fixed palettes in
  `themes/palettes/`) and Material You (colours from the wallpaper by
  Matugen). **Every app follows the theme**, GTK3/4 and Qt included.
- **One mechanism:** every app's colours come from one template in
  `themes/templates/`, shaped like the home folder and written in Matugen's
  placeholder syntax. Easy apps get a small colours file their config
  imports; mixed apps (rmpc) get their whole theme file as a template. Fixed
  themes fill the placeholders with bash/sed from a palette file; Material
  You lets Matugen fill the same templates.
- **lazygit** keeps settings and colours apart: `config.yml` is stowed,
  `theme.yml` is written by `theme`, and fish's `LG_CONFIG_FILE` makes
  lazygit read both (the colours file second, so it wins). tealdeer needs
  no colours file: it uses kitty's named colours.
- **Generated files are not in the repo.** `theme` writes them straight into
  `~/.config`, all-or-nothing (nothing changes if one fails), and records
  the theme in `~/.config/current-theme`.
- **Palette names are Matugen's** (`primary`, `surface_container_high`,
  ...) plus six terminal colours. Under Material You red/green/yellow keep
  their meaning (Matugen custom colours); blue/magenta/cyan are the
  wallpaper's primary/secondary/tertiary, so prompt, fastfetch, btop and
  kitty follow the wallpaper.
- **Gruvbox's accent follows the wallpaper:** `gruvbox.accents` lists
  Gruvbox colour families; `theme` asks Matugen for the wallpaper's main
  hue and picks the nearest family (red becomes orange, grey keeps yellow).
  Any fixed theme could do the same by adding `<name>.accents`.
- **Catppuccin** stays calm: Lavender accent, Mauve and Pink second and
  third; the bar uses only the accent.
- **Folder icons** take the accent colour: `theme` keeps a small
  `~/.local/share/icons/Papirus-Dark` folder of links to the nearest
  Papirus colour. No password, no `papirus-folders`.
- **Reloads:** Mango, Waybar, SwayNC, kitty and cava reload at once; rmpc,
  Luciole, Obsidian and lazygit (when its window next gets focus) update by
  themselves; rofi, wlogout and hyprlock on next open;
  GTK/Qt apps and Kate when restarted (on purpose, nothing flashes).
  Browsers and Electron apps only follow dark mode.

### Wallpapers

- **awww** (the Arch package that replaced swww) draws it: `awww-daemon`
  holds the picture and `awww img` fades to a new one (fade, 0.7 s, 30 fps,
  drawn on the CPU, so kept short for the dual-core; the two settings sit at
  the top of `wallpaper`). At login `wallpaper` starts the daemon and shows the
  picture at once (no fade from nothing); a theme switch or a pick fades. Why
  awww over swaybg: swaybg cannot animate (2026-12-20, David asked for it).
  `wallpaper FILE` sets it and saves the path in
  `~/.config/current-wallpaper`; Mango runs `wallpaper` at login (a missing
  file falls back to the first in the same folder). Under Material You (or
  any theme with `.accents`) a new wallpaper re-colours everything.
- **Walls live in the repo** (`home/wallpapers/`, one folder per theme,
  linked to `~/Pictures/Wallpapers/<theme>/`). Every wall is a numbered JPG
  (`1.jpg`, `2.jpg`, ...), sorted as numbers. Switching theme moves to the
  new theme's first wall unless the current one is already from there.
- **`walls`** is the one command for them (fzf menu, current theme's folder,
  `--theme NAME` for another): *Try* pictures in `~/Pictures/new-walls`
  (preview in kitty, Enter shows, Del throws away), *Add* (converts to JPG,
  numbers after the highest, links, `dots save`), *Remove* (numbers close
  up, the desktop wall is fixed), *Tidy* (offered when `walls` opens, or
  `walls tidy`: walls deleted by hand, e.g. in Luciole, leave the repo and
  number gaps close in every theme folder, one question, one `dots save`),
  *Shrink* (`walls shrink [-n]`, every theme folder: a wall over 2560x1440
  is made just big enough to cover a 1440p screen, `-resize 2560x1440^>`,
  quality 90, no crop, never enlarged; skipped if under 10% smaller; lists
  before/after sizes, one question, one `dots save`). *Add* applies the
  same 1440p cap, so walls stay small. Why: 4K-9K walls made the wallpaper program,
  matugen and the picker slow; on 2026-12-12 a test run on the repo shrank
  53 walls, 128 MB to 54 MB, in 12 s on the cloud machine. **Test walls never go under
  `~/Pictures/Wallpapers`**: `dots save` adopts everything there into the
  public repo, and git keeps it forever (history had to be rewritten once).
- **Picker** (Super+W, `rofi-wallpaper.sh`): one row of 5 wide previews,
  the current one framed in the accent and centred; Left/Right or the wheel
  slides; typing filters. Previews cached in `~/.cache/wallpaper-strip`.
  No favourites, no random.

### Waybar

- **Four fixed bars, no style mixing** (David, 2026-12-03). Super+Shift+T
  lists them; `bar-layout` saves the choice in
  `~/.config/waybar/current-layout` and restarts Waybar.
  - *minimal* + default skin: slim strip after David's old Polybar, accent
    line underneath, "|" lines, active workspace accented and underlined.
  - *floating* + glass: minimal with a gap and 10px corners.
  - *notch* + glass: one pill hanging from the top middle.
  - *islands* + glass: three pills. **On probation**: dropping it is
    deleting `layouts/islands`.
- **Files:** `modules.jsonc` (what each module does), `layouts/<name>/`
  (`config.jsonc` placement, `style.css` shape), `skins/default.css` and
  `skins/glass.css` (nine colour roles), `common.css` (shared font, lines,
  states, a soft text shadow), `colors.css` (written by `theme`).
  Workspaces always come first and never get a "|" line (a test checks).
- **Skins** use palette tints, not grey. Default: `surface_container` at
  72%. Glass: `surface` at 60-65% with a half-strength accent edge. Firmed
  up on 2026-12-08 so bars read over bright wallpapers.
- **Music module** (`music.sh`): follows the last-used player through
  `playerctl --follow` (event-driven, no polling); mpd reaches it through
  mpd-mpris. Left = previous, middle = play/pause, right = next; a stop
  square when idle. It stops its playerctl on exit (it used to leak one per
  restart).
- **On the bar:** workspaces, music, clock (hover: month calendar, Waybar's
  own; scroll changes month, right click resets; 2026-12-22), weather (his town, every 15 min;
  fine in the public repo), volume, Bluetooth and Wi-Fi (the notch
  leaves those two out; Wi-Fi opens the Wi-Fi panel, Bluetooth the
  Bluetooth + earbuds panel, both `connect-panel`), tray, the SwayNC bell
  and power. **Not on the bar:** temperature (taken off 2026-12-21, David;
  still defined in `modules.jsonc` for later, the one unused module kept),
  night light, caffeine, power profile, updates, a recording dot (removed
  2026-12-19, David). Otherwise only modules a bar uses are kept in
  `modules.jsonc`. The Wi-Fi module is Waybar's own `network` (kernel
  events, signal refreshed every 30 s); it turns accent-coloured while connected,
  like Bluetooth, and has extra right padding because the fan glyphs
  spill right.

### SwayNC: notifications and quick settings

- Top-right, corner aligned with the window corner (12px margins = Mango's
  outer gap; change both together). Glass panel (`surface` 72%, cards
  88-90%, accent edges); pop-up notifications stay solid. Mango has
  `blur=0`, so glass is see-through, not blurred.
- **Tiles:** Night light, Caffeine, Silent (Do Not Disturb), VPN, Wi-Fi,
  Bluetooth, Screenshot, Mic off, Ambient. Then volume and night-light
  warmth sliders, the media player (left = previous, middle = play/pause,
  right = next) and notifications. The Wi-Fi and Bluetooth tiles open
  the matching `connect-panel` panel (below). SwayNC asks each script "on or off?" when the panel
  opens, so tiles never drift and nothing polls.
- **VPN:** one tile opening a rofi server menu (last server on top,
  Disconnect while connected). Proton's WireGuard files, saved by
  `vpn add` in `~/.local/share/vpn/`, become NetworkManager connections
  that never auto-connect. No Proton app. Each connect sets DNS priority
  -50, so only Proton's DNS is used (2026-12-12 checks found the router
  listed as backup DNS, leaking lookups to the UK ISP). All NL servers
  geolocate to NL; an "India" result is a site's out-of-date IP database.
- **Mic off:** `mic-mute` mutes every PipeWire input (not monitors); a
  `pactl subscribe` guard, running only while on, mutes mics that appear
  later. Survives reboots (`~/.local/state/mic-mute`).
- **Ambient:** `buds` presses budslink's "Noise Control" over its D-Bus
  remote (budslink starts hidden if needed, quits after ~2 min). `buds on`
  sets Ambient 70% + Focus on Voice (David's choice); `buds level N`,
  `buds voice on|off` change them.

### Wi-Fi and Bluetooth panel (`connect-panel`, 2026-12-21)

- David's ask: a live, phone/KDE-style drop-down instead of rofi/nmtui
  menus ("one of the only real gaps in Linux"). Mock-ups went through three
  rounds (project files `connect-panel/`); built to v3 with his choice C
  for the earbuds card (letters L / R / Case, filled switch).
- One Python + GTK4 script, `home/bin/.local/bin/connect-panel`, with
  gtk4-layer-shell (re-runs itself with it preloaded) so it sits top-right
  under the bar with SwayNC's 12px margins. Two panels (split on David's
  first live try, 2026-12-21): `connect-panel wifi` (Super+Shift+W, the
  bar's Wi-Fi icon, SwayNC Wi-Fi tile) and `connect-panel bluetooth`
  (Super+B, the bar's Bluetooth icon, SwayNC Bluetooth tile; earbuds card
  under it). The same command closes it, the other one swaps; Esc closes
  too, and so does a click anywhere outside it (an invisible full-screen
  layer just under the panel catches that click; David, 2026-12-21). It does
  NOT close when the mouse or focus only moves away (he found that annoying).
- Speed and keyboard (2026-12-21, David's live report: Esc did nothing,
  wanted it snappier): the panel takes the keyboard while open
  (EXCLUSIVE; ON_DEMAND never got focus on Mango). Every open after the
  first sends the page over `$XDG_RUNTIME_DIR/connect-panel.sock` without
  loading GTK (~45 ms vs ~130 ms in the cloud; more on his laptop). The
  running copy restarts itself when the script file changed (after
  `dots pull`), so no `pkill` is needed from now on. CSS transitions off.
- Earbuds card steadiness (2026-12-21, David: a cased earbud showed 0%,
  card vanished and came back): every battery keeps its tile ("–" when
  not reporting or reading 0); earbuds stay known when budslink briefly
  drops them; the card stays through Bluetooth blips of up to 8 s
  (BUDS_GRACE).
- Click-outside, take 2 (2026-12-21, David: Esc works; outside clicks are
  swallowed but don't close it): the backdrop now listens with
  EventControllerLegacy (raw events, capture phase) instead of a click
  gesture. `CONNECT_PANEL_DEBUG=1 connect-panel wifi` (after
  `pkill -f connect-panel`) prints show/hide and backdrop clicks.
- Real cause (found on his PC, 2026-12-22): a fully transparent GTK window
  never gets a buffer, so the backdrop was never mapped; and
  EventControllerLegacy hands Python a None event. Fix: backdrop tinted
  alpha(black, 0.01) + plain GestureClick. Never make it fully transparent. Each section is one solid card (surface_container 96%,
  one accent edge; no outer frame, which looked like two borders). The
  earbud level moves in steps of 5 (scroll and drag).
- Wired (David, 2026-12-21): a "Wired" card above Wi-Fi in the Wi-Fi panel,
  only while a cable is plugged in or it's connected; click connects, ⋯
  shows port / IP / speed and Connect/Disconnect. The bar's network module
  has no interface filter, so it shows 󰈀 (accent) when wired is in use. First open starts it (~1 s); it then stays in the background
  hidden (a GTK single-instance app), so later opens are instant.
- Talks over D-Bus only: NetworkManager through libnm, BlueZ directly
  (plus its own pairing "agent" for the "does this code match?" step),
  budslink's remote control for the earbuds card. All event-driven; Wi-Fi
  scans and Bluetooth searches only while open; budslink is started only
  while the panel is open and headphones are connected (reminded every
  100 s while open, released on close).
- Behaviour: one tile per network/device; click = connect (password box
  inside the tile for new secured networks; "Wrong password" in place;
  a new network whose password failed is not kept). ⋯ on saved items
  opens details + 2x2 buttons (Auto-connect, Change password / Rename,
  Forget, Disconnect). "Show N more" (5 shown) and "Hidden network".
  Enterprise (work/school) Wi-Fi and Bluetooth devices that want a PIN
  typed in say to use nm-connection-editor / bluetoothctl.
- Earbuds card is built from whatever budslink reports (batteries,
  noise-control modes, level slider, Focus on Voice), so nothing is
  WF-C510 specific. Moving the level or Focus on Voice also updates
  `buds`' saved choice, so the SwayNC Ambient tile stays in step.
- Colours: `~/.config/swaync/colors.css` (read on each open, so theme
  changes apply); the CSS is at the end of the script.
- `connect-panel --demo` shows made-up networks and devices (for trying
  the look; touches nothing). rofi-wifi.sh / rofi-bluetooth.sh stay in the
  repo as a fallback until the panel is confirmed live, then go.
- Self-contained on purpose (no paths into this repo) so it could become
  its own repo / AUR package later if David wants.

### Volume / brightness pop-up (SwayOSD, 2026-12-20)

- The volume, mute, mic and brightness keys run `osd` (home/bin), which
  calls `swayosd-client`; `swayosd-server` (started at login by `osd
  start`, `GSK_RENDERER=cairo` like SwayNC) draws a small glass pop-up
  near the bottom for 1.2 s. Event-driven: nothing polls.
- Limits in `~/.config/swayosd/config.toml`: volume max 100% (the
  standing rule), brightness min 5%, 5% steps.
- Colours: `themes/templates/.config/swayosd/colors.css`, imported by
  `style.css` (same glass as SwayNC cards). SwayOSD reads its style only
  at start, so `theme` and Super+Shift+R run `osd restart`.
- Mic key = `mic-mute toggle` (all mics, same as the SwayNC tile, not
  SwayOSD's own default-mic toggle); mic-mute shows the pop-up instead of
  a notification while SwayOSD runs.
- If the server isn't running, `osd` falls back to wpctl / brightnessctl,
  so the keys never stop working (just no pop-up).
- Brightness goes through brightnessctl (logind), so it only changes the
  laptop panel's backlight; an external monitor's brightness is not
  touched (that would need DDC/ddcutil, not added).

### Tools and commands

| Job | Tool |
| --- | --- |
| Clipboard history | cliphist + `rofi-clipboard.sh` (with "clear"). Copied pictures show as pictures (2026-12-22, David): the newest 30 are written to a temporary folder in memory while the menu is open |
| Screenshots | `mango/cli/screenshot`: grim + slurp. Drag an area, click a window for just that window, or click the empty desktop for the whole screen (2026-12-22, David). Window places come from `mmsg get all-clients` |
| Screen recording | `rofi-record.sh`: wf-recorder, full screen under the mouse (no region), asks only for sound. Intel VA-API (h264_vaapi) first, x264 ultrafast crf 16 as fallback. The Radeon can't encode |
| Night light | `mango/cli/night-light`: wlsunset at a fixed temperature |
| Lock and idle | hyprlock via `hypr/scripts/lock.sh`; hypridle locks after 5 min and turns the monitor off after 8 (`wlopm`; not Mango's `disable_monitor`, which acts like unplugging it); `caffeine` stops hypridle, which also locks before sleep, so wlogout's Suspend and Hibernate lock by themselves first (then wait 2 s for hyprlock; 2026-12-21) |
| Power menu | wlogout |
| Launcher, calculator | rofi |
| Wi-Fi, Bluetooth, earbuds | `connect-panel` (see above) |
| Hide a window | `mango/cli/scratchpad` (Super+minus) |
| Repo upkeep | `dots` (see above) |
| Editing configs | `rofi-configs.sh` (Super+Comma): apps grouped in sections (Desktop, Terminal, Music & video, Apps, Colours, My commands, Other) with Nerd Font icons from a small table at the top of the script; an app missing from the table lands in Other. Built each time from `home/` (skips wallpapers, svg icons; home/bin scripts are their own apps) plus each app's `themes/templates/` file and the palettes, marked "(colours)" because `theme` rewrites those files in `~`. Pick an app to see its files (one-file apps open at once; Esc or "back" returns). Opens the repo file itself (resolved path, so an editor that saves by replacing can't break a stow link): Enter ox in kitty, Alt+Enter Kate. Look: `list.rasi` (shared with the Super+K cheat sheet): title + "shown / all" count in the search bar, scrollbar, section headers as nonselectable rofi "active" rows with an accent underline, `meta` so typing a section name finds its rows. David asked for the sections/icons/scrollbar on 2026-12-20 (first version was one flat list and got lost in it) |
| Walls | `walls` (see above) |
| Installing and removing apps | fish `s` / `r` (plain paru; the lists are separate, see section 2); `sf` / `rf` are fzf search lists over all packages / packages you installed, handing picks to `s` / `r` and staying open. Ctrl-R steps through the repos by putting `^core ` / `^extra ` / `^aur ` in front of the search. `paru -Sl` has no AUR versions, so `sf` takes them from the AUR's one-file package list, downloaded at most once a day to `~/.cache/sf/aur-versions` |
| Other fish shortcuts | `f` fastfetch, `syu` upgrade, `c` clear, `cc` cache-clean |
| Package caches | `cache-clean` (`cc`): paccache keeps 2 versions and drops uninstalled ones, cleans paru/yay build leftovers, empties thumbnails; asks once, `-n` dry run, no timer |
| Folder sync (music to USB) | `folder-sync`: rsync mirror with presets (`~/.config/folder-sync/presets`, `name \| from \| to`); asks before deleting. Lines with the same name run together: `folder-sync backup` copies School and Documents to `Backup/` on the stick (2026-12-22, David; it is a mirror, so a file deleted at home goes from the backup too, after the question). His stick: `/run/media/nobloat/FFFF-F0F9` |
| Windows games | `games`: fzf umu-launcher manager (see below) |
| Radeon | `gpu PROGRAM` runs it with `DRI_PRIME=1` |
| File chooser for scripts | `pick-file`: the XDG portal's "Open file" window (Luciole) |
| Discord music status | mpd-discord-rpc (patched for album art) + `mpd-discord-art` (status, logs, restart, tunnel url) |
| YouTube Music in rmpc | `ytm` (Python, `Y` in rmpc; a test David said yes to on 2026-12-22): ytmusicapi search (songs only, no login), fzf list, yt-dlp download to `~/Music/YouTube` as .opus, tags and cover from YouTube Music's song list, synced lyrics from lrclib.net as an .lrc beside the song, then `rmpc update` + `rmpc add`. rmpc's own `searchyt` was not enough: plain YouTube video titles, no artist/album in the list, no lyrics, and files in `/tmp` that vanish at reboot. Being under `~/Music`, the songs also go wherever that folder is synced or copied |
| Flashcards | `study` (fzf menus): lives in David's **private** repo NotAI-fr/Study (`~/Study`, with his notes and decks), not here; it finds its decks next to itself and syncs itself. The dotfiles only list its packages (python, fzf, obsidian, xdg-utils) and `install.sh` clones the repo (needs `gh auth login`). The `study` command is a two-line script in `home/bin` (`exec python3 ~/Study/study.py`), stowed like any dotfile; nothing links straight to `study.py` |

### Games

- `games` (bash, fzf in the `rf`/`sf` style). Each game is
  `~/.config/games/NAME.conf` plus a `.desktop` launcher; prefixes in
  `~/Games/<slug>`. Not in the repo, so the public repo doesn't list his
  games. Playtime and logs in `~/.local/state/games`. Without a terminal
  (started from rofi) errors are shown as a notification too.
- Install runs `setup.exe` in a fresh prefix and offers only the exes that
  appeared (installers, uninstallers and redistributables hidden). Add
  takes an unpacked exe. **One folder per game (2026-12-22):** add offers to
  move the unpacked folder into `~/Games/<slug>/drive_c/Games/`, where
  installed games are too (David found `Balatro` + `balatro` janky). Only
  for games in `~/Games` or `~/Downloads`; anywhere else, or on "no", the
  game stays put and its prefix is `<slug>` or `<slug>-prefix`. `games edit`
  shows a "One folder" row for a game that is still split. The prefix and
  its saves never move, only the game's own files. Every "where is the file" step uses `pick-file`.
- Removing deletes a prefix only inside `~/Games`, only when no other game
  uses it, and a cancelled install never offers to delete a prefix that
  was there before (kept saves). (2026-12-19)
- GE-Proton by default (umu fetches it). Per game: Radeon (`DRI_PRIME=1`),
  gamemode (default yes; run as `gamemoded -r`, because `gamemoderun`
  fails inside umu's container), MangoHud (default on; started with the
  `mangohud` command so OpenGL games show it too; horizontal strip from
  `home/mangohud/`, pinned to the chip the game runs on).
- **Rendering (2026-12-17), one per-game choice, nothing more:** Auto
  (DXVK, default), OpenGL (`PROTON_USE_WINED3D=1`, for old chips without
  Vulkan) or Safe mode (OpenGL plus `PROTON_NO_ESYNC=1 PROTON_NO_FSYNC=1`,
  for a game that won't start). `render =` line in the .conf (missing =
  Auto); Ctrl-E, Rendering. FSR, frame caps and other Proton options left
  out on purpose (the free `env` line still takes any of them).
- **Winetricks (2026-12-17):** Ctrl-W "fix" offers the usual verbs
  (vcrun2022, d3dx9, d3dcompiler_47, xact, dotnet48, corefonts; Tab picks
  several) or typed ones, and runs `umu-run winetricks` in the game's
  prefix. That is the winetricks inside GE-Proton (umu's own feature), so
  **no `winetricks` package** (it would be an unused second copy).
- **Updates (2026-12-17):** umu already downloads a newer GE-Proton when a
  game starts, but never deletes old ones (about 1 GB each). The list's
  "Check for updates" (`games update`) runs `umu-run createprefix` in a
  throwaway prefix to fetch the newest now, offers to delete GE-Proton
  versions that aren't the newest or pinned by a game, then, only for a
  friend's plain-file copy, reruns the installer with `--update` and
  restarts. David's copy is a stow link, so `dots pull` updates it instead.
- **No 32-bit (multilib) drivers** (David declined, 2026-12-10). Revisit
  only if a game needs them. Lutris is not used.
- **For friends (2026-12-10):** `extras/games-install.sh` puts the same
  `games`, `pick-file` and (only if they have none) `MangoHud.conf` from
  main onto another Arch PC, after `pacman -S --needed umu-launcher fzf
  gamemode mangohud python-gobject`. One command, rerun to update:
  `curl -fsSL https://raw.githubusercontent.com/NotAI-fr/mango-dotfiles/main/extras/games-install.sh -o /tmp/games-install.sh; bash /tmp/games-install.sh`
  (two steps, not `bash <(...)`, which fish rejects; the friend uses fish);
  `--remove` takes the scripts away; `--update` (what "Check for updates"
  runs) skips the welcome text. pacman is only called (with sudo) when
  `pacman -T` says a package is missing. So `games` must not depend on the
  dots, the theme or this laptop: chips are found by `boot_vga` (main =
  drives the screen, second = the other one), the gpu question is only
  asked on PCs with two chips, and NVIDIA's own driver gets its offload
  variables instead of `DRI_PRIME`. umu-launcher is in Arch's multilib
  repo, off on a fresh Arch: the installer offers to switch it on and runs
  a full `pacman -Syu` (no partial upgrade).

### Graphics

- Intel HD 4400 drives the display. The Radeon HD 8670M ("Hainan") already
  runs on amdgpu (no boot options needed), has no outputs and no video
  encoder, and draws only for programs run with `gpu` / `DRI_PRIME=1`.
- **The Radeon stays powered on** (`options amdgpu runpm=0` in
  `system/modprobe.d/amdgpu.conf`; David chose this, 2026-12-10). Its idle
  power-off broke: after a few hours waking it failed (kernel: "ring gfx
  test failed (-110)") and Mesa silently drew on Intel instead. Cost: some
  idle battery. install.sh copies the file to `/etc/modprobe.d/` and runs
  `mkinitcpio -P` (amdgpu loads from the boot image) when it changed. Undo:
  delete the /etc file, `sudo mkinitcpio -P`, reboot.
- **No program can take Mango's shortcuts** (`allow_shortcuts_inhibit=0`
  in settings.conf, 2026-12-10): Wine's exclusive fullscreen used to grab
  the keyboard, so workspaces couldn't be switched. Cost: a VM viewer
  couldn't pass Super+keys through (none installed).
- **MangoHud shows 0% GPU load on the Radeon**: this GCN 1 chip gives the
  driver no load reading, so it can't be fixed in config. The strip shows
  the GPU clock (MHz rises when working) instead.

### Look

- **Font:** FiraMono Nerd Font everywhere (`otf-firamono-nerd`). Named in
  app configs only, never in templates.
- **Corners:** 10px windows and panels, 6px buttons inside them, round
  sliders and the lock-screen password box.
- **Accent:** one `primary` colour marks the focused window, selected row
  and active buttons. Monochrome's accent is bright white.
- **Light glass, no blur** (the CPU is weak): rofi 94% solid, Luciole 0.95,
  SwayNC and the glass bars as above. Vesktop stays solid (glass tried and
  dropped). Vesktop's GIF picker shows only an accent ring on hover
  (Discord's hover tint used a colour the theme makes solid and hid the
  GIF). Rofi: accent border and selection tint, rounded rows, no row
  lines; the selected row's text is the normal text colour (accent text
  on the tint was 3.6:1 with Gruvbox's darker accents, 2026-12-19).
- **Power menu (wlogout) hover:** deep accent (primary_container) with an
  accent outline, not a bright accent fill, which hid the grey icons.
- **Kate numbers and constants are magenta** (Gruvbox purple, Catppuccin
  pink), so they no longer match Gruvbox's yellow keywords. Under Material
  You magenta becomes the secondary colour, the same as types.
- **Lock screen:** white text over a darkened blurred screenshot, glass
  cards for weather/clock/date and for now playing with clickable
  previous/play/next. No text shadows (they lagged the HD 4400). Media info
  comes from a `playerctl --follow` watcher started by `lock.sh`.
- **Icons** Papirus-Dark (folders tinted per theme), **cursor** Bibata
  Modern, **GTK** adw-gtk3-dark, **Qt** qt6ct with a generated palette.
- **fastfetch:** a braille planet picture from `ascii.txt` (David likes it,
  2026-12-19), labels in the theme's blue/magenta/cyan.

### Apps

kitty + fish (starship, zoxide; kitty background 95% solid since text
was hard to read over busy walls at 85%; Ctrl+Shift+A then M/L/1/D
changes it per window; its remote control stays off, because with it on any
text shown in the terminal could start programs, 2026-12-21), fastfetch, btop, lazygit (git in a window), tealdeer
(`tldr`), ox (uses kitty's 16 colours by
name; status bar and tabs are light text on a dark strip and selections
dark text on the accent, since light-on-accent measured 1.3-2.4:1; in
notes headings use the accent, bold yellow, italic cyan, code green), Kate,
rmpc + mpd,
mpdscribble (Last.fm), cava, mpv (ModernZ), Syncthing, qimgv (image viewer
and quick editor: X crop, R resize, F2 rename; follows qt6ct colours),
Luciole (file manager and the portal's file chooser), Helium, Proton Pass,
Vesktop, Fragments, Obsidian (study notes), Apostrophe (Markdown editor), budslink (Sony WF-C510 earbuds; `budslink-git`), the
Claude app, power-profiles-daemon, umu-launcher, gamemode, MangoHud.

**Obsidian:** `theme` fills `themes/templates/.config/obsidian/mango.css`
and copies it into every vault listed in Obsidian's `obsidian.json` (normal
or Flatpak) as `<vault>/.obsidian/snippets/mango.css`, written in place so
Obsidian re-applies it with no restart. Switch it on once per vault
(Settings > Appearance > CSS snippets; base colour scheme Dark). Built for
reading: Kate's text/background pair, muted text never below the second
text colour, highlights a solid accent box, Obsidian's own fonts.

### Sound

PipeWire + WirePlumber on defaults. When an app opens a mic, the WF-C510
earbuds switch to call mode (HFP): earbud mic works, but all sound is
phone-line quality and the volume has only 16 steps (jumps like 40% to 1%).
They return to music mode (A2DP) when the app lets go of the mic. David
chose this over blocking the switch (laptop mic, always good music). Both
at once is impossible here: it needs LE Audio, and the laptop's Intel 7260
is Bluetooth 4.0 and the WF-C510 has no LE Audio. Stuck in call mode =
some app still holds the mic.

## 3. Rejected approaches

Don't bring these back without a new request from David.

- **Setup:** the Python installer and theme engine, palette schema
  validator, deployment manifest, coexist profiles (Mango beside i3), the
  transaction/file-ownership install design.
- **Themes:** Everforest; an accent picked from the wallpaper for
  Catppuccin.
- **Waybar:** a style switcher (any look on any shape); bottom, sidebar and
  auto-hide bars; underline, solid, outlined and blocks looks; night-light,
  caffeine, power-profile and updates buttons on the bar; an updates tile
  in SwayNC.
- **Wallpaper picker:** favourites, random, shrinking side cards, one big
  picture with dots, a plain grid, a big preview over a filmstrip. Named
  walls (numbers only).
- **fastfetch:** the custom, tall and ASCII-art logos tried 2026-12-03
  (the current planet picture is David's pick).
- **Recorder:** region recording; a recording dot on the bar.
- **Apps:** JetBrainsMono (FiraMono instead), gThumb (too slow to open),
  swayimg (view only), Lutris, Vesktop glass, `papirus-folders`, blur in
  Mango.
- **Games:** 32-bit multilib drivers (for now).
- **rmpc:** a separate player view of any kind: the F full-screen swap
  (config swap + kitty zoom, slow and flickery) and then a Player tab
  (redundant: the Queue tab and header already show art, lyrics and song
  info). Removed 2026-12-19.
- **Streaming:** paid services (Tidal, Spotify, Deezer: no subscription
  wanted); players that pull paid streams without one; YouTube links added
  to rmpc by hand (`ytm`, 2026-12-22, is a search instead); Pear Desktop (Electron, too heavy); ytm-player (added in
  PR 75, then removed on 2026-12-11: David didn't like it, and its Last.fm
  needs an API key, which Last.fm now only gives to Pro accounts).
- **Tools:** `walls-add`, `music-sync` (replaced by `walls` and
  `folder-sync`), a background service for `dots`, any polling script.

## 4. Where things live

Every folder in `home/` is one stow package; its insides mirror `~`.
`system/` holds files that go outside `~`; install.sh copies them with sudo
(not stowed). So far only `system/modprobe.d/amdgpu.conf`.

| Package | Ends up at | What it is |
| --- | --- | --- |
| `mango` | `~/.config/mango/` | The compositor: `config.conf` plus `config.d/` (settings, env, layout, keybinds, launch), and `cli/` scripts: `night-light`, `caffeine`, `screenshot`, `reload`, `scratchpad`, `weather-tui.sh` |
| `waybar` | `~/.config/waybar/` | `modules.jsonc`, `layouts/`, `skins/`, `common.css`, `music.sh` |
| `swaync` | `~/.config/swaync/` | `config.json` (tiles and what they run), `style.css` |
| `rofi` | `~/.config/rofi/` | Look (`config.rasi`, `fonts.rasi`) and menus: bluetooth, wifi, clipboard, record, bar-layout, theme, wallpaper, configs, keys (cheat sheet) |
| `hypr` | `~/.config/hypr/` | hyprlock, hypridle, `scripts/lock.sh`, `scripts/weather.sh` |
| `wlogout` | `~/.config/wlogout/` | Power menu and icons |
| `swayosd` | `~/.config/swayosd/` | Volume / brightness pop-up: `config.toml` (limits), `style.css` |
| `kitty`, `starship`, `fish` | `~/.config/...` | Terminal, prompt, shell. fish: `config.fish`, `conf.d/` (`start-mango.fish`, `local-bin.fish`, `mango-shortcuts.fish` with f, s, syu, r, rf, sf, c, cc). `config.fish` adds Rust's cargo tools when Rust is installed |
| `bin` | `~/.local/bin/` | `dots`, `theme`, `wallpaper`, `walls`, `bar-layout`, `folder-sync`, `cache-clean`, `games`, `pick-file`, `gpu`, `vpn`, `mic-mute`, `osd`, `buds`, `connect-panel`, `secrets-backup`, `music-queue`, `mpd-discord-art`, `ytm` |
| `rmpc`, `mpd`, `mpv`, `cava` | `~/.config/...` | Music and video |
| `discord-rpc` | `~/.config/discord-rpc/`, `~/.local/libexec/...` | mpd-discord-rpc config, service drop-in, album-art supervisor, art server and source patch |
| `fastfetch`, `btop`, `ox`, `lazygit`, `tealdeer` | `~/.config/...`, `~/.oxrc` | Terminal tools (lazygit's colours: `theme.yml` from `themes/templates/`) |
| `luciole`, `portal`, `xdg` | `~/.config/...` | File manager, portal (Luciole for "Open file", wlr for screen sharing), default apps |
| `gtk`, `qt6ct` | `~/.config/...`, `~/.icons/default` | GTK and Qt look, default cursor |
| `qimgv` | `~/.config/qimgv/` | Image viewer settings (qimgv rewrites it) |
| `keyring` | `~/.config/*-flags.conf`, `~/.local/share/applications/proton-pass.desktop` | Keyring flags for Helium, Vesktop, Claude, Proton Pass |
| `paru`, `mangohud`, `folder-sync` | `~/.config/...` | paru settings, MangoHud strip, folder-sync presets |
| `wallpapers` | `~/Pictures/Wallpapers/<theme>/` | The walls |

Not stowed:

- `themes/palettes/` (fixed palettes and `gruvbox.accents`),
  `themes/templates/` (one colour template per app, path = output path),
  `themes/matugen/config.toml` (Matugen's fixed settings).
- `install.sh`, `packages/pacman.txt`, `packages/aur.txt`,
  `packages/extras.txt`, `packages/my-pc.txt` (written by `dots save`).
- `tests/`: `dots-test.sh`, `dots-doctor-test.sh`, `install-test.sh`, `theme-test.sh`,
  `scripts-test.sh`, `games-test.sh`, `walls-test.sh`, `pick-file-test.sh`,
  `config-menu-test.sh`, `connect-panel-test.sh`,
  `music-queue-test.sh` (a real, silent mpd of its own).
  Each runs alone (`bash tests/NAME.sh`) with fake programs and a
  throwaway home folder. `dots-test.sh` needs `stow` and skips without it.
  2026-12-19 additions: dots with file names holding spaces/accents, a
  package folder deleted whole, pull never overwriting a real file; walls
  renumbering past 9 and named/PNG walls; games removal only inside
  ~/Games (odd hand-edited prefixes, links, shared prefixes).
- `README.md` (GitHub front page) and `screenshots/`. Its Tools table lists every
  command in home/bin with what it needs beyond install.sh; add a row for a new one.

### How the pieces talk

- **Login:** ly starts Mango. `launch.conf`'s first line hands the display
  to background services so the portal can find it; the portal reads
  `mango-portals.conf` because the desktop is named `mango`.
- **Waybar** is started by `bar-layout`, which runs the saved layout's
  `config.jsonc` (it includes `modules.jsonc`) and `style.css` (imports
  `colors.css`, a skin and `common.css`). Its buttons open other things:
  weather opens `weather-tui.sh`, power opens wlogout, the bell toggles
  SwayNC, volume mutes (right click pavucontrol).
- **SwayNC tiles** run the same scripts as the keys (`night-light`,
  `caffeine`, `vpn`, `mic-mute`, `buds`), with `toggle true|false`, and ask
  their state when the panel opens.
- **A theme switch** (`theme NAME`, Super+T): picks the wallpaper, fills
  every template (sed or Matugen), writes them only if all succeeded,
  points folder icons at the accent, saves the theme name, and reloads
  apps.
- **The picker** asks `theme --current` for the folder and hands the pick
  to `wallpaper`, which hands it to `awww img` (the running awww-daemon fades
  it in).
- **rmpc** talks to **mpd**; **mpd-mpris** makes mpd visible to playerctl,
  the bar, SwayNC and the lock screen; **mpdscribble** and the Discord RPC
  read mpd too. **`music-queue`** (rmpc keys b, B, f) is the second queue:
  mpd has only one, so the other is kept in `~/.local/state/music-queue.json`.
  Its listener (`launch.conf`) sleeps until mpd reports a change; it puts the
  shuffle back when an album ends and notes in mpd's stickers (`lastPlayed`)
  when a song was last heard.

## 5. Open items

- **Live checks David hasn't confirmed yet.** Tests pass, but that is not
  proof. Tick-list given to David on 2026-12-22; take a line out when he
  confirms it, fix what he says is broken.
  First: `dots pull`, `sudo pacman -S --needed awww swayosd brightnessctl
  wlopm gtk4-layer-shell`, log out and in.
  1. Wallpaper (Super+W) fades and is there after login. Then
     `sudo pacman -Rs swaybg`.
  2. Volume and brightness keys show the pop-up (all themes; brightness
     should work without the `video` group), mic key too.
  3. Wi-Fi panel (Super+Shift+W) and Bluetooth panel (Super+B): connecting,
     a wrong password, pairing, earbud controls, a click outside closes it.
     Then delete rofi-wifi.sh and rofi-bluetooth.sh.
  4. Super+S: drag, click a window (does the box line up with it?), click
     the empty desktop.
  5. Super+V shows copied pictures; picking one pastes it.
  6. Hovering over the clock shows the calendar, scrolling changes month.
  7. Suspend from the power menu wakes up locked, also with Caffeine on.
  8. Left alone, it locks after 5 minutes and the monitor goes off after 8;
     a key brings it back.
  9. Super+K and Super+Comma: columns line up; Enter opens ox, Alt+Enter Kate.
  10. Super+P: the recording plays back fine (Intel encoder).
  11. `secrets-backup` and `folder-sync backup` onto the USB stick.
  12. `walls`: previews, add, remove, `walls shrink`.
  13. Balatro through `games` runs on the Radeon (`gpu glxinfo -B` names the
      AMD chip; `journalctl -k -b` shows no "ring gfx test failed"). After
      moving it into one folder: it starts and the progress is there.
  14. After a reboot the Claude app is still logged in, Vesktop opens about
      15 s after login, Discord still shows album covers.
  15. lazygit's colours fit the theme; `tldr tar` downloads and shows its page.
  16. `Y` in rmpc: does `ytm` feel good? Search, Enter, the song is in the
      queue with cover and synced lyrics, and Last.fm shows it after playing.
      First: `sudo pacman -S --needed yt-dlp ffmpeg python-ytmusicapi
      python-mutagen`. If David doesn't like it, delete `ytm`, its test, the
      `Y` key and these four packages.
  17. rmpc: b on an album, the shuffle returns by itself when it ends, B
      switches, f shuffles (log out and in first, for the listener).
  Smaller ones, only if he notices something: GIFs staying visible on hover
  in Vesktop's picker, `dots pull` updating `~/Study`, `dots doctor` listing
  something odd, restoring game saves under real Proton.
- **Games for a friend:** the installer was tested only in a container
  (fake pacman, files from the repo); not yet run on a real friend's PC.
  The NVIDIA offload path is untested on real hardware.
- **Polish:** Material You fixes David will raise; review Catppuccin and
  Gruvbox live; decide whether the islands bar stays.
- **Hardware:** a device on USB port 5 fails at boot (about 27 s delay);
  not tracked down.
- **Old repo:** David's public `NotAI-fr/dotfiles` holds PlayStation
  Network tokens; revoke them and make it private.

## 6. Testing rule

Passing tests don't prove the live desktop works. Every change records:

- **Checked by Claude:** what was tested and how.
- **Verified live by David:** what he saw working on the real desktop.

Anything not yet seen live is listed as unverified (section 5).

## 7. Working rules

- Narrow, clearly scoped changes; preserve uncommitted work; tests plus
  honest notes on what is unverified; update this file with each change
  (decision in section 2 or 3, open checks in section 5).
- Prefer the simplest maintainable solution. No new frameworks, services
  or polling.

## 8. History

This file keeps no day-by-day log: decisions go in section 2 or 3, open
checks in section 5. The reasons and test evidence for every change are in
git (`git log -p -- PROJECT_CONTEXT.md`) and in the pull requests on GitHub.
