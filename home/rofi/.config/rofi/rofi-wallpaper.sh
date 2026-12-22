#!/usr/bin/env bash
# Wallpaper picker (Super+W). Shows the pictures in
# ~/Pictures/Wallpapers/<active theme>/ as a strip of previews, and sets the
# one you pick. The work is done by ~/.local/bin/wallpaper.

walls="$HOME/Pictures/Wallpapers"
theme=$("$HOME/.local/bin/theme" --current)
theme=${theme:-monochrome}
dir="$walls/$theme"
current=$("$HOME/.local/bin/wallpaper" --current)

mapfile -t files < <(find -L "$dir" -maxdepth 1 -type f \
    \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \) \
    2>/dev/null | sort -V)
if [[ ${#files[@]} -eq 0 ]]; then
    notify-send "Wallpapers" "No pictures in $dir"
    exit 1
fi

# One row per picture: a readable name ("pink-whale.jpg" shows as
# "pink whale"), then \0icon\x1f<path> so rofi shows the picture itself.
# The current wallpaper is preselected, so the strip opens where you are.
row=0
for i in "${!files[@]}"; do
    [[ ${files[i]} == "$current" ]] && row=$i
done
# Previews, so rofi does not load every full-size picture (a 3000px picture
# takes it a while). Each is a 640x360 copy (the screen's shape, cut to fill
# it like awww does), made once with ffmpeg into ~/.cache/wallpaper-strip,
# and made again when the picture is newer than its preview. Missing ones are
# made two at a time (two processor cores; all at once took 2 GB of memory
# for a full folder). If ffmpeg is missing or fails, the picture
# itself is the preview.
thumbs="$HOME/.cache/wallpaper-strip"
mkdir -p "$thumbs"
thumb_of() {   # one preview per picture path: slashes become %
    local path=${1#"$HOME"/}
    printf '%s/%s.jpg' "$thumbs" "${path//\//%}"
}
if command -v ffmpeg >/dev/null; then
    for file in "${files[@]}"; do
        thumb=$(thumb_of "$file")
        [[ -s $thumb && ! $file -nt $thumb ]] && continue
        while (($(jobs -rp | wc -l) >= 2)); do wait -n; done
        ffmpeg -v error -y -i "$file" \
            -vf "scale=640:360:force_original_aspect_ratio=increase,crop=640:360" \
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

# The look: a strip of cards, on the same light glass panel as the other
# menus (config.rasi, colors.rasi):
#   - a title on the left ("Wallpapers · material-you") and how many pictures
#     match on the right, in the search field (typing filters by name);
#   - one row of 5 wide previews with their names; the one you are on has an
#     accent frame, a faint accent card and an accent name, and stays in the
#     middle while the row slides (Left/Right or the mouse wheel); it wraps
#     from the last picture to the first.
# Every preview is loaded once when it opens, so moving never reloads a
# picture and nothing flickers.
# History (2026-12-06/07, David): shrinking side cards (too visible), one
# big picture with dots (one wall at a time, flickered), a plain grid (what
# he had before, boring) and a big preview over a filmstrip (fancier, but
# this strip is easier to use) were all turned down.
# Sharpness: rofi loads a picture no wider than the height its box asks for,
# so each box asks for 266px (the preview's width) and the picture
# (266x150) sits at the top of it; a negative gap (spacing: -111px) pulls
# the name up under it instead of leaving an empty band.
strip='
window { width: 1500px; padding: 16px; }
mainbox { padding: 0px; spacing: 14px; children: [ "inputbar", "listview" ]; }
inputbar {
    spacing: 12px;
    children: [ "prompt", "entry", "num-filtered-rows", "textbox-of", "num-rows" ];
}
prompt { text-color: @accent; font: "FiraMono Nerd Font Bold 13"; background-color: transparent; }
entry { padding: 0px; placeholder: "type to filter"; }
num-filtered-rows, num-rows { text-color: @foreground; background-color: transparent; }
textbox-of { expand: false; str: "/"; text-color: @border-color; background-color: transparent; }
listview {
    columns: 5; lines: 1; flow: vertical; fixed-columns: true;
    cycle: true; spacing: 12px; padding: 0px; scrollbar: false;
}
element {
    orientation: vertical; padding: 8px; spacing: -111px;
    border: 2px solid; border-radius: 10px; border-color: transparent;
}
element normal.normal, element alternate.normal { background-color: transparent; text-color: @foreground; }
element selected.normal { background-color: @accent-soft; border-color: @accent; text-color: @accent; }
element-icon { size: 266px; horizontal-align: 0.5; vertical-align: 0.0; }
element-text { horizontal-align: 0.5; }
'

chosen=$(rows | rofi -dmenu -i -show-icons -format i \
    -p "Wallpapers · $theme" -scroll-method 1 \
    -selected-row "$row" -theme-str "$strip") || exit 0
[[ $chosen =~ ^[0-9]+$ ]] || exit 0
exec "$HOME/.local/bin/wallpaper" "${files[chosen]}"
