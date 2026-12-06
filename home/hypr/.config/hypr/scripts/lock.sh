#!/usr/bin/env bash
# Lock the screen. Used by Super+L, wlogout and hypridle (idle and sleep).
#
# Starts hyprlock plus a small music watcher, like the Waybar music module:
# `playerctl --follow` sits idle and prints a line only when the song or
# play/pause changes. Each time, this writes two tiny files that the lock
# screen's media labels show, then nudges hyprlock (SIGUSR2) to re-read
# them at once. So nothing is checked on a timer, and the buttons and music
# keys update the lock screen as soon as the player answers.
# The watcher stops when the screen is unlocked.

pidof hyprlock >/dev/null && exit 0

dir="${XDG_RUNTIME_DIR:-/tmp}/lock-media"
mkdir -p "$dir"

show() {   # show STATUS ARTIST TITLE: write what the lock screen displays
    local status=$1 song="$2 - $3"
    [[ -z $2 ]] && song=$3
    if [[ $status == Playing || $status == Paused ]] && [[ -n $song ]]; then
        (( ${#song} > 45 )) && song="${song:0:44}…"
        printf '󰝚  %s\n' "$song" >"$dir/track"
    else
        printf '󰝛  Nothing playing\n' >"$dir/track"
    fi
    if [[ $status == Playing ]]; then
        printf '󰏤\n' >"$dir/button"
    else
        printf '󰐊\n' >"$dir/button"
    fi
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
