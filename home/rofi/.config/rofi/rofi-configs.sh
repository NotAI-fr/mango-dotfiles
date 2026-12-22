#!/usr/bin/env bash
# Config file menu (Super+Comma). Every config file this repo puts in your
# home folder, grouped by kind (Desktop, Terminal, Music & video, ...) and
# then by app, with an icon for each. Type to search: an app ("kitty") or a
# whole section ("music"). Pick an app to see its files; an app with only one
# file opens straight away.
#   Enter      open the file in ox (inside kitty)
#   Alt+Enter  open it in Kate
#   Esc        back to the app list (or close the menu from there)
#
# The list is read from the repo each time, so new configs show up on their
# own (under "Other" until they get a line in the table below). It holds:
#   - Normal configs (home/<app>/...). These are the real files in the repo,
#     so a change is saved straight into the repo (run `dots save` to upload).
#   - "(colours)" files: the theme templates and palettes (themes/...). The
#     colour files in your home folder are rewritten by `theme` every time you
#     switch theme, so editing those would be lost; edit the template or the
#     palette instead, then run `theme` again to see it.
# The look (section bands, scrollbar, row count) is ~/.config/rofi/list.rasi.

# The repo is four folders above this file (home/rofi/.config/rofi/), even
# when it is run through the ~/.config/rofi link that stow makes.
here=$(dirname "$(readlink -f "$0")")
repo=$(cd "$here/../../../.." && pwd)

# Sections, in the order they are shown, with their icons (Nerd Font).
sections=(
    "Desktop|󰍹"
    "Terminal|󰞷"
    "Music & video|󰝚"
    "Apps|󰀻"
    "Colours|󰏘"
    "My commands|󰆍"
    "Other|󰒓"
)
# Which section each app goes in, and its icon. One line per app:
#   app | section | icon
# Your own commands (home/bin) go in "My commands" by themselves; an app
# missing here goes in "Other".
apps_table="
mango|Desktop|󰕮
waybar|Desktop|󰨇
swaync|Desktop|󰂚
swayosd|Desktop|󰕾
rofi|Desktop|󰍉
wlogout|Desktop|󰐥
hypr|Desktop|󰌾
gtk|Desktop|󰉼
qt6ct|Desktop|󰉼
kde|Desktop|󰉼
portal|Desktop|󱂬
xdg|Desktop|󰣆
keyring|Desktop|󰌆
kitty|Terminal|󰄛
fish|Terminal|󰈺
starship|Terminal|󰫢
fastfetch|Terminal|󰣇
btop|Terminal|󰓅
ox|Terminal|󰏫
lazygit|Terminal|󰊢
tealdeer|Terminal|󱓷
paru|Terminal|󰏖
rmpc|Music & video|󰎇
mpd|Music & video|󰆼
mpv|Music & video|󰐌
cava|Music & video|󰺢
ytm|Music & video|󰗃
discord-rpc|Music & video|󰙯
vesktop|Music & video|󰙯
luciole|Apps|󰉋
qimgv|Apps|󰋩
mangohud|Apps|󰊗
folder-sync|Apps|󰴋
obsidian|Apps|󰎞
palettes|Colours|󰢵
"

# Which program opens a file: ox in a terminal, or Kate.
open_in_ox() { setsid -f kitty -e ox "$1" >/dev/null 2>&1; }
open_in_kate() { setsid -f kate "$1" >/dev/null 2>&1; }

# Prints "<app>\t<label>\t<file in repo>" for every file.
list_files() {
    local file relative app
    # 1. Normal configs. home/<app>/<path> is linked to ~/<path>. Wallpapers,
    #    icons and other pictures are left out.
    while IFS= read -r -d '' file; do
        relative=${file#"$repo/home/"}
        app=${relative%%/*}
        [[ $app == wallpapers || $file == *.svg ]] && continue
        grep -Iq . "$file" 2>/dev/null || continue
        # Your own commands (home/bin) are listed under their own names.
        [[ $app == bin ]] && app="bin:$(basename "$file")"
        printf '%s\t~/%s\t%s\n' "$app" "${relative#*/}" "$file"
    done < <(find "$repo/home" -type f -print0)

    # 2. Theme colour templates, under their app. themes/templates/<path>
    #    becomes ~/<path>.
    while IFS= read -r -d '' file; do
        relative=${file#"$repo/themes/templates/"}
        case $relative in
            .config/kdeglobals | .local/share/*) app=kde ;;
            .config/gtk-*) app=gtk ;;
            .config/*) app=${relative#.config/}; app=${app%%/*} ;;
            *) app=other ;;
        esac
        printf '%s\t~/%s  (colours)\t%s\n' "$app" "$relative" "$file"
    done < <(find "$repo/themes/templates" -type f -print0)

    # 3. The fixed theme palettes (catppuccin, gruvbox, monochrome).
    for file in "$repo"/themes/palettes/*; do
        [[ -f $file ]] || continue
        printf 'palettes\t%s  (colours)\t%s\n' "$(basename "$file")" "$file"
    done
}

# Prints "section|icon" for an app.
app_info() {
    local name section icon
    if [[ $1 == bin:* ]]; then echo "My commands|󰆍"; return; fi
    while IFS='|' read -r name section icon; do
        [[ $name == "$1" ]] && { echo "$section|$icon"; return; }
    done <<<"$apps_table"
    echo "Other|󰈔"
}

files=$(list_files | sort -t $'\t' -k1,1 -k2,2)
[[ -n $files ]] || exit 1

# The app list: for each section a header row, then its apps.
#   row_text: what the row shows; row_opts: rofi's options for the row
#   (meta = extra words search also matches); row_apps: the app ("" for a
#   header). Headers are "active" rows (-a), drawn as bands by list.rasi,
#   and nonselectable, so the arrow keys skip them.
row_text=()
row_opts=()
row_apps=()
headers=()
for entry in "${sections[@]}"; do
    section=${entry%%|*}
    apps=()
    while IFS= read -r app; do
        [[ $(app_info "$app") == "$section|"* ]] && apps+=("$app")
    done < <(cut -f1 <<<"$files" | uniq)
    (( ${#apps[@]} )) || continue
    headers+=("${#row_text[@]}")
    row_text+=("${entry#*|}  ${section^^}")
    # The header's search words are the section and all its apps, so a
    # search that finds any app keeps that app's heading above it.
    row_opts+=($'nonselectable\x1ftrue\x1fmeta\x1f'"$section ${apps[*]#bin:}")
    row_apps+=("")
    for app in "${apps[@]}"; do
        info=$(app_info "$app")
        count=$(cut -f1 <<<"$files" | grep -cxF -- "$app")
        detail=""
        (( count > 1 )) && detail="$count files"
        row_text+=("$(printf '   %s  %-16s %s' "${info#*|}" "${app#bin:}" "$detail")")
        row_opts+=($'meta\x1f'"$section")
        row_apps+=("$app")
    done
done
active=$(IFS=,; echo "${headers[*]}")

# Shows a menu. Rows come in as "text<TAB>options" lines on stdin. Prints
# the picked row number; returns rofi's exit code (0 Enter, 10 Alt+Enter,
# 1 Esc).
pick() {
    local prompt=$1 mesg=$2 selected=$3 active_rows=$4
    local extra=()
    [[ -n $active_rows ]] && extra=(-a "$active_rows")
    local text opts
    while IFS=$'\t' read -r text opts; do
        if [[ -n $opts ]]; then printf '%s\0%s\n' "$text" "$opts"; else printf '%s\n' "$text"; fi
    done | rofi -dmenu -i -p "$prompt" -format i -theme "${XDG_CONFIG_HOME:-$HOME/.config}/rofi/list.rasi" \
            -mesg "$mesg" -selected-row "$selected" -kb-custom-1 "Alt+Return" "${extra[@]}"
}

# Opens a file: rofi status 10 (Alt+Enter) in Kate, otherwise in ox.
open_file() {
    if [[ $2 == 10 ]]; then open_in_kate "$1"; else open_in_ox "$1"; fi
}

selected=1
while true; do
    row=$(for i in "${!row_text[@]}"; do printf '%s\t%s\n' "${row_text[i]}" "${row_opts[i]}"; done \
        | pick "󰒓 Configs" "Enter: open   ·   Alt+Enter: open in Kate   ·   type to search" \
            "$selected" "$active")
    status=$?
    [[ $status == 0 || $status == 10 ]] || exit 0
    [[ $row =~ ^[0-9]+$ ]] || exit 0
    app=${row_apps[row]:-}
    [[ -n $app ]] || continue   # a section header: show the list again
    selected=$row
    # The app's files, colour files last.
    app_files=$(awk -F '\t' -v a="$app" '$1 == a && $2 !~ /\(colours\)$/' <<<"$files"
        awk -F '\t' -v a="$app" '$1 == a && $2 ~ /\(colours\)$/' <<<"$files")

    # One file: open it now.
    if [[ $(wc -l <<<"$app_files") == 1 ]]; then
        open_file "$(cut -f3 <<<"$app_files")" "$status"
        exit 0
    fi

    # Several files: list them under the app's name, with a way back.
    info=$(app_info "$app")
    row=$({
        echo "󰁍  back to all apps"
        while IFS=$'\t' read -r _ label _; do
            if [[ $label == *"(colours)" ]]; then echo "󰏘  $label"; else echo "󰈔  $label"; fi
        done <<<"$app_files"
    } | pick "${info#*|} ${app#bin:}" "Enter: open in ox   ·   Alt+Enter: open in Kate   ·   Esc: back" 1 "")
    status=$?
    [[ $status == 0 || $status == 10 ]] || continue   # Esc: back to the apps
    [[ $row =~ ^[0-9]+$ && $row -gt 0 ]] || continue  # "back"
    file=$(sed -n "${row}p" <<<"$app_files" | cut -f3)
    [[ -f $file ]] || exit 1
    open_file "$file" "$status"
    exit 0
done
