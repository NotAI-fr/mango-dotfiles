#!/usr/bin/env bash
# Screenshot menu. grim takes the picture; slurp lets you drag a region.
# "Copy" puts the picture on the clipboard (paste it anywhere);
# "Save" writes a PNG to ~/Pictures/Screenshots.

TARGET_DIR="$HOME/Pictures/Screenshots"
FILE="$TARGET_DIR/shot_$(date +%Y-%m-%d_%H%M%S).png"

OPTS="󰆏  Region → Copy\n󰆏  Region → Save\n󰹑  Fullscreen → Copy\n󰹑  Fullscreen → Save"
CHOICE=$(echo -e "$OPTS" | rofi -dmenu -i -p "󰄀 Screenshot" -theme-str '
  window { width: 300px; border-radius: 10px; padding: 10px; }
  listview { lines: 4; }
')

if [[ -z "$CHOICE" ]]; then exit 0; fi

# Area: a dragged region, or the whole screen.
AREA=()
if [[ "$CHOICE" == *"Region"* ]]; then
    GEOM=$(slurp)
    if [[ -z "$GEOM" ]]; then exit 0; fi
    AREA=(-g "$GEOM")
else
    # Let the Rofi menu fade out so it is not in the picture.
    sleep 0.3
fi

if [[ "$CHOICE" == *"Copy"* ]]; then
    grim "${AREA[@]}" - | wl-copy --type image/png
    notify-send "Screenshot" "󰄀 Copied to the clipboard"
else
    mkdir -p "$TARGET_DIR"
    grim "${AREA[@]}" "$FILE"
    notify-send "Screenshot" "󰄀 Saved to Pictures/Screenshots"
fi
