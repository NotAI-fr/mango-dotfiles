#!/usr/bin/env bash
# The Waybar music module (custom/music). Waybar's own mpris module hides
# itself when a player is stopped, so it could not show a stop sign; this
# prints one line of JSON every time the player changes instead:
#   playing   󰐊 Artist - Title
#   paused    󰏤 Artist - Title   (dimmed by common.css)
#   stopped   󰓛                  (also when no player is open)
# playerctld follows whichever player was used last (rmpc through mpd-mpris,
# a browser, Spotify). Clicks are set in modules.jsonc.

json() {   # json TEXT CLASS: Waybar escapes the text itself ("escape": true)
    local text=${1//\\/\\\\}
    text=${text//\"/\\\"}
    printf '{"text":"%s","class":"%s","alt":"%s"}\n' "$text" "$2" "$2"
}

json "󰓛" stopped

# playerctl runs beside this script and keeps running until its output
# closes, which only happens at the next song change. So when Waybar stops
# this script (every restart and layout switch), stop playerctl too, or one
# is left behind each time (David's PC had 78 of them after a day).
exec {from_player}< <(playerctl -p playerctld --follow metadata \
    --format '{{status}}'$'\t''{{artist}}'$'\t''{{title}}' 2>/dev/null)
follower=$!
trap 'kill "$follower" 2>/dev/null' EXIT
trap 'exit 0' TERM INT HUP

while IFS=$'\t' read -r -u "$from_player" status artist title; do
    song="$artist - $title"
    [[ -z $artist ]] && song=$title
    case $status in
        Playing) json "󰐊 $song" playing ;;
        Paused) json "󰏤 $song" paused ;;
        *) json "󰓛" stopped ;;
    esac
done
