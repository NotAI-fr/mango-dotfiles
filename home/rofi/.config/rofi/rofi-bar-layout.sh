#!/usr/bin/env bash
# Bar layout menu (Super+Shift+T). Lists the Waybar layouts, with the one in
# use highlighted, and switches to the one you pick. The work is done by
# ~/.local/bin/bar-layout; this is only the menu.

bar_layout="$HOME/.local/bin/bar-layout"

layouts=$("$bar_layout" --list) || exit 1
[[ -n $layouts ]] || exit 1
active=$("$bar_layout" --current)
# rofi counts rows from 0; preselect the active layout's row.
row=$(grep -nxF -- "$active" <<<"$layouts" | cut -d: -f1)

chosen=$(rofi -dmenu -i -p "Bar layout" -selected-row "$((${row:-1} - 1))" <<<"$layouts")
[[ -n $chosen && $chosen != "$active" ]] || exit 0
exec "$bar_layout" "$chosen"
