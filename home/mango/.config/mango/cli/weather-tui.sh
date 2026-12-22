#!/usr/bin/env bash
# Weather companion opened from the Waybar weather module.
if command -v wthrr >/dev/null 2>&1; then
    wthrr -f d,w
else
    curl -sf --max-time 10 'https://wttr.in/Crewe?0' || printf 'Weather data is unavailable.\n'
fi
printf '\n'
read -n 1 -s -r -p "Press any key to close..."
printf '\n'
