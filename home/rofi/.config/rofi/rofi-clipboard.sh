#!/usr/bin/env bash
# Clipboard history menu (Super+V). cliphist keeps the history (Mango starts
# `wl-paste --watch cliphist store` at login); picking an entry puts it back
# on the clipboard with wl-copy, ready to paste.
#
# cliphist lists a copied picture as "[[ binary data 955 KiB png 1200x675 ]]".
# Those rows show the picture itself instead. rofi can only show pictures
# that are files, so the newest ones are written to a temporary folder in
# memory while the menu is open. Older pictures get a row without a preview,
# so a long history still opens fast.
max_previews=30

temp=$(mktemp -d "${XDG_RUNTIME_DIR:-/tmp}/clipboard-menu.XXXXXX") || exit 1
trap 'rm -rf "$temp"' EXIT

# One line per entry, newest first: "ID<tab>text".
cliphist list >"$temp/list"

is_picture='^\[\[ binary data (.+) (png|jpe?g|gif|bmp|webp|tiff) ([0-9]+x[0-9]+) \]\]$'

rows() {
    local id text size type pixels file made=0
    printf 'Clear clipboard history\n'
    while IFS=$'\t' read -r id text; do
        if [[ $text =~ $is_picture ]]; then
            size=${BASH_REMATCH[1]} type=${BASH_REMATCH[2]} pixels=${BASH_REMATCH[3]}
            file="$temp/$id.$type"
            printf 'Picture  %s  %s' "$pixels" "$size"
            if ((made++ < max_previews)) && printf '%s\t' "$id" | cliphist decode >"$file"; then
                printf '\0icon\x1f%s' "$file"
            fi
            printf '\n'
        else
            printf '%s\n' "$text"
        fi
    done <"$temp/list"
}

# rofi answers with the row's number: 0 is "Clear", 1 the list's first line.
row=$(rows | rofi -dmenu -show-icons -format i -p Clipboard -theme-str '
    listview { lines: 7; }
    element { padding: 2px 10px; }
    element-icon { size: 80px; }
')
[[ $row =~ ^[0-9]+$ ]] || exit 0

if ((row == 0)); then
    cliphist wipe
else
    sed -n "${row}p" "$temp/list" | cliphist decode | wl-copy
fi
