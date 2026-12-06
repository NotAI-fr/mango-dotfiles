#!/usr/bin/env bash
# Lock the screen. Used by Super+L, wlogout and hypridle (idle and sleep).
#
# Starts hyprlock plus a small music watcher, like the Waybar music module:
# `playerctl --follow` sits idle and prints a line only when the song or
# play/pause changes. Each time, this writes two tiny files that the lock
# screen's media labels show, then nudges hyprlock (SIGUSR2) to re-read
# them at once. The player is never asked on a timer.
#
# hyprlock drops a nudge that arrives while it is still drawing the last
# one (one song change sends several in a row), which left the title or
# the button stuck. So the labels also re-read the files once a second
# (just `cat`, no player call): a dropped nudge heals within a second.
# Files are written whole (write a temp file, then rename), so a label
# never reads one half-written.
# The watcher stops when the screen is unlocked.

pidof hyprlock >/dev/null && exit 0

dir="${XDG_RUNTIME_DIR:-/tmp}/lock-media"
mkdir -p "$dir"

show() {   # show STATUS ARTIST TITLE: write what the lock screen displays
    local status=$1 song="$2 - $3"
    [[ -z $2 ]] && song=$3
    if [[ $status == Playing || $status == Paused ]] && [[ -n $song ]]; then
        (( ${#song} > 45 )) && song="${song:0:44}…"
        put track "󰝚  $song"
    else
        put track "󰝛  Nothing playing"
    fi
    if [[ $status == Playing ]]; then put button "󰏤"; else put button "󰐊"; fi
}

put() {    # put NAME TEXT: replace a file in one step
    printf '%s\n' "$2" >"$dir/.$1" && mv -f "$dir/.$1" "$dir/$1"
}

format='{{status}}'$'\t''{{artist}}'$'\t''{{title}}'

# What is playing right now, so the lock screen is right from the start.
IFS=$'\t' read -r status artist title < <(playerctl -p playerctld metadata --format "$format" 2>/dev/null)
show "$status" "$artist" "$title"

hyprlock &
lock=$!

# hyprlock needs a moment to set up before it can take the nudge signal
# (before that, SIGUSR2 would close it).
sleep 1

exec {from_player}< <(playerctl -p playerctld --follow metadata --format "$format" 2>/dev/null)
follower=$!
while IFS=$'\t' read -r -u "$from_player" status artist title; do
    show "$status" "$artist" "$title"
    kill -USR2 "$lock" 2>/dev/null
done &
watcher=$!

wait "$lock"
kill "$follower" "$watcher" 2>/dev/null
