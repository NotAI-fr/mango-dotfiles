# Mango dotfiles

David's Arch Linux desktop on the MangoWC compositor: configs, colour themes
and one install script. `PROJECT_CONTEXT.md` explains every decision and
where each file ends up.

```
mango-dotfiles/
├── README.md            this file
├── PROJECT_CONTEXT.md   the plan, decisions and progress (source of truth)
├── install.sh           sets up a fresh Arch install (try --dry-run first)
├── packages/            pacman.txt and aur.txt: what install.sh installs
├── themes/              palettes (colour lists), templates (one per app), matugen/
├── tests/               test scripts (bash tests/<name>.sh)
└── home/                one folder per app, linked into ~ by GNU Stow
    ├── mango/       window manager: config.d/ (keys, startup, ...) and cli/
    ├── waybar/      top bar: modules.jsonc + layouts/<name>/
    ├── swaync/      notifications + quick-settings panel
    ├── rofi/        launcher look + every rofi-*.sh menu
    ├── hypr/        lock screen + idle timer
    ├── wlogout/     power menu
    ├── kitty/  fish/  starship/  fastfetch/   terminal and shell
    ├── gtk/  qt6ct/  portal/   app look and file dialogs
    ├── rmpc/  mpd/  mpv/   music and video
    ├── ox/  luciole/   editor, file manager
    ├── bin/         your commands: dots, theme, wallpaper, bar-layout, folder-sync
    ├── folder-sync/ your saved folder-sync presets
    ├── keyring/     tells Helium, Vesktop, Proton Pass to keep logins in the keyring
    └── wallpapers/  wallpapers, one folder per theme
```

Inside `home/<app>/` a file sits at the path it gets in your home folder:
`home/kitty/.config/kitty/kitty.conf` becomes `~/.config/kitty/kitty.conf`,
a link back into this repo, so editing either edits both.

Where scripts live: commands you type are in `home/bin/`, rofi menus in
`home/rofi/`, and helpers for one app stay with that app (Mango's in
`home/mango/.config/mango/cli/`).

## Saving and undoing: `dots`

- `dots status` shows what changed since the last save, and new files it will add.
- `dots save` adds new files you dropped into a managed folder (a script in `~/.local/bin`, a wallpaper, a config), then saves everything and uploads it. It also handles deletions: a file you delete in ~ can be deleted from the repo too (it asks), and links left pointing at deleted files are removed.
- `dots undo` lets you pick changed files and puts them back as they were at the last save; `dots undo --all` puts back everything.
- `dots pull` (or `dots sync`) brings in changes made somewhere else, such as a file edited on GitHub's website. It refuses while you have unsaved changes (save or undo them first), then links new files into ~, removes links to deleted ones, re-applies the theme if colours changed, reloads the desktop if Mango, Waybar or SwayNC settings changed, and tells you the install command for any new apps in the package lists.
- Every save is kept by git, so nothing you change through the links is lost for good.

What `dots save` does not cover, so a new PC is complete:

- **New apps:** add each package you install for good to `packages/pacman.txt` or `packages/aur.txt`.
- **A config for a new app:** make a folder for it in `home/` (laid out like your home folder) and run `dots save`; only folders the repo already looks after are picked up by themselves.
- **Secrets** (Syncthing's identity, the Last.fm login): run `secrets-backup /path/to/usb` now and then; `install.sh --secrets` puts them back.

## Install

On a fresh minimal Arch install with a sudo user:

```
git clone https://github.com/NotAI-fr/mango-dotfiles ~/mango-dotfiles
cd ~/mango-dotfiles
./install.sh --dry-run   # shows everything, changes nothing
./install.sh
```

Then reboot and log in on the first text screen: Mango starts by itself.
Keep the repo in `~/mango-dotfiles`; your configs link into it.
