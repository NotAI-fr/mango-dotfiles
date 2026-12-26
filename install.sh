#!/usr/bin/env bash
# install.sh: turn a fresh, minimal Arch install into the Mango desktop.
#
#   ./install.sh            install everything
#   ./install.sh --dry-run  only show what would happen; changes nothing
#   ./install.sh --secrets FILE
#                           also put back Syncthing's identity, the
#                           mpdscribble login, the Proton VPN server files
#                           and your games list and saves from FILE, made on the old
#                           computer by `secrets-backup` (both options mix).
#                           Without it, step 6 offers to look on a USB stick.
#
# Run it as your normal user (not root), from the cloned repo. It asks for
# your password (sudo) when it installs packages. It is safe to run again:
# every step skips what is already done.
#
# Keep the repo where you cloned it (for example ~/mango-dotfiles): your
# configs become links pointing into it, so moving it breaks them.
#
# The steps:
#   1. Official packages from packages/pacman.txt, with pacman.
#   2. paru, the helper that builds AUR packages, if it is missing.
#   3. AUR packages from packages/aur.txt, with paru, after showing the list.
#   4. Link every config into your home folder with GNU Stow.
#   5. Colours (`theme`), and the GTK theme, icons, cursor and font.
#   6. Your saved private files (only with --secrets), the background
#      services (network, Bluetooth, power profiles, sound, mpd, Syncthing,
#      mpdscribble), the Radeon kept powered on, and your own tools: juice-lyrics, the Discord music
#      status with album art, and `study` (from your private Study repo).
#   7. fish as your shell, and ly as the login screen (tty1 still works too).
# Last, it lists the extra apps from packages/extras.txt and you pick some or none.

set -euo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)

usage="usage: $0 [--dry-run] [--secrets FILE]"
dry_run=false
secrets=""
while (($#)); do
    case $1 in
        --dry-run) dry_run=true ;;
        --secrets)
            [[ -n ${2:-} ]] || { echo "$usage" >&2; exit 1; }
            secrets=$(readlink -f "$2")
            shift
            ;;
        *) echo "$usage" >&2; exit 1 ;;
    esac
    shift
done
if [[ -n $secrets && ! -f $secrets ]]; then
    echo "No such file: $secrets" >&2
    exit 1
fi

not_found=() # package names nobody could find, listed at the end
notes=()     # warnings, repeated at the end so they aren't missed

step() { printf '\n==> %s\n' "$*"; }
info() { printf '    %s\n' "$*"; }
warn() { printf '    WARNING: %s\n' "$*"; notes+=("$*"); }

# Every command that changes the system goes through `run`. In a dry run it is
# only printed. Read-only checks (is this installed? is that file in the way?)
# run for real in both modes, so a dry run still finds problems.
run() {
    if $dry_run; then
        printf '    would run:'
        printf ' %q' "$@"
        printf '\n'
    else
        "$@"
    fi
}

# Print a package list file without comments and blank lines.
read_list() { sed -e 's/#.*//' -e 's/[[:space:]]//g' -e '/^$/d' "$1"; }

if [[ $(id -u) -eq 0 ]]; then
    echo "Run this as your normal user, not as root. It uses sudo when needed." >&2
    exit 1
fi
if ! command -v pacman >/dev/null; then
    echo "pacman not found: this script is for Arch Linux." >&2
    exit 1
fi
if $dry_run; then
    echo "DRY RUN: nothing will be changed. 'would run' lines show what a real run does."
fi

# ---------------------------------------------------------------------------
step "1/7 Official packages (packages/pacman.txt)"

# Update the whole system first. This also refreshes pacman's package lists,
# so the name check below is up to date. (Never refresh the lists without
# updating: Arch doesn't support mixing old and new packages.)
run sudo pacman -Syu

mapfile -t wanted < <(read_list "$repo/packages/pacman.txt")
official=()
for_paru=() # names pacman doesn't know; paru gets a go at them in step 3
if ! pacman -Si pacman >/dev/null 2>&1; then
    # pacman doesn't even know itself: its package lists are missing.
    if ! $dry_run; then
        echo "    pacman's package lists are empty. Check the internet connection" >&2
        echo "    and try 'sudo pacman -Syu' by hand." >&2
        exit 1
    fi
    warn "pacman's package lists are empty here, so names can't be checked in a dry run (a real run refreshes them first)."
    official=("${wanted[@]}")
else
    for pkg in "${wanted[@]}"; do
        if pacman -Si "$pkg" >/dev/null 2>&1; then
            official+=("$pkg")
        else
            for_paru+=("$pkg")
        fi
    done
fi
if ((${#for_paru[@]})); then
    warn "Not in the official repos, trying them with paru instead: ${for_paru[*]}"
fi
# --needed skips packages that are already installed.
if ((${#official[@]})); then
    run sudo pacman -S --needed "${official[@]}"
fi

# ---------------------------------------------------------------------------
step "2/7 AUR helper (paru)"

# paru, because it is the most widely used helper. Its settings are in
# home/paru/ (stowed in step 4): they skip the build-file (PKGBUILD) review
# David found noisy, so from then on AUR builds don't stop to show diffs. paru-bin is the ready-made version:
# no 15-minute compile on the ThinkPad.
if command -v paru >/dev/null; then
    info "paru is already installed."
else
    build_dir="${TMPDIR:-/tmp}/paru-bin-build"
    run rm -rf "$build_dir"
    run git clone https://aur.archlinux.org/paru-bin.git "$build_dir"
    run env -C "$build_dir" makepkg -si --noconfirm
    run rm -rf "$build_dir"
fi

# ---------------------------------------------------------------------------
step "3/7 AUR packages (packages/aur.txt)"

mapfile -t aur_wanted < <(read_list "$repo/packages/aur.txt")
aur_wanted+=("${for_paru[@]}")

to_build=()
for pkg in "${aur_wanted[@]}"; do
    pacman -Q "$pkg" >/dev/null 2>&1 || to_build+=("$pkg")
done

if command -v paru >/dev/null; then
    checked=()
    for pkg in "${to_build[@]}"; do
        if paru -Si "$pkg" >/dev/null 2>&1; then
            checked+=("$pkg")
        else
            not_found+=("$pkg")
        fi
    done
    to_build=("${checked[@]}")
else
    info "(paru isn't installed yet, so these names can't be checked in a dry run.)"
fi

if ((${#to_build[@]} == 0)); then
    if ((${#not_found[@]})); then
        info "Nothing to build: the rest is installed, but ${#not_found[@]} name(s) were not found (see the summary)."
    else
        info "Nothing to build: everything in the list is installed."
    fi
else
    info "These will be downloaded and built on this computer:"
    printf '      %s\n' "${to_build[@]}"
    info "On a first install paru may show each build file (PKGBUILD) first: read or press q, then confirm."
    if $dry_run; then
        run paru -S --needed "${to_build[@]}"
    else
        read -rp "    Build them now? [Y/n] " answer
        if [[ $answer == [nN]* ]]; then
            warn "AUR packages skipped. Run the script again to build them."
        else
            paru -S --needed "${to_build[@]}"
        fi
    fi
fi

# ---------------------------------------------------------------------------
step "4/7 Link the configs into $HOME (GNU Stow)"

# The usual home folders (Music for mpd, Pictures for screenshots and wallpapers).
run xdg-user-dirs-update
run mkdir -p "$HOME/.config/mpd/playlists"

# Every folder in home/ is a stow package: one per app, laid out like your
# home folder.
packages=()
for dir in "$repo"/home/*/; do
    packages+=("$(basename "$dir")")
done
info "Packages: ${packages[*]}"

# --no-folding links single files, never whole folders, so files apps write
# for themselves stay out of the repo. --restow also removes links to files
# that have since been deleted from the repo.
stow_args=(--no-folding --restow --dir "$repo/home" --target "$HOME")

if ! command -v stow >/dev/null; then
    info "(stow isn't installed yet, so files in the way can't be checked in a dry run.)"
    run stow "${stow_args[@]}" "${packages[@]}"
# Try it first without touching anything. Stow refuses to replace a real
# file with a link, and so does this script: you decide what happens to it.
elif ! conflicts=$(stow --simulate "${stow_args[@]}" "${packages[@]}" 2>&1); then
    echo
    echo "    These files in your home folder are in the way (stow's words below):"
    printf '%s\n' "$conflicts" | sed 's/^/      /'
    echo "    Nothing was linked. Move each file somewhere safe (or delete it if you"
    echo "    don't need it), then run this script again."
    if ! $dry_run; then
        exit 1
    fi
    warn "Files in the way (see above): a real run would stop here."
else
    run stow "${stow_args[@]}" "${packages[@]}"
fi

# ---------------------------------------------------------------------------
step "5/7 Colours, icons, cursor and font"

# The theme script writes every app's colours file. On a re-run, keep the
# theme you picked rather than going back to Monochrome.
theme="$repo/home/bin/.local/bin/theme"
if [[ -f $HOME/.config/current-theme ]]; then
    run "$theme" "$(<"$HOME/.config/current-theme")"
else
    run "$theme" monochrome
fi

# GTK apps on Wayland read these settings, not settings.ini.
gset() {
    run gsettings set org.gnome.desktop.interface "$1" "$2" ||
        warn "Could not set GTK setting $1 (run the script again from inside Mango)."
}
gset gtk-theme 'adw-gtk3-dark'
gset color-scheme 'prefer-dark'
gset icon-theme 'Papirus-Dark'
gset cursor-theme 'Bibata-Modern-Classic'
gset cursor-size 24
gset font-name 'FiraMono Nerd Font 10'
gset monospace-font-name 'FiraMono Nerd Font 10'

# Folder icon colours need nothing here: the theme script above sets them
# (in ~/.local/share/icons, so no password is needed).

# Kate picks its own colours (Breeze) unless told to use the Mango ones the
# theme script writes. katerc is Kate's own file (it keeps sessions and
# window sizes there), so only these three settings are set, not the file.
if command -v kwriteconfig6 >/dev/null; then
    run kwriteconfig6 --file katerc --group "KTextEditor Renderer" --key "Auto Color Theme Selection" false
    run kwriteconfig6 --file katerc --group "KTextEditor Renderer" --key "Color Theme" Mango
    run kwriteconfig6 --file katerc --group UiSettings --key ColorScheme Mango
else
    warn "kwriteconfig6 is missing, so Kate keeps its own colours (Settings > Color Scheme: Mango)."
fi

# ---------------------------------------------------------------------------
step "6/7 Private files, background services and your own tools"

# Syncthing's identity and the mpdscribble login are secrets, so they are not
# in the repo. `secrets-backup` packed them on the old computer; put them back
# before the services start, so Syncthing comes up as the same device instead
# of making a new identity. Files already here are never overwritten, so this
# is safe to run again.
# The VPN files are set up in NetworkManager the first time you press the VPN
# button (`vpn on`), since NetworkManager may only start after a reboot.
secret_paths='^(\.local/state/syncthing/(cert|key|https-cert|https-key)\.pem|\.local/state/syncthing/config\.xml|\.config/mpdscribble/mpdscribble\.conf|\.local/share/vpn/[A-Za-z0-9-]+\.conf)$'
# The games list, and game saves: only in a normal (not hidden) folder, inside
# a prefix's C:/users or a folder with one of the names `games` looks for.
game_paths='^(\.config/games/[^/]+\.conf|\.local/share/applications/games-[^/]+\.desktop|\.local/state/games/[^/]+\.played)$'
save_paths='^[^./][^/]*/(.+/)?(drive_c/users|saves?|saved|save ?games?|saved ?games|save ?data|preferences|profiles|user ?data)/.+'
# Your projects, which `secrets-backup` packs into projects.tar.gz next to it.
project_paths='^(Projects|Study|claude-workspace|Documents/claude-notes|\.config/999|\.local/share/999|\.usha|\.claude/projects/[^/]+/memory|\.android|\.ssh|\.gnupg)/|\.(jks|keystore|p12|pfx)$'
# Look for the newest secrets.tar.gz on the USB sticks that are plugged in, at
# the top or one folder down. A stick that isn't open yet is opened read-only
# in $stick; it is closed again after the restore.
stick=""
find_backup() {
    local hotplug dev fs dir
    while read -r hotplug dev fs; do
        [[ $hotplug == 1 && -n $fs ]] || continue
        dir=$(findmnt -nfo TARGET "$dev" || true)
        if [[ -z $dir ]]; then
            stick=$(mktemp -d)
            dir=$stick
            sudo mount -o ro "$dev" "$stick" 2>/dev/null </dev/null || { close_stick; continue; }
        fi
        secrets=$(find "$dir" -maxdepth 2 -name secrets.tar.gz -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2-)
        [[ -n $secrets ]] && return 0
        close_stick
    done < <(lsblk -rnpo HOTPLUG,PATH,FSTYPE)
    return 1
}
close_stick() {
    [[ -n $stick ]] || return 0
    mountpoint -q "$stick" && sudo umount "$stick"
    rmdir "$stick" || true
    stick=""
}
# Asked here and not at the very end: once Syncthing has started it has made
# itself a new identity, and the old one would no longer be put back.
if [[ -z $secrets ]] && ! $dry_run; then
    while read -rp "    Put your backup back from a USB stick? Plug it in and type y, or Enter to skip: " answer &&
        [[ $answer == [yY]* ]]; do
        find_backup && break
        info "No secrets.tar.gz on any USB stick I can see."
    done
fi
if [[ -z $secrets ]]; then
    info "No --secrets file given: Syncthing starts as a new device and"
    info "mpdscribble stays off. Run again with --secrets FILE to put them back."
elif ! listing=$(tar -tzf "$secrets" --quoting-style=literal 2>/dev/null); then
    warn "Did not restore $secrets: it is not a readable .tar.gz archive."
elif unexpected=$(grep -aEv "$secret_paths|$game_paths" <<<"$listing" | grep -aEiv "$save_paths"); then
    # Only the files secrets-backup writes are accepted, so a wrong or
    # damaged archive can't scatter files around your home folder.
    warn "Did not restore $secrets: it holds files secrets-backup never writes: $(echo "$unexpected" | head -3 | tr '\n' ' ')"
else
    info "Restoring from $secrets:"
    grep -aE "$secret_paths|$game_paths" <<<"$listing" | sed 's/^/      ~\//' || true
    info "and $(grep -aEic "$save_paths" <<<"$listing" || true) game save files (games themselves: download again, then \`games install\` or \`games add\` with the same name)"
    # ~/.cache/mpdscribble holds mpdscribble's offline journal (its config
    # points there; it can't write to /var/cache as you).
    run mkdir -p "$HOME/.local/state/syncthing" "$HOME/.config/mpdscribble" "$HOME/.cache/mpdscribble" "$HOME/.local/share/vpn"
    run chmod 700 "$HOME/.local/state/syncthing" "$HOME/.config/mpdscribble" "$HOME/.local/share/vpn"
    run tar -xzf "$secrets" -C "$HOME" --skip-old-files --no-same-owner
    while IFS= read -r path; do
        run chmod 600 "$HOME/$path"
    done < <(grep -aE "$secret_paths" <<<"$listing" || true)

    projects="$(dirname "$secrets")/projects.tar.gz"
    if [[ ! -f $projects ]]; then
        info "No projects.tar.gz next to it, so no projects to put back."
    elif ! listing=$(tar -tzf "$projects" --quoting-style=literal 2>/dev/null); then
        warn "Did not restore $projects: it is not a readable .tar.gz archive."
    elif unexpected=$(grep -aEiv "$project_paths" <<<"$listing"); then
        warn "Did not restore $projects: it holds files secrets-backup never writes: $(head -3 <<<"$unexpected" | tr '\n' ' ')"
    else
        info "Restoring your projects from $projects"
        run tar -xzf "$projects" -C "$HOME" --skip-old-files --no-same-owner ||
            warn "Some project files could not be put back."
    fi
fi
close_stick

run sudo systemctl enable --now bluetooth.service ||
    warn "Could not turn on Bluetooth."

# Power profiles: Mango asks for "performance" at login (launch.conf).
run sudo systemctl enable --now power-profiles-daemon.service ||
    warn "Could not turn on power profiles."

# Keep the Radeon powered on (system/modprobe.d/amdgpu.conf says why). amdgpu
# loads from the boot image, so that is rebuilt too; both only when the file
# is new or changed. It takes effect after a reboot.
amdgpu_conf=/etc/modprobe.d/amdgpu.conf
if cmp -s "$repo/system/modprobe.d/amdgpu.conf" "$amdgpu_conf"; then
    info "The Radeon is already set to stay on."
elif run sudo install -Dm644 "$repo/system/modprobe.d/amdgpu.conf" "$amdgpu_conf" &&
    run sudo mkinitcpio -P; then
    warn "The Radeon stays on after a reboot."
else
    warn "Could not set the Radeon to stay on (system/modprobe.d/amdgpu.conf)."
fi

# ThinkPad S440 only: its built-in touchscreen fails at boot and the kernel
# retries it for minutes, holding up the disk and the USB keyboard and mouse.
# A udev rule turns its USB port off; a mkinitcpio drop-in puts the rule in the
# boot image so it acts early. Both files say more. Takes effect after a reboot.
if [[ $(cat /sys/class/dmi/id/product_version 2>/dev/null) == *S440* ]]; then
    touch_rule=/etc/udev/rules.d/50-no-touchscreen.rules
    touch_conf=/etc/mkinitcpio.conf.d/no-touchscreen.conf
    if cmp -s "$repo/system/udev/rules.d/50-no-touchscreen.rules" "$touch_rule" &&
        cmp -s "$repo/system/mkinitcpio.conf.d/no-touchscreen.conf" "$touch_conf"; then
        info "The touchscreen is already switched off."
    elif run sudo install -Dm644 "$repo/system/udev/rules.d/50-no-touchscreen.rules" "$touch_rule" &&
        run sudo install -Dm644 "$repo/system/mkinitcpio.conf.d/no-touchscreen.conf" "$touch_conf" &&
        run sudo mkinitcpio -P; then
        warn "The touchscreen is switched off after a reboot."
    else
        warn "Could not switch the touchscreen off (system/udev/rules.d/50-no-touchscreen.rules)."
    fi
fi

# NetworkManager runs Wi-Fi (the Super+Shift+W panel talks to it). If the network
# was set up another way during the Arch install, turning NetworkManager on
# now could cut the connection mid-install, so it only starts after a reboot.
if systemctl is-enabled --quiet NetworkManager.service 2>/dev/null; then
    info "NetworkManager is already on."
else
    run sudo systemctl enable NetworkManager.service
    warn "NetworkManager starts after a reboot. If the Arch install set up iwd or systemd-networkd, turn those off so they don't fight: sudo systemctl disable iwd systemd-networkd"
fi

# Sound (normally on already; this just makes sure), the music server rmpc
# talks to, and Syncthing. These run as you, not as root.
run systemctl --user enable pipewire.socket pipewire-pulse.socket wireplumber.service ||
    warn "Could not turn on the sound services."
run systemctl --user enable --now mpd.service syncthing.service ||
    warn "Could not turn on mpd and Syncthing."

# Your own tools, which no package provides:
#   - juice-lyrics (and its `999` command), from your GitHub, with pipx.
#   - mpd-discord-rpc with album art: the AUR package gives the service; the
#     program itself is built from the same upstream release with the art
#     patch (home/discord-rpc/.local/libexec/mpd-discord-rpc-embedded-art),
#     into ~/.local/bin. The service runs it through supervisor.py there,
#     which also starts the art server and a cloudflared tunnel.
if command -v pipx >/dev/null || $dry_run; then
    if [[ -e $HOME/.local/share/pipx/venvs/juice-wrld-lyrics ]]; then
        info "juice-lyrics is already installed."
    else
        run pipx install "git+https://github.com/NotAI-fr/juice-lyrics.git@v2.0.0b3" ||
            warn "Could not install juice-lyrics (pipx install git+https://github.com/NotAI-fr/juice-lyrics.git)."
    fi
fi
rpc_src="$HOME/.local/share/src/mpd-discord-rpc-embedded-art"
rpc_patch="$repo/home/discord-rpc/.local/libexec/mpd-discord-rpc-embedded-art/patch_source.py"
if [[ -x $HOME/.local/bin/mpd-discord-rpc ]]; then
    info "The patched mpd-discord-rpc is already built."
else
    [[ -d $rpc_src ]] ||
        run git clone --depth 1 --branch v1.11.0 https://github.com/JakeStanger/mpd-discord-rpc.git "$rpc_src"
    if $dry_run; then
        run python3 "$rpc_patch" "$rpc_src/src/main.rs"
        run cargo build --release --manifest-path "$rpc_src/Cargo.toml"
        run install -Dm755 "$rpc_src/target/release/mpd-discord-rpc" "$HOME/.local/bin/mpd-discord-rpc"
    elif [[ -f $rpc_src/src/main.rs ]] && python3 "$rpc_patch" "$rpc_src/src/main.rs" &&
        run cargo build --release --manifest-path "$rpc_src/Cargo.toml" &&
        run install -Dm755 "$rpc_src/target/release/mpd-discord-rpc" "$HOME/.local/bin/mpd-discord-rpc"; then
        info "Built the patched mpd-discord-rpc."
    else
        warn "Could not build the patched mpd-discord-rpc (see $rpc_src); Discord shows no album art until it is built."
    fi
fi
if [[ -x $HOME/.local/bin/mpd-discord-rpc ]] || $dry_run; then
    run systemctl --user enable --now mpd-discord-rpc.service ||
        warn "Could not turn on mpd-discord-rpc."
fi

# study, your flashcard app. It lives in your private Study repo (~/Study),
# next to the cards and notes it reads, and keeps itself in sync with GitHub.
# Here it is only downloaded (that needs `gh auth login` first). The `study`
# command is a two-line script in home/bin, linked with the rest in step 4,
# that runs ~/Study/study.py. Its menus need fzf; Ctrl-O in its notes opens Obsidian.
study_dir="$HOME/Study"
if [[ -d $study_dir/.git ]]; then
    info "Your Study repo is already in ~/Study."
elif gh auth status >/dev/null 2>&1 || $dry_run; then
    run gh repo clone NotAI-fr/Study "$study_dir" ||
        warn "Could not download your Study repo (gh repo clone NotAI-fr/Study ~/Study)."
else
    warn "study is not set up: sign in with \`gh auth login\`, then run install.sh again."
fi

# mpdscribble sends what you play to Last.fm. It needs the login from the
# secrets file; without it it would only fail at every login.
if [[ -f $HOME/.config/mpdscribble/mpdscribble.conf ]] ||
    { [[ -n $secrets ]] && $dry_run; }; then
    run systemctl --user enable --now mpdscribble.service ||
        warn "Could not turn on mpdscribble."
else
    info "mpdscribble stays off: no ~/.config/mpdscribble/mpdscribble.conf."
fi

# ---------------------------------------------------------------------------
step "7/7 Shell and login"

# Use fish's path exactly as /etc/shells lists it (chsh only accepts those).
# On Arch /usr/sbin is a link to /usr/bin, so `command -v` can say /usr/sbin.
fish_path=$(grep -m1 -x '/usr/bin/fish' /etc/shells 2>/dev/null ||
    grep -m1 '/fish$' /etc/shells 2>/dev/null || echo /usr/bin/fish)
if [[ $(getent passwd "$(id -un)" | cut -d: -f7) == "$fish_path" ]]; then
    info "fish is already your shell."
else
    run chsh -s "$fish_path"
fi
# The login screen: ly, on the second text screen (tty2). ly takes that
# screen over, so its plain text login (getty) is switched off there, as ly's
# own instructions say; otherwise both fight over it. Not started now (that
# would jump to the login screen mid-install): it comes up at the next boot.
# Pick "Mango" in ly. If ly ever breaks, Ctrl+Alt+F1 still gives the plain
# login, and logging in there starts Mango too (start-mango.fish).
if systemctl is-enabled --quiet ly@tty2.service 2>/dev/null; then
    info "ly (the login screen) is already on."
else
    run sudo systemctl disable getty@tty2.service ||
        warn "Could not switch off the text login on tty2."
    run sudo systemctl enable ly@tty2.service ||
        warn "Could not turn on ly. Log in on tty1 instead and Mango starts."
fi

# ---------------------------------------------------------------------------
step "Extra apps (packages/extras.txt)"

# Last on purpose: the desktop is already set up, so nothing here can stop it.
extras=()
while read -r pkg about; do
    [[ -z $pkg || $pkg == \#* ]] && continue
    pacman -Q "$pkg" >/dev/null 2>&1 && continue
    extras+=("$pkg")
    printf '    %2d) %-20s %s\n' "${#extras[@]}" "$pkg" "${about#\# }"
done <"$repo/packages/extras.txt"

if ((${#extras[@]} == 0)); then
    info "You already have all of them."
elif $dry_run; then
    info "A real run asks which of these to install."
else
    read -rp "    Which ones? Numbers with spaces (1 3), a for all, Enter for none: " answer || true
    picked=()
    if [[ $answer == [aA]* ]]; then
        picked=("${extras[@]}")
    else
        for number in ${answer//,/ }; do
            if [[ $number =~ ^[1-9][0-9]?$ ]] && ((number <= ${#extras[@]})); then
                picked+=("${extras[number - 1]}")
            else
                warn "Extra apps: there is no number '$number'. Run the script again to pick more."
            fi
        done
    fi
    if ((${#picked[@]})); then
        paru -S --needed "${picked[@]}" ||
            warn "Some extra apps did not install. Try: paru -S --needed ${picked[*]}"
    fi
fi

# ---------------------------------------------------------------------------
step "Summary"

if ((${#not_found[@]})); then
    echo "    These packages were not found. Fix the names in packages/aur.txt"
    echo "    (or install them another way), then run the script again:"
    printf '      %s\n' "${not_found[@]}"
fi
for note in "${notes[@]}"; do
    info "- $note"
done
if $dry_run; then
    echo "    Dry run finished. Nothing was changed."
else
    echo "    Done. Reboot, log in at the ly screen (session: Mango), and Mango starts."
fi
