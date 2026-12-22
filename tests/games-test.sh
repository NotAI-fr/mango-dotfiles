#!/usr/bin/env bash
# shellcheck disable=SC2016,SC2088  # fakes are single-quoted code; ~ is literal text in .conf files
# Checks the `games` command (home/bin/.local/bin/games) in a throwaway home.
# Run from anywhere:  bash tests/games-test.sh
#
# umu-run, fzf, mangohud, gamemoded, xdg-open and setsid are fakes:
# - umu-run writes down how it was called (arguments, folder, the variables
#   umu reads) and, when handed an installer, "installs" a pretend game into
#   the prefix: a big game exe, a small launcher, an uninstaller, a
#   redistributable and Windows' own files.
# - fzf picks the first line matching the next answer in $FAKE_FZF
#   ("KEY|PATTERN"; PATTERN ESC means Esc). It saves the list it was shown.
# No Proton runs and no window opens. Passing here does NOT prove a game
# installs or plays on the real PC.

set -uo pipefail
unset WAYLAND_DISPLAY DISPLAY

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
games="$repo/home/bin/.local/bin/games"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

passes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }
logged() { grep -qF -- "$1" "$log"; }
said() { grep -qF -- "$1" "$out"; }
conf_has() { grep -qxF -- "$2" "$home/.config/games/$1.conf"; }

fakes="$work/fakes"
mkdir -p "$fakes"
fake() { printf '#!/usr/bin/env bash\n%s\n' "$2" >"$fakes/$1"; chmod +x "$fakes/$1"; }

fake umu-run '
{
    echo "umu-run $*"
    echo "  cwd=$PWD"
    echo "  WINEPREFIX=$WINEPREFIX PROTONPATH=$PROTONPATH GAMEID=$GAMEID DRI_PRIME=${DRI_PRIME:-} DXVK_HUD=${DXVK_HUD:-} MANGOHUD=${MANGOHUD:-} NV=${__NV_PRIME_RENDER_OFFLOAD:-} HUDFILE=${MANGOHUD_CONFIGFILE:-}"
    echo "  WINED3D=${PROTON_USE_WINED3D:-} NO_ESYNC=${PROTON_NO_ESYNC:-} NO_FSYNC=${PROTON_NO_FSYNC:-}"
    if [[ -n ${MANGOHUD_CONFIGFILE:-} ]]; then sed "s/^/  hud: /" "$MANGOHUD_CONFIGFILE"; fi
} >>"$FAKE_LOG"
if [[ ${1,,} == *setup*.exe ]]; then
    c=$WINEPREFIX/drive_c
    mkdir -p "$c/windows/system32" "$c/Program Files/Internet Explorer" "$c/GOG Games/Dead Cells/redist"
    head -c 900 /dev/zero >"$c/windows/system32/notepad.exe"
    head -c 900 /dev/zero >"$c/Program Files/Internet Explorer/iexplore.exe"
    head -c 5000 /dev/zero >"$c/GOG Games/Dead Cells/DeadCells.exe"
    head -c 300 /dev/zero >"$c/GOG Games/Dead Cells/Launcher.exe"
    head -c 9000 /dev/zero >"$c/GOG Games/Dead Cells/unins000.exe"
    head -c 9000 /dev/zero >"$c/GOG Games/Dead Cells/redist/vcredist_x64.exe"
fi
# createprefix with PROTONPATH=GE-Proton: "downloads" the newest GE.
if [[ $1 == createprefix && $PROTONPATH == GE-Proton ]]; then
    mkdir -p "$HOME/.local/share/Steam/compatibilitytools.d/${FAKE_NEWEST_GE:-GE-Proton10-26}"
    touch "$WINEPREFIX/made-by-umu"
fi
if [[ $1 == *DeadCells.exe ]]; then exit "${FAKE_GAME_EXIT:-0}"; fi
exit "${FAKE_UMU_EXIT:-0}"'
fake mangohud 'echo "mangohud $*" >>"$FAKE_LOG"; exec "$@"'
# gamemoded -r holds gamemode until it is stopped; the fake notes both.
cat >"$fakes/gamemoded" <<'EOF2'
#!/usr/bin/env bash
echo "gamemoded $*" >>"$FAKE_LOG"
trap 'echo "gamemoded stopped" >>"$FAKE_LOG"; exit 0' TERM
while :; do /usr/bin/sleep 0.05; done
EOF2
chmod +x "$fakes/gamemoded"
# pick-file (the file window) answers with the next line of $FAKE_PICK:
# a path, CANCEL (exit 1) or NONE (no desktop: exit 2). No file = not installed.
fake pick-file '
echo "pick-file $*" >>"$FAKE_LOG"
n=$(( $(cat "$FAKE_PICK.n" 2>/dev/null || echo 0) + 1 ))
echo "$n" >"$FAKE_PICK.n"
answer=$(sed -n "${n}p" "$FAKE_PICK")
case $answer in CANCEL) exit 1 ;; NONE | "") exit 2 ;; esac
echo "$answer"'
fake notify-send 'echo "notify-send $*" >>"$FAKE_LOG"'
fake xdg-open 'echo "xdg-open $*" >>"$FAKE_LOG"'
fake setsid '[[ $1 == -f ]] && shift; exec "$@"'
fake fzf '
n=$(( $(cat "$FAKE_FZF.n" 2>/dev/null || echo 0) + 1 ))
echo "$n" >"$FAKE_FZF.n"
cat >"$FAKE_FZF.list$n"
echo "fzf $*" >>"$FAKE_LOG"
answer=$(sed -n "${n}p" "$FAKE_FZF")
key=${answer%%|*}
pattern=${answer#*|}
[[ $pattern == ESC || -z $answer ]] && exit 130
[[ " $* " == *" --expect "* ]] && echo "$key"
grep -m1 -E -- "$pattern" "$FAKE_FZF.list$n" || exit 1'

# A pretend /sys/class/drm: the Intel chip (card0, with a screen) and the Radeon (card1).
sysdrm="$work/sys/class/drm"
mkdir -p "$work/sys/devices/0000:00:02.0" "$work/sys/devices/0000:0a:00.0" "$sysdrm/card0" "$sysdrm/card1" "$sysdrm/card0-HDMI-A-2"
echo 0x8086 >"$work/sys/devices/0000:00:02.0/vendor"
echo 0x1002 >"$work/sys/devices/0000:0a:00.0/vendor"
echo 1 >"$work/sys/devices/0000:00:02.0/boot_vga"
echo 0 >"$work/sys/devices/0000:0a:00.0/boot_vga"
ln -s "$work/sys/devices/0000:00:02.0" "$sysdrm/card0/device"
ln -s "$work/sys/devices/0000:0a:00.0" "$sysdrm/card1/device"
ln -s "$work/sys/devices/0000:00:02.0" "$sysdrm/card0-HDMI-A-2/device"
export SYS_DRM="$sysdrm"

# A fresh home for each scenario.
new_home() {
    home="$work/home$((++homes))"
    mkdir -p "$home/Downloads" "$home/.local/bin"
    ln -s "$games" "$home/.local/bin/games"
    mkdir -p "$home/.config/MangoHud"
    ln -s "$repo/home/mangohud/.config/MangoHud/MangoHud.conf" "$home/.config/MangoHud/MangoHud.conf"
    log="$home/calls.log"
    out="$home/out"
    : >"$log"
    : >"$home/fzf"
    rm -f "$home/fzf.n"
}
homes=0

# g INPUT FZF_ANSWERS... -- ARGS: run games with typed INPUT (one answer per
# line) and fzf answers.
g() {
    local input=$1
    shift
    : >"$home/fzf"
    rm -f "$home/fzf.n" "$home"/fzf.list* "$home/picks.n"
    while [[ $1 != -- ]]; do echo "$1" >>"$home/fzf"; shift; done
    shift
    HOME="$home" XDG_CONFIG_HOME="$home/.config" XDG_DATA_HOME="$home/.local/share" \
        XDG_STATE_HOME="$home/.local/state" PATH="$fakes:$PATH" FAKE_LOG="$log" FAKE_FZF="$home/fzf" FAKE_PICK="$home/picks" \
        "$games" "$@" >"$out" 2>&1 <<<"$input"
}
shown() { grep -qF -- "$2" "$home/fzf.list$1"; }        # fzf call N listed TEXT

# 1. shellcheck, executable bit, packages.
if command -v shellcheck >/dev/null; then
    check "shellcheck found problems" shellcheck "$games" "$repo/tests/games-test.sh"
else
    echo "skip: shellcheck not installed"
fi
check "games is not executable" test -x "$games"
check "umu-launcher is in pacman.txt" grep -qE '^umu-launcher([[:space:]]|$)' "$repo/packages/pacman.txt"
check "games: only plain characters (fancy glyphs showed as boxes in kitty)" not grep -qP '[^\x00-\x7F]' "$games"
check "games: list header fits two short lines" eval 'grep -F "Enter: play" "$games" | grep -q "\\\\nCtrl-O"'
check "mangohud is in pacman.txt" grep -qE '^mangohud([[:space:]]|$)' "$repo/packages/pacman.txt"
check "MangoHud: horizontal strip" grep -qx "horizontal" "$repo/home/mangohud/.config/MangoHud/MangoHud.conf"
check "MangoHud: shows which chip" grep -q "^gpu_name" "$repo/home/mangohud/.config/MangoHud/MangoHud.conf"
check "MangoHud: no power readings (0 W without root)" not grep -qE "^(cpu|gpu)_power" "$repo/home/mangohud/.config/MangoHud/MangoHud.conf"
check "gamemode is in pacman.txt" grep -qE '^gamemode([[:space:]]|$)' "$repo/packages/pacman.txt"

# 2. Install from a setup.exe (the Dead Cells mock).
new_home
setup="$home/Downloads/setup_dead_cells.exe"
echo installer >"$setup"
g $'Dead Cells\n\n\n' '|DeadCells.exe' -- install "$setup"
prefix="$home/Games/dead-cells"
check "install: ran the installer in a new prefix" logged "umu-run $setup"
check "install: prefix ~/Games/dead-cells" logged "WINEPREFIX=$prefix PROTONPATH=GE-Proton GAMEID=umu-default"
check "install: biggest new exe is first" eval 'head -n1 "$home/fzf.list1" | grep -qF "DeadCells.exe"'
check "install: small launcher is still offered" shown 1 "Launcher.exe"
check "install: uninstaller hidden" not shown 1 "unins000"
check "install: redistributable hidden" not shown 1 "vcredist"
check "install: Windows' own exes hidden" not shown 1 "notepad.exe"
check "install: Internet Explorer hidden" not shown 1 "iexplore"
check "install: says how many are hidden" shown 1 "(2 hidden"
check "install: shows the Windows-style folder" shown 1 "C:/GOG Games/Dead Cells/"
check "install: saved the name" conf_has dead-cells "name = Dead Cells"
check "install: saved the prefix with ~" conf_has dead-cells "prefix = ~/Games/dead-cells"
check "install: saved the exe inside the prefix" conf_has dead-cells "exe = drive_c/GOG Games/Dead Cells/DeadCells.exe"
check "install: Radeon, gamemode and MangoHud on by default" conf_has dead-cells "flags = gpu gamemode mangohud"
check "install: GE-Proton by default" conf_has dead-cells "proton = GE-Proton"
desktop="$home/.local/share/applications/games-dead-cells.desktop"
check "install: launcher file written" grep -qx "Name=Dead Cells" "$desktop"
check "install: launcher runs games play" grep -qxF "Exec=\"$home/.local/bin/games\" play dead-cells" "$desktop"
check "install: launcher is a Game" grep -qx "Categories=Game;" "$desktop"
check "install: the installer was not saved as a game" not grep -rq "setup_dead_cells" "$home/.config/games"
check "install: only one game saved" test "$(find "$home/.config/games" -name '*.conf' | wc -l)" -eq 1
check "install: says the installer can go" said "You can delete the installer now"

# 3. Playing.
g '' -- play "dead cells"
check "play: finds a game by its name, any case" logged "umu-run $prefix/drive_c/GOG Games/Dead Cells/DeadCells.exe"
check "play: starts in the game's folder" logged "cwd=$prefix/drive_c/GOG Games/Dead Cells"
check "play: Radeon via DRI_PRIME" logged "DRI_PRIME=1"
check "play: same prefix and Proton" logged "WINEPREFIX=$prefix PROTONPATH=GE-Proton GAMEID=umu-default"
check "play: gamemode requested from its service" logged "gamemoded -r"
check "play: no gamemoderun (its library fails inside umu)" not logged "gamemoderun"
check "play: no notification when all is well" not logged "notify-send"
FAKE_GAME_EXIT=1 g '' -- play "dead cells"
check "play: a failed start shows a notification" logged "notify-send -a Games Games Dead Cells stopped right after starting"
: >"$log"
g '' -- play nosuchgame
check "play: an unknown game shows a notification" logged "notify-send -a Games"
check "play: an unknown game starts nothing" not logged "umu-run"
g '' 'ESC' -- edit nosuchgame
check "edit: an unknown game makes no files" not test -e "$home/.local/share/applications/games-.desktop"
g '' -- play "dead cells"
check "play: MangoHud wraps umu-run (Vulkan and OpenGL games)" logged "mangohud umu-run"
check "play: MangoHud gets its own config copy" logged "HUDFILE=$home/.local/state/games/mangohud.conf"
check "play: the copy keeps your MangoHud settings" logged "hud: horizontal"
check "play: MangoHud reports the Radeon when the game runs on it" logged "hud: pci_dev=0000:0a:00.0"
check "play: pci_dev not passed through MANGOHUD_CONFIG" not logged "MANGOHUD_CONFIG="
check "play: playtime written" test -s "$home/.local/state/games/dead-cells.played"
check "play: says how long" said "Played "
check "play: log kept" test -f "$home/.local/state/games/dead-cells.log"
g '' -- preview dead-cells
check "preview: name" said "Dead Cells"
check "preview: played and last date" said "last on"
check "preview: Windows-style exe" said "Game      C:/GOG Games/Dead Cells/DeadCells.exe"

# 4. Hand-edited settings are used, and nothing in them is run.
conf="$home/.config/games/dead-cells.conf"
sed -i 's/^flags = .*/flags = gamemode/; s/^env = .*/env = DXVK_HUD=fps $(touch PWNED) not-a-setting/; s/^args = .*/args = -windowed -nosplash/' "$conf"
: >"$log"
g '' -- play dead-cells
check "settings: gamemode requested" logged "gamemoded -r"
sleep 0.3
check "settings: gamemode let go after the game" logged "gamemoded stopped"
check "settings: env passed on" logged "DXVK_HUD=fps"
check "settings: Radeon off when not in flags" logged "DRI_PRIME= "
check "settings: MangoHud off when not in flags" not logged "mangohud umu-run"
check "settings: launch options passed" logged "DeadCells.exe -windowed -nosplash"
check "settings: bad env words skipped" said 'skipping "not-a-setting"'
check "settings: nothing in the file is run" not test -e "$home/PWNED"
check "settings: nothing run in the game folder" not test -e "$prefix/drive_c/GOG Games/Dead Cells/PWNED"

# 5. Edit through the menu: Radeon back on, a fixed Proton version, a new name.
mkdir -p "$home/.local/share/Steam/compatibilitytools.d/GE-Proton9-20"
touch "$home/.local/share/Steam/compatibilitytools.d/GE-Proton9-20/proton"
g '' '|^gpu' '|^proton' '|^GE-Proton9-20' 'ESC' -- edit dead-cells
check "edit: Radeon toggled back on" conf_has dead-cells "flags = gamemode gpu"
check "edit: installed Proton versions offered" shown 3 "GE-Proton9-20"
check "edit: Proton version saved" conf_has dead-cells "proton = GE-Proton9-20"
g '' '|^mangohud' 'ESC' -- edit dead-cells
check "edit: MangoHud toggled on" conf_has dead-cells "flags = gamemode gpu mangohud"
sed -i 's/^flags = .*/flags = mangohud/' "$conf"
: >"$log"
g '' -- play dead-cells
check "MangoHud reports the Intel chip when the game runs on it" logged "hud: pci_dev=0000:00:02.0"
sed -i 's/^flags = .*/flags = gamemode gpu mangohud/' "$conf"
g 'Dead Cells GOTY' '|^name' 'ESC' -- edit dead-cells
check "edit: new name saved" conf_has dead-cells "name = Dead Cells GOTY"
check "edit: launcher file follows the name" grep -qx "Name=Dead Cells GOTY" "$desktop"

# 6. Winetricks and the folder.
: >"$log"
g '' -- winetricks dead-cells vcrun2019 d3dx9
check "winetricks: runs in the game's prefix" logged "umu-run winetricks vcrun2019 d3dx9"
check "winetricks: with the game's Proton" logged "WINEPREFIX=$prefix PROTONPATH=GE-Proton9-20"
: >"$log"
g '' '|^vcrun2022' -- winetricks dead-cells
check "winetricks menu: offers the usual fixes" shown 1 "Visual C++"
check "winetricks menu: Tab picks several" logged "fzf --multi"
check "winetricks menu: picked verb installed" logged "umu-run winetricks vcrun2022"
: >"$log"
g 'xna40 physx' '|^\+type' -- winetricks dead-cells
check "winetricks menu: other verbs typed" logged "umu-run winetricks xna40 physx"
: >"$log"
g '' 'ESC' -- winetricks dead-cells
check "winetricks menu: Esc runs nothing (umu fails without verbs)" not logged "umu-run winetricks"
check "winetricks: no system winetricks package needed (umu uses GE's)" not grep -qE '^winetricks([[:space:]]|$)' "$repo/packages/pacman.txt"
g '' -- folder dead-cells
check "folder: opens the game's folder" logged "xdg-open $prefix/drive_c/GOG Games/Dead Cells"

# 6b. Rendering: Auto, OpenGL, Safe mode.
check "render: new games start on Auto" conf_has dead-cells "render = auto"
: >"$log"
g '' -- play dead-cells
check "render auto: DXVK left alone" logged "WINED3D= NO_ESYNC= NO_FSYNC="
g '' -- preview dead-cells
check "preview: rendering shown" said "Rendering Auto (DXVK)"
g '' '|^render' '|^opengl' 'ESC' -- edit dead-cells
check "edit: offers exactly three ways to render" test "$(wc -l <"$home/fzf.list2")" -eq 3
check "edit: rendering saved" conf_has dead-cells "render = opengl"
: >"$log"
g '' -- play dead-cells
check "render opengl: WineD3D on, sync left alone" logged "WINED3D=1 NO_ESYNC= NO_FSYNC="
g '' '|^render' '|^safe' 'ESC' -- edit dead-cells
: >"$log"
g '' -- play dead-cells
check "render safe: WineD3D on, esync and fsync off" logged "WINED3D=1 NO_ESYNC=1 NO_FSYNC=1"
g '' -- preview dead-cells
check "preview: safe mode shown" said "Rendering Safe mode"
sed -i '/^render/d' "$conf"
: >"$log"
g '' -- play dead-cells
check "render: older .conf without the line counts as Auto" logged "WINED3D= NO_ESYNC= NO_FSYNC="

# 6c. Check for updates.
compat="$home/.local/share/Steam/compatibilitytools.d"
mkdir -p "$compat/GE-Proton9-1" "$compat/GE-Proton10-3" "$compat/UMU-Proton-9.0"
head -c 4096 /dev/zero >"$compat/GE-Proton10-3/big"
: >"$log"
g $'
' -- update
check "update: asks umu for the newest GE" logged "umu-run createprefix"
check "update: with PROTONPATH=GE-Proton" eval 'grep -A2 "umu-run createprefix" "$log" | grep -qF "PROTONPATH=GE-Proton GAMEID=umu-default"'
check "update: throwaway prefix deleted" not eval 'grep -A2 "umu-run createprefix" "$log" | grep -oP "WINEPREFIX=\S+" | cut -d= -f2 | xargs -r test -d'
check "update: names the newest" said "Newest: GE-Proton10-26"
check "update: newest kept" test -d "$compat/GE-Proton10-26"
check "update: a version a game is set to is kept" test -d "$compat/GE-Proton9-20"
check "update: old unused GE deleted" not test -d "$compat/GE-Proton10-3"
check "update: old unused GE deleted (version sort)" not test -d "$compat/GE-Proton9-1"
check "update: other Protons untouched" test -d "$compat/UMU-Proton-9.0"
check "update: a linked games is left to dots pull" said "dots pull"
mkdir -p "$compat/GE-Proton10-4"
g $'n
' -- update
check "update: answering n keeps old versions" test -d "$compat/GE-Proton10-4"
g $'\n' -- update
g '' -- update
check "update: nothing old, nothing asked" said "Nothing to tidy."
check "list: offers check for updates" eval 'g "" "ESC" -- "" ; shown 1 "Check for updates"'

# A friend's copy (a plain file, not a link) updates itself via the installer.
friend="$work/friend-bin"
mkdir -p "$friend"
cp "$games" "$friend/games"
fake curl 'echo "curl $*" >>"$FAKE_LOG"; printf "%s\n" "echo \"installer \$*\" >>\"$FAKE_LOG\"" "exit ${FAKE_INSTALL_EXIT:-0}"'
: >"$log"
HOME="$home" XDG_CONFIG_HOME="$home/.config" XDG_DATA_HOME="$home/.local/share" XDG_STATE_HOME="$home/.local/state" \
    PATH="$fakes:$PATH" FAKE_LOG="$log" FAKE_FZF="$home/fzf" FAKE_INSTALL_EXIT=1 "$friend/games" update >"$out" 2>&1 <<<''
check "friend update: runs the installer from the repo" logged "curl -fsSL https://raw.githubusercontent.com/NotAI-fr/mango-dotfiles/main/extras/games-install.sh"
check "friend update: installer told it's an update" logged "installer --update"
check "friend update: says so when it fails" said "Couldn't update it"
fake curl 'exit 6'
HOME="$home" XDG_CONFIG_HOME="$home/.config" XDG_DATA_HOME="$home/.local/share" XDG_STATE_HOME="$home/.local/state" \
    PATH="$fakes:$PATH" FAKE_LOG="$log" FAKE_FZF="$home/fzf" "$friend/games" update >"$out" 2>&1 <<<''
check "friend update: says so when offline" said "Couldn't update it"
rm -f "$fakes/curl"

# 7. A taken name is refused and asked again.
g $'Dead Cells GOTY\nDead Cells 2\nn\nn\n' '|DeadCells.exe' -- install "$setup"
check "name taken: asked again" said "already on your list"
check "name taken: second name used" test -f "$home/.config/games/dead-cells-2.conf"
check "name taken: only MangoHud when both answered n" conf_has dead-cells-2 "flags = mangohud"

# 8. Cancelling the exe pick saves nothing and can delete the prefix.
new_home
echo installer >"$home/Downloads/setup_thing.exe"
echo "$home/Downloads/setup_thing.exe" >"$home/picks"
g $'Thing\ny\n' 'ESC' -- install
check "file window: opened for the installer" logged "pick-file --title Pick the installer (setup .exe) --folder $home/Downloads --filter Windows programs:*.exe"
check "file window: picked installer is run" logged "umu-run $home/Downloads/setup_thing.exe"
check "cancel: nothing saved" not test -e "$home/.config/games/thing.conf"
check "cancel: no launcher file" not test -e "$home/.local/share/applications/games-thing.desktop"
check "cancel: prefix deleted when asked" not test -e "$home/Games/thing"

# File window cancelled: nothing happens.
: >"$log"
echo CANCEL >"$home/picks"
g '' -- install
check "file window cancelled: no installer run" not logged "umu-run"
check "file window cancelled: no terminal question" not said "type the path"
# No desktop (pick-file exits 2): asks in the terminal; quotes and file:// work.
: >"$log"
echo NONE >"$home/picks"
g $'\'/nowhere.exe\'\nfile://'"$home"$'/Downloads/setup_thing.exe\nOther\nn\n' 'ESC' -- install
check "no desktop: falls back to typing" said "type the path"
check "no desktop: says when a path is wrong" said "There's no file at /nowhere.exe"
check "no desktop: file:// path accepted" logged "umu-run $home/Downloads/setup_thing.exe"
# pick-file not installed at all: also typing.
: >"$log"
mv "$fakes/pick-file" "$work/pick-file.off"
g $'~/Downloads/setup_thing.exe\nOther 2\nn\n' 'ESC' -- install
check "no pick-file: ~ path typed" logged "umu-run $home/Downloads/setup_thing.exe"
mv "$work/pick-file.off" "$fakes/pick-file"

# 9. "Show every exe" fallback finds a hidden one.
g $'Thing\n\n\n' '|^\+all' '|unins000' -- install "$home/Downloads/setup_thing.exe"
check "show all: hidden exes listed" shown 2 "unins000.exe"
check "show all: picked exe saved" conf_has thing "exe = drive_c/GOG Games/Dead Cells/unins000.exe"

# 10. Adding a game that's already unpacked.
new_home
mkdir -p "$home/Downloads/Celeste"
touch "$home/Downloads/Celeste/Celeste.exe"
g $'\nn\nn\n\n' -- add "$home/Downloads/Celeste/Celeste.exe"
check "add: name suggested from the folder" conf_has celeste "name = Celeste"
check "add: exe kept where it is when answered n" conf_has celeste "exe = ~/Downloads/Celeste/Celeste.exe"
check "add: fresh prefix of its own" conf_has celeste "prefix = ~/Games/celeste"
check "add: Radeon off when answered n" conf_has celeste "flags = gamemode mangohud"
: >"$log"
g '' -- play celeste
check "add: plays the exe outside the prefix" logged "umu-run $home/Downloads/Celeste/Celeste.exe"
check "add: with its own prefix" logged "WINEPREFIX=$home/Games/celeste "

# add with no path opens the file window in the home folder.
mkdir -p "$home/Games-unpacked/Tunic"
touch "$home/Games-unpacked/Tunic/Tunic.exe"
echo "$home/Games-unpacked/Tunic/Tunic.exe" >"$home/picks"
g $'\n\n\n' -- add
check "add: file window starts in home" logged "pick-file --title Pick the game's .exe --folder $home "
check "add: picked exe saved" conf_has tunic "exe = ~/Games-unpacked/Tunic/Tunic.exe"
# The exe list's "choose" row opens the file window in the prefix.
mkdir -p "$home/Games/tunic/drive_c/Other"
touch "$home/Games/tunic/drive_c/Other/Real.exe"
echo "$home/Games/tunic/drive_c/Other/Real.exe" >"$home/picks"
g '' '|^exe' '|^\+type' 'ESC' -- edit tunic
check "edit exe: file window starts in drive_c" logged "--folder $home/Games/tunic/drive_c"
check "edit exe: chosen exe saved inside the prefix" conf_has tunic "exe = drive_c/Other/Real.exe"
# Proton folder chosen in the file window (folder mode).
mkdir -p "$home/Protons/GE-Custom"
touch "$home/Protons/GE-Custom/proton"
echo "$home/Protons/GE-Custom" >"$home/picks"
g '' '|^proton' '|^\+type' 'ESC' -- edit tunic
check "proton folder: file window in folder mode" logged "--directory"
check "proton folder: saved with ~" conf_has tunic "proton = ~/Protons/GE-Custom"

# A game unpacked to ~/Games/Balatro: its prefix must not be ~/Games/balatro
# (the same name apart from case) or that very folder.
mkdir -p "$home/Games/Balatro"
touch "$home/Games/Balatro/Balatro.exe"
g $'\nn\n\n\n' -- add "$home/Games/Balatro/Balatro.exe"
check "unpacked in ~/Games: prefix kept apart from the game" conf_has balatro "prefix = ~/Games/balatro-prefix"
check "unpacked in ~/Games: no look-alike folder made" not test -e "$home/Games/balatro"
mkdir -p "$home/Games/hollow-knight"
touch "$home/Games/hollow-knight/hollow_knight.exe"
g $'Hollow Knight\nn\n\n\n' -- add "$home/Games/hollow-knight/hollow_knight.exe"
check "same name: prefix not inside the game folder" conf_has hollow-knight "prefix = ~/Games/hollow-knight-prefix"

# An exe already inside a prefix (made by Lutris, say) keeps that prefix.
mkdir -p "$work/elsewhere/old-prefix/drive_c/Games/Hades"
touch "$work/elsewhere/old-prefix/drive_c/Games/Hades/Hades.exe"
g $'Hades\n\n\n' -- add "$work/elsewhere/old-prefix/drive_c/Games/Hades/Hades.exe"
check "add in a prefix: uses that prefix" conf_has hades "prefix = $work/elsewhere/old-prefix"
check "add in a prefix: exe inside it" conf_has hades "exe = drive_c/Games/Hades/Hades.exe"

# 10b. One folder per game: an unpacked game moves into its prefix.
home10=$home log10=$log out10=$out
new_home
bala="$home/Games/Balatro"
mkdir -p "$bala/data" "$home/Games/hollow-knight/bin" "$home/Downloads/packs/Tunic" "$home/Games/one drive"
touch "$bala/Balatro.exe" "$bala/data/a b" "$home/Games/hollow-knight/bin/hk.exe" "$home/Games/hollow-knight/top.dll" \
    "$home/Downloads/packs/Tunic/Tunic.exe" "$home/Downloads/packs/other" "$home/Downloads/loose.exe"
g $'\n\n\n\n' -- add "$bala/Balatro.exe"
check "one folder: Enter moves the game in" test -f "$home/Games/balatro/drive_c/Games/Balatro/data/a b"
check "one folder: the old folder is gone" not test -e "$bala"
check "one folder: prefix" conf_has balatro "prefix = ~/Games/balatro"
check "one folder: exe inside it" conf_has balatro "exe = drive_c/Games/Balatro/Balatro.exe"
: >"$log"
g '' -- play balatro
check "one folder: plays from there" logged "cwd=$home/Games/balatro/drive_c/Games/Balatro"
g $'Hollow Knight\n\n\n\n' -- add "$home/Games/hollow-knight/bin/hk.exe"
check "one folder, same name: the whole game moves, not just bin" test -f "$home/Games/hollow-knight/drive_c/Games/hollow-knight/top.dll"
check "one folder, same name: exe" conf_has hollow-knight "exe = drive_c/Games/hollow-knight/bin/hk.exe"
check "one folder, same name: nothing left over" not test -e "$home/Games/hollow-knight.moving"
g $'\n\n\n\n' -- add "$home/Downloads/packs/Tunic/Tunic.exe"
check "one folder: deeper in Downloads, Enter leaves it" conf_has tunic "exe = ~/Downloads/packs/Tunic/Tunic.exe"
g $'Loose\n\n\n' -- add "$home/Downloads/loose.exe"
check "one folder: an exe loose in Downloads stays" test -f "$home/Downloads/loose.exe"
check "one folder: and isn't asked about" not said "whole folder"
# Two listed games in one folder: moving one would break the other.
mkdir -p "$home/Games/Duo"
touch "$home/Games/Duo/a.exe" "$home/Games/Duo/b.exe"
g $'Duo A\nn\n\n\n' -- add "$home/Games/Duo/a.exe"
g $'Duo B\n\n\n' -- add "$home/Games/Duo/b.exe"
check "one folder: a folder two games share isn't moved" test -f "$home/Games/Duo/a.exe"
check "one folder: shared, exe stays" conf_has duo-b "exe = ~/Games/Duo/b.exe"

# An existing pair, as on David's PC: games edit joins it, saves untouched.
new_home
mkdir -p "$home/.config/games" "$home/Games/Balatro" "$home/Games/balatro/drive_c/users/steamuser/AppData/Roaming/Balatro"
touch "$home/Games/Balatro/Balatro.exe"
bsave="$home/Games/balatro/drive_c/users/steamuser/AppData/Roaming/Balatro/save.jkr"
echo progress >"$bsave"
printf 'name = Balatro\nprefix = ~/Games/balatro\nexe = ~/Games/Balatro/Balatro.exe\nflags = gpu\nargs = -keep\n' >"$home/.config/games/balatro.conf"
g $'n\n' '|^onefolder' 'ESC' -- edit balatro
check "join: n changes nothing" test -f "$home/Games/Balatro/Balatro.exe"
g $'\n' '|^onefolder' 'ESC' -- edit balatro
check "join: game moved in" test -f "$home/Games/balatro/drive_c/Games/Balatro/Balatro.exe"
check "join: one folder left" test "$(ls "$home/Games")" = balatro
check "join: save untouched" grep -qx progress "$bsave"
check "join: exe updated" conf_has balatro "exe = drive_c/Games/Balatro/Balatro.exe"
check "join: settings kept" conf_has balatro "args = -keep"
check "join: not offered again" not shown 2 "onefolder"
g '' -- saves
check "join: saves still found" said "$bsave"
# A game already in there is never overwritten.
mkdir -p "$home/Games/Balatro"
echo new >"$home/Games/Balatro/Balatro.exe"
sed -i 's|^exe = .*|exe = ~/Games/Balatro/Balatro.exe|' "$home/.config/games/balatro.conf"
g $'\n\n' '|^onefolder' 'ESC' -- edit balatro
check "join: refuses when a game is already there" said "nothing was moved"
check "join: refused, game stays" grep -qx new "$home/Games/Balatro/Balatro.exe"

# After a reinstall: restored saves that sit next to the exe win over the
# download's, also when the new download's folder has another name.
new_home
mkdir -p "$home/.config/games" "$home/Games/foo/drive_c/Games/Foo/Saves" "$home/Games/Foo v2/Saves"
echo mine >"$home/Games/foo/drive_c/Games/Foo/Saves/1.sav"
echo blank >"$home/Games/Foo v2/Saves/1.sav"
touch "$home/Games/Foo v2/foo.exe"
printf 'name = Foo\nprefix = ~/Games/foo\nexe = drive_c/Games/Foo/foo.exe\nargs = -keep\n' >"$home/.config/games/foo.conf"
g $'foo\n\n' -- add "$home/Games/Foo v2/foo.exe"
check "restored: game moved to its old place" test -f "$home/Games/foo/drive_c/Games/Foo/foo.exe"
check "restored: my saves win" grep -qx mine "$home/Games/foo/drive_c/Games/Foo/Saves/1.sav"
check "restored: no spare copy left" not test -e "$home/Games/foo/drive_c/Games/Foo.saves"
check "restored: settings kept" conf_has foo "args = -keep"
check "restored: exe" conf_has foo "exe = drive_c/Games/Foo/foo.exe"

home=$home10 log=$log10 out=$out10
# 11. The list: Enter plays, then Enter brings the list back, Esc leaves.
: >"$log"
g $'\n' '|Celeste' 'ESC' -- ''
check "list: shows games by name" shown 1 "Celeste"
check "list: offers install" shown 1 "Install a game from its setup.exe"
check "list: offers add" shown 1 "Add a game that is already unpacked"
check "list: Enter plays" logged "umu-run $home/Downloads/Celeste/Celeste.exe"
check "list: came back after playing" test -f "$home/fzf.list2"
check "list: has keys for edit, winetricks, folder, remove" logged "--expect ctrl-e,ctrl-w,ctrl-o,ctrl-d"
check "list: preview calls games preview" eval "grep -qF -- 'preview {1}' \"\$log\""
g '' -- '' 2>/dev/null
g '' 'ESC' -- cel
check "list: games WORD starts with WORD typed" logged "--query cel"

# 12. Removing.
touch "$home/Games/celeste/save.dat"
g $'y\nn\n' -- remove celeste
check "remove: .conf gone" not test -e "$home/.config/games/celeste.conf"
check "remove: launcher file gone" not test -e "$home/.local/share/applications/games-celeste.desktop"
check "remove: prefix kept when answered n" test -f "$home/Games/celeste/save.dat"
check "remove: game's own folder untouched" test -f "$home/Downloads/Celeste/Celeste.exe"
check "remove: says the folder is untouched" said "Its own folder is untouched"
g $'y\ny\n' -- remove hades
check "remove: a prefix outside ~/Games is never deleted" test -f "$work/elsewhere/old-prefix/drive_c/Games/Hades/Hades.exe"
check "remove: says it left it" said "Left "
g $'\n' -- remove nothing-here
check "remove: unknown name refused" said 'no game called "nothing-here"'
new_home
g $'Dead Cells\n\n\n' '|DeadCells.exe' -- install "$setup"
g $'n\n' -- remove dead-cells
check "remove: n keeps the game" test -f "$home/.config/games/dead-cells.conf"
g $'y\ny\n' -- remove dead-cells
check "remove: y y deletes the prefix in ~/Games" not test -e "$home/Games/dead-cells"
check "remove: ~/Games itself stays" test -d "$home/Games"

# 12b. Removing never deletes anything outside ~/Games, nor ~/Games itself,
# nor a prefix another game still uses.
new_home
g $'Dead Cells\n\n\n' '|DeadCells.exe' -- install "$setup"
g $'Dead Cells Launcher\n\n\n' -- add "$home/Games/dead-cells/drive_c/GOG Games/Dead Cells/Launcher.exe"
check "shared: the second game uses the same prefix" conf_has dead-cells-launcher "prefix = ~/Games/dead-cells"
g $'y\ny\n' -- remove dead-cells
check "shared: a prefix another game uses is kept" test -f "$home/Games/dead-cells/drive_c/GOG Games/Dead Cells/Launcher.exe"
check "shared: says why" said "Dead Cells Launcher still use(s) it"
check "shared: the removed game is off the list" not test -e "$home/.config/games/dead-cells.conf"
check "shared: the other game is still listed" test -f "$home/.config/games/dead-cells-launcher.conf"
g $'y\ny\n' -- remove dead-cells-launcher
check "shared: the last game out may delete it" not test -e "$home/Games/dead-cells"

# Hand-edited prefixes that point at ~/Games itself, out of it with .., at
# ~, or through a link inside ~/Games to somewhere else.
mkdir -p "$home/Games/keep-me" "$home/Documents" "$work/outside-$homes"
touch "$home/Games/keep-me/save.dat" "$home/Documents/thesis.odt" "$work/outside-$homes/save.dat"
ln -s "$work/outside-$homes" "$home/Games/linked"
for p in '~/Games' '~/Games/' '~/Games/../Documents' '~' '~/Games/linked' '~/Games/keep-me/..'; do
    printf 'name = Odd\nprefix = %s\nexe = drive_c/odd.exe\n' "$p" >"$home/.config/games/odd.conf"
    g $'y\ny\n' -- remove odd
    check "odd prefix $p: the game is still removed" not test -e "$home/.config/games/odd.conf"
done
check "odd prefixes: ~/Games and what is in it survive" test -f "$home/Games/keep-me/save.dat"
check "odd prefixes: ~/Documents survives" test -f "$home/Documents/thesis.odt"
check "odd prefixes: a folder a link in ~/Games points to survives" test -f "$work/outside-$homes/save.dat"
check "odd prefixes: the home folder survives" test -d "$home/Documents"

# A cancelled install into a prefix that was already there (kept, with its
# saves, when the game was removed before) never offers to delete it.
mkdir -p "$home/Games/thing/drive_c/users"
touch "$home/Games/thing/drive_c/users/save.dat"
echo installer >"$home/Downloads/setup_thing.exe"
g $'Thing\ny\n' 'ESC' -- install "$home/Downloads/setup_thing.exe"
check "cancel into an old prefix: its saves are kept" test -f "$home/Games/thing/drive_c/users/save.dat"
check "cancel into an old prefix: says it kept it" said "it was there before this install"
check "cancel into an old prefix: nothing saved" not test -e "$home/.config/games/thing.conf"

# 13. Other PCs (a friend's): one graphics chip, or an NVIDIA second chip.
one="$work/one-gpu/class/drm"
mkdir -p "$one/card0" "$work/one-gpu/devices/0000:00:02.0"
echo 0x8086 >"$work/one-gpu/devices/0000:00:02.0/vendor"
echo 1 >"$work/one-gpu/devices/0000:00:02.0/boot_vga"
ln -s "$work/one-gpu/devices/0000:00:02.0" "$one/card0/device"
new_home
mkdir -p "$home/Downloads/Celeste"
touch "$home/Downloads/Celeste/Celeste.exe"
SYS_DRM="$one" g $'\nn\n\n' -- add "$home/Downloads/Celeste/Celeste.exe"
check "one chip: no GPU question, gamemode still asked" conf_has celeste "flags = gamemode mangohud"
: >"$log"
SYS_DRM="$one" g '' -- play celeste
check "one chip: no DRI_PRIME" logged "DRI_PRIME= "
check "one chip: MangoHud reports that chip" logged "hud: pci_dev=0000:00:02.0"

SYS_DRM="$one" g '' -- edit celeste   # Esc at once
sed -i 's/^flags = .*/flags = gpu mangohud/' "$home/.config/games/celeste.conf"
: >"$log"
SYS_DRM="$one" g '' -- play celeste
check "one chip: a gpu flag does no harm" logged "umu-run $home/Downloads/Celeste/Celeste.exe"

# NVIDIA's driver on the second chip; it comes first in /sys (card0).
nv="$work/nv/class/drm"
mkdir -p "$nv/card0" "$nv/card1" "$work/nv/devices/0000:01:00.0" "$work/nv/devices/0000:00:02.0" "$work/nv/drivers/nvidia"
echo 0x10de >"$work/nv/devices/0000:01:00.0/vendor"
echo 0 >"$work/nv/devices/0000:01:00.0/boot_vga"
ln -s "$work/nv/drivers/nvidia" "$work/nv/devices/0000:01:00.0/driver"
echo 0x8086 >"$work/nv/devices/0000:00:02.0/vendor"
echo 1 >"$work/nv/devices/0000:00:02.0/boot_vga"
ln -s "$work/nv/devices/0000:01:00.0" "$nv/card0/device"
ln -s "$work/nv/devices/0000:00:02.0" "$nv/card1/device"
new_home
mkdir -p "$home/Downloads/Celeste"
touch "$home/Downloads/Celeste/Celeste.exe"
SYS_DRM="$nv" g $'\n\ny\n\n' -- add "$home/Downloads/Celeste/Celeste.exe"
: >"$log"
check "nvidia: second chip asked about and on" conf_has celeste "flags = gpu gamemode mangohud"
SYS_DRM="$nv" g '' -- play celeste
check "nvidia: offload variables set" logged "NV=1"
check "nvidia: no DRI_PRIME" logged "DRI_PRIME= "
check "nvidia: MangoHud reports the NVIDIA chip" logged "hud: pci_dev=0000:01:00.0"
sed -i 's/^flags = .*/flags = mangohud/' "$home/.config/games/celeste.conf"
: >"$log"
SYS_DRM="$nv" g '' -- play celeste
check "nvidia off: MangoHud reports the screen's chip (boot_vga), not card0" logged "hud: pci_dev=0000:00:02.0"

# 14. Without umu-run it says what to install.
nofakes="$work/no-umu"
mkdir -p "$nofakes"
cp "$fakes/fzf" "$nofakes/"
HOME="$home" PATH="$nofakes:/usr/bin:/bin" "$games" install "$setup" >"$work/no-umu.out" 2>&1 </dev/null
check "no umu: says to install umu-launcher" grep -qF "sudo pacman -S umu-launcher" "$work/no-umu.out"

# 15. Save files, laid out as on David's PC: Balatro keeps them in the
#     prefix, ULTRAKILL next to its exe. Then a reinstall: only the settings
#     and saves are there, and the same name picks them up again.
new_home
mkdir -p "$home/.config/games"
bal="$home/Games/balatro/drive_c/users/steamuser/AppData"
ultra="$home/Games/ultrakill/drive_c/Games/ULTRAKILL"
mkdir -p "$bal/Roaming/Balatro/1" "$bal/Local/Temp" "$bal/Local/dxvk" "$bal/Roaming/Microsoft/Windows" \
    "$home/Games/Balatro" "$ultra/Saves/Slot 1" "$ultra/Preferences" "$ultra/ULTRAKILL_Data"
touch "$bal/Roaming/Balatro/1/save.jkr" "$bal/Local/Temp/junk" "$bal/Local/dxvk/a.bin" "$bal/Roaming/Balatro/x.log" \
    "$bal/Roaming/Microsoft/Windows/w" "$home/Games/Balatro/Balatro.exe" \
    "$ultra/ULTRAKILL.exe" "$ultra/Saves/Slot 1/general.bepis" "$ultra/Preferences/Prefs.json" "$ultra/ULTRAKILL_Data/big"
ln -s steamuser "$home/Games/balatro/drive_c/users/nobloat"
printf 'name = Balatro\nprefix = ~/Games/balatro\nexe = ~/Games/Balatro/Balatro.exe\nflags = gpu\nargs = -keep\n' >"$home/.config/games/balatro.conf"
printf 'name = ULTRAKILL\nprefix = ~/Games/ultrakill\nexe = drive_c/Games/ULTRAKILL/ULTRAKILL.exe\nflags = gpu\nargs = -keep\n' >"$home/.config/games/ultrakill.conf"
printf '%s\t%s\n' balatro "$bal/Roaming/Balatro/1/save.jkr" \
    ultrakill "$ultra/Preferences/Prefs.json" ultrakill "$ultra/Saves/Slot 1/general.bepis" >"$work/want-saves"
g '' -- saves
check "saves: exactly the save files, no caches, logs or game files" cmp -s "$out" "$work/want-saves"

g $'Balatro\nBalatro 2\n\n\n' -- add "$home/Games/Balatro/Balatro.exe"
check "back: a game that still works is not replaced" said "already on your list"
rm -rf "$home/Games/Balatro"
mkdir -p "$home/Games/Balatro v2"
touch "$home/Games/Balatro v2/Balatro.exe"
g $'balatro\nn\n' -- add "$home/Games/Balatro v2/Balatro.exe"
check "back: add points the old entry at the new exe" conf_has balatro "exe = ~/Games/Balatro v2/Balatro.exe"
check "back: add keeps the old prefix" conf_has balatro "prefix = ~/Games/balatro"
check "back: add keeps the settings" conf_has balatro "args = -keep"
check "back: add keeps the save" test -f "$bal/Roaming/Balatro/1/save.jkr"
rm "$ultra/ULTRAKILL.exe"
g $'ULTRAKILL\n' 'DeadCells.exe' -- install "$setup"
check "back: install runs in the old prefix" logged "WINEPREFIX=$home/Games/ultrakill "
check "back: install keeps the settings" conf_has ultrakill "args = -keep"
check "back: install takes the picked exe" conf_has ultrakill "exe = drive_c/GOG Games/Dead Cells/DeadCells.exe"
check "back: install keeps the save" test -f "$ultra/Saves/Slot 1/general.bepis"
# The installer puts the exe where the settings expect it: nothing to pick.
rm "$home/Games/ultrakill/drive_c/GOG Games/Dead Cells/DeadCells.exe"
: >"$log"
g $'ULTRAKILL\n' -- install "$setup"
check "back: same place, no questions" said "ULTRAKILL is back"
check "back: same place, no list shown" not logged "fzf "

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
