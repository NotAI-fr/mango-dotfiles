#!/bin/bash
# Now playing, for the lock screen.
#   media.sh        "Title - Artist" (or "Nothing playing")
#   media.sh button the play or pause icon for the middle button

status=$(playerctl status 2>/dev/null | head -n 1)

if [[ "$1" == button ]]; then
    if [[ "$status" == Playing ]]; then printf "󰏤\n"; else printf "󰐊\n"; fi
    exit 0
fi

if [[ -z "$status" || "$status" == "Stopped" ]]; then
    printf "󰝛  Nothing playing\n"
else
    track=$(playerctl metadata --format '{{ title }} - {{ artist }}' 2>/dev/null | head -n 1)
    (( ${#track} > 45 )) && track="${track:0:44}…"
    printf "󰝚  %s\n" "$track"
fi
