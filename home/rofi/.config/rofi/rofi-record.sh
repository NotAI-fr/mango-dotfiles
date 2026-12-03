#!/usr/bin/env bash
# Screen recorder. Run it once to pick what to record, run it again to stop.
# Records with wf-recorder (Wayland); slurp lets you drag a region.
# Videos go to ~/Videos/Recordings.

TARGET_DIR="$HOME/Videos/Recordings"
mkdir -p "$TARGET_DIR"
TIMESTAMP=$(date +%Y-%m-%d_%H%M%S)
FILE="$TARGET_DIR/rec_$TIMESTAMP.mp4"

# For "Mic + PC Audio", wf-recorder can only take one sound source, so the
# script makes a temporary PipeWire "mix" that both are fed into. The ids of
# the pieces it made are kept here so stopping can remove them again.
MIX_FILE="${XDG_RUNTIME_DIR:-/tmp}/rofi-record-mix"

# ==========================================
#  SMART TOGGLE: Stop recording if running
# ==========================================
if pgrep -x "wf-recorder" > /dev/null; then
    pkill -INT -x "wf-recorder"
    pkill -RTMIN+10 -x waybar   # hide the bar's red recording dot
    if [[ -f "$MIX_FILE" ]]; then
        sleep 1
        while read -r module; do pactl unload-module "$module"; done < "$MIX_FILE"
        rm -f "$MIX_FILE"
    fi
    notify-send "Recorder" "󰕧 Recording saved to Videos/Recordings!"
    exit 0
fi

# ==========================================
#  STEP 1: Select Video Area
# ==========================================
VIDEO_OPTS="󰆏  Select Region\n󰹑  Capture Fullscreen"
VIDEO_CHOICE=$(echo -e "$VIDEO_OPTS" | rofi -dmenu -i -p "󰕧 Video" -theme-str '
  window { width: 300px; border-radius: 10px; padding: 10px; }
  listview { lines: 2; }
')

if [[ -z "$VIDEO_CHOICE" ]]; then exit 0; fi

# ==========================================
#  STEP 2: Select Audio Source
# ==========================================
AUDIO_OPTS="󰍭  Muted (No Audio)\n󰍬  Microphone Only\n󰎆  PC Audio Only\n󰋎  Mic + PC Audio"
AUDIO_CHOICE=$(echo -e "$AUDIO_OPTS" | rofi -dmenu -i -p "󰎆 Audio" -theme-str '
  window { width: 300px; border-radius: 10px; padding: 10px; }
  listview { lines: 4; }
')

if [[ -z "$AUDIO_CHOICE" ]]; then exit 0; fi

# ==========================================
#  AREA: a dragged region, or the whole screen
# ==========================================
AREA=()
if [[ "$VIDEO_CHOICE" == *"Region"* ]]; then
    GEOM=$(slurp)
    if [[ -z "$GEOM" ]]; then exit 0; fi
    AREA=(-g "$GEOM")
else
    # Fullscreen: name the screen the mouse is on, as Mango reports it, so
    # wf-recorder never has to guess (the laptop panel is switched off).
    OUTPUT=$(mmsg get cursorpos 2>/dev/null | sed -n 's/.*"monitor":"\([^"]*\)".*/\1/p')
    if [[ -n "$OUTPUT" ]]; then AREA=(-o "$OUTPUT"); fi
fi

# ==========================================
#  SOUND
# ==========================================
MIC=$(pactl get-default-source)
SYS_AUDIO="$(pactl get-default-sink).monitor"
SOUND=()

if [[ "$AUDIO_CHOICE" == *"Microphone"* ]]; then
    SOUND=(--audio="$MIC")
elif [[ "$AUDIO_CHOICE" == *"PC Audio Only"* ]]; then
    SOUND=(--audio="$SYS_AUDIO")
elif [[ "$AUDIO_CHOICE" == *"Mic + PC"* ]]; then
    # A silent "rec_mix" output, with the mic and the PC sound both looped
    # into it; we then record what rec_mix hears.
    {
        pactl load-module module-null-sink sink_name=rec_mix
        pactl load-module module-loopback source="$MIC" sink=rec_mix
        pactl load-module module-loopback source="$SYS_AUDIO" sink=rec_mix
    } > "$MIX_FILE"
    SOUND=(--audio=rec_mix.monitor)
fi

# ==========================================
#  EXECUTION
# ==========================================
notify-send "Recorder" "󰕧 Recording starting... Press your shortcut again to stop."

# Let the Rofi menu completely fade out before recording
sleep 0.5

wf-recorder "${AREA[@]}" "${SOUND[@]}" \
    -c libx264 -p preset=ultrafast -p crf=22 -x yuv420p -C aac \
    -f "$FILE" > /dev/null 2>&1 &
pkill -RTMIN+10 -x waybar   # show the bar's red recording dot
