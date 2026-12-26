#!/usr/bin/env bash
# shellcheck disable=SC2016  # the fakes are single-quoted code on purpose
# Checks install.sh against a throwaway home folder.
# Run from anywhere:  bash tests/install-test.sh   (needs GNU Stow installed)
#
# pacman, paru, sudo, systemctl, gsettings, chsh and the rest are replaced by
# fakes that only write down how they were called, so nothing is installed or
# switched on. Stow and the theme script are real. This proves the script's
# logic (what it runs, in which order, what it skips, when it stops); it does
# NOT prove a real install on Arch works.

set -uo pipefail

# Never reach the real desktop: with no Wayland display, `wallpaper` starts no
# awww. (Before this, every run left wallpaper programs drawing test
# wallpapers, gruvbox ones included, over the real one.)
unset WAYLAND_DISPLAY DISPLAY

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

if ! command -v stow >/dev/null; then
    echo "skip: stow not installed"
    exit 0
fi

repo_before=$(git -C "$repo" status --porcelain --ignored)
passes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }
logged() { grep -qF -- "$1" "$FAKE_LOG"; }
said() { grep -qF -- "$1" "$out"; }

# --- Fakes ------------------------------------------------------------------
# Official repo: every name in pacman.txt except "rmpc" (to test the hand-over
# to paru). The AUR: everything except "budslink-git" (to test "not found").
# "Installed" packages are lines in $FAKE_STATE/installed.
fakes="$work/fakes"
stash="$work/stash"
mkdir -p "$fakes" "$stash"

fake() { printf '#!/usr/bin/env bash\n%s\n' "$2" >"$fakes/$1"; chmod +x "$fakes/$1"; }
log_line='echo "$(basename "$0") $*" >>"$FAKE_LOG"'

fake sudo 'echo "sudo $*" >>"$FAKE_LOG"; "$@"'
fake id 'case $1 in -u) echo "${FAKE_UID:-1000}" ;; -un) echo david ;; *) /usr/bin/id "$@" ;; esac'
fake getent 'echo "david:x:1000:1000::/home/david:${FAKE_SHELL:-/bin/bash}"'
fake pacman '
case $1 in
    -Si) grep -qx -- "$2" "$FAKE_STATE/official" ;;
    -Q) grep -qx -- "$2" "$FAKE_STATE/installed" ;;
    -Sy) '"$log_line"' ;;
    -Syu) '"$log_line"' ;;
    -S) '"$log_line"'; shift 2; printf "%s\n" "$@" >>"$FAKE_STATE/installed" ;;
    *) echo "fake pacman: unexpected $*" >&2; exit 2 ;;
esac'
cat >"$stash/paru" <<'EOF'
#!/usr/bin/env bash
case $1 in
    -Si) [[ $2 != budslink-git ]] ;;
    -S) echo "paru $*" >>"$FAKE_LOG"; [[ -n ${FAKE_FAIL:-} && $* == *"$FAKE_FAIL"* ]] && exit 1; shift 2; printf "%s\n" "$@" >>"$FAKE_STATE/installed" ;;
    *) echo "fake paru: unexpected $*" >&2; exit 2 ;;
esac
EOF
chmod +x "$stash/paru"
fake git "$log_line"'; mkdir -p "${@: -1}"'
fake makepkg "$log_line"'; cp "'"$stash"'/paru" "'"$fakes"'/paru"'
# Your own tools: pipx and cargo would download; kwriteconfig6 is logged.
fake pipx "$log_line"
fake cargo "$log_line"
fake kwriteconfig6 "$log_line"
# GitHub: signed in only when FAKE_GH_AUTH=yes; a clone makes a fake Study repo.
fake gh '[[ $1 == auth ]] && { [[ ${FAKE_GH_AUTH:-} == yes ]]; exit; }
'"$log_line"'
[[ $1 == repo && $2 == clone ]] && mkdir -p "$4/.git" && touch "$4/study.py"
exit 0'
# The Radeon setting: copying into /etc and rebuilding the boot image are only
# logged; `install` into the home folder (mpd-discord-rpc) is real.
fake mkinitcpio "$log_line"
fake install '[[ ${*: -1} == /etc/* ]] && { echo "install $*" >>"$FAKE_LOG"; exit 0; }; exec /usr/bin/install "$@"'
for name in systemctl gsettings chsh papirus-folders xdg-user-dirs-update pgrep swaybg awww awww-daemon; do
    fake "$name" "[[ \$1 == is-enabled ]] && exit 1; $log_line; [[ \$(basename \$0) == pgrep ]] && exit 1; exit 0"
done

# The real programs, minus any AUR helper installed on this computer: the tests
# decide whether "paru" exists, and a real paru must never be reached.
hostbin="$work/hostbin"
mkdir -p "$hostbin"
IFS=: read -ra host_path <<<"$PATH"
for dir in "${host_path[@]}"; do
    for prog in "$dir"/*; do
        name=${prog##*/}
        [[ -x $prog && ! -d $prog && ! -e $hostbin/$name ]] || continue
        [[ $name == paru || $name == yay ]] && continue
        ln -s "$prog" "$hostbin/$name"
    done
done

# One full run: fresh_home <name>, then installer [--dry-run] with $answer on stdin.
new_home() {
    home="$work/$1"
    rm -rf "$home"
    mkdir -p "$home"
    export FAKE_STATE="$work/state-$1" FAKE_LOG="$work/log-$1"
    rm -rf "$FAKE_STATE"
    mkdir -p "$FAKE_STATE"
    : >"$FAKE_LOG"
    : >"$FAKE_STATE/installed"
    sed -e 's/#.*//' -e 's/[[:space:]]//g' -e '/^$/d' "$repo/packages/pacman.txt" |
        grep -vx rmpc >"$FAKE_STATE/official"
    echo pacman >>"$FAKE_STATE/official"
    rm -f "$fakes/paru"
}
installer() {
    out="$work/out"
    printf '%s\n' "${answer:-y}" "${stick:-}" "${extras:-}" | HOME="$home" PATH="$fakes:$hostbin" TMPDIR="$work" \
        bash "$repo/install.sh" "$@" >"$out" 2>&1
}
links_to_repo() { [[ -L $1 && $(readlink -f "$1") == "$repo"/* ]]; }

# 1. Refuses to run as root.
new_home root
FAKE_UID=0 installer
check "root was not refused" test $? -ne 0
check "root run changed something" test ! -s "$FAKE_LOG"

# 2. Dry run on an empty home: prints the plan, changes nothing.
new_home dry
installer --dry-run
check "dry run failed" test $? -eq 0
check "dry run left files in the home folder" test -z "$(find "$home" -mindepth 1 -print -quit)"
check "dry run ran a changing command: $(cat "$FAKE_LOG")" test ! -s "$FAKE_LOG"
check "dry run doesn't show the pacman install" said "would run: sudo pacman -S --needed base-devel git stow ly waybar"
check "dry run doesn't show paru being installed" said "would run: git clone https://aur.archlinux.org/paru-bin.git"
check "dry run doesn't show stow" said "would run: stow --no-folding --restow"
check "dry run doesn't show the theme" said "/bin/.local/bin/theme monochrome"
check "dry run doesn't show chsh" said "would run: chsh -s"
check "dry run doesn't say it changed nothing" said "Dry run finished. Nothing was changed."

# 3. Real run on a fresh home (fakes for everything but stow and theme).
new_home fresh
installer
check "fresh run failed: $(tail -5 "$out")" test $? -eq 0
check "system update missing" logged "sudo pacman -Syu"
check "lone pacman -Sy (partial-upgrade risk)" not grep -qx "sudo pacman -Sy" "$FAKE_LOG"
check "official packages not installed" logged "pacman -S --needed base-devel git stow ly waybar"
check "rmpc (not official here) went to pacman" not grep -q "pacman -S .* rmpc" "$FAKE_LOG"
check "paru-bin was not built" logged "makepkg -si --noconfirm"
check "AUR packages not built" logged "paru -S --needed mangowm wlogout"
check "rmpc was not handed to paru" grep -q "paru -S --needed .* rmpc" "$FAKE_LOG"
check "unknown budslink was passed to paru" not grep -q "paru -S .*budslink-git" "$FAKE_LOG"
check "unknown budslink not reported" grep -A3 "were not found" "$out" -q
check "budslink not named in the report" said "      budslink-git"
check "kitty.conf not linked" links_to_repo "$home/.config/kitty/kitty.conf"
check "theme script not linked" links_to_repo "$home/.local/bin/theme"
check "fish start file not linked" links_to_repo "$home/.config/fish/conf.d/start-mango.fish"
check "paru.conf not linked" links_to_repo "$home/.config/paru/paru.conf"
check "paru.conf doesn't skip the build-file review" grep -qx SkipReview "$home/.config/paru/paru.conf"
check "cursor default not linked" links_to_repo "$home/.icons/default/index.theme"
check "wallpapers not linked" links_to_repo "$(find "$home/Pictures/Wallpapers/monochrome" -mindepth 1 -print -quit)"
check "a folder was linked whole (needs --no-folding)" not test -L "$home/.config/kitty"
check "packages/ was stowed" not test -e "$home/pacman.txt"
check "themes/ or tests/ was stowed" not test -e "$home/palettes"
check "a package landed in the wrong place" not test -e "$home/bin/.local"
check "Monochrome not applied" test "$(cat "$home/.config/current-theme" 2>/dev/null)" = monochrome
check "kitty colours not written" test -f "$home/.config/kitty/colors.conf"
check "mpd playlists folder missing" test -d "$home/.config/mpd/playlists"
check "GTK theme not set" logged "gsettings set org.gnome.desktop.interface gtk-theme adw-gtk3-dark"
check "dark mode not set" logged "gsettings set org.gnome.desktop.interface color-scheme prefer-dark"
check "cursor not set" logged "gsettings set org.gnome.desktop.interface cursor-theme Bibata-Modern-Classic"
check "asked for a password to colour folders (theme does it)" not logged "papirus-folders"
check "no first wallpaper picked" grep -q "/Pictures/Wallpapers/monochrome/" "$home/.config/current-wallpaper"
check "Bluetooth not enabled" logged "sudo systemctl enable --now bluetooth.service"
check "NetworkManager not enabled" logged "sudo systemctl enable NetworkManager.service"
check "NetworkManager started mid-install" not logged "enable --now NetworkManager"
check "mpd/Syncthing not enabled" logged "systemctl --user enable --now mpd.service syncthing.service"
check "mpdscribble turned on without its login" not logged "mpdscribble.service"
check "power profiles not turned on" logged "sudo systemctl enable --now power-profiles-daemon.service"
# /etc is this computer's real one: set up already, or copied and rebuilt.
if cmp -s "$repo/system/modprobe.d/amdgpu.conf" /etc/modprobe.d/amdgpu.conf; then
    check "Radeon setting redone although /etc has it" not logged "modprobe.d/amdgpu.conf"
else
    check "Radeon setting not copied to /etc" logged "sudo install -Dm644 $repo/system/modprobe.d/amdgpu.conf /etc/modprobe.d/amdgpu.conf"
    check "boot image not rebuilt for the Radeon setting" logged "sudo mkinitcpio -P"
fi
# The touchscreen switch-off is for the ThinkPad S440 only, and done once.
if [[ $(cat /sys/class/dmi/id/product_version 2>/dev/null) != *S440* ]]; then
    check "touchscreen switched off on another laptop" not logged "no-touchscreen"
elif cmp -s "$repo/system/udev/rules.d/50-no-touchscreen.rules" /etc/udev/rules.d/50-no-touchscreen.rules &&
    cmp -s "$repo/system/mkinitcpio.conf.d/no-touchscreen.conf" /etc/mkinitcpio.conf.d/no-touchscreen.conf; then
    check "touchscreen switch-off redone although /etc has it" not logged "no-touchscreen"
else
    check "touchscreen rule not copied to /etc" logged "sudo install -Dm644 $repo/system/udev/rules.d/50-no-touchscreen.rules /etc/udev/rules.d/50-no-touchscreen.rules"
    check "touchscreen rule not put in the boot image" logged "sudo install -Dm644 $repo/system/mkinitcpio.conf.d/no-touchscreen.conf /etc/mkinitcpio.conf.d/no-touchscreen.conf"
    check "boot image not rebuilt for the touchscreen" logged "sudo mkinitcpio -P"
fi
check "ly login screen not turned on" logged "sudo systemctl enable ly@tty2.service"
check "tty2 text login not switched off for ly" logged "sudo systemctl disable getty@tty2.service"
check "ly started mid-install" not logged "enable --now ly"
check "Kate not told to use the Mango colours" logged "kwriteconfig6 --file katerc --group UiSettings --key ColorScheme Mango"
check "juice-lyrics not installed with pipx" logged "pipx install git+https://github.com/NotAI-fr/juice-lyrics.git@v2.0.0b3"
check "mpd-discord-rpc source not fetched at the release" logged "git clone --depth 1 --branch v1.11.0 https://github.com/JakeStanger/mpd-discord-rpc.git"
check "a failed RPC build was not reported" said "Could not build the patched mpd-discord-rpc"
check "mpd-discord-rpc turned on without its program" not logged "mpd-discord-rpc.service"
check "study cloned without a GitHub sign-in" not logged "gh repo clone"
check "missing sign-in for study not explained" said "study is not set up"
check "no-secrets run didn't explain the skip" said "No --secrets file given"
check "shell not changed to /usr/bin/fish" logged "chsh -s /usr/bin/fish"
check "the install changed files in the repo" test "$(git -C "$repo" status --porcelain --ignored)" = "$repo_before"

# 4. Re-run after switching theme: keeps the theme, builds nothing again.
HOME="$home" PATH="$fakes:$PATH" "$home/.local/bin/theme" gruvbox >/dev/null 2>&1
: >"$FAKE_LOG"
FAKE_SHELL=/usr/bin/fish installer # the path install.sh picks (from /etc/shells)
check "re-run failed: $(tail -5 "$out")" test $? -eq 0
check "re-run went back to Monochrome" test "$(cat "$home/.config/current-theme")" = gruvbox
check "re-run built paru again" not logged "makepkg"
check "re-run rebuilt AUR packages" not logged "paru -S"
check "re-run didn't say nothing to build" said "Nothing to build"
check "re-run changed the shell again" not logged "chsh"
check "re-run broke a link" links_to_repo "$home/.config/kitty/kitty.conf"

# 5. A real file in the way: stop before linking anything, keep the file.
new_home conflict
mkdir -p "$home/.config/kitty"
echo "my old kitty config" >"$home/.config/kitty/kitty.conf"
installer
check "conflict did not stop the script" test $? -ne 0
check "conflict file was changed" test "$(cat "$home/.config/kitty/kitty.conf")" = "my old kitty config"
check "conflict: something was linked anyway" not test -e "$home/.config/waybar/modules.jsonc"
check "conflict: theme ran anyway" not test -e "$home/.config/current-theme"
check "conflict not explained" said "are in the way"
check "conflict doesn't name the file" said "kitty.conf"

# 6. Same, as a dry run: reports it, carries on, still changes nothing.
new_home conflict-dry
mkdir -p "$home/.config/kitty"
echo "my old kitty config" >"$home/.config/kitty/kitty.conf"
installer --dry-run
check "conflict dry run failed" test $? -eq 0
check "conflict dry run didn't warn" said "a real run would stop here"
check "conflict dry run didn't carry on" said "Dry run finished"
check "conflict dry run changed the file" test "$(cat "$home/.config/kitty/kitty.conf")" = "my old kitty config"

# 7. Saying "n" to the AUR list builds nothing and says so.
new_home say-no
answer=n installer
check "say-no run failed" test $? -eq 0
check "AUR built after saying no" not logged "paru -S"
check "saying no not reported" said "AUR packages skipped"
answer=y

# 7b. Extra apps: listed at the end, only the picked ones are installed.
mapfile -t extra < <(sed -e 's/#.*//' -e 's/[[:space:]]//g' -e '/^$/d' "$repo/packages/extras.txt")
new_home extras
installer
check "extras: not listed" said "1) ${extra[0]}"
check "extras: Enter installed something" not grep -q "paru -S .*${extra[0]}" "$FAKE_LOG"
check "extras: also in the lists that always install" not grep -qwF "$(printf '%s\n' "${extra[@]}")" \
    <(sed 's/#.*//' "$repo/packages/pacman.txt" "$repo/packages/aur.txt")
: >"$FAKE_LOG"
answer=n stick="1, 3 9" installer   # a second run asks nothing about the AUR list: n skips the stick
check "extras: 1 and 3 not installed" grep -qx "paru -S --needed ${extra[0]} ${extra[2]}" "$FAKE_LOG"
check "extras: wrong number not reported" said "there is no number '9'"
: >"$FAKE_LOG"
answer=n stick=a installer
check "extras: a did not install just the one left" grep -qx "paru -S --needed ${extra[1]}" "$FAKE_LOG"
installer
check "extras: installed ones still offered" said "You already have all of them."
new_home extras-fail
FAKE_FAIL="${extra[0]}" extras=1 installer
check "extras: a failed one stopped the script" test $? -eq 0
check "extras: a failed one not reported" said "Some extra apps did not install"
new_home extras-dry
installer --dry-run
check "extras: dry run doesn't list them" said "1) ${extra[0]}"

# 8. pacman's package lists are empty (never synced): a dry run says it can't
#    check names instead of sending everything to paru; a real run stops
#    before installing anything.
new_home no-db
: >"$FAKE_STATE/official"
installer --dry-run
check "no-db dry run failed" test $? -eq 0
check "no-db dry run didn't explain" said "package lists are empty"
check "no-db dry run sent official packages to paru" not said "trying them with paru instead"
installer
check "no-db real run carried on" test $? -ne 0
check "no-db real run did more than refresh: $(cat "$FAKE_LOG")" test "$(cat "$FAKE_LOG")" = "sudo pacman -Syu
pacman -Syu"

# 9. A name nobody knows, everything else installed: "nothing to build" must
#    not claim everything is installed.
new_home missing-only
installer
sed -e 's/#.*//' -e 's/[[:space:]]//g' -e '/^$/d' "$repo/packages/aur.txt" | grep -vx budslink-git >>"$FAKE_STATE/installed"
echo rmpc >>"$FAKE_STATE/installed"
installer --dry-run
check "missing-only: claimed everything is installed" not said "everything in the list is installed"
check "missing-only: didn't point at the missing name" said "were not found"

# 10. --secrets: an archive made by the real secrets-backup on a fake old home
#     is put back with private permissions, before the services start.
old="$work/old-home"
mkdir -p "$old/.local/state/syncthing/index-v2" "$old/.config/mpdscribble"
for f in cert.pem key.pem https-cert.pem https-key.pem config.xml; do
    echo "old $f" >"$old/.local/state/syncthing/$f"
done
echo "big index" >"$old/.local/state/syncthing/index-v2/db"
echo "password = hunter2" >"$old/.config/mpdscribble/mpdscribble.conf"
mkdir -p "$old/.local/share/vpn"
echo "[Interface]" >"$old/.local/share/vpn/NL-FREE-12.conf"
# One game with its saves in the prefix, one with them next to the exe.
mkdir -p "$old/.config/games" "$old/.local/share/applications" "$old/.local/state/games" \
    "$old/Games/one/drive_c/users/steamuser/Saved Games" "$old/Games/two/drive_c/Games/Two/Saves/Slot é"
printf 'name = One\nprefix = ~/Games/one\nexe = drive_c/one.exe\n' >"$old/.config/games/one.conf"
printf 'name = Two\nprefix = ~/Games/two\nexe = drive_c/Games/Two/two.exe\n' >"$old/.config/games/two.conf"
printf 'name = Hidden\nprefix = ~/.wine\nexe = drive_c/h.exe\n' >"$old/.config/games/hidden.conf"
mkdir -p "$old/.wine/drive_c/users/me"
echo s >"$old/.wine/drive_c/users/me/s"
echo launcher >"$old/.local/share/applications/games-one.desktop"
echo "60 1" >"$old/.local/state/games/one.played"
echo "save one" >"$old/Games/one/drive_c/users/steamuser/Saved Games/a b.sav"
echo "save two" >"$old/Games/two/drive_c/Games/Two/Saves/Slot é/1.sav"
echo "huge" >"$old/Games/two/drive_c/Games/Two/two.exe"
# A project with a file git ignores, an app and libraries; keys inside and outside it.
mkdir -p "$old/Projects/app/.git" "$old/Projects/app/node_modules/x" "$old/Documents/claude-notes" "$old/.ssh" "$old/.cache"
echo "TOKEN=1" >"$old/Projects/app/.env"
echo commit >"$old/Projects/app/.git/HEAD"
echo key >"$old/Projects/app/release.jks"
echo mine >"$old/Projects/app/app.apk"
mkdir -p "$old/Projects/phone-setup/apk/x" "$old/.usha/browser-profile" "$old/.claude/projects/p/memory" "$old/.local/share/keyrings"
echo big >"$old/Projects/phone-setup/apk/x/other.apk"
echo login >"$old/.usha/credentials.toml"
echo junk >"$old/.usha/browser-profile/junk"
echo note >"$old/.claude/projects/p/memory/note.md"
echo chat >"$old/.claude/projects/p/junk.jsonl"
echo ring >"$old/.local/share/keyrings/junk.keystore"
echo lib >"$old/Projects/app/node_modules/x/x.js"
echo note >"$old/Documents/claude-notes/MEMORY.md"
echo private >"$old/Documents/letter.txt"
echo ssh >"$old/.ssh/id_ed25519"
chmod 700 "$old/.ssh"
chmod 600 "$old/.ssh/id_ed25519"
echo key >"$old/My key.keystore"
echo key >"$old/.cache/junk.keystore"
mkdir -p "$work/usb"
echo "older backup" >"$work/usb/secrets.tar.gz"
HOME="$old" bash "$repo/home/bin/.local/bin/secrets-backup" "$work/usb" >"$work/backup-out" 2>&1
check "secrets-backup didn't keep the older backup" grep -q "older backup" "$work/usb/secrets.previous.tar.gz"
check "secrets-backup took the game itself" not grep -q two.exe <(tar -tzf "$work/usb/secrets.tar.gz")
check "secrets-backup doesn't count saves" grep -q "saves of two: 1 files" "$work/backup-out"
check "secrets-backup is silent about a game without saves" grep -q "WARNING: no save files found for hidden" "$work/backup-out"
check "secrets-backup is silent about saves it can't take" grep -q "skipped (not in a normal folder" "$work/backup-out"
check "secrets-backup failed: $(cat "$work/backup-out")" test -f "$work/usb/secrets.tar.gz"
check "secrets archive is readable by others" test "$(stat -c %a "$work/usb/secrets.tar.gz")" = 600
check "secrets-backup took Syncthing's index" not grep -q index-v2 <(tar -tzf "$work/usb/secrets.tar.gz")
packed=$(tar -tzf "$work/usb/projects.tar.gz")
check "projects: left something out: $packed" test "$(grep -cxE 'Projects/app/(\.env|\.git/HEAD|release\.jks|app\.apk)|\.usha/credentials\.toml|\.claude/projects/p/memory/note\.md|Documents/claude-notes/MEMORY\.md|\.ssh/id_ed25519|My key\.keystore' <<<"$packed")" = 9
check "projects: took apps, libraries, caches or other documents" not grep -qE 'other\.apk|node_modules|junk|letter' <<<"$packed"
check "projects: outside signing key not named" grep -q "signing key: ~/My key.keystore" "$work/backup-out"

new_home secrets-dry
installer --dry-run --secrets "$work/usb/secrets.tar.gz"
check "secrets dry run failed: $(tail -3 "$out")" test $? -eq 0
check "secrets dry run wrote files" test ! -e "$home/.local/state/syncthing"
check "secrets dry run doesn't show the restore" said "would run: tar -xzf"
check "secrets dry run doesn't show mpdscribble" said "mpdscribble.service"

new_home secrets
installer --secrets "$work/usb/secrets.tar.gz"
check "secrets run failed: $(tail -5 "$out")" test $? -eq 0
check "Syncthing key not restored" test "$(cat "$home/.local/state/syncthing/key.pem" 2>/dev/null)" = "old key.pem"
check "mpdscribble login not restored" test -f "$home/.config/mpdscribble/mpdscribble.conf"
check "restored key readable by others" test "$(stat -c %a "$home/.local/state/syncthing/key.pem")" = 600
check "Syncthing folder readable by others" test "$(stat -c %a "$home/.local/state/syncthing")" = 700
check "mpdscribble journal folder missing" test -d "$home/.cache/mpdscribble"
check "VPN server file not restored" test -f "$home/.local/share/vpn/NL-FREE-12.conf"
check "VPN server file readable by others" test "$(stat -c %a "$home/.local/share/vpn/NL-FREE-12.conf")" = 600
check "VPN folder readable by others" test "$(stat -c %a "$home/.local/share/vpn")" = 700
check "games list not restored" cmp -s "$home/.config/games/two.conf" "$old/.config/games/two.conf"
check "game launcher not restored" test -f "$home/.local/share/applications/games-one.desktop"
check "playtime not restored" test -f "$home/.local/state/games/one.played"
check "save in the prefix not restored" cmp -s {"$home","$old"}"/Games/one/drive_c/users/steamuser/Saved Games/a b.sav"
check "save next to the exe not restored" cmp -s {"$home","$old"}"/Games/two/drive_c/Games/Two/Saves/Slot é/1.sav"
check "ignored project file not restored" cmp -s {"$home","$old"}/Projects/app/.env
check "local Claude note not restored" test -f "$home/.claude/projects/p/memory/note.md"
check "signing key not restored" test -f "$home/My key.keystore"
check "ssh key readable by others" test "$(stat -c %a "$home/.ssh/id_ed25519")" = 600
check "restore doesn't count the saves" said "and 2 game save files"
check "mpdscribble not turned on" logged "systemctl --user enable --now mpdscribble.service"
# Restored inside step 6, which turns the services on after it.
step6=$(grep -n "6/7" "$out" | cut -d: -f1)
restored=$(grep -n "Restoring from" "$out" | cut -d: -f1)
step7=$(grep -n "7/7" "$out" | cut -d: -f1)
check "restore not inside step 6" test "${step6:-0}" -lt "${restored:-0}" -a "${restored:-0}" -lt "${step7:-0}"

# No --secrets, but y to the USB stick question: the stick that isn't open yet
# is opened, its backup put back, and it is closed again. No stick: asks again.
fake lsblk '[[ -n ${FAKE_STICK:-} ]] && printf "0 /dev/sda1 ext4\n1 /dev/sdb\n1 /dev/sdb1 exfat\n"; exit 0'
fake findmnt 'exit 1'
fake mount "$log_line"'; cp -r "$FAKE_STICK/." "${@: -1}/"'
fake mountpoint 'exit 0'
fake umount "$log_line"'; rm -rf "${1:?}"/*'
mkdir -p "$work/ventoy/secrets-backup"
cp "$work"/usb/{secrets,projects}.tar.gz "$work/ventoy/secrets-backup/"
new_home stick
FAKE_STICK="$work/ventoy" stick=y installer
check "stick run failed: $(tail -5 "$out")" test $? -eq 0
check "stick not opened read-only" logged "mount -o ro /dev/sdb1"
check "internal disk was opened" not logged "/dev/sda1"
check "backup on the stick not put back" test "$(cat "$home/.local/state/syncthing/key.pem" 2>/dev/null)" = "old key.pem"
check "projects on the stick not put back" test -f "$home/Projects/app/.env"
check "stick not closed" logged "sudo umount"
new_home stick-none
stick=y installer
check "no stick: run failed" test $? -eq 0
check "no stick: not explained" said "No secrets.tar.gz on any USB stick"
home="$work/secrets" FAKE_STATE="$work/state-secrets" FAKE_LOG="$work/log-secrets"

# Run again after Syncthing made changes: nothing is overwritten.
echo "changed by syncthing" >"$home/.local/state/syncthing/config.xml"
installer --secrets "$work/usb/secrets.tar.gz"
check "secrets re-run overwrote a newer file" test "$(cat "$home/.local/state/syncthing/config.xml")" = "changed by syncthing"

# An archive with anything else in it is refused whole.
mkdir -p "$work/evil/.config/fish"
echo "evil" >"$work/evil/.config/fish/config.fish"
echo "evil" >"$work/evil/.bashrc"
tar -czf "$work/evil.tar.gz" -C "$work/evil" .config/fish/config.fish .bashrc
new_home secrets-evil
installer --secrets "$work/evil.tar.gz"
check "foreign archive was unpacked" not test -e "$home/.bashrc"
check "foreign archive not reported" said "Did not restore"

# The same for the projects archive next to it.
mkdir -p "$work/evil-usb"
cp "$work/usb/secrets.tar.gz" "$work/evil-usb/"
cp "$work/evil.tar.gz" "$work/evil-usb/projects.tar.gz"
new_home projects-evil
installer --secrets "$work/evil-usb/secrets.tar.gz"
check "foreign projects archive was unpacked" not test -e "$home/.bashrc"
check "foreign projects archive not reported" said "Did not restore $work/evil-usb/projects.tar.gz"

# A missing file stops before anything happens.
new_home secrets-missing
installer --secrets "$work/nope.tar.gz"
check "missing secrets file not refused" test $? -ne 0
check "missing secrets file still ran things" test ! -s "$FAKE_LOG"

# study: signed in to GitHub, the Study repo is cloned; a re-run leaves it
# alone. The `study` command is the repo's own script, linked by stow.
new_home study
FAKE_GH_AUTH=yes installer
check "Study repo not cloned" logged "gh repo clone NotAI-fr/Study $home/Study"
check "install.sh made its own study link (it would fight stow's)" not logged "ln -sfn"
: >"$FAKE_LOG"
FAKE_GH_AUTH=yes installer
check "re-run cloned the Study repo again" not logged "gh repo clone"

echo "$passes passed, $failures failed"
((failures == 0))
