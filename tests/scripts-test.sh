#!/usr/bin/env bash
# shellcheck disable=SC2088  # folder-sync tests pass a literal ~, as typed
# Checks the Wayland tool scripts (recorder, screenshot, clipboard, Wi-Fi,
# night light, caffeine, keybind cheat sheet, VPN, mic mute, rmpc player view, earbuds ambient sound, folder sync, bar layout, wallpaper, theme menu) and
# the files that call them.
# Run from anywhere:  bash tests/scripts-test.sh
#
# Every outside program (rofi, grim, wf-recorder, nmcli, rsync, ...) is
# replaced by a fake that only writes down how it was called, so nothing on
# your screen, network or USB stick is touched. Each test then checks the
# script called the right programs with the right options.
# Passing here does NOT prove anything works on the live desktop.

set -uo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
rofi_dir="$repo/home/rofi/.config/rofi"
cli_dir="$repo/home/mango/.config/mango/cli"
scripts=(
    "$rofi_dir/rofi-record.sh" "$cli_dir/screenshot" "$cli_dir/reload" "$cli_dir/scratchpad"
    "$rofi_dir/rofi-clipboard.sh"
    "$cli_dir/night-light" "$cli_dir/caffeine" "$repo/home/bin/.local/bin/folder-sync"
    "$repo/home/bin/.local/bin/bar-layout" "$rofi_dir/rofi-bar-layout.sh"
    "$repo/home/bin/.local/bin/secrets-backup" "$repo/home/bin/.local/bin/vpn" "$repo/home/bin/.local/bin/mic-mute" "$repo/home/bin/.local/bin/osd" "$repo/home/bin/.local/bin/buds" "$repo/home/bin/.local/bin/gpu" "$repo/home/bin/.local/bin/cache-clean" "$repo/home/bin/.local/bin/walls" "$repo/home/waybar/.config/waybar/music.sh" "$repo/home/hypr/.config/hypr/scripts/lock.sh"
    "$repo/home/bin/.local/bin/wallpaper" "$rofi_dir/rofi-wallpaper.sh" "$rofi_dir/rofi-theme.sh" "$rofi_dir/rofi-keys.sh"
)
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
logged() { grep -qF -- "$1" "$log"; }   # logged "wf-recorder -g"  => some call contained it

# Fakes. Each logs "name args" to $FAKE_LOG.
#   rofi answers with the next line of $FAKE_ANSWERS.
#   pgrep succeeds only for names listed in $FAKE_RUNNING (so does `awww query`
#   for awww-daemon).
#   Fakes listed in $FAKE_FAIL exit 1.
#   nmcli and pactl print canned output; mountpoint succeeds if $FAKE_MOUNTED=1.
mkdir -p "$work/fakebin"
for cmd in rofi slurp grim wl-copy notify-send pgrep pkill pactl wf-recorder setsid \
    mmsg swaync-client bar-layout wlsunset hypridle cliphist nmcli mountpoint rsync sleep waybar paccache sudo awww; do
    cat >"$work/fakebin/$cmd" <<'EOF'
#!/usr/bin/env bash
name=$(basename "$0")
echo "$name $*" >>"$FAKE_LOG"
[[ " ${FAKE_FAIL:-} " == *" $name "* ]] && exit 1
case $name in
    rofi)
        cat >"$FAKE_LOG.stdin"
        n=$(( $(cat "$FAKE_LOG.n" 2>/dev/null || echo 0) + 1 ))
        echo "$n" >"$FAKE_LOG.n"
        sed -n "${n}p" "$FAKE_ANSWERS"
        ;;
    slurp) cat >"$FAKE_LOG.boxes"; echo "10,20 300x200" ;;
    # A 1 second wait (the recorder giving wf-recorder time to fail) takes
    # 0.2 s here, enough for a fake wf-recorder to have stopped.
    sleep) [[ $1 == 1 ]] && /usr/bin/sleep 0.2 ;;
    mmsg)
        [[ "$*" == "get cursorpos" ]] && echo '{"x":10.5,"y":20.2,"monitor":"HDMI-A-2"}'
        [[ "$*" == "get all-clients" ]] && echo "${FAKE_WINDOWS:-}" ;;
    pgrep) [[ " ${FAKE_RUNNING:-} " == *" ${*: -1} "* ]]; exit ;;
    # `awww query` answers only while awww-daemon is listed as running.
    awww) [[ $1 == query ]] && { [[ " ${FAKE_RUNNING:-} " == *" awww-daemon "* ]]; exit; } ;;
    pactl)
        case $1 in
            get-default-source) echo mic0 ;;
            get-default-sink) echo speakers0 ;;
            load-module) echo $((RANDOM % 100 + 500)) ;;
        esac
        ;;
    cliphist) [[ $1 == list ]] && printf '3\tworld\n2\t[[ binary data 955 KiB png 1200x675 ]]\n1\thello\n'
        [[ $1 == decode ]] && { tee -a "$FAKE_LOG.decoded"; echo >>"$FAKE_LOG.decoded"; } ;;
    wl-copy) cat >/dev/null ;;
    paccache) echo "==> finished dry run: 3 candidates (disk space saved: 12.00 MiB)" ;;
    wf-recorder) /usr/bin/sleep 0.6 ;;   # keeps recording for a moment
    mountpoint) [[ ${FAKE_MOUNTED:-0} == 1 ]]; exit ;;
    nmcli)
        case "$*" in
            "-t -f WIFI radio") echo "${FAKE_WIFI:-enabled}" ;;
            "-t -f IN-USE,SIGNAL,SECURITY,SSID device wifi list --rescan no")
                printf '*:80:WPA2:Home\n :40:WPA2:Cafe\\:Guest\n :90::Open Net\n :30:WPA2:Home\n :50:WPA2:\n' ;;
            "-t -f NAME connection show") echo Home ;;
        esac
        ;;
esac
exit 0
EOF
    chmod +x "$work/fakebin/$cmd"
done

# run <script> [args...] with HOME, answers and fakes set up fresh.
# Set ANSWERS, RUNNING, MOUNTED, FAIL, WIFI before calling.
run() {
    home="$work/home$((++runs))"
    mkdir -p "$home/Music"
    touch "$home/Music/song.mp3"
    [[ -n ${PRESETS:-} ]] && install -D -m644 "$PRESETS" "$home/.config/folder-sync/presets"
    log="$home/calls.log"
    : >"$log"
    printf '%s\n' "${ANSWERS[@]}" >"$home/answers"
    HOME="$home" XDG_CONFIG_HOME="$home/.config" XDG_RUNTIME_DIR="$home" USER=tester \
        PATH="$work/fakebin:$PATH" FAKE_LOG="$log" FAKE_ANSWERS="$home/answers" \
        FAKE_RUNNING="${RUNNING:-}" FAKE_MOUNTED="${MOUNTED:-0}" FAKE_FAIL="${FAIL:-}" \
        FAKE_WIFI="${WIFI:-enabled}" "$@" >"$home/out" 2>&1 </dev/null
    # The recorder starts wf-recorder in the background; give it a moment to log.
    [[ $1 == *rofi-record.sh ]] && sleep 0.3
    return 0
}
runs=0

# 1. shellcheck and executable bits.
if command -v shellcheck >/dev/null; then
    check "shellcheck found problems" shellcheck "${scripts[@]}" "$repo/tests/scripts-test.sh"
else
    echo "skip: shellcheck not installed"
fi
for s in "${scripts[@]}"; do check "$s is not executable" test -x "$s"; done

# 2. No X11-only or replaced tools are left in configs and scripts.
check "an X11 tool or gammastep is still used" \
    not grep -rlE 'xclip|x11grab|xdpyinfo|\bslop\b|gammastep|hyprctl' \
    "$repo/home/rofi" "$repo/home/mango" "$repo/home/waybar" "$repo/home/wlogout" "$repo/home/swaync" "$repo/home/hypr" "$repo/home/bin"

# 3. Recorder.
# No Intel video driver here, so x264 makes the picture.
export VAAPI_DRIVER_DIR="$work/no-vaapi"
ANSWERS=("󰍭  Muted (No Audio)"); RUNNING=""
run "$rofi_dir/rofi-record.sh"
check "recorder: asks only for the sound (one menu)" test "$(grep -c '^rofi ' "$log")" -eq 1
check "recorder: no region picking" not logged "slurp"
check "recorder: muted, whole screen under the mouse" logged "wf-recorder -o HDMI-A-2 -c libx264 -p preset=ultrafast -p crf=16"
check "recorder: muted has no audio" not logged "--audio"
check "recorder: no driver, no hardware try" not logged "h264_vaapi"
check "recorder: file in ~/Videos/Recordings" grep -qE "wf-recorder .*-f $home/Videos/Recordings/rec_.*\.mp4" "$log"

ANSWERS=("󰍬  Microphone Only")
run "$rofi_dir/rofi-record.sh"
check "recorder: mic" logged "wf-recorder -o HDMI-A-2 --audio=mic0"

ANSWERS=("󰎆  PC Audio Only")
run "$rofi_dir/rofi-record.sh"
check "recorder: PC audio" logged "wf-recorder -o HDMI-A-2 --audio=speakers0.monitor"

# With the Intel driver: the graphics chip is tried first. The fake
# wf-recorder stops at once, as a refusing chip would, so x264 takes over.
intel_node=""
for node in /dev/dri/renderD*; do
    [[ $(cat "/sys/class/drm/${node##*/}/device/vendor" 2>/dev/null) == 0x8086 ]] && intel_node=$node
done
if [[ -n $intel_node ]]; then
    mkdir -p "$work/vaapi"; : >"$work/vaapi/i965_drv_video.so"
    export VAAPI_DRIVER_DIR="$work/vaapi"
    ANSWERS=("󰍭  Muted (No Audio)")
    FAIL="wf-recorder" run "$rofi_dir/rofi-record.sh"
    check "recorder: tries the Intel chip first" logged "wf-recorder -o HDMI-A-2 -c h264_vaapi -d $intel_node"
    check "recorder: falls back to x264 when the chip refuses" logged "-c libx264 -p preset=ultrafast"
    export VAAPI_DRIVER_DIR="$work/no-vaapi"
else
    echo "skip: no Intel graphics here, hardware-recording path not tried"
fi

ANSWERS=("󰋎  Mic + PC Audio")
run "$rofi_dir/rofi-record.sh"
check "recorder: mix makes a null sink" logged "pactl load-module module-null-sink sink_name=rec_mix"
check "recorder: mix loops the mic" logged "module-loopback source=mic0 sink=rec_mix"
check "recorder: mix loops PC sound" logged "module-loopback source=speakers0.monitor sink=rec_mix"
check "recorder: mix records rec_mix" logged "wf-recorder -o HDMI-A-2 --audio=rec_mix.monitor"
check "recorder: mix ids saved" test "$(wc -l <"$home/rofi-record-mix")" -eq 3
check "recorder: a working recording is not called failed" not logged "did not start"
mixhome=$home

FAIL="wf-recorder" run "$rofi_dir/rofi-record.sh"
check "recorder: says so when it can't start" logged "Recording did not start"
check "recorder: a failed start removes the mix" test "$(grep -c 'pactl unload-module' "$log")" -eq 3

# Stop: second press while wf-recorder runs. Reuse the home with the mix file.
home=$mixhome log="$home/calls.log"; : >"$log"
HOME="$home" XDG_RUNTIME_DIR="$home" PATH="$work/fakebin:$PATH" FAKE_LOG="$log" \
    FAKE_RUNNING="wf-recorder" "$rofi_dir/rofi-record.sh" >/dev/null 2>&1
check "recorder: stop sends INT" logged "pkill -INT -x wf-recorder"
check "recorder: stop removes the mix" test "$(grep -c 'pactl unload-module' "$log")" -eq 3
check "recorder: stop deletes the id file" not test -e "$home/rofi-record-mix"
check "recorder: stop opens no menu" not logged "rofi"

ANSWERS=("")
run "$rofi_dir/rofi-record.sh"
check "recorder: Escape records nothing" not grep -q "^wf-recorder" "$log"

# 4. Screenshot: drag an area. Plain = copy only; "save" = copy AND save.
ANSWERS=()
run "$cli_dir/screenshot"
check "screenshot: drags an area" logged "slurp"
check "screenshot: takes the area" logged "grim -g 10,20 300x200 -"
check "screenshot: copies a PNG" logged "wl-copy --type image/png"
check "screenshot: plain key saves nothing" not eval "ls \"\$home\"/Pictures/Screenshots/shot_*.png >/dev/null 2>&1"
run "$cli_dir/screenshot" save
check "screenshot save: saves the file" eval "ls \"\$home\"/Pictures/Screenshots/shot_*.png >/dev/null"
check "screenshot save: also copies a PNG" logged "wl-copy --type image/png"
# Windows as Mango prints them (one line): one on screen with an awkward
# title, one on another workspace, one hidden with Super+minus.
win() {   # win TITLE VISIBLE FULLSCREEN MINIMIZED X
    printf '{"id":7,"title":"%s","is_visible":%s,"is_fullscreen":%s,"is_minimized":%s,"x":%s,"y":48,"width":900,"height":1000,"scroller_proportion":0.5}' "$@"
}
export FAKE_WINDOWS
FAKE_WINDOWS="[$(win '},{\"id\":1,\"x\":5,\"is_visible\":true' true false false 12),$(win b false false false 500),$(win c true false true 600)]"
run "$cli_dir/screenshot"
check "screenshot: a click can take the whole screen" logged "slurp -o"
check "screenshot: offers only the windows on screen" test "$(cat "$log.boxes")" = "12,48 900x1000"
FAKE_WINDOWS="[$(win a true false false 12),$(win game true true false 0)]"
run "$cli_dir/screenshot"
check "screenshot: under a fullscreen window offers none behind it" test ! -s "$log.boxes"
unset FAKE_WINDOWS
FAIL="slurp" run "$cli_dir/screenshot"
check "screenshot: Escape takes nothing" not logged "grim"

# Reload: Mango, then Waybar and SwayNC.
run "$cli_dir/reload"
check "reload: reloads Mango" logged "mmsg dispatch reload_config"
check "reload: restarts Waybar" logged "bar-layout"
check "reload: reloads SwayNC" logged "swaync-client --reload-config"
check "reload: reloads SwayNC style" logged "swaync-client --reload-css"
# shellcheck disable=SC2016  # the literal text in the script
check "reload: restarts the volume pop-up" grep -qF '"$HOME/.local/bin/osd" restart' "$cli_dir/reload"

# Waybar music module: a stop square when stopped or no player, else the song.
mkdir -p "$work/musicbin"
printf '#!/usr/bin/env bash\nprintf "Playing\\tArtist\\tA \\"quoted\\" song\\nPaused\\tArtist\\tSong\\nStopped\\tArtist\\tSong\\n\\n"\n' >"$work/musicbin/playerctl"
chmod +x "$work/musicbin/playerctl"
music_out=$(PATH="$work/musicbin:$PATH" "$repo/home/waybar/.config/waybar/music.sh")
check "music: starts with a stop square" eval '[[ $(head -1 <<<"$music_out") == "{\"text\":\"󰓛\",\"class\":\"stopped\",\"alt\":\"stopped\"}" ]]'
check "music: playing shows the song, quotes escaped" grep -qF '{"text":"󰐊 Artist - A \"quoted\" song","class":"playing"' <<<"$music_out"
check "music: paused" grep -qF '"class":"paused"' <<<"$music_out"
check "music: stopped and no player both show the square" test "$(grep -c '"class":"stopped"' <<<"$music_out")" -eq 3
# Waybar stops music.sh on every restart; the playerctl it started must stop
# with it (they used to pile up, one per restart).
mkdir -p "$work/musicbin2"
printf '#!/usr/bin/env bash\necho "Playing\tA\tB"\nexec -a "follow-%s" sleep 300\n' "$work" >"$work/musicbin2/playerctl"
chmod +x "$work/musicbin2/playerctl"
PATH="$work/musicbin2:$PATH" "$repo/home/waybar/.config/waybar/music.sh" >/dev/null &
music_pid=$!
for _ in {1..20}; do pgrep -f "follow-$work" >/dev/null && break; sleep 0.1; done
check "music: its playerctl is running" pkill -0 -f "follow-$work"
kill -TERM "$music_pid"; wait "$music_pid" 2>/dev/null
for _ in {1..20}; do pgrep -f "follow-$work" >/dev/null || break; sleep 0.1; done
check "music: stopping it stops its playerctl" not pkill -0 -f "follow-$work"

# gpu: runs the program with DRI_PRIME=1 (the Radeon), and says how without one.
check "gpu: sets DRI_PRIME=1" test "$("$repo/home/bin/.local/bin/gpu" sh -c 'echo $DRI_PRIME')" = 1
check "gpu: no program is an error" not "$repo/home/bin/.local/bin/gpu"

# fish's s and r: plain paru; the installer's lists are never edited.
if command -v fish >/dev/null; then
    rhome="$work/r-home"; mkdir -p "$rhome/mango-dotfiles/packages" "$work/rbin"
    printf '# c\nfoo\nfoobar   # keep\n' >"$rhome/mango-dotfiles/packages/pacman.txt"
    printf 'baz\n' >"$rhome/mango-dotfiles/packages/aur.txt"
    printf '#!/bin/sh\necho "paru $*" >>"%s"\nexit 0\n' "$work/r.log" >"$work/rbin/paru"
    chmod +x "$work/rbin/paru"
    rfish() { HOME="$rhome" PATH="$work/rbin:$PATH" fish --no-config -c "source '$repo/home/fish/.config/fish/conf.d/mango-shortcuts.fish'; $1" >/dev/null 2>&1; }
    # f: every picture must come from the ASCII folder, and options pass through.
    mkdir -p "$rhome/.config/fastfetch/ASCII"
    touch "$rhome/.config/fastfetch/ASCII/"{one,two}.txt
    printf '#!/bin/sh\necho "$*" >>"%s"\n' "$work/f.log" >"$work/rbin/fastfetch"
    chmod +x "$work/rbin/fastfetch"
    rfish "for i in (seq 30); f --logo-padding 1; end"
    check "f: shows a random picture from ASCII/" test "$(sort -u "$work/f.log")" = \
"--file $rhome/.config/fastfetch/ASCII/one.txt --logo-padding 1
--file $rhome/.config/fastfetch/ASCII/two.txt --logo-padding 1"
    check "fastfetch: the default picture exists" test -f \
        "$repo/$(sed -n 's|.*"source": "~/mango-dotfiles/\(.*\)".*|\1|p' "$repo/home/fastfetch/.config/fastfetch/config.jsonc")"
    rfish "r foo baz"
    check "r: removes with paru -Rns" grep -qx "paru -Rns foo baz" "$work/r.log"
    check "r: leaves the installer's pacman.txt alone" grep -qx "foo" "$rhome/mango-dotfiles/packages/pacman.txt"
    check "r: leaves the installer's aur.txt alone" grep -qx "baz" "$rhome/mango-dotfiles/packages/aur.txt"

    # Fakes for s / rf / sf. pacman: -Qe lists qux (extra) and quux (AUR).
    # paru: logs, -Sl prints two repo lines. fzf: logs its options, saves
    # what it was given, "picks" $FZF_PICK on its first run only, then
    # nothing (as Esc would).
    cat >"$work/rbin/pacman" <<EOF
#!/bin/sh
echo "pacman \$*" >>"$work/r.log"
case "\$1" in
    -Qe) printf 'qux 1-1\nquux 2-1\n' ;;
    -Sl) printf 'core linux 6-1 [installed]\nextra qux 1-1 [installed]\n' ;;
esac
EOF
    cat >"$work/rbin/paru" <<EOF
#!/bin/sh
echo "paru \$*" >>"$work/r.log"
[ "\$1" = -Sl ] && printf 'extra steam 1.0-1\naur vesktop unknown-version [installed]\naur newborn unknown-version\n'
exit 0
EOF
    cat >"$work/rbin/fzf" <<EOF
#!/bin/sh
echo "fzf \$*" >>"$work/r.log"
cat >"$work/fzf.in"
n=\$(cat "$work/fzf.n" 2>/dev/null || echo 0); echo \$((n + 1)) >"$work/fzf.n"
[ "\$n" = 0 ] && [ -n "\${FZF_PICK:-}" ] && printf '%s\n' "\$FZF_PICK" | tr '|' '\n'
exit 0
EOF
    printf '#!/bin/sh\nprintf "core\\nextra\\n"\n' >"$work/rbin/pacman-conf"
    # curl: the AUR's version file (one package per line), or a failure.
    cat >"$work/rbin/curl" <<EOF
#!/bin/sh
echo "curl \$*" >>"$work/r.log"
[ "\${CURLFAIL:-}" = 1 ] && exit 22
printf '%s\n' '[' \\
    '{"ID":1,"Name":"vesktop","PackageBaseID":1,"PackageBase":"vesktop","Version":"1:1.2-1","Description":"a \\"Version\\":\\"9\\" b"},' \\
    '{"ID":2,"Name":"other","PackageBaseID":2,"PackageBase":"other","Version":"3-1","Description":null}' ']' | gzip -c
EOF
    chmod +x "$work/rbin/"*
    fresh() { : >"$work/r.log"; rm -f "$work/fzf.n"; }

    # rf: pacman -Qe, with each one's repo, into fzf; the picks go to r; Enter brings the list back.
    fresh
    printf '\n' | FZF_PICK="extra qux 1-1|aur quux 2-1" rfish "rf"
    check "rf: lists explicitly installed packages" grep -qx "pacman -Qe" "$work/r.log"
    check "rf: shows the repo of an official package" grep -qx "extra qux 1-1" "$work/fzf.in"
    check "rf: a package in no repo shows as aur" grep -qx "aur quux 2-1" "$work/fzf.in"
    check "rf: lists only what you installed" test "$(wc -l <"$work/fzf.in")" = 2
    check "rf: fzf lets you pick several" grep -q "^fzf.*--multi" "$work/r.log"
    check "rf: preview shows pacman -Qi" grep -qF "pacman -Qi {2}" "$work/r.log"
    check "rf: removes the picked ones with paru -Rns" grep -qx "paru -Rns qux quux" "$work/r.log"
    check "rf: goes back to the list after removing" test "$(grep -c '^fzf' "$work/r.log")" = 2
    fresh
    rfish "rf disc" </dev/null
    check "rf: typed word starts the search" grep -q "^fzf.*--query disc" "$work/r.log"
    check "rf: Esc / nothing picked removes nothing" not grep -q "^paru" "$work/r.log"

    # s: installs, and leaves the installer's list alone.
    fresh
    rfish "s --needed newapp"
    check "s: installs with paru -S" grep -qx "paru -S --needed newapp" "$work/r.log"
    check "s: adds nothing to the installer's lists" not grep -rq "newapp" "$rhome/mango-dotfiles/packages"

    # sf: paru -Sl into fzf; the picked names (2nd column) go to s.
    fresh
    printf '\n' | FZF_PICK="extra steam 1.0-1|aur vesktop 1.2-1 [installed]" rfish "sf"
    check "sf: lists official and AUR packages (paru -Sl)" grep -qx "paru -Sl" "$work/r.log"
    check "sf: fzf got the repo list" grep -q "^aur vesktop" "$work/fzf.in"
    check "sf: preview shows paru -Si for the name" grep -qF "paru -Si {2}" "$work/r.log"
    check "sf: installs the picked names with paru -S" grep -qx "paru -S steam vesktop" "$work/r.log"
    check "sf: goes back to the list after installing" test "$(grep -c '^fzf' "$work/r.log")" = 2
    fresh
    rfish "sf" </dev/null
    check "sf: Esc installs nothing" not grep -q "^paru -S " "$work/r.log"

    # sf's AUR versions: one download a day, kept when a later one fails.
    vlist="$rhome/.cache/sf/aur-versions"
    check "sf: AUR rows get their version" grep -qx "aur vesktop 1:1.2-1 \[installed\]" "$work/fzf.in"
    check "sf: an AUR package not in the file yet stays unknown" grep -qx "aur newborn unknown-version" "$work/fzf.in"
    check "sf: official rows unchanged" grep -qx "extra steam 1.0-1" "$work/fzf.in"
    check "sf: no second download the same day" not grep -q "^curl" "$work/r.log"
    touch -d '2 days ago' "$vlist"; fresh
    CURLFAIL=1 rfish "sf" </dev/null
    check "sf: tries a new download after a day" grep -q "^curl" "$work/r.log"
    check "sf: a failed download keeps the old versions" grep -q "^aur vesktop 1:1.2-1" "$work/fzf.in"
    rm "$vlist"; fresh
    CURLFAIL=1 rfish "sf" </dev/null
    check "sf: still lists everything without versions" grep -q "^aur vesktop unknown-version" "$work/fzf.in"

    # Ctrl-R: run the script given to fzf, as fzf would, on several searches.
    cat >"$work/rbin/fzf" <<EOF
#!/bin/sh
cat >/dev/null
for a in "\$@"; do case "\$a" in ctrl-r:transform-query:*) printf '%s' "\${a#ctrl-r:transform-query:}" >"$work/next-repo" ;; esac; done
EOF
    rfish "rf" </dev/null
    next_repo() { FZF_QUERY="$1" sh -c "$(cat "$work/next-repo")"; }
    check "Ctrl-R: all -> first repo, keeps the search" test "$(next_repo 'claude desk')" = "^core claude desk"
    check "Ctrl-R: core -> extra" test "$(next_repo '^core claude')" = "^extra claude"
    check "Ctrl-R: extra -> aur, nothing typed" test "$(next_repo '^extra ')" = "^aur "
    check "Ctrl-R: aur -> all" test "$(next_repo '^aur claude')" = "claude"
    check "Ctrl-R: your own ^word is left alone" test "$(next_repo '^corefoo')" = "^core ^corefoo"
else
    echo "skip: fish not installed"
fi

# Scratchpad: one key hides the focused window, or brings a hidden one back.
run "$cli_dir/scratchpad"
check "scratchpad: hides the focused window" logged "mmsg dispatch minimized"

# 5. Clipboard.
ANSWERS=(3)
run "$rofi_dir/rofi-clipboard.sh"
check "clipboard: decodes the picked row" grep -qx $'1\thello' "$log.decoded"
check "clipboard: copies with wl-copy" logged "wl-copy"
check "clipboard: a picture row shows the picture" \
    grep -qaE '^Picture  1200x675  955 KiB.icon.+/2\.png$' "$log.stdin"
check "clipboard: other rows show their text" grep -qax hello "$log.stdin"
check "clipboard: previews are cleaned up" not eval 'ls -d "$home"/clipboard-menu.* >/dev/null 2>&1'
ANSWERS=(0)
run "$rofi_dir/rofi-clipboard.sh"
check "clipboard: clear wipes" logged "cliphist wipe"
check "clipboard: clear copies nothing" not logged "wl-copy"
ANSWERS=()
run "$rofi_dir/rofi-clipboard.sh"
check "clipboard: Esc wipes nothing" not logged "cliphist wipe"
check "clipboard: Esc copies nothing" not logged "wl-copy"

# 7. Night light.
nl="$cli_dir/night-light"
ANSWERS=()
run "$nl" status
check "night-light: off by default" grep -qx false "$home/out"
run "$nl" toggle
check "night-light: toggle starts wlsunset at 3500" logged "setsid -f wlsunset -t 3500 -T 3501"
check "night-light: toggle saves on" grep -qx "true 3500" "$home/.config/mango/cli/night-light.state"
nlhome=$home
nl_again() { HOME="$nlhome" XDG_CONFIG_HOME="$nlhome/.config" PATH="$work/fakebin:$PATH" FAKE_LOG="$nlhome/calls.log" "$nl" "$@" 2>/dev/null; }
check "night-light: status shows on" eval 'nl_again status | grep -qx true'
nl_again set 4200 >/dev/null 2>&1
check "night-light: set restarts at 4200" logged "setsid -f wlsunset -t 4200 -T 4201"
check "night-light: get" test "$(nl_again get)" = 4200
: >"$nlhome/calls.log"; nl_again toggle >/dev/null 2>&1
check "night-light: toggle again stops wlsunset" logged "pkill -x wlsunset"
check "night-light: and starts nothing" not logged "setsid"
check "night-light: keeps the temperature" grep -qx "false 4200" "$nlhome/.config/mango/cli/night-light.state"
: >"$nlhome/calls.log"; nl_again restore
check "night-light: restore does nothing when off" not logged "setsid"
nl_again toggle true >/dev/null 2>&1; : >"$nlhome/calls.log"; nl_again restore
check "night-light: restore switches on" logged "setsid -f wlsunset -t 4200"
nl_again toggle false
check "night-light: SwayNC false" grep -qx "false 4200" "$nlhome/.config/mango/cli/night-light.state"
check "night-light: too cold refused" not nl_again set 1000
check "night-light: bad word refused" not nl_again toggle maybe

# 8. Caffeine.
cf="$cli_dir/caffeine"
RUNNING="hypridle"
run "$cf" toggle
check "caffeine: on stops hypridle" logged "pkill -x hypridle"
RUNNING=""
run "$cf" toggle
check "caffeine: off starts hypridle" logged "setsid -f hypridle"
run "$cf" status
check "caffeine: status on when hypridle is not running" grep -qx on "$home/out"
RUNNING="hypridle"
run "$cf" status
check "caffeine: status off when hypridle runs" grep -qx off "$home/out"
run "$cf" swaync
check "caffeine: SwayNC sees false when hypridle runs" grep -qx false "$home/out"
run "$cf" toggle true
check "caffeine: SwayNC true stops hypridle" logged "pkill -x hypridle"
RUNNING=""
run "$cf" swaync
check "caffeine: SwayNC sees true when hypridle is stopped" grep -qx true "$home/out"
run "$cf" toggle false
check "caffeine: SwayNC false starts hypridle" logged "setsid -f hypridle"
RUNNING="hypridle"
run "$cf" toggle false
check "caffeine: false when already off starts nothing" not logged "setsid"
RUNNING=""
run "$cf" toggle maybe
check "caffeine: bad word refused" grep -q "usage: caffeine toggle" "$home/out"
check "caffeine: bad word changes nothing" not logged "hypridle"

# 9. Folder sync: first a preset tied to one USB stick.
fs="$repo/home/bin/.local/bin/folder-sync"
printf 'music | ~/Music | /run/media/%s/FFFF-F0F9/Music\n' "\$USER" >"$work/fixed-presets"
PRESETS="$work/fixed-presets"
MOUNTED=0
run "$fs" music
check "folder-sync: refuses without the stick" not logged "rsync"
check "folder-sync: says where it looked" grep -q "nothing is mounted at /run/media/tester/FFFF-F0F9" "$home/out"
MOUNTED=1
run "$fs" -n music
check "folder-sync: dry run" logged "--dry-run"
check "folder-sync: only a dry run" test "$(grep -c '^rsync' "$log")" -eq 1
check "folder-sync: mirrors ~/Music to the stick with --delete" \
    grep -qE "^rsync -rt --modify-window=1 --delete .*-- $home/Music/ /run/media/tester/FFFF-F0F9/Music/$" "$log"
run "$fs" music
check "folder-sync: real run copies" grep -qE "^rsync -rt --modify-window=1 --delete --info=progress2 -- $home/Music/ /run/media/tester/FFFF-F0F9/Music/$" "$log"
run "$fs" nosuch
check "folder-sync: unknown preset refused" grep -q "no preset called nosuch" "$home/out"
check "folder-sync: unknown preset lists the real ones" grep -q "music .*~/Music" "$home/out"
run "$fs" list
check "folder-sync: list shows the music preset" grep -q "music .*/run/media/\$USER/FFFF-F0F9/Music" "$home/out"
MOUNTED=0
PRESETS="$repo/home/folder-sync/.config/folder-sync/presets"
run "$fs" music
check "folder-sync: the repo's music preset looks for any USB" grep -q "no USB found" "$home/out"
check "folder-sync: no USB runs nothing" not logged "rsync"
PRESETS=""
run "$fs" add docs "~/Music" "~/Backup"
check "folder-sync: add saves with ~" grep -qx "docs | ~/Music | ~/Backup" "$home/.config/folder-sync/presets"
run "$fs" add "two words" "~/Music" "~/Backup"
check "folder-sync: preset names are one word" grep -q "one word" "$home/out"
run "$fs" add list "~/Music" "~/Backup"
check "folder-sync: command names can't be presets" grep -q "is a folder-sync command" "$home/out"
mkdir -p "$work/emptysrc"
run "$fs" "$work/emptysrc" "$work/emptydst"
check "folder-sync: empty source refused" grep -q "is empty" "$home/out"
check "folder-sync: empty source runs nothing" not logged "rsync"
run "$fs" "~/Music" "~/Music/inside"
check "folder-sync: folder inside the other refused" grep -q "inside the other" "$home/out"

# Real rsync, real files: choosing folders by hand, saving a preset, and the
# question before deleting. Only the stick is left out (a folder in ~).
if command -v rsync >/dev/null; then
    rh="$work/realsync"
    mkdir -p "$rh/Music/album" "$rh/Stick/Music"
    echo a >"$rh/Music/album/one.mp3"
    echo old >"$rh/Stick/Music/gone.mp3"
    rs() { HOME="$rh" XDG_CONFIG_HOME="$rh/.config" USER=tester "$fs" "$@" >"$rh/out" 2>&1; }
    printf '~/Music\n~/Stick/Music\nmusic\nn\n' | rs
    check "folder-sync (real): choosing folders offers a preset" grep -qx "music | ~/Music | ~/Stick/Music" "$rh/.config/folder-sync/presets"
    check "folder-sync (real): asks before deleting" grep -q "gone.mp3" "$rh/out"
    check "folder-sync (real): no means nothing changes" test -f "$rh/Stick/Music/gone.mp3" -a ! -e "$rh/Stick/Music/album"
    printf 'y\n' | rs music
    check "folder-sync (real): yes copies" test -f "$rh/Stick/Music/album/one.mp3"
    check "folder-sync (real): yes deletes" test ! -e "$rh/Stick/Music/gone.mp3"
    printf '1\n' | rs
    check "folder-sync (real): menu runs the preset" grep -q "Syncing music" "$rh/out"
    # A preset with several lines copies each folder; an empty one is
    # reported and doesn't stop the others.
    mkdir -p "$rh/Empty" "$rh/School"
    echo b >"$rh/School/essay.txt"
    printf 'two | ~/Empty | ~/Stick/Empty\ntwo | ~/School | ~/Stick/School\n' >>"$rh/.config/folder-sync/presets"
    not rs two
    check "folder-sync (real): several folders, the rest still copied" test -f "$rh/Stick/School/essay.txt"
    check "folder-sync (real): says one was not copied" grep -q "1 of 2 folders in two not copied" "$rh/out"
    echo c >"$rh/Empty/now.txt"
    check "folder-sync (real): several folders all copied" rs two
    mkdir "$rh/School/locked" && chmod 000 "$rh/School/locked"
    not rs two
    check "folder-sync (real): a file that can't be copied is reported" grep -q "some files in .*School were not copied" "$rh/out"
    chmod 700 "$rh/School/locked"
    printf 'x\n' | rs
    check "folder-sync (real): menu lists it once" test "$(grep -c ') two$' "$rh/out")" -eq 1
    rs remove two
    check "folder-sync (real): remove takes all its lines" not grep -q "^two" "$rh/.config/folder-sync/presets"
    rs remove music
    check "folder-sync (real): remove" not grep -q "^music" "$rh/.config/folder-sync/presets"

    # Any USB, with the repo's own music preset. The script copy looks for USBs
    # in a test folder, and a fake mountpoint calls everything there mounted.
    uh="$work/usbsync" usbs="$work/usbs/tester"
    mkdir -p "$uh/bin" "$uh/Music" "$usbs/A STICK/music" "$usbs/BLANK"
    sed "s#/run/media#$work/usbs#g" "$fs" >"$uh/folder-sync"
    printf '#!/bin/sh\nexit 0\n' >"$uh/bin/mountpoint"
    chmod +x "$uh/folder-sync" "$uh/bin/mountpoint"
    install -D -m644 "$repo/home/folder-sync/.config/folder-sync/presets" "$uh/.config/folder-sync/presets"
    echo a >"$uh/Music/one.mp3"
    echo b >"$usbs/A STICK/music/theirs.mp3"
    us() { HOME="$uh" XDG_CONFIG_HOME="$uh/.config" USER=tester PATH="$uh/bin:$PATH" "$uh/folder-sync" "$@" >"$uh/out" 2>&1; }
    printf '1\nn\n' | us music
    check "folder-sync (usb): lists every USB" grep -q "2) BLANK" "$uh/out"
    check "folder-sync (usb): warns about other music on it" grep -q "theirs.mp3" "$uh/out"
    check "folder-sync (usb): no changes nothing" test -f "$usbs/A STICK/music/theirs.mp3" -a ! -e "$usbs/A STICK/music/one.mp3"
    printf '1\ny\n' | us music
    check "folder-sync (usb): uses the music folder that is there" test -f "$usbs/A STICK/music/one.mp3" -a ! -e "$usbs/A STICK/Music"
    printf '2\nn\n' | us music
    check "folder-sync (usb): asks before making a folder" grep -q "no Music folder on BLANK" "$uh/out"
    check "folder-sync (usb): no makes no folder" test ! -e "$usbs/BLANK/Music"
    printf '2\n' | us -n music
    check "folder-sync (usb): dry run lists the songs" grep -q "one.mp3" "$uh/out"
    check "folder-sync (usb): dry run makes no folder" test ! -e "$usbs/BLANK/Music"
    printf '2\ny\n' | us music
    check "folder-sync (usb): yes makes it and copies" test -f "$usbs/BLANK/Music/one.mp3"
    us music </dev/null
    check "folder-sync (usb): no answer copies nothing" not grep -q "Syncing" "$uh/out"
    for bad in usb: usb:. usb:.. usb:../BLANK; do
        printf '1\ny\ny\n' | us -y "$uh/Music" "$bad"
        check "folder-sync (usb): $bad refused" grep -q "must name a folder" "$uh/out"
    done
    printf 'pair | ~/Music | usb:One\npair | ~/Music | usb:Two\n' >>"$uh/.config/folder-sync/presets"
    printf '2\n' | us -y pair
    check "folder-sync (usb): several folders ask for the USB once" test -f "$usbs/BLANK/One/one.mp3" -a -f "$usbs/BLANK/Two/one.mp3"
    us add songs "~/Music" usb:Songs
    check "folder-sync (usb): add keeps usb:" grep -qx "songs | ~/Music | usb:Songs" "$uh/.config/folder-sync/presets"
else
    echo "skip: rsync not installed (real folder-sync checks)"
fi

# 10. Bar layout switcher. A home with the real minimal layout plus a made-up
# "notch" folder, linked the way stow would.
bl="$repo/home/bin/.local/bin/bar-layout"
blhome="$work/barhome"
mkdir -p "$blhome/.config/waybar/layouts/notch" "$blhome/.config/waybar/layouts/broken" "$blhome/.local/bin"
ln -s "$repo/home/waybar/.config/waybar/layouts/minimal" "$blhome/.config/waybar/layouts/minimal"
touch "$blhome/.config/waybar/layouts/notch/config.jsonc" "$blhome/.config/waybar/layouts/notch/style.css"
touch "$blhome/.config/waybar/layouts/broken/config.jsonc" # no style.css: not a layout
ln -s "$bl" "$blhome/.local/bin/bar-layout"
log="$blhome/calls.log"
bl_run() {
    : >"$log"; rm -f "$log.n"
    printf '%s\n' "${ANSWERS[@]}" >"$blhome/answers"
    HOME="$blhome" PATH="$work/fakebin:$PATH" FAKE_LOG="$log" FAKE_ANSWERS="$blhome/answers" \
        FAKE_RUNNING="${RUNNING:-}" "$@" >"$blhome/out" 2>&1 </dev/null
}
lay="$blhome/.config/waybar/layouts"
check "bar-layout: lists layout folders" eval "bl_run '$bl' --list && [[ \$(cat '$blhome/out') == \$'minimal\\nnotch' ]]"
bl_run "$bl"
check "bar-layout: starts minimal when nothing is saved" logged "setsid -f waybar -c $lay/minimal/config.jsonc -s $lay/minimal/style.css"
check "bar-layout: stops the old bar first" logged "pkill -x waybar"
bl_run "$bl" notch
check "bar-layout: switches to notch" logged "setsid -f waybar -c $lay/notch/config.jsonc -s $lay/notch/style.css"
check "bar-layout: remembers notch" grep -qx notch "$blhome/.config/waybar/current-layout"
bl_run "$bl"
check "bar-layout: login uses the saved layout" logged "waybar -c $lay/notch/config.jsonc"
check "bar-layout: --current" eval "bl_run '$bl' --current && grep -qx notch '$blhome/out'"
check "bar-layout: unknown name refused" not bl_run "$bl" nope
check "bar-layout: unknown name starts nothing" not logged "setsid"
check "bar-layout: half-made folder refused" not bl_run "$bl" broken
check "bar-layout: path refused" not bl_run "$bl" ../layouts/notch
check "bar-layout: refusals keep the saved choice" grep -qx notch "$blhome/.config/waybar/current-layout"
echo gone >"$blhome/.config/waybar/current-layout"
bl_run "$bl"
check "bar-layout: missing saved layout falls back to minimal" logged "waybar -c $lay/minimal/config.jsonc"
echo notch >"$blhome/.config/waybar/current-layout"
ANSWERS=("minimal")
bl_run "$rofi_dir/rofi-bar-layout.sh"
check "bar menu: preselects the active layout" logged "rofi -dmenu -i -p Bar layout -selected-row 1"
check "bar menu: switches to the pick" logged "waybar -c $lay/minimal/config.jsonc"
check "bar menu: pick is saved" grep -qx minimal "$blhome/.config/waybar/current-layout"
ANSWERS=("")
bl_run "$rofi_dir/rofi-bar-layout.sh"
check "bar menu: Escape changes nothing" not logged "setsid"

# 10b. Wallpaper setter, wallpaper picker and theme menu.
#      wp_run <home> <script> [args...] runs a script in a prepared home.
#      A fake `theme` sits next to a copy of `wallpaper` (which calls the
#      theme script beside it) and in the home's ~/.local/bin for the menus:
#      it prints $FAKE_THEME for --current, a fixed list for --list, and logs
#      everything else (failing if $FAKE_THEME_FAIL is set).
wp_run() {
    local home=$1
    shift
    log="$home/calls.log"
    : >"$log"; rm -f "$log.n"
    printf '%s\n' "${ANSWERS[@]}" >"$home/answers"
    HOME="$home" PATH="$work/fakebin:$PATH" FAKE_LOG="$log" FAKE_ANSWERS="$home/answers" \
        FAKE_RUNNING="${RUNNING:-}" FAKE_THEME="${THEME:-monochrome}" FAKE_THEME_FAIL="${THEME_FAIL:-}" \
        WAYLAND_DISPLAY="${WAYLAND-wayland-1}" "$@" >"$home/out" 2>&1 </dev/null
}
fake_theme() {
    cat >"$1" <<'FAKE'
#!/usr/bin/env bash
case $1 in
    --current) echo "$FAKE_THEME" ;;
    --list) printf 'monochrome\ngruvbox\nmaterial-you\n' ;;
    *) echo "theme $*" >>"$FAKE_LOG"; [[ -z $FAKE_THEME_FAIL ]] || { echo "matugen is missing" >&2; exit 1; } ;;
esac
FAKE
    chmod +x "$1"
}
# Laid out like the repo, so `wallpaper` finds themes/palettes four folders up.
wpbin="$work/wprepo/home/bin/.local/bin"
wp="$wpbin/wallpaper"
mkdir -p "$wpbin" "$work/wprepo/themes/palettes"
touch "$work/wprepo/themes/palettes/gruvbox.accents"
cp "$repo/home/bin/.local/bin/wallpaper" "$wp"
fake_theme "$wpbin/theme"
wphome="$work/wphome"
walls="$wphome/Pictures/Wallpapers"
mkdir -p "$walls/gruvbox" "$walls/monochrome" "$wphome/.local/bin"
# a.jpg is a link, like the pictures stow puts there.
touch "$work/picture.jpg" "$walls/gruvbox/b.png" "$walls/gruvbox/notes.txt" "$walls/monochrome/c.png"
ln -s "$work/picture.jpg" "$walls/gruvbox/a.jpg"
saved="$wphome/.config/current-wallpaper"

RUNNING="awww-daemon" wp_run "$wphome" "$wp" "$walls/gruvbox/a.jpg"
check "wallpaper: choice not saved (as the ~/Pictures path, not the link's target)" grep -qx "$walls/gruvbox/a.jpg" "$saved"
check "wallpaper: the new one did not fade in" \
    logged "awww img $walls/gruvbox/a.jpg --resize crop --transition-type fade --transition-duration 0.7 --transition-fps 30"
check "wallpaper: started a second awww-daemon" not logged "setsid -f awww-daemon"
check "wallpaper: an old swaybg was left drawing over awww" logged "pkill -x swaybg"
check "wallpaper: re-coloured a fixed theme" not logged "theme "
THEME=material-you wp_run "$wphome" "$wp" "$walls/gruvbox/b.png"
check "wallpaper: Material You not re-coloured" logged "theme material-you"
THEME=gruvbox wp_run "$wphome" "$wp" "$walls/gruvbox/b.png"
check "wallpaper: Gruvbox (has an accents file) not re-coloured" logged "theme gruvbox"
wp_run "$wphome" "$wp"
check "wallpaper: login did not start awww-daemon" logged "setsid -f awww-daemon"
check "wallpaper: login does not show the saved one at once (no fade from nothing)" \
    logged "awww img $walls/gruvbox/b.png --resize crop --transition-type none"
RUNNING="awww-daemon" wp_run "$wphome" "$wp"
check "wallpaper: a theme switch (daemon running) did not fade" \
    logged "awww img $walls/gruvbox/b.png --resize crop --transition-type fade"
check "wallpaper: --current" eval "wp_run '$wphome' '$wp' --current && grep -qx '$walls/gruvbox/b.png' '$wphome/out'"
check "wallpaper: a missing file was accepted" not wp_run "$wphome" "$wp" "$walls/nope.png"
check "wallpaper: a missing file replaced the choice" grep -qx "$walls/gruvbox/b.png" "$saved"
WAYLAND="" wp_run "$wphome" "$wp" "$walls/gruvbox/a.jpg"
check "wallpaper: drew outside Mango" not logged "awww"
check "wallpaper: outside Mango the choice is still saved" grep -qx "$walls/gruvbox/a.jpg" "$saved"
echo "$walls/monochrome/renamed.png" >"$saved"
wp_run "$wphome" "$wp"
check "wallpaper: a renamed wallpaper did not fall back to the folder's first picture" logged "awww img $walls/monochrome/c.png"
check "wallpaper: the fallback was not saved" grep -qx "$walls/monochrome/c.png" "$saved"
echo "$walls/gone/x.png" >"$saved"
check "wallpaper: a gone folder was not reported" not wp_run "$wphome" "$wp"
check "wallpaper: a gone folder changed the saved path" grep -qx "$walls/gone/x.png" "$saved"

# The picker lists only the active theme's pictures, with previews.
ln -sf "$wp" "$wphome/.local/bin/wallpaper"
fake_theme "$wphome/.local/bin/theme"
echo "$walls/gruvbox/b.png" >"$saved"
# rofi answers with the picked picture's place in the list (-format i): 0 is a.jpg.
ANSWERS=("0")
THEME=gruvbox wp_run "$wphome" "$rofi_dir/rofi-wallpaper.sh"
check "picker: rofi not asked for previews, by number, current preselected" \
    logged "rofi -dmenu -i -show-icons -format i -p Wallpapers · gruvbox -scroll-method 1 -selected-row 1"
check "picker: not one row of 5 that keeps the current one in the middle" \
    grep -q "columns: 5; lines: 1; flow: vertical;" "$rofi_dir/rofi-wallpaper.sh"
check "picker: strip does not wrap around" grep -q "cycle: true" "$rofi_dir/rofi-wallpaper.sh"
check "picker: has a big preview again (turned down: flickers)" not grep -q "icon-current-entry" "$rofi_dir/rofi-wallpaper.sh"
check "picker: previews not sharp (size must be their width) or name not pulled up" \
    grep -q "element-icon { size: 266px;" "$rofi_dir/rofi-wallpaper.sh"
# (rofi's separators \0 and \x1f shown as | and ^ to compare them)
check "picker: rows are not readable name + preview" grep -qxF "a|icon^$walls/gruvbox/a.jpg" <(tr '\0\037' '|^' <"$log.stdin")
check "picker: listed another theme's picture" not grep -qa "c.png" "$log.stdin"
check "picker: listed a file that is not a picture" not grep -qa "notes.txt" "$log.stdin"
check "picker: pick not set" grep -qx "$walls/gruvbox/a.jpg" "$saved"
check "picker: a picture ffmpeg cannot read has no preview" grep -qaF "icon$(printf '\037')$walls/gruvbox/b.png" "$log.stdin"
# Previews: a real picture gets a small cached copy, made again only when
# the picture changes.
if command -v ffmpeg >/dev/null; then
    ffmpeg -v error -f lavfi -i color=c=red:s=1600x900 -frames:v 1 "$walls/gruvbox/big.png" </dev/null
    ANSWERS=("")
    THEME=gruvbox wp_run "$wphome" "$rofi_dir/rofi-wallpaper.sh"
    thumb="$wphome/.cache/wallpaper-strip/Pictures%Wallpapers%gruvbox%big.png.jpg"
    check "picker: no cached preview made" test -s "$thumb"
    if command -v ffprobe >/dev/null; then
        check "picker: preview is not 640x360" \
            test "$(ffprobe -v error -show_entries stream=width,height -of csv=p=0 "$thumb")" = "640,360"
    fi
    check "picker: rofi not shown the preview" grep -qaF "big|icon^$thumb" <(tr '\0\037' '|^' <"$log.stdin")
    touch -d '2000-01-01' "$thumb"
    old=$(stat -c %Y "$thumb")
    THEME=gruvbox wp_run "$wphome" "$rofi_dir/rofi-wallpaper.sh"
    check "picker: preview not made again for a newer picture" not test "$(stat -c %Y "$thumb")" = "$old"
    old=$(stat -c %Y "$thumb")
    sleep 1
    THEME=gruvbox wp_run "$wphome" "$rofi_dir/rofi-wallpaper.sh"
    check "picker: preview made again although the picture did not change" test "$(stat -c %Y "$thumb")" = "$old"
    rm -f "$walls/gruvbox/big.png"
else
    echo "skip: ffmpeg not installed (picker previews)"
fi
ANSWERS=("")
THEME=gruvbox wp_run "$wphome" "$rofi_dir/rofi-wallpaper.sh"
check "picker: Escape changed the wallpaper" grep -qx "$walls/gruvbox/a.jpg" "$saved"
THEME=catppuccin wp_run "$wphome" "$rofi_dir/rofi-wallpaper.sh"
check "picker: an empty folder was not reported" logged "notify-send Wallpapers No pictures in $walls/catppuccin"

# The theme menu.
ANSWERS=("material-you")
wp_run "$wphome" "$rofi_dir/rofi-theme.sh"
check "theme menu: does not preselect the active theme" logged "rofi -dmenu -i -p Theme -selected-row 0"
check "theme menu: pick not applied" logged "theme material-you"
ANSWERS=("")
wp_run "$wphome" "$rofi_dir/rofi-theme.sh"
check "theme menu: Escape changed the theme" not logged "theme "
ANSWERS=("gruvbox")
THEME_FAIL=1 wp_run "$wphome" "$rofi_dir/rofi-theme.sh"
check "theme menu: a failure was not shown" logged "notify-send -u critical Theme matugen is missing"

# 11. Config files that call the scripts.
# Waybar files are JSONC (JSON with // comments); drop comment lines for jq.
jsonc() { sed -E 's#^[[:space:]]*//.*##' "$1"; }
modules="$repo/home/waybar/.config/waybar/modules.jsonc"
minimal="$repo/home/waybar/.config/waybar/layouts/minimal/config.jsonc"
if command -v jq >/dev/null; then
    check "modules.jsonc is not valid JSONC" eval "jsonc '$modules' | jq -e . >/dev/null"
    check "minimal config.jsonc is not valid JSONC" eval "jsonc '$minimal' | jq -e . >/dev/null"
    check "modules.jsonc holds no placement (layouts do that)" eval "jsonc '$modules' | jq -e 'has(\"modules-left\") or has(\"modules-center\") or has(\"modules-right\") | not' >/dev/null"
    check "minimal includes the shared modules" eval "jsonc '$minimal' | jq -e '.include == [\"~/.config/waybar/modules.jsonc\"]' >/dev/null"
    # Every module a layout places must be defined in modules.jsonc.
    for cfg in "$repo"/home/waybar/.config/waybar/layouts/*/config.jsonc; do
        while read -r m; do
            check "$(basename "$(dirname "$cfg")") places undefined module $m" \
                eval "jsonc '$modules' | jq -e --arg m '$m' 'has(\$m)' >/dev/null"
        done < <(jsonc "$cfg" | jq -r '(.["modules-left"], .["modules-center"], .["modules-right"]) // [] | .[]')
    done
    check "media module is custom/music, centred" eval "jsonc '$minimal' | jq -e '.\"modules-center\" == [\"custom/music\"]' >/dev/null"
    check "bar has a SwayNC panel button" eval "jsonc '$modules' | jq -e '.\"custom/notification\".\"on-click\" | startswith(\"swaync-client --toggle-panel\")' >/dev/null"
    check "music left = previous" eval "jsonc '$modules' | jq -e '.\"custom/music\".\"on-click\" == \"playerctl previous\"' >/dev/null"
    check "music middle = play/pause" eval "jsonc '$modules' | jq -e '.\"custom/music\".\"on-click-middle\" == \"playerctl play-pause\"' >/dev/null"
    check "music right = next" eval "jsonc '$modules' | jq -e '.\"custom/music\".\"on-click-right\" == \"playerctl next\"' >/dev/null"
else
    echo "skip: jq not installed"
fi
# Suspend and Hibernate lock first themselves: with caffeine on, hypridle (which
# normally locks before sleep) is not running. Runs the real button commands.
sleep_home=$(mktemp -d)
mkdir -p "$sleep_home/bin" "$sleep_home/.config/hypr/scripts"
# shellcheck disable=SC2016  # $HOME and $1 are for the fake programs
{
    printf '#!/bin/sh\necho lock >>"$HOME/order"\n' >"$sleep_home/.config/hypr/scripts/lock.sh"
    printf '#!/bin/sh\necho "$1" >>"$HOME/order"\n' >"$sleep_home/bin/systemctl"
}
chmod +x "$sleep_home/.config/hypr/scripts/lock.sh" "$sleep_home/bin/systemctl"
for what in suspend hibernate; do
    rm -f "$sleep_home/order"
    action=$(sed -n 's/.*"action" : "\(.*systemctl '"$what"'.*\)",$/\1/p' "$repo/home/wlogout/.config/wlogout/layout")
    HOME="$sleep_home" PATH="$sleep_home/bin:$PATH" sh -c "$action"
    check "wlogout $what locks first" test "$(tr '\n' ' ' <"$sleep_home/order")" = "lock $what "
done
rm -rf "$sleep_home"
check "wlogout logout uses Mango's quit" grep -q '"mmsg dispatch quit"' "$repo/home/wlogout/.config/wlogout/layout"
launch="$repo/home/mango/.config/mango/config.d/launch.conf"
check "Mango starts the clipboard watcher" grep -qx 'exec_once=wl-paste --watch cliphist store' "$launch"
idle="$repo/home/hypr/.config/hypr/hypridle.conf"
check "the monitor never turns off when idle" grep -q "on-timeout = wlopm --off '\*'" "$idle"
check "the monitor does not come back on" grep -q "on-resume = wlopm --on '\*'" "$idle"
check "wlopm is not in pacman.txt" grep -qE '^wlopm([[:space:]]|$)' "$repo/packages/pacman.txt"
check "Mango starts hypridle" grep -qx 'exec_once=hypridle' "$launch"
check "Mango starts Waybar through bar-layout" grep -qxF "exec_once=\$HOME/.local/bin/bar-layout" "$launch"
# Every script a keybind points at exists in the repo.
keybinds="$repo/home/mango/.config/mango/config.d/keybinds.conf"
while read -r path; do
    rel=${path#\$HOME/}
    pkg=$(cd "$repo/home" && for p in */; do [[ -e $p$rel ]] && echo "$p$rel"; done)
    check "keybind points at a missing file: $path" test -n "$pkg"
done < <(grep -hoE "^[^#]*,spawn,[$]HOME/[^ ]+|^exec_once=[$]HOME/[^ ]+" "$keybinds" "$launch" | grep -oE "[$]HOME/[^ ]+" | sort -u)
check "volume keys stop at 100%" grep -q "wpctl set-volume -l 1.0 " "$repo/home/bin/.local/bin/osd"
check "no volume key goes past 100%" not grep -qE "set-volume -l (1\.[1-9]|[2-9])" "$keybinds" "$repo/home/bin/.local/bin/osd"
check "Waybar volume stops at 100%" grep -q '"max-volume": 100,' "$repo/home/waybar/.config/waybar/modules.jsonc"
check "Waybar volume scrolls in steps of 5" grep -q '"scroll-step": 5,' "$repo/home/waybar/.config/waybar/modules.jsonc"
check "no keybind is bound twice" eval "[[ -z \$(grep -E '^bindl?=' '$keybinds' '$launch' | cut -d: -f2- | cut -d, -f1,2 | sort | uniq -d) ]]"
# The SwayNC panel: valid JSON, every script it runs exists, no fixed colours.
swaync_config="$repo/home/swaync/.config/swaync/config.json"
if command -v jq >/dev/null; then
    check "SwayNC config.json is not valid JSON" jq -e . "$swaync_config" >/dev/null
    check "SwayNC panel has its widgets in order" eval "jq -e '.widgets == [\"buttons-grid\",\"volume\",\"slider\",\"mpris\",\"title\",\"notifications\"]' '$swaync_config' >/dev/null"
    check "SwayNC has 9 quick-settings buttons" eval "jq -e '.\"widget-config\".\"buttons-grid\".actions | length == 9' '$swaync_config' >/dev/null"
fi
while read -r path; do
    rel=${path#\$HOME/}
    pkg=$(cd "$repo/home" && for p in */; do [[ -e $p$rel ]] && echo "$p$rel"; done)
    check "SwayNC points at a missing file: $path" test -n "$pkg"
done < <(grep -oE "[$]HOME/[^ \"]+" "$swaync_config" | sort -u)
check "SwayNC style has no hard-coded colours" not grep -qE '#[0-9A-Fa-f]{3,8}\b|rgba?\(' "$repo/home/swaync/.config/swaync/style.css"
# Bar CSS: only theme roles (colors.css) and the names every skin defines.
wbdir="$repo/home/waybar/.config/waybar"
skin_names="bar_bg bar_line group_bg group_line pill_bg pill_line sep_line fg fg_soft fg_dim"
for sk in "$wbdir"/skins/*.css; do
    for n in $skin_names; do
        check "skin ${sk##*/} does not define @$n" grep -q "^@define-color $n " "$sk"
    done
done
for css in "$wbdir"/common.css "$wbdir"/skins/*.css "$wbdir"/layouts/*/style.css; do
    for n in $(grep -o '@[a-z_]*' "$css" | sort -u | grep -vx '@import\|@define'); do
        n=${n#@}
        [[ " $skin_names " == *" $n "* ]] && continue
        check "$css uses @$n, which colors.css does not define" grep -q "^@define-color $n " "$repo/themes/templates/.config/waybar/colors.css"
    done
    check "$css has hard-coded colours" not grep -qE '#[0-9A-Fa-f]{3,8}\b|rgba?\(' "$css"
done
# Each bar: colours, a skin that exists, the shared rules, in that order;
# its own rules give shape only (colours by the skin's names).
for css in "$wbdir"/layouts/*/style.css; do
    imports=$(grep '^@import' "$css")
    skin=$(sed -n 's|^@import "../../skins/\(.*\)\.css";$|\1|p' "$css")
    check "$css imports not colours, skin, common in that order" \
        test "$imports" = $'@import "../../colors.css";\n@import "../../skins/'"$skin"$'.css";\n@import "../../common.css";'
    check "$css imports a skin that does not exist" test -f "$wbdir/skins/$skin.css"
    check "$css picks a theme colour itself (the skin's job)" not grep -qE '@(surface|on_surface|primary|secondary|outline|error)[a-z_]*\b' "$css"
done
# The workspaces open every bar's left side and must never get a "|" line
# (it came back twice): every layout puts them first, and common.css says
# so for them by name.
first_module() {   # the first module of the bar: left side, or the middle if left is empty
    local m
    m=$(sed -n '/"modules-left": \[$/{n;p;q}' "$1")
    [[ -n $m ]] || m=$(sed -n '/"modules-center": \[$/{n;p;q}' "$1")
    tr -d ' ,' <<<"$m"
}
for cfg in "$wbdir"/layouts/*/config.jsonc; do
    check "${cfg%/*}: workspaces are not the first module of the bar" test "$(first_module "$cfg")" = '"mango/workspaces"'
done
check "common.css does not take the line off the workspaces by name" \
    eval "awk '/^#workspaces,\$/,/}/' '$wbdir/common.css' | grep -q 'border-left: none'"
check "new rofi scripts set no colours" not grep -qE '#[0-9A-Fa-f]{6}' "$rofi_dir/rofi-record.sh" "$cli_dir/screenshot"

# Cache cleaner. paccache and sudo are fakes; the AUR build folder is a real
# git folder in the fake home, so "git clean" really runs on it.
cc_script="$repo/home/bin/.local/bin/cache-clean"
make_cache_home() {   # build folders for paru and yay, previews, another app's cache
    local h=$1 d
    for d in "$h/.cache/paru/clone/budslink-git" "$h/.cache/yay/old-thing"; do
        mkdir -p "$d"
        git -C "$d" init -q
        echo "pkgname=x" >"$d/PKGBUILD"
        git -C "$d" add PKGBUILD
        git -C "$d" -c user.name=t -c user.email=t@t commit -qm recipe
        mkdir -p "$d/src"
        head -c 300000 /dev/zero >"$d/src/source.tar"
        head -c 200000 /dev/zero >"$d/x-1-1-x86_64.pkg.tar.zst"
    done
    mkdir -p "$h/.cache/thumbnails/large" "$h/.cache/helium"
    head -c 100000 /dev/zero >"$h/.cache/thumbnails/large/a.png"
    echo login >"$h/.cache/helium/keep-me"
}
cc_run() {   # cc_run ANSWER ARGS...: like run, with the cache home and an answer on stdin
    local answer=$1
    shift
    home="$work/home$((++runs))"
    make_cache_home "$home"
    log="$home/calls.log"
    : >"$log"
    echo "$answer" | HOME="$home" PATH="$work/fakebin:$PATH" FAKE_LOG="$log" \
        CACHE_CLEAN_PKG_DIR="$work/pkgcache" "$cc_script" "$@" >"$home/out" 2>&1
}
mkdir -p "$work/pkgcache"
cc_run "" --dry-run
check "cache-clean: dry run previews old versions, keeping 2" logged "paccache --nocolor -d -k2 -c $work/pkgcache"
check "cache-clean: dry run previews uninstalled packages" logged "paccache --nocolor -d -u -k0 -c $work/pkgcache"
check "cache-clean: dry run never uses sudo" not logged "sudo"
check "cache-clean: dry run keeps AUR leftovers" test -f "$home/.cache/paru/clone/budslink-git/src/source.tar"
check "cache-clean: dry run keeps previews" test -f "$home/.cache/thumbnails/large/a.png"
check "cache-clean: counts paru and yay folders" grep -q "AUR build leftovers: .* in 2 package folders" "$home/out"
check "cache-clean: says it deleted nothing" grep -q "Dry run: nothing was deleted" "$home/out"
check "cache-clean: lists other caches without touching them" grep -q "~/.cache/helium" "$home/out"
cc_run "n"
check "cache-clean: answering no deletes nothing" not logged "sudo"
check "cache-clean: answering no keeps AUR leftovers" test -f "$home/.cache/yay/old-thing/src/source.tar"
cc_run "y"
check "cache-clean: removes old versions with sudo" logged "sudo paccache -r -k2 -c $work/pkgcache"
check "cache-clean: removes uninstalled packages with sudo" logged "sudo paccache -r -u -k0 -c $work/pkgcache"
for d in paru/clone/budslink-git yay/old-thing; do
    check "cache-clean: $d sources removed" not test -e "$home/.cache/$d/src"
    check "cache-clean: $d built package removed" not test -e "$home/.cache/$d/x-1-1-x86_64.pkg.tar.zst"
    check "cache-clean: $d recipe kept" test -f "$home/.cache/$d/PKGBUILD"
done
check "cache-clean: previews emptied" not test -e "$home/.cache/thumbnails/large"
check "cache-clean: previews folder kept" test -d "$home/.cache/thumbnails"
check "cache-clean: other app caches kept" test -f "$home/.cache/helium/keep-me"
cc_run "" --bogus
check "cache-clean: unknown option refused" grep -q "unknown option" "$home/out"
check "cache-clean: unknown option changes nothing" test -f "$home/.cache/paru/clone/budslink-git/src/source.tar"

check "fish: cc runs cache-clean" grep -q "cache-clean \$argv" "$repo/home/fish/.config/fish/conf.d/mango-shortcuts.fish"
check "pacman-contrib (paccache) is in the package list" grep -qE "^pacman-contrib( |$)" "$repo/packages/pacman.txt"

# Lock screen: lock.sh writes the media files, nudges hyprlock on each music
# change, and stops its playerctl when the screen unlocks.
lk="$work/lock"
mkdir -p "$lk/bin" "$lk/run"
cat >"$lk/bin/playerctl" <<'FAKE'
#!/usr/bin/env bash
if [[ " $* " == *" --follow "* ]]; then
    printf 'Playing\tArtist\tSong\n'; sleep 0.3; printf 'Paused\tArtist\tSong\n'; exec sleep 30
fi
printf 'Paused\tA\tOld\n'
FAKE
cat >"$lk/bin/hyprlock" <<'FAKE'
#!/usr/bin/env bash
trap 'echo "nudge $(cat "$XDG_RUNTIME_DIR/lock-media/button")" >>"$XDG_RUNTIME_DIR/log"' USR2
echo "start $(cat "$XDG_RUNTIME_DIR/lock-media/track")" >>"$XDG_RUNTIME_DIR/log"
for _ in $(seq 20); do sleep 0.1; done
FAKE
printf '#!/bin/sh\nexit 1\n' >"$lk/bin/pidof"
chmod +x "$lk/bin/"*
PATH="$lk/bin:$PATH" XDG_RUNTIME_DIR="$lk/run" bash "$repo/home/hypr/.config/hypr/scripts/lock.sh"
check "lock: shows the current song from the start" grep -q "^start 󰝚  A - Old$" "$lk/run/log"
check "lock: nudges hyprlock when playing starts" grep -qx "nudge 󰏤" "$lk/run/log"
check "lock: nudges hyprlock when paused" grep -qx "nudge 󰐊" "$lk/run/log"
sleep 0.3
check "lock: playerctl stopped after unlock" not pgrep -f "$lk/bin/playerctl"
printf '#!/bin/sh\nexit 0\n' >"$lk/bin/pidof"
: >"$lk/run/log"
PATH="$lk/bin:$PATH" XDG_RUNTIME_DIR="$lk/run" bash "$repo/home/hypr/.config/hypr/scripts/lock.sh"
check "lock: does nothing when already locked" not test -s "$lk/run/log"
hl="$repo/home/hypr/.config/hypr/hyprlock.conf"
check "hyprlock: no text shadows (full-screen blur each)" not grep -q shadow_passes "$hl"
check "hyprlock: lock screen never asks the player on a timer" not grep -qE 'cmd\[.*playerctl' "$hl"
check "hyprlock: media labels re-read their files (heals dropped nudges)" test "$(grep -c 'cmd\[update:1000:1\] cat .*lock-media' "$hl")" -eq 2
check "lock: no half-written files left" not test -e "$lk/run/lock-media/.track"
check "every lock goes through lock.sh" not grep -rqE '(spawn,|action" : "|= )hyprlock' "$repo/home/mango" "$repo/home/wlogout" "$repo/home/hypr/.config/hypr/hypridle.conf"

# VPN. A fake NetworkManager that remembers connections in files:
# conns (every connection) and active (connected ones). Like the real one,
# an import connects straight away. Names listed in $VPN_BAD fail to connect.
vp="$work/vpn"
mkdir -p "$vp/bin" "$vp/dl"
cat >"$vp/bin/nmcli" <<'FAKE'
#!/usr/bin/env bash
echo "nmcli $*" >>"$VPN_NM/log"
touch "$VPN_NM/conns" "$VPN_NM/active"
case "$*" in
    "-t -f NAME,TYPE connection show") sed 's/$/:wireguard/' "$VPN_NM/conns"; echo "Home:802-11-wireless" ;;
    "-t -f NAME,TYPE connection show --active") sed 's/$/:wireguard/' "$VPN_NM/active"; echo "Home:802-11-wireless" ;;
    "connection import type wireguard file "*)
        n=$(basename "$6" .conf); echo "$n" >>"$VPN_NM/conns"; echo "$n" >>"$VPN_NM/active" ;;
    "connection down "*) grep -vxF "$3" "$VPN_NM/active" >"$VPN_NM/a2"; mv "$VPN_NM/a2" "$VPN_NM/active" ;;
    "connection up "*)
        [[ " ${VPN_BAD:-} " == *" $3 "* ]] && exit 4
        grep -qxF "$3" "$VPN_NM/conns" || exit 10
        echo "$3" >>"$VPN_NM/active" ;;
esac
exit 0
FAKE
printf '#!/bin/sh\nexit 0\n' >"$vp/bin/notify-send"
# shellcheck disable=SC2016  # $VPN_NM is for the fake to expand
printf '#!/bin/sh\ncat >"$VPN_NM/menu"\nhead -n1 "$VPN_NM/answer"\n' >"$vp/bin/rofi"
chmod +x "$vp/bin/"*
wg='[Interface]
PrivateKey = secret
[Peer]
Endpoint = 1.2.3.4:51820'
echo "$wg" >"$vp/dl/NL-FREE#12.conf"
echo "$wg" >"$vp/dl/CH-FREE#3.conf"
echo "$wg" >"$vp/dl/A really long server name.conf"
echo "not wireguard" >"$vp/dl/notes.conf"
vh="$vp/home"
mkdir -p "$vh" "$vp/nm"
vpn() { HOME="$vh" VPN_NM="$vp/nm" PATH="$vp/bin:$PATH" bash "$repo/home/bin/.local/bin/vpn" "$@"; }
vlog() { grep -qxF -- "$1" "$vp/nm/log"; }

check "vpn: no servers yet is an error" not vpn on
check "vpn: no servers yet is not explained" grep -q "No servers yet" <(vpn on)
check "vpn: no servers yet is not explained in the menu" grep -q "No servers yet" <(vpn pick)
check "vpn: no servers yet is off" test "$(vpn status)" = off
vpn add "$vp/dl/"*.conf >"$vp/out" 2>&1
check "vpn: add saves cleaned-up names" test -f "$vh/.local/share/vpn/NL-FREE-12.conf" -a -f "$vh/.local/share/vpn/CH-FREE-3.conf"
check "vpn: names cut to 15 characters" test -f "$vh/.local/share/vpn/A-really-long-s.conf"
check "vpn: non-WireGuard file skipped" grep -q "notes.conf: not a WireGuard file" "$vp/out"
check "vpn: saved files private" test "$(stat -c %a "$vh/.local/share/vpn/NL-FREE-12.conf")" = 600
check "vpn: folder private" test "$(stat -c %a "$vh/.local/share/vpn")" = 700
check "vpn: imported into NetworkManager" vlog "nmcli connection import type wireguard file $vh/.local/share/vpn/NL-FREE-12.conf"
check "vpn: never connects by itself" vlog "nmcli connection modify NL-FREE-12 connection.autoconnect no"
check "vpn: import's auto-connect undone" test "$(vpn status)" = off
check "vpn: list" test "$(vpn list | tr '\n' ' ')" = "A-really-long-s CH-FREE-3 NL-FREE-12 "
vpn add "$vp/dl/NL-FREE#12.conf" >"$vp/out" 2>&1
check "vpn: adding the same server twice refused" grep -q "already set up" "$vp/out"

vpn toggle true >/dev/null
check "vpn: first connect picks the Netherlands" test "$(cat "$vp/nm/active")" = NL-FREE-12
check "vpn: SwayNC sees true" test "$(vpn swaync)" = true
check "vpn: only Proton DNS while connected (no leak to the router)" vlog "nmcli connection modify NL-FREE-12 ipv4.dns-priority -50 ipv6.dns-priority -50"
vpn toggle false >/dev/null
check "vpn: SwayNC false disconnects" test "$(vpn swaync)" = false
echo "󰖂  CH-FREE-3" >"$vp/nm/answer"
vpn pick >/dev/null
check "vpn: picking a server connects to it" test "$(cat "$vp/nm/active")" = CH-FREE-3
echo "󰖂  NL-FREE-12" >"$vp/nm/answer"
vpn pick >/dev/null
check "vpn: switching leaves one tunnel" test "$(cat "$vp/nm/active")" = NL-FREE-12
check "vpn: menu has the server used last on top, the rest, then Disconnect" test "$(tr '\n' '|' <"$vp/nm/menu")" = "󰖂  CH-FREE-3  (connected)|󰖂  A-really-long-s|󰖂  NL-FREE-12|󰖪  Disconnect|"
vpn off >/dev/null
vpn >/dev/null
check "vpn: plain toggle reconnects to the last one" test "$(cat "$vp/nm/active")" = NL-FREE-12
echo "󰖪  Disconnect" >"$vp/nm/answer"
vpn pick >/dev/null
check "vpn: Disconnect in the list" test "$(vpn status)" = off
VPN_BAD=CH-FREE-3 check "vpn: failed connect is an error" not vpn on CH-FREE-3
check "vpn: failed connect leaves it off" test "$(vpn status)" = off
check "vpn: failed server not remembered" test "$(cat "$vh/.local/state/vpn-last")" = NL-FREE-12
: >"$vp/nm/answer"
check "vpn: closing the list is fine" vpn pick
check "vpn: bad toggle word refused" not vpn toggle maybe

# After a reinstall: NetworkManager knows nothing, the saved files are back.
rm -f "$vp/nm/conns" "$vp/nm/active" "$vh/.local/state/vpn-last"
vpn on >/dev/null
check "vpn: re-imports the saved files" test "$(wc -l <"$vp/nm/conns")" -eq 3
check "vpn: and connects to just one" test "$(cat "$vp/nm/active")" = NL-FREE-12
# Earbuds ambient sound through budslink's D-Bus remote control. A fake
# busctl plays budslink: files in $BUDS_FAKE say whether it is installed,
# running, which mode the earbuds are on, and whether they are connected.
# Like the real D-Bus, any call without --auto-start=no starts budslink.
bd="$work/buds"
mkdir -p "$bd/bin" "$bd/fake" "$bd/home"
cat >"$bd/bin/busctl" <<'FAKE'
#!/usr/bin/env bash
f=$BUDS_FAKE
echo "busctl $*" >>"$f/log"
[[ -e $f/installed ]] || exit 1
if [[ " $* " == *" --auto-start=no "* ]]; then
    [[ -e $f/running ]] || exit 1
else
    touch "$f/running"
fi
dev=/io/github/maniacx/BudsLink/Devices/hci0/dev_AA_BB
case "$*" in
    *" ListDevices") if [[ -e $f/connected ]]; then echo "ao 1 \"$dev\""; else echo "ao 0"; fi ;;
    *" get-property "*" State") printf 's "{\\"battery1Level\\":80,\\"toggle1State\\":%s}"\n' "$(cat "$f/mode")" ;;
    *" UiAction si toggle1State "*) echo "${*: -1}" >"$f/mode" ;;
    *" UiAction si box1SliderValue "*) echo "${*: -1}" >"$f/level" ;;
    *" UiAction si box1CheckButton1State "*) echo "${*: -1}" >"$f/voice" ;;
esac
exit 0
FAKE
printf '#!/bin/sh\nexit 0\n' >"$bd/bin/notify-send"
printf '#!/bin/sh\nexit 0\n' >"$bd/bin/sleep"
chmod +x "$bd/bin/"*
buds() { HOME="$bd/home" BUDS_FAKE="$bd/fake" BUDS_WAIT_STEPS=3 PATH="$bd/bin:$PATH" bash "$repo/home/bin/.local/bin/buds" "$@"; }
blog() { grep -qF -- "$1" "$bd/fake/log"; }

check "buds: not installed is an error" not buds on
check "buds: not installed, tile shows off" test "$(buds swaync)" = false
touch "$bd/fake/installed"
echo 1 >"$bd/fake/mode"
check "buds: earbuds not connected is an error" not buds on
check "buds: asks budslink to stay up for a while" blog "HoldService s mango-buds"
rm -f "$bd/fake/running" "$bd/fake/log"
buds swaync >/dev/null
check "buds: tile never starts budslink" not test -e "$bd/fake/running"
touch "$bd/fake/connected"
buds toggle true >/dev/null
check "buds: on presses Ambient (2)" test "$(cat "$bd/fake/mode")" = 2
check "buds: SwayNC sees true" test "$(buds swaync)" = true
check "buds: on sets ambient level 70 by default" test "$(cat "$bd/fake/level")" = 70
check "buds: on ticks Focus on Voice by default" test "$(cat "$bd/fake/voice")" = 1
check "buds: level after Ambient (budslink resends its own)" eval "grep -n 'toggle1State 2' '$bd/fake/log' | tail -1 | cut -d: -f1 | xargs -I{} awk 'NR>{} && /box1SliderValue/' '$bd/fake/log' | grep -q ."
buds level 40 >/dev/null
check "buds: level while on applies now" test "$(cat "$bd/fake/level")" = 40
check "buds: level remembered" test "$(buds level)" = 40
check "buds: bad level refused" not buds level 101
buds voice off >/dev/null
buds on >/dev/null
check "buds: Focus on Voice off when chosen" test "$(cat "$bd/fake/voice")" = 0
check "buds: bad voice word refused" not buds voice maybe
buds level 70 >/dev/null; buds voice on >/dev/null
buds toggle false >/dev/null
check "buds: off presses Off (1)" test "$(cat "$bd/fake/mode")" = 1
check "buds: status off" test "$(buds status)" = off
echo 2 >"$bd/fake/mode"   # changed on the buds themselves
check "buds: status follows the earbuds" test "$(buds status)" = on
buds >/dev/null
check "buds: plain flip reads the earbuds first" test "$(cat "$bd/fake/mode")" = 1
buds >/dev/null
check "buds: plain flip back on" test "$(cat "$bd/fake/mode")" = 2
rm -f "$bd/fake/running"
check "buds: budslink closed, tile shows the last mode" test "$(buds swaync)" = true
check "buds: bad toggle word refused" not buds toggle maybe
# shellcheck disable=SC2016  # the literal text SwayNC expands
check "SwayNC: Ambient button runs buds" grep -qF 'buds toggle $SWAYNC_TOGGLE_STATE' "$repo/home/swaync/.config/swaync/config.json"

check "SwayNC: one VPN tile, which opens the menu" test "$(grep -c 'vpn pick' "$repo/home/swaync/.config/swaync/config.json")" -eq 1
# shellcheck disable=SC2016  # the literal text SwayNC expands
check "SwayNC: VPN tile lights up from vpn swaync" grep -qF '"update-command": "$HOME/.local/bin/vpn swaync"' "$repo/home/swaync/.config/swaync/config.json"
check "SwayNC: no separate VPN server tile" not grep -q 'VPN server' "$repo/home/swaync/.config/swaync/config.json"
check "no WireGuard file in the repo" not grep -rlq --exclude-dir=.git --exclude=scripts-test.sh '^PrivateKey' "$repo"

# Mic mute. A fake PipeWire (pactl) that keeps inputs in a file, one
# "NAME yes|no" line each (yes = muted). Its `subscribe` plugs in a new
# input (earbuds switching to call mode), reports it, and someone switches
# the laptop mic back on; then it ends, as when PipeWire restarts.
mm="$work/mic"
mkdir -p "$mm/bin" "$mm/home" "$mm/run"
cat >"$mm/bin/pactl" <<'FAKE'
#!/usr/bin/env bash
echo "pactl $*" >>"$MM/log"
case $1 in
    list)
        n=0
        while read -r name mute; do
            printf 'Source #%d\n\tState: SUSPENDED\n\tName: %s\n\tMute: %s\n\n' $((n++)) "$name" "$mute"
        done <"$MM/sources" ;;
    set-source-mute)
        [[ $3 == 1 ]] && m=yes || m=no
        awk -v n="$2" -v m="$m" '$1 == n { $2 = m } { print }' "$MM/sources" >"$MM/s2"
        mv "$MM/s2" "$MM/sources" ;;
    subscribe)
        echo "Event 'change' on sink #3"
        echo "bluez_input.earbuds no" >>"$MM/sources"
        echo "Event 'new' on source #9"
        awk '$1 == "alsa_input.laptop" { $2 = "no" } { print }' "$MM/sources" >"$MM/s2"
        mv "$MM/s2" "$MM/sources"
        echo "Event 'change' on source #1"
        [[ -e $MM/turn-off ]] && rm -f "$HOME/.local/state/mic-mute"
        ;;
esac
exit 0
FAKE
# shellcheck disable=SC2016  # the fake expands these
printf '#!/bin/sh\necho "setsid $*" >>"$MM/log"\n' >"$mm/bin/setsid"
printf '#!/bin/sh\nexit 0\n' >"$mm/bin/notify-send"
printf '#!/bin/sh\nexit 0\n' >"$mm/bin/sleep"
chmod +x "$mm/bin/"*
printf '%s\n' "alsa_input.laptop no" "alsa_output.speakers.monitor no" "alsa_input.jack yes" >"$mm/sources"
: >"$mm/log"
mic() { HOME="$mm/home" XDG_RUNTIME_DIR="$mm/run" MM="$mm" PATH="$mm/bin:$PATH" bash "$repo/home/bin/.local/bin/mic-mute" "$@"; }
muted() { grep -qxF "$1 yes" "$mm/sources"; }

check "mic: off at first" test "$(mic swaync)" = false
mic toggle true >/dev/null
check "mic: SwayNC sees true" test "$(mic swaync)" = true
check "mic: laptop mic muted" muted alsa_input.laptop
check "mic: jack input stays muted" muted alsa_input.jack
check "mic: recording monitor left alone" not muted alsa_output.speakers.monitor
check "mic: only unmuted inputs touched" not grep -q "set-source-mute alsa_input.jack" "$mm/log"
check "mic: starts the guard" grep -qF "setsid -f $repo/home/bin/.local/bin/mic-mute watch" "$mm/log"
check "mic: remembered for the next login" test -e "$mm/home/.local/state/mic-mute"
touch "$mm/turn-off"
mic watch
check "mic: guard mutes earbuds plugged in later" muted bluez_input.earbuds
check "mic: guard mutes a mic switched back on" muted alsa_input.laptop
check "mic: guard stops when turned off" not test -e "$mm/run/mic-mute.pid"
rm -f "$mm/turn-off"
touch "$mm/home/.local/state/mic-mute"
setsid sleep 30 &
guard=$!
echo "$guard" >"$mm/run/mic-mute.pid"
mic toggle false >/dev/null
/usr/bin/sleep 0.2
check "mic: off stops the guard" not kill -0 "$guard" 2>/dev/null
check "mic: SwayNC sees false" test "$(mic swaync)" = false
check "mic: everything back on" not grep -q " yes$" "$mm/sources"
check "mic: forgotten for the next login" not test -e "$mm/home/.local/state/mic-mute"
: >"$mm/log"
mic restore
check "mic: restore does nothing when off" not grep -q . "$mm/log"
mic toggle >/dev/null
check "mic: plain toggle turns it on" test "$(mic status)" = on
: >"$mm/log"
mic restore
check "mic: restore restarts the guard" grep -qF "mic-mute watch" "$mm/log"
check "mic: bad toggle word refused" not mic toggle maybe
# shellcheck disable=SC2016  # the literal text SwayNC expands
check "SwayNC: Mic off button runs mic-mute" grep -qF 'mic-mute toggle $SWAYNC_TOGGLE_STATE' "$repo/home/swaync/.config/swaync/config.json"
# shellcheck disable=SC2016  # the literal text in launch.conf
check "login restores mic mute" grep -qx 'exec_once=$HOME/.local/bin/mic-mute restore' "$repo/home/mango/.config/mango/config.d/launch.conf"

# Volume / brightness / mic pop-up (osd + SwayOSD).
# Fakes log their call; pgrep finds swayosd-server only when $OSD_UP=1.
od="$work/osd"
mkdir -p "$od/bin"
for cmd in swayosd-client swayosd-server wpctl brightnessctl pkill setsid notify-send pactl; do
    # shellcheck disable=SC2016  # the fake expands these
    printf '#!/bin/sh\necho "%s $*" >>"$OD/log"\n' "$cmd" >"$od/bin/$cmd"
done
# shellcheck disable=SC2016  # the fake expands these
printf '#!/bin/sh\n[ "$OSD_UP" = 1 ]\n' >"$od/bin/pgrep"
printf '#!/bin/sh\nexit 0\n' >"$od/bin/sleep"
chmod +x "$od/bin/"*
osd() { HOME="$od/home" XDG_RUNTIME_DIR="$od/run" OD="$od" PATH="$od/bin:$PATH" bash "$repo/home/bin/.local/bin/osd" "$@"; }
olog() { grep -qxF -- "$1" "$od/log"; }
: >"$od/log"
OSD_UP=1 osd volume up
OSD_UP=1 osd volume down
OSD_UP=1 osd volume mute
OSD_UP=1 osd brightness up
OSD_UP=1 osd brightness down
check "osd: volume up 5, capped at 100" olog "swayosd-client --output-volume +5 --max-volume 100"
check "osd: volume down 5" olog "swayosd-client --output-volume -5"
check "osd: mute" olog "swayosd-client --output-volume mute-toggle"
check "osd: brightness up 5" olog "swayosd-client --brightness +5"
check "osd: brightness down 5" olog "swayosd-client --brightness -5"
check "osd: wpctl/brightnessctl unused while SwayOSD runs" not grep -qE '^(wpctl|brightnessctl) ' "$od/log"
: >"$od/log"
OSD_UP=0 osd volume up
OSD_UP=0 osd volume down
OSD_UP=0 osd volume mute
OSD_UP=0 osd brightness up
OSD_UP=0 osd brightness down
check "osd: no SwayOSD, volume still capped at 100" olog "wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+"
check "osd: no SwayOSD, volume down" olog "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"
check "osd: no SwayOSD, mute" olog "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"
check "osd: no SwayOSD, brightness up" olog "brightnessctl -q -n 5% set 5%+"
check "osd: no SwayOSD, brightness never below 5%" olog "brightnessctl -q -n 5% set 5%-"
check "osd: no SwayOSD, no pop-up tried" not grep -q '^swayosd-client' "$od/log"
: >"$od/log"
OSD_UP=0 osd start
check "osd: starts the server drawn by the CPU" olog "setsid -f swayosd-server"
check "osd: bad words refused" not osd volume loud 2>/dev/null
check "osd: no words refused" not osd 2>/dev/null
# The mic key: mic-mute shows the pop-up when SwayOSD runs, else a notification.
: >"$od/log"
OSD_UP=1 osd mic >/dev/null
check "osd mic: pop-up says mics off" olog "swayosd-client --custom-icon source-volume-muted-symbolic --custom-message Microphones off"
check "osd mic: no notification with the pop-up" not grep -q '^notify-send' "$od/log"
: >"$od/log"
OSD_UP=0 osd mic >/dev/null
check "osd mic: notification without SwayOSD" grep -q '^notify-send -a Mic Microphones Microphones on' "$od/log"
keys="$repo/home/mango/.config/mango/config.d/keybinds.conf"
# shellcheck disable=SC2016  # the literal text in the configs
{
    check "keys: volume up shows the pop-up" grep -qx 'bindl=NONE,XF86AudioRaiseVolume,spawn,$HOME/.local/bin/osd volume up' "$keys"
    check "keys: mic key" grep -qx 'bindl=NONE,XF86AudioMicMute,spawn,$HOME/.local/bin/osd mic' "$keys"
    check "keys: brightness up" grep -qx 'bindl=NONE,XF86MonBrightnessUp,spawn,$HOME/.local/bin/osd brightness up' "$keys"
    check "keys: brightness down" grep -qx 'bindl=NONE,XF86MonBrightnessDown,spawn,$HOME/.local/bin/osd brightness down' "$keys"
    check "keys: no volume key skips the pop-up" not grep -qE 'XF86Audio(Raise|Lower)Volume,spawn,wpctl' "$keys"
    check "login starts SwayOSD" grep -qx 'exec_once=$HOME/.local/bin/osd start' "$repo/home/mango/.config/mango/config.d/launch.conf"
}
osdconf="$repo/home/swayosd/.config/swayosd/config.toml"
check "SwayOSD: volume capped at 100" grep -qx 'max_volume = 100' "$osdconf"
check "SwayOSD: brightness floor 5%" grep -qx 'min_brightness = 5' "$osdconf"
check "SwayOSD style has no hard-coded colours" not grep -qE '#[0-9A-Fa-f]{3,8}\b|rgba?\(' "$repo/home/swayosd/.config/swayosd/style.css"
check "SwayOSD style imports the theme colours" grep -qxF '@import url("colors.css");' "$repo/home/swayosd/.config/swayosd/style.css"
check "SwayOSD colour template exists" test -f "$repo/themes/templates/.config/swayosd/colors.css"
check "packages: swayosd and brightnessctl listed" eval "grep -qE '^swayosd\b' '$repo/packages/pacman.txt' && grep -qE '^brightnessctl\b' '$repo/packages/pacman.txt'"


# Speed fixes (2026-12-19): Vesktop starts after the bar, the Discord art
# helper polls slowly, and fish caches the starship/zoxide setup.
check "Vesktop starts 15 seconds after login" grep -qxF "exec_once=sh -c 'sleep 15; exec vesktop'" "$launch"
sup="$repo/home/discord-rpc/.local/libexec/mpd-discord-rpc-embedded-art/supervisor.py"
check "art helper checks the tunnel every 5 minutes" grep -qE '^HEALTH_INTERVAL = 300 ' "$sup"
check "art helper looks at its programs every 5 seconds" grep -qE '^LOOP_SECONDS = 5 ' "$sup"
check "art helper has no half-second loop left" not grep -q 'wait(0\.5)' "$sup"
if command -v fish >/dev/null; then
    fhome="$work/fishcache"; mkdir -p "$fhome/bin"
    for tool in starship zoxide; do
        printf '#!/bin/sh\necho "%s $*" >>"$HOME/calls"; echo "set -g %s_ok yes"\n' "$tool" "$tool" >"$fhome/bin/$tool"
        chmod +x "$fhome/bin/$tool"
    done
    ffish() { HOME="$fhome" PATH="$fhome/bin:$PATH" fish --no-config -c "source '$repo/home/fish/.config/fish/config.fish'; echo \$starship_ok \$zoxide_ok" 2>/dev/null; }
    check "fish: starship and zoxide set up (first terminal)" eval '[[ $(ffish) == "yes yes" ]]'
    check "fish: setup still works from the cache" eval '[[ $(ffish) == "yes yes" ]]'
    check "fish: each tool ran only once over two terminals" eval '[[ $(wc -l <"$fhome/calls") -eq 2 ]]'
    check "fish: starship cached with its full init" grep -qx 'starship init fish --print-full-init' "$fhome/calls"
    touch -d '+1 minute' "$fhome/bin/zoxide"
    ffish >/dev/null
    check "fish: an updated program makes its cache again" eval '[[ $(grep -c "^zoxide" "$fhome/calls") -eq 2 ]]'
    touch -d '2 days ago' "$fhome/bin/zoxide"
    ffish >/dev/null
    check "fish: so does an update built before the last one was saved" eval '[[ $(grep -c "^zoxide" "$fhome/calls") -eq 3 ]]'
    ffish >/dev/null
    check "fish: and only once" eval '[[ $(grep -c "^zoxide" "$fhome/calls") -eq 3 ]]'
else
    echo "skip: fish not installed (cache tests)"
fi

# Keybind cheat sheet (Super+K): built from the real keybinds file each time.
kb="$repo/home/mango/.config/mango/config.d/keybinds.conf"
sheet=$(KEYBINDS_FILE="$kb" "$rofi_dir/rofi-keys.sh" --list)
has_row() { grep -qE "^  $1 {3,}$2\$" <<<"$sheet"; }
# Which section header a row sits under.
section_of() { awk -v r="$1" '/^[^ ]/ { h = $0 } $0 ~ "^  " r " " { print h; exit }' <<<"$sheet"; }
check "keys: Super+K opens the cheat sheet" grep -qx 'bind=SUPER,k,spawn,$HOME/.config/rofi/rofi-keys.sh' "$kb"
check "keys: only one bind on Super+K" eval '[[ $(grep -ciE "^bind[a-z]*=SUPER,k," "$kb") -eq 1 ]]'
# 10 workspace binds fold into 2 rows, 8 arrow binds into 2.
check "keys: one row per bind (number and arrow runs folded)" \
    eval '[[ $(grep -c "^  " <<<"$sheet") -eq $(( $(grep -cE "^(bind[a-z]*|mousebind)=" "$kb") - 14 )) ]]'
check "keys: sections in order" eval '[[ $(grep -v "^  " <<<"$sheet" | sed "s/^[^ ]*  //" | paste -sd,) == "APPS,MENUS,WINDOWS,WORKSPACES,SCREENSHOTS AND RECORDING,MUSIC AND SOUND,SYSTEM" ]]'
check "keys: no empty Other section" not grep -q 'OTHER' <<<"$sheet"
check "keys: workspaces folded" has_row 'Super \+ 1-5' 'Go to workspace 1-5'
check "keys: send to workspace folded" has_row 'Super \+ Shift \+ 1-5' 'Send window to workspace 1-5'
check "keys: arrows folded" has_row 'Super \+ arrow keys' 'Focus the window in that direction'
check "keys: shift arrows folded" has_row 'Super \+ Shift \+ arrow keys' 'Move the window in that direction'
check "keys: screenshot save named" has_row 'Super \+ Shift \+ S' 'Screenshot an area or window \(copy and save\)'
check "keys: media keys named" has_row 'Volume up key' 'Volume up'
check "keys: mouse binds named" has_row 'Super \+ left mouse drag' 'Drag a window'
check "keys: Super+Q under Apps" eval '[[ $(section_of "Super \\+ Q") == *APPS ]]'
check "keys: Super+L under System" eval '[[ $(section_of "Super \\+ L") == *SYSTEM ]]'
check "keys: media under Music and sound" eval '[[ $(section_of "Super \\+ Alt \\+ Space") == *"MUSIC AND SOUND" ]]'
check "keys: every current bind has a plain name" not grep -qE ' (Run: |spawn )' <<<"$sheet"
# A bind it doesn't know yet still shows, under Other, with its command;
# comments are skipped.
kbt="$work/keybinds-test.conf"
printf '%s\n' '# bind=SUPER,z,spawn,ignored' 'bind=SUPER+CTRL,y,spawn,foo --bar' 'bind=SUPER,3,view,3,0' 'bind=SUPER,Left,focusdir,left' >"$kbt"
sheet=$(KEYBINDS_FILE="$kbt" "$rofi_dir/rofi-keys.sh" --list)
check "keys: unknown bind shows its command" has_row 'Super \+ Ctrl \+ Y' 'Run: foo --bar'
check "keys: unknown bind under Other" eval '[[ $(section_of "Super \\+ Ctrl") == *OTHER ]]'
check "keys: commented binds skipped" not grep -q ignored <<<"$sheet"
check "keys: a lone workspace bind is not a range" has_row 'Super \+ 3' 'Go to workspace 3'
check "keys: a lone arrow bind is not folded" has_row 'Super \+ Left' 'Focus the window left'
run env KEYBINDS_FILE="$kb" "$rofi_dir/rofi-keys.sh"
check "keys: opens one searchable rofi list" logged "rofi -dmenu -i -no-custom -p Keys"
check "keys: headers are the active rows" grep -qE 'rofi .* -a 0,[0-9]+,' "$log"
check "keys: rofi gets the rows" grep -q 'Lock screen' "$log.stdin"
check "keys: headers can't be picked" grep -qa 'APPS.nonselectable.true' "$log.stdin"
check "keys: section name is searchable on each row" grep -qa 'Lock screen.meta.System' "$log.stdin"
check "keys: a header's search text holds its rows (search keeps the header)" grep -qa 'SYSTEM.nonselectable.true.meta.System .*Lock screen' "$log.stdin"
check "keys: uses the shared list look" logged "-theme $home/.config/rofi/list.rasi"

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
