#!/usr/bin/env bash
# Wallpaper picker (Super+W). Shows the pictures in
# ~/Pictures/Wallpapers/<active theme>/ as a filmstrip of previews, and sets
# the one you pick. The work is done by ~/.local/bin/wallpaper.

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
# The current wallpaper is preselected, so the filmstrip opens where you are.
row=0
for i in "${!files[@]}"; do
    [[ ${files[i]} == "$current" ]] && row=$i
done
# Previews, so rofi does not load every full-size picture (a 3000px picture
# takes it a while). Each is a 964x542 copy (the screen's shape, cut to fill
# it like swaybg does), made once with ffmpeg into ~/.cache/wallpaper-film,
# and made again when the picture is newer than its preview. All missing ones
# are made at the same time. If ffmpeg is missing or fails, the picture
# itself is the preview.
thumbs="$HOME/.cache/wallpaper-film"
mkdir -p "$thumbs"
thumb_of() {   # one preview per picture path: slashes become %
    local path=${1#"$HOME"/}
    printf '%s/%s.jpg' "$thumbs" "${path//\//%}"
}
if command -v ffmpeg >/dev/null; then
    for file in "${files[@]}"; do
        thumb=$(thumb_of "$file")
        [[ -s $thumb && ! $file -nt $thumb ]] && continue
        ffmpeg -v error -y -i "$file" \
            -vf "scale=964:542:force_original_aspect_ratio=increase,crop=964:542" \
            -frames:v 1 -q:v 3 "$thumb" </dev/null >/dev/null 2>&1 || rm -f "$thumb" &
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

# The look: a filmstrip, on the same light glass panel as the other menus
# (config.rasi, colors.rasi):
#   - a title on the left ("Wallpapers · material-you") and how many pictures
#     match on the right, in the search field (typing filters by name);
#   - one big, sharp preview of the picture you are on (icon-current-entry);
#   - under it a strip of 6 small previews with their names; the one you are
#     on has an accent frame, a faint accent card and an accent name, and
#     stays in the middle while the strip slides (Left/Right or the mouse
#     wheel); it wraps from the last picture to the first.
# History (2026-12-06/07, David): side cards that shrink (too visible), one
# big picture with dots (only one wall at a time, flickered), and a plain
# grid (what he had before, boring) were all turned down.
# Flicker: the big preview is loaded when you land on a picture. Previews
# are cut to exactly the size it is drawn at (964x542), so that load is as
# short as it can be, and rofi keeps each one, so going back is instant.
# Sharpness: rofi loads a picture no wider than the height its box asks for.
#   - The big preview asks for 964px and then gets only the space left in a
#     fixed-height window (expand: true), so it is loaded at full width.
#   - Each small one asks for 144px (its width) and sits at the top of its
#     box; a negative gap (spacing: -60px) pulls the name up under it
#     instead of leaving an empty band.
film='
window { width: 1000px; height: 790px; padding: 16px; }
mainbox { padding: 0px; spacing: 14px; children: [ "inputbar", "icon-current-entry", "listview" ]; }
inputbar {
    spacing: 12px;
    children: [ "prompt", "entry", "num-filtered-rows", "textbox-of", "num-rows" ];
}
prompt { text-color: @accent; font: "FiraMono Nerd Font Bold 13"; background-color: transparent; }
entry { padding: 0px; placeholder: "type to filter"; }
num-filtered-rows, num-rows { text-color: @foreground; background-color: transparent; }
textbox-of { expand: false; str: "/"; text-color: @border-color; background-color: transparent; }
icon-current-entry { size: 964px; expand: true; horizontal-align: 0.5; vertical-align: 0.5; background-color: transparent; }
listview {
    columns: 6; lines: 1; flow: vertical; fixed-columns: true;
    cycle: true; spacing: 8px; padding: 0px; scrollbar: false; expand: false;
}
element {
    orientation: vertical; padding: 4px; spacing: -60px; font: "FiraMono Nerd Font 9";
    border: 2px solid; border-radius: 8px; border-color: transparent;
}
element normal.normal, element alternate.normal { background-color: transparent; text-color: @foreground; }
element selected.normal { background-color: @accent-soft; border-color: @accent; text-color: @accent; }
element-icon { size: 144px; horizontal-align: 0.5; vertical-align: 0.0; }
element-text { horizontal-align: 0.5; }
'

chosen=$(rows | rofi -dmenu -i -show-icons -format i \
    -p "Wallpapers · $theme" -scroll-method 1 \
    -selected-row "$row" -theme-str "$film") || exit 0
[[ $chosen =~ ^[0-9]+$ ]] || exit 0
exec "$HOME/.local/bin/wallpaper" "${files[chosen]}"
