#!/usr/bin/env bash
# Wallpaper picker (Super+W). Shows the pictures in
# ~/Pictures/Wallpapers/<active theme>/ as a carousel of previews, and sets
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
# The current wallpaper is preselected, so the carousel opens where you are.
row=0
for i in "${!files[@]}"; do
    [[ ${files[i]} == "$current" ]] && row=$i
done
# Small previews, so rofi does not load every full-size picture (a 3000px
# picture takes it a while). Each is a 270x360 card cut from the middle of the
# picture (tall cards: see the look below for why), made once with ffmpeg into
# ~/.cache/wallpaper-cards, and made again when the picture is newer than its
# card. All missing ones are made at the same time. If ffmpeg is missing or
# fails, the picture itself is the preview.
thumbs="$HOME/.cache/wallpaper-cards"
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
            -vf "scale=270:360:force_original_aspect_ratio=increase,crop=270:360" \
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

# The look: a carousel, on the same light glass panel as the other menus
# (config.rasi, colors.rasi):
#   - a title on the left ("Wallpapers · material-you") and how many pictures
#     match on the right, in the search field;
#   - one row of 7 tall cards. The one you are on stays in the middle and the
#     row slides past it (columns, 1 line, filled top to bottom, so rofi's
#     "continuous" scrolling keeps the selection centred); Left/Right move,
#     and it wraps from the last picture to the first;
#   - the one you are on has an accent frame, a faint accent card and its
#     name under it; the others have no frame and no name;
#   - the others are drawn smaller: each card's border is a thick invisible
#     frame (30px) that shrinks the picture, and on the selected card it is
#     a thin accent one (2px). rofi only re-reads borders when a row is
#     selected, which is why the trick uses the border and not padding.
#     This needs rofi 2.1 or newer, which fits a picture into its box; older
#     rofi draws every card the same size (still a working carousel).
#     Cards are tall because rofi loads a preview no wider than its height:
#     a wide card would be drawn from a smaller picture and look blurry.
#   - rofi cannot fade a picture, so the neighbours are smaller, not faded.
carousel='
window { width: 1780px; padding: 16px; }
mainbox { padding: 0px; spacing: 16px; children: [ "inputbar", "listview" ]; }
inputbar {
    spacing: 12px;
    children: [ "prompt", "entry", "num-filtered-rows", "textbox-of", "num-rows" ];
}
prompt { text-color: @accent; font: "FiraMono Nerd Font Bold 13"; background-color: transparent; }
entry { padding: 0px; placeholder: "type to filter"; }
num-filtered-rows, num-rows { text-color: @foreground; background-color: transparent; }
textbox-of { expand: false; str: "/"; text-color: @border-color; background-color: transparent; }
listview {
    columns: 7; lines: 1; flow: vertical; fixed-columns: true; fixed-height: true;
    cycle: true; spacing: 8px; padding: 0px; scrollbar: false;
}
element {
    orientation: vertical; padding: 6px; spacing: 6px;
    border: 30px solid; border-radius: 12px; border-color: transparent;
}
element normal.normal, element alternate.normal { background-color: transparent; text-color: transparent; }
element selected.normal { border: 2px solid; background-color: @accent-soft; border-color: @accent; text-color: @accent; }
element-icon { size: 300px; horizontal-align: 0.5; vertical-align: 0.5; }
element-text { horizontal-align: 0.5; }
'

chosen=$(rows | rofi -dmenu -i -show-icons -format i \
    -p "Wallpapers · $theme" -scroll-method 1 \
    -selected-row "$row" -theme-str "$carousel") || exit 0
[[ $chosen =~ ^[0-9]+$ ]] || exit 0
exec "$HOME/.local/bin/wallpaper" "${files[chosen]}"
