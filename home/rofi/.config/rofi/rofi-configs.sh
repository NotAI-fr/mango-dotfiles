#!/usr/bin/env bash
# Config file menu (Super+Comma). Lists every config file this repo puts in
# your home folder, one row per file, named after its app ("kitty",
# "waybar", ...). Type to search, then:
#   Enter      open the file in ox (inside kitty)
#   Alt+Enter  open it in Kate
#
# The list is read from the repo each time, so new configs show up on their
# own. It has two kinds of rows:
#   - Normal configs (home/<app>/...). These are the real files in the repo,
#     so a change is saved straight into the repo (run `dots save` to upload).
#   - "colours" rows: the theme templates and palettes (themes/...). The
#     colour files in your home folder are rewritten by `theme` every time you
#     switch theme, so editing those would be lost; edit the template or the
#     palette instead, then run `theme` again to see it.

# The repo is four folders above this file (home/rofi/.config/rofi/), even
# when it is run through the ~/.config/rofi link that stow makes.
here=$(dirname "$(readlink -f "$0")")
repo=$(cd "$here/../../../.." && pwd)

# Which program opens a file: ox in a terminal, or Kate.
open_in_ox() { setsid -f kitty -e ox "$1" >/dev/null 2>&1; }
open_in_kate() { setsid -f kate "$1" >/dev/null 2>&1; }

# Prints "<app>\t<label>\t<file in repo>" for every row.
list_rows() {
    local file relative app
    # 1. Normal configs. home/<app>/<path> is linked to ~/<path>. Wallpapers,
    #    icons and other pictures are left out.
    while IFS= read -r -d '' file; do
        relative=${file#"$repo/home/"}
        app=${relative%%/*}
        [[ $app == wallpapers || $file == *.svg ]] && continue
        grep -Iq . "$file" 2>/dev/null || continue
        # Your own commands (home/bin) are listed under their own names.
        [[ $app == bin ]] && app=$(basename "$file")
        printf '%s\t~/%s\t%s\n' "$app" "${relative#*/}" "$file"
    done < <(find "$repo/home" -type f -print0)

    # 2. Theme colour templates. themes/templates/<path> becomes ~/<path>.
    while IFS= read -r -d '' file; do
        relative=${file#"$repo/themes/templates/"}
        case $relative in
            .config/kdeglobals | .local/share/*) app=kde ;;
            .config/*) app=${relative#.config/}; app=${app%%/*} ;;
            *) app=theme ;;
        esac
        printf '%s\t~/%s  (colours)\t%s\n' "$app" "$relative" "$file"
    done < <(find "$repo/themes/templates" -type f -print0)

    # 3. The fixed theme palettes (catppuccin, gruvbox, monochrome).
    for file in "$repo"/themes/palettes/*; do
        [[ -f $file ]] || continue
        printf 'theme\tpalette: %s  (colours)\t%s\n' "$(basename "$file")" "$file"
    done
}

rows=$(list_rows | sort -t $'\t' -k1,1 -k2,2)
[[ -n $rows ]] || exit 1

# rofi shows "app   label" (app padded so the labels line up) and hands
# back the row's number, so the file path never has to be parsed.
row=$(awk -F '\t' '{ printf "%-12s %s\n", $1, $2 }' <<<"$rows" \
    | rofi -dmenu -i -p "Config" -format i \
        -mesg "Enter: open in ox   ·   Alt+Enter: open in Kate" \
        -kb-custom-1 "Alt+Return" -theme-str 'window { width: 760px; } message { border: 0px; }')
status=$?
[[ $row =~ ^[0-9]+$ ]] || exit 0
file=$(sed -n "$((row + 1))p" <<<"$rows" | cut -f3)
[[ -f $file ]] || exit 1

case $status in
    0) open_in_ox "$file" ;;
    10) open_in_kate "$file" ;;
esac
