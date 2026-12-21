#!/usr/bin/env bash
# Screen recorder (Super+P). Run it once to pick the sound and record the
# whole screen the mouse is on; run it again to stop. Records with
# wf-recorder (Wayland). Videos go to ~/Videos/Recordings.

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
remove_mix() {
    [[ -f "$MIX_FILE" ]] || return 0
    while read -r module; do pactl unload-module "$module"; done < "$MIX_FILE"
    rm -f "$MIX_FILE"
}
if pgrep -x "wf-recorder" > /dev/null; then
    pkill -INT -x "wf-recorder"
    if [[ -f "$MIX_FILE" ]]; then sleep 1; remove_mix; fi
    notify-send "Recorder" "󰕧 Recording saved to Videos/Recordings!"
    exit 0
fi

# ==========================================
#  Pick the sound
# ==========================================
AUDIO_OPTS="󰍭  Muted (No Audio)\n󰍬  Microphone Only\n󰎆  PC Audio Only\n󰋎  Mic + PC Audio"
AUDIO_CHOICE=$(echo -e "$AUDIO_OPTS" | rofi -dmenu -i -p "󰎆 Audio" -theme-str '
  window { width: 300px; border-radius: 10px; padding: 10px; }
  listview { lines: 4; }
')

if [[ -z "$AUDIO_CHOICE" ]]; then exit 0; fi

# ==========================================
#  SCREEN: the one the mouse is on
# ==========================================
# Named as Mango reports it, so wf-recorder never has to guess (the laptop
# panel is switched off).
AREA=()
OUTPUT=$(mmsg get cursorpos 2>/dev/null | sed -n 's/.*"monitor":"\([^"]*\)".*/\1/p')
if [[ -n "$OUTPUT" ]]; then AREA=(-o "$OUTPUT"); fi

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

# The picture is made (encoded) by the Intel graphics chip when it can, so
# the CPU stays free: that needs Haswell's video driver (libva-intel-driver,
# "i965"). The Radeon can't encode video at all. If the driver is missing, or
# the chip refuses, the CPU does it with x264: "ultrafast" keeps the CPU load
# what it always was, and crf 16 (was 22; lower is sharper) gives it far more
# room, so text and motion stay clean. Files are bigger for it.
record() {
    wf-recorder "${AREA[@]}" "${SOUND[@]}" "$@" -C aac -f "$FILE" > /dev/null 2>&1 &
}
INTEL_NODE=""
for node in /dev/dri/renderD*; do
    [[ $(cat "/sys/class/drm/${node##*/}/device/vendor" 2>/dev/null) == 0x8086 ]] && INTEL_NODE=$node
done
STARTED=false
if [[ -n "$INTEL_NODE" && -e "${VAAPI_DRIVER_DIR:-/usr/lib/dri}/i965_drv_video.so" ]]; then
    LIBVA_DRIVER_NAME=i965 record -c h264_vaapi -d "$INTEL_NODE" \
        -p rc_mode=CQP -p global_quality=20
    # wf-recorder stops at once if the chip says no.
    sleep 1
    kill -0 $! 2>/dev/null && STARTED=true
fi
if ! $STARTED; then
    rm -f "$FILE"
    record -c libx264 -p preset=ultrafast -p crf=16 -x yuv420p
    sleep 1
    kill -0 $! 2>/dev/null && STARTED=true
fi
# Neither worked: say so, or you would think it is recording.
if ! $STARTED; then
    rm -f "$FILE"
    remove_mix
    notify-send -u critical "Recorder" "Recording did not start: nothing is being recorded."
    exit 1
fi
