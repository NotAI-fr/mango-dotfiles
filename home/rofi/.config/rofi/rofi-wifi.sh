#!/usr/bin/env bash
# Wi-Fi menu, in the same style as rofi-bluetooth.sh. It talks to
# NetworkManager through nmcli.
#
# The menu lists nearby networks (strongest first, 󰌾 = needs a password,
#  = connected), then the controls. Picking a network connects to it,
# asking for the password only the first time. Picking the connected one
# offers to disconnect or forget it.

divider="---------"
goback="Back"
rofi_command="rofi -dmenu -i -p"

wifi_on() {
    [[ $(nmcli -t -f WIFI radio) == enabled ]]
}

# Ask rofi for a choice: menu "Prompt" "line\nline..."
menu() {
    echo -e "$2" | $rofi_command "$1"
}

# A submenu for the network you are connected to.
connected_menu() {
    local ssid=$1
    chosen=$(menu "$ssid" "Disconnect\nForget\n$divider\n$goback\nExit")
    case "$chosen" in
        Disconnect) nmcli connection down id "$ssid" ;;
        Forget) nmcli connection delete id "$ssid" ;;
        "$goback") show_menu ;;
    esac
}

try_connect() {
    local ssid=$1 security=$2 password
    if nmcli -t -f NAME connection show | grep -qxF -- "$ssid"; then
        # Known network: NetworkManager already has its password.
        nmcli connection up id "$ssid" >/dev/null
    elif [[ -n $security && $security != "--" ]]; then
        password=$(rofi -dmenu -password -p "Password for $ssid" < /dev/null)
        [[ -n $password ]] || return 1
        nmcli device wifi connect "$ssid" password "$password" >/dev/null
    else
        nmcli device wifi connect "$ssid" >/dev/null
    fi
}

connect() {
    if try_connect "$1" "$2"; then
        notify-send "Wi-Fi" "Connected to $1"
    else
        notify-send "Wi-Fi" "Not connected to $1"
    fi
}

show_menu() {
    local lines=() ssids=() secs=() current="" seen=" "
    if wifi_on; then
        # One network per line: in-use(*), signal, security, name. nmcli writes
        # a ":" inside a name as "\:", which is put back after reading.
        while IFS=: read -r inuse signal security ssid; do
            ssid=${ssid//\\:/:}
            [[ -z $ssid || $seen == *" $ssid "* ]] && continue
            seen+="$ssid "
            local icon="󰤨"
            (( signal < 75 )) && icon="󰤥"
            (( signal < 50 )) && icon="󰤢"
            (( signal < 25 )) && icon="󰤟"
            local lock=""
            [[ -n $security && $security != "--" ]] && lock=" 󰌾"
            if [[ $inuse == "*" ]]; then
                current=$ssid
                lines+=("$icon  $ssid$lock  ")
            else
                lines+=("$icon  $ssid$lock")
            fi
            ssids+=("$ssid")
            secs+=("$security")
        done < <(nmcli -t -f IN-USE,SIGNAL,SECURITY,SSID device wifi list --rescan no | sort -t: -k2 -rn)
        power="Wi-Fi: on"
        options=$(printf '%s\n' "${lines[@]}")
        options+="\n$divider\nScan\n$power\nExit"
    else
        power="Wi-Fi: off"
        options="$power\nExit"
    fi

    chosen=$(menu "Wi-Fi" "$options")
    case "$chosen" in
        "" | "$divider" | Exit) ;;
        "$power")
            if wifi_on; then nmcli radio wifi off; else nmcli radio wifi on; sleep 3; fi
            show_menu
            ;;
        Scan)
            nmcli device wifi rescan 2>/dev/null
            sleep 3
            show_menu
            ;;
        *)
            local i
            for i in "${!lines[@]}"; do
                [[ ${lines[$i]} == "$chosen" ]] || continue
                if [[ ${ssids[$i]} == "$current" ]]; then
                    connected_menu "$current"
                else
                    connect "${ssids[$i]}" "${secs[$i]}"
                fi
            done
            ;;
    esac
}

show_menu
