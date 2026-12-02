#!/usr/bin/env bash
# Wallpaper picker (Super+Shift+W). Shows the pictures in
# ~/Pictures/Wallpapers/<active theme>/ with a small preview of each, and sets
# the one you pick. The work is done by ~/.local/bin/wallpaper.

walls="$HOME/Pictures/Wallpapers"
theme=$("$HOME/.local/bin/theme" --current)
dir="$walls/${theme:-monochrome}"
current=$("$HOME/.local/bin/wallpaper" --current)

mapfile -t files < <(find -L "$dir" -maxdepth 1 -type f \
    \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \) \
    2>/dev/null | sort)
if [[ ${#files[@]} -eq 0 ]]; then
    notify-send "Wallpapers" "No pictures in $dir"
    exit 1
fi

# One row per picture: its name, then \0icon\x1f<path> so rofi shows the
# picture itself as the preview. The current wallpaper's row is preselected.
row=0
for i in "${!files[@]}"; do
    [[ ${files[i]} == "$current" ]] && row=$i
done
rows() {
    local file
    for file in "${files[@]}"; do
        printf '%s\0icon\x1f%s\n' "${file##*/}" "$file"
    done
}

# A grid of three columns with big previews; everything else is the normal
# rofi look (colours from the theme).
grid='window { width: 900px; }
listview { columns: 3; lines: 3; }
element { orientation: vertical; padding: 10px; }
element-icon { size: 220px; horizontal-align: 0.5; }
element-text { horizontal-align: 0.5; }'

chosen=$(rows | rofi -dmenu -i -show-icons -p "Wallpaper" \
    -selected-row "$row" -theme-str "$grid") || exit 0
[[ -n $chosen ]] || exit 0
exec "$HOME/.local/bin/wallpaper" "$dir/$chosen"
