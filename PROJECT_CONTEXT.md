# Project Context

The single source of truth for this project: where it is going, what was
decided and why, what was rejected, and what is still open. If another file
disagrees with this one, this one wins.

It leaves out what is easy to find elsewhere: every script in
`home/bin/.local/bin` opens with a comment saying how it works, `README.md`
lists the commands and keys, and git has the history.

## 1. Direction

A personal Arch Linux desktop on the MangoWC compositor, for one person
(David) and one machine. Not a general-purpose product.

- **Goal:** clean, fast, attractive, easy to understand, easy to maintain.
- **Machine:** ThinkPad S440, i5-4200U (2 cores, 4 threads). The CPU is
  weak: nothing may poll on a timer unless there is no other way.
- **Screen:** one external 1080p 60 Hz monitor on `HDMI-A-2`; the laptop
  screen (`eDP-1`) is off in `settings.conf`.
- **Status:** David has lived in Mango since the 2026-12-02 reinstall. What
  remains is live polish (section 5).

## 2. Settled decisions

Don't reopen these without new evidence.

### Repo and install

- **Plain config files and small bash scripts.** Python only where bash
  can't do the job (`connect-panel`, `pick-file`, `ytm`, `music-queue`, the
  Discord album-art helpers). Mango only, no i3 beside it.
- **GNU Stow links the configs.** Each folder in `home/` is one package
  shaped like `~`, so editing the live file edits the repo. Always
  `--no-folding`: it links single files, which keeps files that apps write
  (mpd's database, state) out of the repo.
- **`dots` hides git** (status, save, undo, pull, doctor). It only acts when
  run. `save` adopts new files in folders that already hold a repo file, but
  never colour files, app state or secret-looking names, and it asks before
  deleting. `pull` refuses while there are unsaved changes and never installs
  packages. `doctor` never changes anything.
- **`~/Study`** is David's private flashcard repo. `dots pull` may only
  fast-forward it: never commit, merge, push or edit there. The `study`
  command here just starts it.
- **One install script,** `install.sh`, safe to run again. An unknown package
  name is listed at the end, never fatal.
- **The installer's lists change only when David and Claude decide**, so
  trying apps doesn't bloat it. `pacman.txt` and `aur.txt` are installed;
  `extras.txt` is offered at the end; `my-pc.txt` is only a record, rewritten
  by `dots save`. fish `s` / `r` touch none of them.
- **AUR helper:** paru (`paru-bin`), PKGBUILD review off (David).
- **Login:** ly on tty2. Spare way in: log in on tty1 and
  `start-mango.fish` starts Mango (log in `~/.cache/mango.log`).
- **Keyring:** gnome-keyring, unlocked by ly. Electron and Chromium apps
  don't recognise Mango, so `home/keyring/` gives them
  `--password-store=gnome-libsecret`; without it they forget their logins
  after a reboot. A new app of that kind needs the same.
- **Secrets never go in git.** `secrets-backup` packs them, plus the games
  list and saves, for a USB stick; `install.sh --secrets FILE` restores them.
  Projects go in a second archive as whole folders, `.git` included: simpler
  than working out what is missing from GitHub, and it catches unpushed work.
  Without `--secrets` the installer offers to look on a USB stick (David keeps
  the backup on his Ventoy one), before Syncthing makes a new identity.
  Game saves kept in the Windows registry are not found.

### Mango

- `config.conf` only pulls in `config.d/`. Keys live in `keybinds.conf` and
  nowhere else; the README's key table follows it, and the Super+K cheat
  sheet reads it. A new key needs a name in `describe()` in `rofi-keys.sh`
  (a test checks).
- What starts at login, and why, is in `launch.conf`. Vesktop waits 15
  seconds so the bar and wallpaper get the CPU first. Power profile is always
  `performance`.
- The only always-on polling is the Discord album-art supervisor (every 5 s,
  the tunnel over the internet every 5 min). David was offered dropping the
  tunnel and kept it.
- **Volume** is capped at 100% everywhere, in 5% steps.
- **No program can take Mango's shortcuts** (`allow_shortcuts_inhibit=0`):
  fullscreen Wine games used to block switching workspace. Cost: a virtual
  machine viewer couldn't receive Super+keys.

### Themes

- **Four themes:** Monochrome, Catppuccin, Gruvbox (fixed palettes) and
  Material You (colours from the wallpaper, by Matugen). **Every app follows
  the theme**, GTK and Qt included; browsers and Electron apps other than
  Vesktop only follow dark mode.
- **One mechanism:** one template per app in `themes/templates/`, in
  Matugen's placeholder syntax. Fixed themes fill it with sed from
  `themes/palettes/`, Material You with Matugen. `theme` writes all files or
  none, straight into `~`; the results are never in the repo.
- **Palette names are Matugen's** (`primary`, ...) plus six terminal colours.
  Under Material You red, green and yellow keep their meaning; blue, magenta
  and cyan follow the wallpaper.
- **Gruvbox's accent** moves to the Gruvbox colour nearest the wallpaper
  (`gruvbox.accents`). **Catppuccin** stays calm: Lavender, then Mauve and
  Pink; its bar uses only the accent.
- **Folder icons** take the accent through a small folder of links to
  Papirus. No password needed.
- **GTK, Qt and Kate** pick up a theme only when restarted, on purpose, so
  nothing flashes.
- **Obsidian:** `theme` writes a CSS snippet into every vault; David switches
  it on once per vault.

### Wallpapers

- **awww** draws them, because swaybg can't fade. The fade is drawn on the
  CPU, so it stays short (0.7 s, 30 fps); none at login.
- **Walls live in the repo** (`home/wallpapers/`, one folder per theme) as
  numbered JPGs, at most 1440p: 4K-9K walls made everything slow. `walls`
  tries, adds, removes, tidies and shrinks them.
- **Never put test walls under `~/Pictures/Wallpapers`.** `dots save` adopts
  everything there into the public repo and git keeps it forever (history had
  to be rewritten once). They go in `~/Pictures/new-walls`.
- **Picker** (Super+W): one row of 5 wide previews, the current one centred.

### Waybar

- **Four fixed bars, no style mixing:** *minimal* (default, after David's old
  Polybar), *floating*, *notch* and *islands*. Islands is on probation:
  dropping it is deleting `layouts/islands`.
- **On the bar:** workspaces (always first, never followed by a "|" line; a
  test checks), music, clock with a hover calendar, weather (his town is fine
  in the public repo), volume, Bluetooth, Wi-Fi, tray, bell, power. The notch
  leaves out Bluetooth and Wi-Fi.
- **Not on the bar:** temperature (still defined in `modules.jsonc` for
  later; otherwise only used modules stay there), night light, caffeine, power
  profile, updates, a recording dot.
- **Music buttons**, here and in SwayNC: left previous, middle play/pause,
  right next.
- **Skins** use palette tints, not grey, solid enough to read over bright
  wallpapers.

### SwayNC (quick settings)

- Top right with 12px margins, equal to Mango's outer gap: change both
  together. Pop-up notifications stay solid.
- Tiles: Night light, Caffeine, Silent, VPN, Wi-Fi, Bluetooth, Screenshot,
  Mic off, Ambient. They ask their script for the state when the panel opens,
  so nothing polls.
- **VPN:** Proton's WireGuard files through NetworkManager, never connected
  automatically, no Proton app. DNS priority -50 is needed: without it lookups
  leaked to the UK provider.
- **Mic off** mutes every microphone, also ones plugged in later, and
  survives a reboot. The mic key does the same.
- **Ambient** is David's choice of 70% with Focus on Voice.

### Wi-Fi and Bluetooth panels (`connect-panel`)

- David's idea: a live, phone-style drop-down instead of rofi and nmtui
  menus. Two panels, Wi-Fi (with a Wired card while a cable is in) and
  Bluetooth (with an earbuds card). Mock-ups are in the project files.
- The same key closes it, and so do Esc and a click outside, but not the
  mouse or focus moving away (David found that annoying).
- Everything comes over D-Bus events. Scans run, and budslink is started,
  only while it is open. It stays hidden in the background so it opens fast,
  and restarts itself when its file changes.
- Traps already hit on his PC: a fully transparent GTK window is never drawn,
  so the click-catching backdrop must keep its 1% black; the keyboard mode
  must be EXCLUSIVE, because ON_DEMAND never gets focus on Mango.
- Nothing moves under the mouse: lists keep the order things first showed up
  in while it's open, with room kept for a full page. Bluetooth shows only
  saved devices until "Pair a new device" starts a search.
- The earbuds card is built from whatever budslink reports. It rides out short
  Bluetooth drops, and a battery that doesn't report shows a dash. budslink
  quits once nothing holds it, so after a reopen the card says "Connecting…"
  with its controls greyed until budslink answers (about 8 s on his PC); a
  failed action wakes budslink and retries once.
- Work Wi-Fi and devices that want a PIN typed in are left to
  nm-connection-editor and bluetoothctl.
- It uses nothing else from this repo, so it could become its own project.
- Debugging: `--demo` shows made-up devices, `CONNECT_PANEL_DEBUG=1` prints
  clicks.

### Tools

- **Volume, brightness and mic keys** run `osd` (SwayOSD pop-up). If the
  server isn't running the keys still work, without the pop-up. Brightness
  only changes the laptop screen, not the external monitor.
- **Screen recording:** full screen, asks only about sound. Intel encoder
  first, x264 as the spare; the Radeon can't encode video.
- **Lock and idle:** locks after 5 min, monitor off after 8. That uses
  `wlopm`, because Mango's `disable_monitor` acts like unplugging it. hypridle
  also locks before sleep; Caffeine stops hypridle, so wlogout's Suspend and
  Hibernate lock first themselves.
- **Config menu** (Super+Comma): grouped in sections with icons, because David
  got lost in one flat list. It opens the repo's own file, so an editor can't
  break a link.
- **`cache-clean`** and **`folder-sync`** ask before deleting and have no
  timer. `folder-sync` makes mirrors: a file deleted at home goes from the
  copy too. The `music` preset asks which plugged-in USB and uses its Music
  folder (`usb:Music`); `backup` stays on the one stick.
- **`ytm`** (YouTube Music search in rmpc, `Y`) is on trial. rmpc's own search
  gave plain video titles, no lyrics, and files lost at reboot. Songs are
  temporary (David, 2026-12-23: he wants to try music without keeping it):
  `~/.cache/ytm`, linked as `~/Music/Trying` because mpd only gives cover,
  lyrics and tags for files in its folder, and folder-sync skips links. Opening
  `ytm` deletes the ones no queue or playlist uses; `K` keeps the playing one.
  For speed the first result downloads while the list is open, in two ways at
  once (YouTube refuses the quick one for some songs); measured on his PC. If
  "not a bot" errors come back often, drop one of the two (`WAYS`).
- **`music-queue`** gives rmpc a second queue, since mpd has only one: play an
  album and the shuffle comes back after it.

### Games (`games`)

- An fzf manager around umu-launcher and GE-Proton. Each game is a text file in
  `~/.config/games`, kept out of the public repo.
- **One folder per game:** `~/Games/<slug>` holds the prefix, the saves and the
  game. Moving a game in never moves its prefix or saves.
- Removing deletes a prefix only inside `~/Games`, only when no other game
  uses it.
- **One rendering choice per game:** Auto, OpenGL or Safe mode. FSR, frame
  caps and the like are left out on purpose; the `env` line takes any of them.
- Winetricks is the one inside GE-Proton, so no `winetricks` package.
- gamemode runs as `gamemoded -r`, because `gamemoderun` fails inside umu.
- **It must keep working for friends** who install it with
  `extras/games-install.sh`: `games` may not depend on `dots`, the theme or
  this laptop.

### Graphics

- Intel HD 4400 drives the display. The Radeon HD 8670M (amdgpu) has no
  outputs and draws only for programs run with `gpu`.
- **The Radeon stays powered on** (`system/modprobe.d/amdgpu.conf`, with the
  way to undo it): after a few hours it failed to wake and games silently ran
  on Intel. Costs some idle battery.
- MangoHud always shows 0% load on the Radeon: the chip can't report it.

### Look

- **Font:** FiraMono Nerd Font everywhere, named in app configs, never in
  templates. **Icons** Papirus-Dark, **cursor** Bibata Modern, **GTK**
  adw-gtk3-dark, **Qt** qt6ct.
- **Corners:** 10px windows and panels, 6px buttons inside them. Clear borders
  around panes.
- **One accent colour** (`primary`) marks focus, selection and active buttons;
  Monochrome's is bright white.
- **Light glass, no blur** (weak CPU). Vesktop stays solid.
- **Readable first:** a rofi selection keeps normal text colour, and ox uses
  dark text on the accent, because the other way round had too little
  contrast. The power menu's hover is a deep accent, since a bright one hid
  the icons. Kate's numbers are magenta, so they differ from Gruvbox's
  keywords. kitty is 95% solid, since text was hard to read at 85%.
- **Lock screen:** no text shadows (they lagged).
- **fastfetch:** the braille planet picture is David's pick and the default.
  `f` shows a random one from `fastfetch/ASCII/` (his braille anime art and
  the planet).

### Apps and sound

- `packages/` lists the apps. Main ones: kitty + fish, Luciole (also the
  "Open file" window), Helium, rmpc + mpd, mpv, qimgv, ox, Kate, Obsidian,
  Vesktop, Proton Pass, Syncthing.
- **kitty's remote control stays off:** with it on, any text shown in the
  terminal could start programs.
- **Earbuds in call mode:** when an app opens a mic, the WF-C510 drop to phone
  quality with coarse volume steps, until the app lets go of it. David chose
  this over always using the laptop mic. Having both is impossible on this
  hardware.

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

- `home/<app>/`: one stow package per app, its insides mirror `~`. `home/bin`
  holds the commands, `home/mango/.config/mango/cli/` the small scripts the
  keys run, `home/rofi` the menus.
- `themes/`: `palettes/`, `templates/` (the path is the output path),
  `matugen/config.toml`.
- `system/`: files that go outside `~`; `install.sh` copies them with sudo.
- `packages/`: the four lists above. `extras/`: the `games` installer for
  friends.
- `tests/`: each runs alone (`bash tests/NAME.sh`) with fake programs and a
  throwaway home folder. `dots-test.sh` skips without `stow`.
- `README.md`: the GitHub front page. A new command in `home/bin` needs a row
  in its Tools table.

### How the pieces talk

- **Login:** ly starts Mango, and `launch.conf` starts the rest. Its first line
  hands the display to background services so the portal can find it; the
  portal reads `mango-portals.conf` because the desktop is named `mango`.
- **Bar:** `bar-layout` starts Waybar with the saved layout. A layout includes
  `modules.jsonc` and imports `colors.css`, a skin and `common.css`.
- **SwayNC tiles** run the same scripts as the keys.
- **Theme switch:** `theme` picks the wallpaper, fills the templates, recolours
  the folder icons, then reloads the apps.
- **Wallpaper picker:** `rofi-wallpaper.sh` hands the pick to `wallpaper`,
  which hands it to awww and, when colours follow the wallpaper, runs `theme`.
- **Music:** rmpc controls mpd; mpd-mpris makes mpd visible to the bar, SwayNC
  and the lock screen; mpdscribble (Last.fm) and the Discord status read mpd
  too.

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
  3. Bluetooth panel: earbud noise controls stopped working on
     2026-12-22 (being fixed); pairing a new device not tried yet. Then
     delete rofi-bluetooth.sh (rofi-wifi.sh is gone: Wi-Fi confirmed).
  4. Super+S: drag, click a window (does the box line up with it?), click
     the empty desktop.
  5. Super+V shows copied pictures; picking one pastes it.
  6. Hovering over the clock shows the calendar, scrolling changes month.
  7. Suspend from the power menu wakes up locked, also with Caffeine on.
  8. Left alone, it locks after 5 minutes and the monitor goes off after 8;
     a key brings it back.
  9. Super+K and Super+Comma: columns line up; Enter opens ox, Alt+Enter Kate.
  10. Super+P: the recording plays back fine (Intel encoder).
  11. `secrets-backup` (now with projects) and `folder-sync backup` onto the
      USB stick; `folder-sync music` onto a different USB.
  12. `walls`: previews, add, remove, `walls shrink`.
  13. Balatro through `games` runs on the Radeon (`gpu glxinfo -B` names the
      AMD chip; `journalctl -k -b` shows no "ring gfx test failed"). After
      moving it into one folder: it starts and the progress is there.
  14. After a reboot the Claude app is still logged in, Vesktop opens about
      15 s after login, Discord still shows album covers.
  15. lazygit's colours fit the theme; `tldr tar` downloads and shows its page.
  16. `Y` in rmpc: does `ytm` feel good? Search, Enter, the song is in the
      queue with cover and synced lyrics (seen working 2026-12-23), and Last.fm
      shows it after playing. `K` keeps a song; the others go by themselves.
      First: `sudo pacman -S --needed yt-dlp ffmpeg python-ytmusicapi
      python-mutagen`. If David doesn't like it, delete `ytm`, its test, the
      `Y` and `K` keys and these four packages.
  17. rmpc: b on an album, the shuffle returns by itself when it ends, B
      switches, f shuffles (log out and in first, for the listener).
  Smaller ones, only if he notices something: GIFs staying visible on hover
  in Vesktop's picker, `dots pull` updating `~/Study`, `dots doctor` listing
  something odd, restoring game saves under real Proton.
- **Games for a friend:** the installer was tested only in a container, never
  on a real friend's PC. NVIDIA laptops are untested.
- **Polish:** Material You fixes David will raise; review Catppuccin and
  Gruvbox live; decide whether the islands bar stays.
- **Slow boot:** the built-in touchscreen (USB port 5) sometimes hangs at boot.
  Proposed fix: `usbcore.quirks=04f3:0074:g` on the kernel command line,
  waiting for David's OK.
- **Old repo:** David's public `NotAI-fr/dotfiles` holds PlayStation
  Network tokens; revoke them and make it private.

## 6. Testing rule

Passing tests don't prove the live desktop works. Each pull request says what
Claude checked and how. Anything David hasn't seen working on the real desktop
is listed in section 5 until he confirms it.

## 7. Working rules

- Narrow, clearly scoped changes; preserve uncommitted work; test, and be
  honest about what is unverified.
- Prefer the simplest maintainable solution. No new frameworks, services or
  polling.

## 8. Keeping this file short

- Update it with each change, by editing the line that changed rather than
  adding a dated note under it.
- Write down the decision and the reason. How something works goes in a comment
  in the script; test evidence goes in the pull request.
- Take things out when they stop being true. Git keeps the old versions
  (`git log -p -- PROJECT_CONTEXT.md`); the long one is from 2026-12-22.
