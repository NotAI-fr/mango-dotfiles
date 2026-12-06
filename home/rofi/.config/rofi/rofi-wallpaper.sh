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
# Previews, so rofi does not load every full-size picture (a 3000px picture
# takes it a while). Each is a 1280x720 copy (the screen's shape, cut to fill
# it like swaybg does), made once with ffmpeg into ~/.cache/wallpaper-previews,
# and made again when the picture is newer than its preview. All missing ones
# are made at the same time. If ffmpeg is missing or fails, the picture
# itself is the preview.
thumbs="$HOME/.cache/wallpaper-previews"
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
            -vf "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720" \
            -frames:v 1 -q:v 4 "$thumb" </dev/null >/dev/null 2>&1 || rm -f "$thumb" &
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

# The look: a carousel that keeps all the attention on one picture, on the
# same light glass panel as the other menus (config.rasi, colors.rasi):
#   - a title on the left ("Wallpapers · material-you") and how many pictures
#     match on the right, in the search field (typing filters by name);
#   - one big preview of the picture you are on, in the screen's shape
#     (rofi's icon-current-entry);
#   - under it a row of small dots, one per picture: the one you are on is
#     the accent colour, the rest are faint. Left/Right (or the mouse wheel)
#     slide to the next picture, and it wraps from the last to the first.
# Why one big picture and dots, not side cards: side cards took the
# attention away from the middle and were too narrow to show the wallpaper
# (David, 2026-12-06). And rofi can only draw a picture sharp if it loads it
# at the height its box asks for, so the preview asks for 964px (its width)
# and then gets only the space left in a fixed-height window (expand: true):
# the 964x542 picture fills it exactly, sharp, on rofi 2.0 and 2.1.
n=${#files[@]}
(( n > 30 )) && n=30
dots_pad=$(( (964 - n * 22 - (n - 1) * 8) / 2 ))
(( dots_pad < 0 )) && dots_pad=0
carousel="
window { width: 1000px; height: 684px; padding: 16px; }
mainbox { padding: 0px; spacing: 14px; children: [ \"inputbar\", \"icon-current-entry\", \"listview\" ]; }
inputbar {
    spacing: 12px;
    children: [ \"prompt\", \"entry\", \"num-filtered-rows\", \"textbox-of\", \"num-rows\" ];
}
prompt { text-color: @accent; font: \"FiraMono Nerd Font Bold 13\"; background-color: transparent; }
entry { padding: 0px; placeholder: \"type to filter\"; }
num-filtered-rows, num-rows { text-color: @foreground; background-color: transparent; }
textbox-of { expand: false; str: \"/\"; text-color: @border-color; background-color: transparent; }
icon-current-entry { size: 964px; expand: true; horizontal-align: 0.5; vertical-align: 0.5; background-color: transparent; }
listview {
    columns: $n; lines: 1; flow: vertical; fixed-columns: true; fixed-height: true;
    cycle: true; spacing: 8px; padding: 2px ${dots_pad}px; scrollbar: false; expand: false;
}
element { padding: 4px; border-radius: 4px; background-color: @background-alt; }
element normal.normal, element alternate.normal { background-color: @background-alt; }
element selected.normal { background-color: @accent; }
element-icon, element-text { enabled: false; }
"

chosen=$(rows | rofi -dmenu -i -show-icons -format i \
    -p "Wallpapers · $theme" -scroll-method 1 \
    -selected-row "$row" -theme-str "$carousel") || exit 0
[[ $chosen =~ ^[0-9]+$ ]] || exit 0
exec "$HOME/.local/bin/wallpaper" "${files[chosen]}"
