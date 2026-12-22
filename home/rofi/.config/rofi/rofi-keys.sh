#!/usr/bin/env bash
# Keybind cheat sheet (Super+K). Reads Mango's keybinds file every time it
# opens, so it always shows the keys as they are right now: add or change a
# bind in keybinds.conf and it shows up here, no second list to keep in step.
#
# The keys are sorted into sections (Apps, Menus, Windows, ...), each under a
# tinted header bar that the arrow keys skip. Type to search: a section's name
# finds all its keys ("music", "windows"), so does a key ("shift").
# Enter or Esc closes it.
#
# Each bind gets a plain-English name and a section from describe() below. A
# bind that list doesn't know yet still shows, under "Other", with its
# command instead of a name; add a line to describe() to place it.

binds=${KEYBINDS_FILE:-$HOME/.config/mango/config.d/keybinds.conf}
[[ -r $binds ]] || { notify-send "Keybinds" "Can't read $binds"; exit 1; }

# Section order and header icons (FiraMono Nerd Font glyphs).
sections=(Apps Menus Windows Workspaces "Screenshots and recording" "Music and sound" System Other)
declare -A icon=([Apps]=󰀻 [Menus]=󰍜 [Windows]=󰖯 [Workspaces]=󰕰
    ["Screenshots and recording"]=󰄀 ["Music and sound"]=󰝚 [System]=󰒓 [Other]=󰘳)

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

# What a bind does, from its action ("killclient", "spawn,kitty", ...), as
# "Section|Name".
describe() {
    case $1 in
        view,*) echo "Workspaces|Go to workspace ${1#view,}" ;;
        tag,*) echo "Workspaces|Send window to workspace ${1#tag,}" ;;
        toggleworkspaceoverview*) echo "Workspaces|Workspace overview" ;;
        killclient*) echo "Windows|Close window" ;;
        togglefullscreen*) echo "Windows|Fullscreen" ;;
        togglefloating*) echo "Windows|Float window" ;;
        focusdir,*) echo "Windows|Focus the window ${1#focusdir,}" ;;
        move_client,*) echo "Windows|Move the window ${1#move_client,}" ;;
        moveresize,curmove) echo "Windows|Drag a window" ;;
        moveresize,curresize) echo "Windows|Resize a window" ;;
        */cli/scratchpad) echo "Windows|Hide / bring back the window" ;;
        "spawn,rofi -show drun") echo "Apps|App launcher" ;;
        "spawn,rofi -show calc"*) echo "Apps|Calculator" ;;
        spawn,kitty) echo "Apps|Terminal (kitty)" ;;
        spawn,luciole) echo "Apps|Files (Luciole)" ;;
        spawn,helium-browser) echo "Apps|Browser (Helium)" ;;
        "spawn,swaync-client --toggle-panel") echo "Menus|Quick settings and notifications" ;;
        */rofi-keys.sh) echo "Menus|This cheat sheet" ;;
        */rofi-configs.sh) echo "Menus|Config files (Enter: ox, Alt+Enter: Kate)" ;;
        */rofi-theme.sh) echo "Menus|Theme" ;;
        */rofi-wallpaper.sh) echo "Menus|Wallpaper" ;;
        */rofi-bar-layout.sh) echo "Menus|Bar layout" ;;
        */rofi-clipboard.sh) echo "Menus|Clipboard history" ;;
        *"/connect-panel wifi") echo "Menus|Wi-Fi panel" ;;
        *"/connect-panel bluetooth") echo "Menus|Bluetooth and earbuds panel" ;;
        */rofi-bluetooth.sh) echo "Menus|Bluetooth" ;;
        */rofi-wifi.sh) echo "Menus|Wi-Fi" ;;
        *"/cli/screenshot save") echo "Screenshots and recording|Screenshot an area or window (copy and save)" ;;
        */cli/screenshot) echo "Screenshots and recording|Screenshot an area or window (copy)" ;;
        */rofi-record.sh) echo "Screenshots and recording|Start / stop recording the screen" ;;
        "spawn,playerctl previous") echo "Music and sound|Previous track" ;;
        "spawn,playerctl next") echo "Music and sound|Next track" ;;
        "spawn,playerctl play-pause") echo "Music and sound|Play / pause" ;;
        *"osd volume up" | *"set-volume"*"%+") echo "Music and sound|Volume up" ;;
        *"osd volume down" | *"set-volume"*"%-") echo "Music and sound|Volume down" ;;
        *"osd volume mute" | *"set-mute"*) echo "Music and sound|Mute / unmute" ;;
        *"osd mic") echo "Music and sound|Microphone mute / unmute" ;;
        */lock.sh) echo "System|Lock screen" ;;
        spawn,wlogout) echo "System|Power menu (log out, restart, shut down)" ;;
        *"/cli/reload") echo "System|Reload Mango, Waybar and SwayNC" ;;
        *"/night-light toggle") echo "System|Night light on / off" ;;
        *"/caffeine toggle") echo "System|Caffeine on / off (no auto-lock)" ;;
        *"osd brightness up") echo "System|Brightness up" ;;
        *"osd brightness down") echo "System|Brightness down" ;;
        spawn,* | spawn_shell,*) echo "Other|Run: ${1#*,}" ;;
        *) echo "Other|${1//,/ }" ;;
    esac
}

# Turn every bind line into "key<TAB>Section|Name". Runs of binds that only
# differ by number or arrow are folded into one line: Super+1 ... Super+5 is
# "Super + 1-5", Super+Left/Down/Up/Right is "Super + arrow keys".
rows() {
    local line mods key action kind this group="" first="" last="" gmods="" gact="" gkey=""
    flush() {
        [[ -n $group ]] || return 0
        local d
        if [[ $first == arrow && $last != arrow ]]; then
            d=$(describe "$gact,X")
            printf '%s\t%s\n' "$(pretty_key "$gmods" "arrow keys")" "${d% X} in that direction"
        elif [[ $first == arrow ]]; then
            printf '%s\t%s\n' "$(pretty_key "$gmods" "$gkey")" "$(describe "$gact,${gkey,,}")"
        elif [[ $first == "$last" ]]; then
            printf '%s\t%s\n' "$(pretty_key "$gmods" "$first")" "$(describe "$gact,$first")"
        else
            d=$(describe "$gact,X")
            printf '%s\t%s\n' "$(pretty_key "$gmods" "$first-$last")" "${d% X} $first-$last"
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
        kind=""
        if [[ $key =~ ^[0-9]$ && $action =~ ^(view|tag),$key(,|$) ]]; then
            kind=${BASH_REMATCH[1]}
        elif [[ $key =~ ^(Left|Right|Up|Down)$ && $action =~ ^(focusdir|move_client),${key,,}$ ]]; then
            kind=${BASH_REMATCH[1]}
        fi
        if [[ -n $kind ]]; then
            this="$mods|$kind"
            if [[ $this == "$group" ]]; then
                if [[ $first == arrow ]]; then last=$key; continue; fi
                if [[ $key -eq $((last + 1)) ]]; then last=$key; continue; fi
            fi
            flush
            group=$this gmods=$mods gact=$kind gkey=$key first=$key last=$key
            # An arrow run starts as "arrow"; a second arrow sets last to it.
            [[ $key =~ ^[0-9]$ ]] || first=arrow last=arrow
            continue
        fi
        flush
        printf '%s\t%s\n' "$(pretty_key "$mods" "$key")" "$(describe "$action")"
    done <"$binds"
    flush
}

# Build the list: a header row per section, then its keys with the two
# columns lined up (rofi uses the monospace FiraMono, so spaces align).
# Rofi row options ride after a NUL: "meta" is extra searchable text (the
# section name), "nonselectable" makes the arrow keys skip the header.
# Bash strings can't hold a NUL, so \x01 stands in until the list is sent.
all=$(rows)
width=$(cut -f1 <<<"$all" | awk '{ if (length($0) > w) w = length($0) } END { print w + 3 }')
list="" headers="" n=0
for sec in "${sections[@]}"; do
    keys=$(awk -F '\t' -v s="$sec" '{ split($2, p, "|"); if (p[1] == s) printf "%-" W "s%s\n", $1, substr($2, length(s) + 2) }' W="$width" <<<"$all")
    [[ -n $keys ]] || continue
    # The header's search text also holds its rows' text, so a search that
    # finds any key in a section keeps that section's header above it.
    list+="${icon[$sec]}  ${sec^^}"$'\x01'"nonselectable"$'\x1f'"true"$'\x1f'"meta"$'\x1f'"$sec ${keys//$'\n'/ }"$'\n'
    headers+="${headers:+,}$n"
    n=$((n + 1))
    while IFS= read -r row; do
        list+="  $row"$'\x01'"meta"$'\x1f'"$sec"$'\n'
        n=$((n + 1))
    done <<<"$keys"
done

# --list: the same rows as plain text (for the tests and a terminal).
[[ ${1:-} == --list ]] && { printf '%s' "$list" | cut -d $'\x01' -f1; exit 0; }

# list.rasi (shared with the config menu) draws the header rows (marked
# "active") as accent headings, and adds a scrollbar and a "shown / all"
# count. Only the width is set here: key and description side by side need a
# little more room than the config menu.
printf '%s' "$list" | tr '\001' '\000' | rofi -dmenu -i -no-custom -p "Keys" -a "$headers" \
    -theme "${XDG_CONFIG_HOME:-$HOME/.config}/rofi/list.rasi" -theme-str 'window { width: 820px; }' \
    -mesg "Search a key, a word or a section (music)  ·  Esc closes" >/dev/null
exit 0
