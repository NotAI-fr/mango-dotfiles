#!/usr/bin/env bash
# Clipboard history menu. cliphist keeps the history (Mango starts
# `wl-paste --watch cliphist store` at login); picking an entry puts it back
# on the clipboard with wl-copy, ready to paste.

choice=$(
    {
        printf 'CLEAR\t Clear clipboard history\n'
        cliphist list
    } | rofi -dmenu -p Clipboard -display-columns 2
)

[[ -z "$choice" ]] && exit 0

if [[ "$choice" == CLEAR$'\t'* ]]; then
    cliphist wipe
else
    printf '%s\n' "$choice" | cliphist decode | wl-copy
fi
