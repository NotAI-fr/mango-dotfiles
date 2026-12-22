#!/bin/bash
# Weather for the lock screen: a Nerd Font icon and the temperature.
# wttr.in's own icons are emoji, so this asks for the condition as words
# ("Light rain", "Partly cloudy") and picks a matching Nerd Font icon.

line=$(curl -sf --max-time 10 "https://wttr.in/Crewe?format=%C|%t") || exit 0
condition=${line%%|*}
temp=${line#*|}
[[ "$line" == *"|"* ]] || exit 0

hour=$(date +%-H)
case "${condition,,}" in
    *thunder*)                    icon="󰖓" ;;  # lightning
    *snow*|*sleet*|*blizzard*|*ice*) icon="󰖘" ;;  # snow
    *heavy*rain*|*torrential*)    icon="󰖖" ;;  # pouring
    *rain*|*drizzle*|*shower*)    icon="󰖗" ;;  # rain
    *fog*|*mist*|*haze*)          icon="󰖑" ;;  # fog
    *partly*)                     icon="󰖕" ;;  # sun behind cloud
    *cloud*|*overcast*)           icon="󰖐" ;;  # cloud
    *)  # clear or sunny: moon at night
        if (( hour >= 19 || hour < 7 )); then icon="󰖔"; else icon="󰖙"; fi ;;
esac
printf "%s  %s\n" "$icon" "$temp"
