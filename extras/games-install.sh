#!/usr/bin/env bash
# games-install.sh: put `games` (a small manager for Windows games, played
# through umu and Proton) on another Arch Linux PC, for example a friend's.
#
# Paste this into a terminal, as your normal user (not root):
#
#   curl -fsSL https://raw.githubusercontent.com/NotAI-fr/mango-dotfiles/main/extras/games-install.sh -o /tmp/games-install.sh
#   bash /tmp/games-install.sh
#
# (Two lines so it works in any shell, fish included; fish can't do bash <(...).)
#
# It asks for your password once (to install packages), then copies two
# small scripts to ~/.local/bin:
#   games      the game manager itself (type `games`)
#   pick-file  opens your desktop's "Open file" window when games asks for a file
# and, if you have no MangoHud settings yet, a MangoHud.conf (the in-game
# overlay: FPS, CPU/GPU load and temperatures, Right Shift + F12 hides it).
#
# To update later, pick "Check for updates" in games (or run this again).
# Run it with --remove (bash /tmp/games-install.sh --remove) to take the
# two scripts away again (your games, their saves and settings stay).
#
# Packages it installs (official Arch repos, nothing from the AUR):
#   umu-launcher    runs Windows games through Proton without Steam
#                   (it's in Arch's "multilib" repo, which is off on a fresh
#                   Arch; the installer offers to switch it on)
#   fzf             the searchable list you pick from
#   gamemode        keeps the CPU at full speed while a game runs
#   mangohud        the in-game overlay
#   python-gobject  lets pick-file talk to the desktop's file window
# Proton GE (the Wine that runs the games) and winetricks (fixes for games
# that miss a Windows part) aren't packages: umu downloads Proton GE when the
# first game starts and keeps it up to date, and winetricks comes inside it.

set -euo pipefail

src=${GAMES_SRC:-https://raw.githubusercontent.com/NotAI-fr/mango-dotfiles/main}
bin=$HOME/.local/bin
hud=${XDG_CONFIG_HOME:-$HOME/.config}/MangoHud/MangoHud.conf
packages=(umu-launcher fzf gamemode mangohud python-gobject)

say() { printf '%s\n' "$*"; }
die() { printf 'games-install: %s\n' "$*" >&2; exit 1; }

[[ $EUID -ne 0 ]] || die "run this as your normal user, not as root (it asks for the password itself)"

update=""
[[ ${1:-} == --update ]] && update=1   # games' "Check for updates" runs it like this

if [[ ${1:-} == --remove ]]; then
    rm -f -- "$bin/games" "$bin/pick-file"
    say "Removed games and pick-file from $bin."
    say "Your games are untouched: ~/Games (prefixes and saves), ~/.config/games (settings),"
    say "and their app launcher entries (~/.local/share/applications/games-*.desktop)."
    exit 0
fi

command -v pacman >/dev/null || die "this installer is for Arch Linux (and Arch-based systems like EndeavourOS or CachyOS). Elsewhere, install ${packages[*]} yourself and copy home/bin/.local/bin/games and pick-file from the repo."
command -v curl >/dev/null || die "curl is missing: sudo pacman -S curl"

say "1. Packages: ${packages[*]}"
# pacman -T lists the ones not installed yet, so the password is only
# asked for when something is missing.
missing=$(pacman -T "${packages[@]}" 2>/dev/null || true)
if [[ -z $missing ]]; then
    say "   All there."
elif [[ -n ${GAMES_SKIP_PACMAN:-} ]]; then
    say "   (skipped: $missing)"
else
    pacman_conf=${PACMAN_CONF:-/etc/pacman.conf}
    if [[ " $missing " == *" umu-launcher "* ]] && ! pacman -Si umu-launcher >/dev/null 2>&1; then
        # umu-launcher lives in multilib (Arch's repo for games and 32-bit
        # programs). pacman.conf ships with it written in but commented out.
        say "   umu-launcher is in Arch's \"multilib\" repo, which is switched off on this PC."
        if grep -qx '#\[multilib\]' "$pacman_conf" &&
            { read -rp "   Switch it on now (edits $pacman_conf, then updates the system)? [Y/n] " answer || answer=n
              [[ -z $answer || $answer == [yY]* ]]; }; then
            # Uncomment [multilib] and the Include line under it.
            sudo sed -i '/^#\[multilib\]$/{s/^#//;n;s/^#//}' "$pacman_conf"
            grep -qx '\[multilib\]' "$pacman_conf" || die "couldn't switch multilib on; see the steps at https://wiki.archlinux.org/title/Official_repositories#multilib"
            # -Syu, not -Sy: on Arch, new packages go with a full update.
            # shellcheck disable=SC2086  # one package name per word
            sudo pacman -Syu --needed $missing
        else
            say ""
            say "Switch it on yourself, then run this installer again:"
            say "  1. sudo nano $pacman_conf"
            say "  2. remove the # in front of these two lines:"
            say "       #[multilib]"
            say "       #Include = /etc/pacman.d/mirrorlist"
            say "  3. save (Ctrl+O, Enter, Ctrl+X), then: sudo pacman -Syu"
            exit 1
        fi
    else
        # shellcheck disable=SC2086  # one package name per word
        sudo pacman -S --needed $missing
    fi
fi

# Download into a temporary folder first, so a broken download never
# replaces a working copy.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fetch() {   # fetch REPO_PATH FILE
    curl -fsSL "$src/$1" -o "$tmp/$2" || die "couldn't download $2 (no internet?)"
    [[ -s $tmp/$2 ]] || die "the download of $2 came back empty"
}

say "2. Scripts in $bin"
fetch home/bin/.local/bin/games games
fetch home/bin/.local/bin/pick-file pick-file
[[ $(head -n1 "$tmp/games") == *bash* ]] || die "the downloaded games doesn't look like a script"
mkdir -p "$bin"
install -m 755 "$tmp/games" "$bin/games"
install -m 755 "$tmp/pick-file" "$bin/pick-file"
say "   games and pick-file installed."

say "3. MangoHud settings"
if [[ -e $hud ]]; then
    say "   You already have $hud; left it as it is."
else
    fetch home/mangohud/.config/MangoHud/MangoHud.conf MangoHud.conf
    mkdir -p "$(dirname "$hud")"
    install -m 644 "$tmp/MangoHud.conf" "$hud"
    say "   Added $hud (a thin strip across the top; Right Shift + F12 hides it)."
fi

[[ -z $update ]] || exit 0

say ""
say "Done. Start it with: games"
if [[ :$PATH: != *":$bin:"* ]]; then
    say ""
    say "Your terminal doesn't look in $bin yet, so \`games\` won't be found. Fix it once:"
    case ${SHELL##*/} in
        fish) say "  fish_add_path ~/.local/bin" ;;
        zsh) say "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc   (then open a new terminal)" ;;
        *) say "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc   (then open a new terminal)" ;;
    esac
fi
say ""
say "How it works: games installs or adds a game, then it shows up in your app menu."
say "The first game you start downloads Proton GE (about 1 GB), so that one takes a while."
say "Proton GE keeps itself up to date; \"Check for updates\" in games also tidies old"
say "versions away and updates games itself. A game that won't run: Ctrl-E, Rendering."
say "Each game lives in its own folder in ~/Games. \`games --help\` lists everything."
