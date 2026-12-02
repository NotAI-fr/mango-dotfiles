#!/usr/bin/env bash
# Theme menu (Super+Shift+T). Lists the themes, with the active one
# highlighted, and switches to the one you pick. The work is done by
# ~/.local/bin/theme; this is only the menu.

theme="$HOME/.local/bin/theme"

themes=$("$theme" --list) || exit 1
[[ -n $themes ]] || exit 1
active=$("$theme" --current)
# rofi counts rows from 0; preselect the active theme's row.
row=$(grep -nxF -- "$active" <<<"$themes" | cut -d: -f1)

chosen=$(rofi -dmenu -i -p "Theme" -selected-row "$((${row:-1} - 1))" <<<"$themes")
[[ -n $chosen && $chosen != "$active" ]] || exit 0
# Show what went wrong (for example Matugen missing) as a notification.
if ! error=$("$theme" "$chosen" 2>&1 >/dev/null); then
    notify-send -u critical "Theme" "$error"
    exit 1
fi
