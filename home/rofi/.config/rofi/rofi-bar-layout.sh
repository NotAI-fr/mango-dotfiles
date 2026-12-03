#!/usr/bin/env bash
# Bar menu (Super+Shift+B). First asks what to change, the layout (the
# bar's shape: minimal, notch, islands, ...) or the style (its look:
# default, glass, blocks, ...), then lists those with the one in use
# preselected, and switches to the one you pick. The work is done by
# ~/.local/bin/bar-layout; this is only the menu.

bar_layout="$HOME/.local/bin/bar-layout"

layout=$("$bar_layout" --current) || exit 1
style=$("$bar_layout" --current-style) || exit 1

what=$(printf '%s\n' "󰕮  Layout: $layout" "󰏘  Style: $style" |
    rofi -dmenu -i -p "Bar" -format i -theme-str 'listview { lines: 2; }') || exit 0

# pick "prompt" "current" list...: a rofi list with the current one
# preselected; prints the pick.
pick() {
    local prompt=$1 now=$2 row
    shift 2
    row=$(printf '%s\n' "$@" | grep -nxF -- "$now" | cut -d: -f1)
    printf '%s\n' "$@" | rofi -dmenu -i -p "$prompt" -selected-row "$((${row:-1} - 1))"
}

case $what in
    0)
        mapfile -t names < <("$bar_layout" --list)
        [[ ${#names[@]} -gt 0 ]] || exit 1
        chosen=$(pick "Bar layout" "$layout" "${names[@]}") || exit 0
        [[ -n $chosen && $chosen != "$layout" ]] || exit 0
        exec "$bar_layout" "$chosen"
        ;;
    1)
        mapfile -t names < <("$bar_layout" --styles)
        [[ ${#names[@]} -gt 0 ]] || exit 1
        chosen=$(pick "Bar style" "$style" "${names[@]}") || exit 0
        [[ -n $chosen && $chosen != "$style" ]] || exit 0
        exec "$bar_layout" --style "$chosen"
        ;;
esac
