#!/usr/bin/env bash
# Wallpaper picker (Super+W). Shows the pictures in
# ~/Pictures/Wallpapers/<active theme>/ as a grid of previews, and sets the
# one you pick. The work is done by ~/.local/bin/wallpaper.

walls="$HOME/Pictures/Wallpapers"
theme=$("$HOME/.local/bin/theme" --current)
theme=${theme:-monochrome}
dir="$walls/$theme"
current=$("$HOME/.local/bin/wallpaper" --current)

mapfile -t files < <(find -L "$dir" -maxdepth 1 -type f \
    \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \) \
    2>/dev/null | sort)
if [[ ${#files[@]} -eq 0 ]]; then
    notify-send "Wallpapers" "No pictures in $dir"
    exit 1
fi

# One row per picture: a readable name ("pink-whale.jpg" shows as
# "pink whale"), then \0icon\x1f<path> so rofi shows the picture itself.
# The current wallpaper is preselected, so the grid opens where you are.
row=0
for i in "${!files[@]}"; do
    [[ ${files[i]} == "$current" ]] && row=$i
done
# Small previews, so rofi does not load every full-size picture (a 3000px
# picture takes it a while). Made once with ffmpeg into
# ~/.cache/wallpaper-thumbs, and made again when the picture is newer than
# its preview. All missing ones are made at the same time. If ffmpeg is
# missing or fails, the picture itself is the preview.
thumbs="$HOME/.cache/wallpaper-thumbs"
mkdir -p "$thumbs"
thumb_of() {   # one preview per picture path: slashes become %
    local path=${1#"$HOME"/}
    printf '%s/%s.jpg' "$thumbs" "${path//\//%}"
}
if command -v ffmpeg >/dev/null; then
    for file in "${files[@]}"; do
        thumb=$(thumb_of "$file")
        [[ -s $thumb && ! $file -nt $thumb ]] && continue
        ffmpeg -v error -y -i "$file" -vf "scale=520:-2" -frames:v 1 -q:v 3 \
            "$thumb" </dev/null >/dev/null 2>&1 || rm -f "$thumb" &
    done
    wait
fi
rows() {
    local file name icon
    for file in "${files[@]}"; do
        name=${file##*/}
        name=${name%.*}
        name=${name//[-_]/ }
        icon=$(thumb_of "$file")
        [[ -s $icon ]] || icon=$file
        printf '%s\0icon\x1f%s\n' "$name" "$icon"
    done
}

# The look, on top of the normal rofi colours (config.rasi, colors.rasi):
#   - a title on the left ("Wallpapers · material-you") and how many pictures
#     match on the right, above the search field;
#   - 4 columns, filled left to right like reading, 2 rows visible at a time;
#     it scrolls one row at a time, and the bar on the right shows where you
#     are in the list;
#   - room around and between the previews; the one you are on gets the
#     accent colour as a frame, the others none.
grid='
window { width: 1240px; border-color: @accent; }
mainbox { padding: 20px; spacing: 16px; children: [ "inputbar", "listview" ]; }
inputbar {
    padding: 0px 4px 12px 4px; spacing: 12px; border: 0px 0px 1px 0px;
    children: [ "prompt", "entry", "num-filtered-rows", "textbox-of", "num-rows" ];
}
prompt { text-color: @accent; font: "FiraMono Nerd Font Bold 13"; background-color: transparent; }
entry { padding: 0px; placeholder: "type to filter"; }
num-filtered-rows, num-rows { text-color: @foreground; background-color: transparent; }
textbox-of { expand: false; str: "/"; text-color: @border-color; background-color: transparent; }
listview {
    columns: 4; lines: 2; flow: horizontal; fixed-columns: true;
    spacing: 14px; padding: 0px; scrollbar: true;
}
scrollbar { handle-width: 4px; handle-color: @accent; background-color: @background-alt; border-radius: 4px; margin: 0px 0px 0px 6px; }
element {
    orientation: vertical; padding: 10px; spacing: 8px;
    border: 2px solid; border-radius: 10px; border-color: transparent;
}
element normal.normal, element alternate.normal { background-color: transparent; }
element selected.normal { background-color: @background-alt; border-color: @accent; text-color: @accent; }
element-icon { size: 260px; horizontal-align: 0.5; }
element-text { horizontal-align: 0.5; }
'

chosen=$(rows | rofi -dmenu -i -show-icons -format i \
    -p "Wallpapers · $theme" -scroll-method 1 \
    -selected-row "$row" -theme-str "$grid") || exit 0
[[ $chosen =~ ^[0-9]+$ ]] || exit 0
exec "$HOME/.local/bin/wallpaper" "${files[chosen]}"
