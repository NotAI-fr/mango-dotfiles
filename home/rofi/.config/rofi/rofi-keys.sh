#!/usr/bin/env bash
# Keybind cheat sheet (Super+K). Reads Mango's keybinds file every time it
# opens, so it always shows the keys as they are right now: add or change a
# bind in keybinds.conf and it shows up here, no second list to keep in step.
# Type to search ("screen", "Shift", "music"); Enter or Esc closes it.
#
# Each bind gets a plain-English name from the list in describe() below. A
# bind that list doesn't know yet still shows, with its command instead of a
# name; add a line to describe() to give it a nicer one.

binds=${KEYBINDS_FILE:-$HOME/.config/mango/config.d/keybinds.conf}
[[ -r $binds ]] || { notify-send "Keybinds" "Can't read $binds"; exit 1; }

# "SUPER+SHIFT" + "s"  ->  "Super + Shift + S"
pretty_key() {
    local mods=$1 key=$2 out="" m
    IFS=+ read -ra parts <<<"$mods"
    for m in "${parts[@]}"; do
        case ${m^^} in
            NONE | "") ;;
            SUPER) out+="Super + " ;;
            SHIFT) out+="Shift + " ;;
            ALT) out+="Alt + " ;;
            CTRL) out+="Ctrl + " ;;
            *) out+="${m,,} + " ;;
        esac
    done
    case $key in
        space) key=Space ;;
        minus) key=- ;;
        comma) key=, ;;
        btn_left) key="left mouse drag" ;;
        btn_right) key="right mouse drag" ;;
        XF86AudioRaiseVolume) key="Volume up key" ;;
        XF86AudioLowerVolume) key="Volume down key" ;;
        XF86AudioMute) key="Mute key" ;;
        XF86AudioMicMute) key="Mic mute key" ;;
        XF86MonBrightnessUp) key="Brightness up key" ;;
        XF86MonBrightnessDown) key="Brightness down key" ;;
        XF86AudioPlay) key="Play key" ;;
        XF86AudioNext) key="Next track key" ;;
        XF86AudioPrev) key="Previous track key" ;;
        ?) key=${key^^} ;;
    esac
    printf '%s' "$out$key"
}

# What a bind does, from its action ("killclient", "spawn,kitty", ...).
describe() {
    case $1 in
        view,*) echo "Go to workspace ${1#view,}" ;;
        tag,*) echo "Send window to workspace ${1#tag,}" ;;
        toggleworkspaceoverview*) echo "Workspace overview" ;;
        killclient*) echo "Close window" ;;
        togglefullscreen*) echo "Fullscreen" ;;
        togglefloating*) echo "Float window" ;;
        focusdir,*) echo "Focus window ${1#focusdir,}" ;;
        move_client,*) echo "Move window ${1#move_client,}" ;;
        moveresize,curmove) echo "Move window" ;;
        moveresize,curresize) echo "Resize window" ;;
        *"/cli/reload") echo "Reload Mango, Waybar and SwayNC" ;;
        "spawn,rofi -show drun") echo "App launcher" ;;
        "spawn,rofi -show calc"*) echo "Calculator" ;;
        spawn,kitty) echo "Terminal (kitty)" ;;
        spawn,luciole) echo "Files (Luciole)" ;;
        spawn,helium-browser) echo "Browser (Helium)" ;;
        "spawn,swaync-client --toggle-panel") echo "Quick settings and notifications" ;;
        */lock.sh) echo "Lock screen" ;;
        spawn,wlogout) echo "Power menu" ;;
        *"/cli/screenshot save") echo "Screenshot an area (copy and save)" ;;
        */cli/screenshot) echo "Screenshot an area (copy)" ;;
        */rofi-keys.sh) echo "This cheat sheet" ;;
        */rofi-configs.sh) echo "Config file menu (Enter: ox, Alt+Enter: Kate)" ;;
        */rofi-theme.sh) echo "Theme menu" ;;
        */rofi-wallpaper.sh) echo "Wallpaper picker" ;;
        */rofi-clipboard.sh) echo "Clipboard history" ;;
        */rofi-bluetooth.sh) echo "Bluetooth menu" ;;
        */rofi-bar-layout.sh) echo "Bar layout menu" ;;
        */rofi-record.sh) echo "Start / stop recording the screen" ;;
        */rofi-wifi.sh) echo "Wi-Fi menu" ;;
        *"/night-light toggle") echo "Night light on / off" ;;
        *"/caffeine toggle") echo "Caffeine on / off (no auto-lock)" ;;
        */cli/scratchpad) echo "Hide / bring back the window" ;;
        "spawn,playerctl previous") echo "Music: previous track" ;;
        "spawn,playerctl next") echo "Music: next track" ;;
        "spawn,playerctl play-pause") echo "Music: play / pause" ;;
        *"osd volume up" | *"set-volume"*"%+") echo "Volume up" ;;
        *"osd volume down") echo "Volume down" ;;
        *"osd volume mute") echo "Mute / unmute" ;;
        *"osd mic") echo "Microphone mute / unmute" ;;
        *"osd brightness up") echo "Brightness up" ;;
        *"osd brightness down") echo "Brightness down" ;;
        *"set-volume"*"%-") echo "Volume down" ;;
        *"set-mute"*) echo "Mute / unmute" ;;
        spawn,* | spawn_shell,*) echo "Run: ${1#*,}" ;;
        *) echo "${1//,/ }" ;;
    esac
}

# Turn every bind line into "key<TAB>description". Runs of workspace binds
# (Super+1 ... Super+5) are folded into one line ("Super + 1-5").
rows() {
    local line mods key action group="" first="" last="" gkey="" gdesc=""
    flush() {
        [[ -n $group ]] || return 0
        if [[ $first == "$last" ]]; then
            printf '%s\t%s\n' "$gkey$first" "$gdesc $first"
        else
            printf '%s\t%s\n' "$gkey$first-$last" "$gdesc $first-$last"
        fi
        group=""
    }
    while IFS= read -r line; do
        line=${line%%#*}
        [[ $line =~ ^[[:space:]]*(bind[a-z]*|mousebind)[[:space:]]*=[[:space:]]*([^,]*),([^,]*),(.*)$ ]] || continue
        mods=${BASH_REMATCH[2]} key=${BASH_REMATCH[3]} action=${BASH_REMATCH[4]}
        # Trim spaces around the parts.
        mods=${mods//[[:space:]]/} key=${key//[[:space:]]/}
        action=${action%"${action##*[![:space:]]}"}
        if [[ $key =~ ^[0-9]$ && $action =~ ^(view|tag),$key(,|$) ]]; then
            local this="$mods|${BASH_REMATCH[1]}"
            if [[ $this == "$group" && $key -eq $((last + 1)) ]]; then
                last=$key
                continue
            fi
            flush
            group=$this first=$key last=$key
            gkey=$(pretty_key "$mods" "")
            gdesc=$(describe "${BASH_REMATCH[1]},X")
            gdesc=${gdesc% X}
            continue
        fi
        flush
        printf '%s\t%s\n' "$(pretty_key "$mods" "$key")" "$(describe "$action")"
    done <"$binds"
    flush
}

# Line the two columns up (rofi uses the monospace FiraMono, so spaces align).
list=$(rows | awk -F '\t' '{ k[NR] = $1; d[NR] = $2; if (length($1) > w) w = length($1) }
    END { for (i = 1; i <= NR; i++) printf "%-" w + 3 "s%s\n", k[i], d[i] }')

[[ ${1:-} == --list ]] && { printf '%s\n' "$list"; exit 0; }

rofi -dmenu -i -no-custom -p "Keys" -theme-str 'window { width: 800px; } listview { lines: 14; }' \
    <<<"$list" >/dev/null
exit 0
