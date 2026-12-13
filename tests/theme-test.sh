#!/usr/bin/env bash
# Checks the `theme` script without touching your real home folder or apps.
# Run from anywhere:  bash tests/theme-test.sh
#
# It runs `theme` with HOME pointing at a throwaway folder and with fake
# pgrep, pkill, mmsg, swaync-client, gsettings and dbus-send, so no real app
# gets a signal and your real GTK settings could never be touched. Material
# You is tried with a fake matugen, and with the real one if it is installed.
# Passing here does NOT prove the desktop looks right or reloads live.

set -uo pipefail

# Never reach the real desktop: with no Wayland display, `wallpaper` starts no
# swaybg. (Before this, every run left swaybg processes drawing test
# wallpapers, gruvbox ones included, over the real one.)
unset WAYLAND_DISPLAY DISPLAY

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
theme="$repo/home/bin/.local/bin/theme"
templates="$repo/themes/templates"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

passes=0
failures=0
# check "what went wrong" command...   runs the command; counts a failure if it fails.
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }
same() { [[ $1 == "$2" ]]; }

# Fake commands. FAKE_RUNNING lists the apps pgrep should say are running;
# every call is written to FAKE_LOG.
mkdir -p "$work/fakebin"
for cmd in pgrep pkill mmsg swaync-client gsettings dbus-send; do
    cat >"$work/fakebin/$cmd" <<'EOF'
#!/usr/bin/env bash
echo "$(basename "$0") $*" >>"$FAKE_LOG"
if [[ $(basename "$0") == pgrep ]]; then
    [[ " ${FAKE_RUNNING:-} " == *" ${*: -1} "* ]]
fi
EOF
    chmod +x "$work/fakebin/$cmd"
done

# run_theme <script> <home> <running apps> <args...>
run_theme() {
    local script=$1 home=$2 apps=$3
    shift 3
    HOME="$home" PATH="$work/fakebin:${TEST_PATH:-$PATH}" FAKE_LOG="$home/calls.log" FAKE_RUNNING="$apps" \
        PAPIRUS_DIR="${PAPIRUS_DIR:-$work/no-papirus}" WAYLAND_DISPLAY="" "$script" "$@"
}

templates_list() { (cd "$templates" && find . -type f | sed 's|^\./||' | sort); }

# 1. shellcheck, when it is installed.
if command -v shellcheck >/dev/null; then
    check "shellcheck found problems" shellcheck "$theme" "$repo/home/bin/.local/bin/wallpaper" "$repo/tests/theme-test.sh"
else
    echo "skip: shellcheck not installed"
fi

# 2. Every palette has the same colour names as monochrome.
names() { grep -oE '^[a-z_]+' "$1" | sort; }
for palette in "$repo"/themes/palettes/*.colors; do
    check "$(basename "$palette") does not have the same colour names as monochrome.colors" \
        same "$(names "$palette")" "$(names "$repo/themes/palettes/monochrome.colors")"
done

# A PATH without the real matugen (if it is installed), so each test below
# decides which matugen it gets: none, a fake, or the real one. A folder that
# holds matugen (on Arch that is /usr/bin, where bash lives too) is swapped for
# a copy made of links to everything in it except matugen.
no_matugen_path=$(tr ":" "\n" <<<"$PATH" | while IFS= read -r d; do
    if [[ -x $d/matugen ]]; then
        copy="$work/no-matugen$(echo "$d" | tr / _)"
        mkdir -p "$copy"
        for f in "$d"/*; do [[ ${f##*/} == matugen ]] || ln -sf "$f" "$copy/"; done
        echo "$copy"
    else
        echo "$d"
    fi
done | paste -sd:)
real_matugen=$(command -v matugen || true)
TEST_PATH=$no_matugen_path

# 3. Every theme fills every template completely.
for palette in "$repo"/themes/palettes/*.colors; do
    name=$(basename "$palette" .colors)
    home="$work/home-$name"
    mkdir -p "$home"
    check "theme $name exited with an error" run_theme "$theme" "$home" "" "$name" >/dev/null
    while IFS= read -r rel; do
        check "$name: $rel was not written" test -f "$home/$rel"
        check "$name: $rel still has a placeholder" not grep -q '{{' "$home/$rel"
        check "$name: $rel.tmp was left behind" not test -e "$home/$rel.tmp"
    done < <(templates_list)
    check "$name: current-theme not recorded" same "$(cat "$home/.config/current-theme")" "$name"
    check "$name: tried to reload apps that were not running" not grep -qv "^pgrep " "$home/calls.log"
done

# 4. A value really lands: monochrome's accent is #FFFFFF.
home="$work/home-monochrome"
check "mango focus colour is wrong" grep -qx 'focus_color=0xFFFFFFff' "$home/.config/mango/config.d/colors.conf"
check "waybar primary is wrong" grep -qx '@define-color primary #FFFFFF;' "$home/.config/waybar/colors.css"
check "hyprlock accent is wrong" grep -qxF "\$accent = rgb(FFFFFF)" "$home/.config/hypr/colors.conf"
# Light glass (2026-12-06): rofi's panel and search field are a little
# see-through. Vesktop stays solid (glass there showed no change for David and
# made it slower to load).
check "rofi panel is not 94% glass" grep -qE '^ *background: +#1C1C1CF0;' "$home/.config/rofi/colors.rasi"
check "rofi search field is not 96% glass" grep -qE '^ *background-alt: +#2E2E2EF5;' "$home/.config/rofi/colors.rasi"
check "vesktop base layer is not solid" grep -qE -- '--background-base-lower: #[0-9A-F]{6};' "$home/.config/vesktop/themes/mango.theme.css"
check "vesktop GIF hover tint not cleared" grep -q '#gif-picker-tab-panel \[class^="result_"\]::after,' "$home/.config/vesktop/themes/mango.theme.css"
check "luciole is not light glass (0.95)" grep -qx 'background_opacity = 0.95' "$repo/home/luciole/.config/luciole/config.toml"
check "qt6ct line does not have 21 colours" same "$(grep '^active_colors=' "$home/.config/qt6ct/colors/theme.conf" | tr ',' '\n' | grep -c '#ff[0-9A-F]\{6\}')" 21

# 4a. Obsidian: the snippet goes into every vault in Obsidian's list (and the
#     Flatpak's), written in place, and a vault that no longer exists is skipped.
home="$work/home-obsidian"
mkdir -p "$home/.config/obsidian" "$home/Notes" "$home/School vault" \
    "$home/.var/app/md.obsidian.Obsidian/config/obsidian" "$home/FlatNotes"
printf '{"vaults":{"a1":{"path":"%s","ts":1,"open":true},"b2":{"path":"%s","ts":2},"c3":{"path":"%s","ts":3}}}' \
    "$home/Notes" "$home/School vault" "$home/Gone" >"$home/.config/obsidian/obsidian.json"
printf '{\n  "vaults": {\n    "d4": {\n      "path": "%s"\n    }\n  }\n}\n' "$home/FlatNotes" \
    >"$home/.var/app/md.obsidian.Obsidian/config/obsidian/obsidian.json"
check "theme failed with Obsidian vaults" run_theme "$theme" "$home" "" monochrome >/dev/null
for vault in Notes "School vault" FlatNotes; do
    check "obsidian snippet missing in $vault" cmp -s "$home/.config/obsidian/mango.css" "$home/$vault/.obsidian/snippets/mango.css"
done
check "obsidian: a missing vault was created" not test -e "$home/Gone"
check "obsidian text colour is not the palette's" grep -qx '  --text-normal: #D4D4D4;' "$home/Notes/.obsidian/snippets/mango.css"
inode=$(stat -c %i "$home/Notes/.obsidian/snippets/mango.css")
check "theme failed the second time" run_theme "$theme" "$home" "" gruvbox >/dev/null
check "obsidian snippet not rewritten in place (Obsidian would miss it)" same "$(stat -c %i "$home/Notes/.obsidian/snippets/mango.css")" "$inode"
check "obsidian snippet did not follow the theme change" grep -qx '  --text-normal: #EBDBB2;' "$home/Notes/.obsidian/snippets/mango.css"

# 4b. qimgv (image viewer) takes the Qt colours qt6ct gets from the theme,
# and pictures open in it. Whether it looks right is only visible live.
check "qimgv does not use the system (qt6ct) colours" \
    grep -qx 'useSystemColorScheme=true' "$repo/home/qimgv/.config/qimgv/qimgv.conf"
check "pictures do not open in qimgv" awk '/^image\// && !/=qimgv\.desktop;?$/ {bad = 1} END {exit bad}' "$repo/home/xdg/.config/mimeapps.list"
check "png is not set to qimgv" grep -qx 'image/png=qimgv.desktop' "$repo/home/xdg/.config/mimeapps.list"

# 5. GTK 3 and GTK 4 templates stay identical.
check "the two gtk.css templates differ" cmp -s "$templates/.config/gtk-3.0/gtk.css" "$templates/.config/gtk-4.0/gtk.css"

# 6. Running apps are told to reload, and GTK, Qt and Kate are left alone
#    (David restarts those himself; nothing should flash on screen).
home="$work/home-running"
mkdir -p "$home/.config/qt6ct"
touch -d '2020-01-01' "$home/.config/qt6ct/qt6ct.conf"
run_theme "$theme" "$home" "mango waybar swaync kitty btop" monochrome >/dev/null
for expected in "mmsg dispatch reload_config" "pkill -USR2 -x waybar" "swaync-client --reload-css" "pkill -USR1 -x kitty" "pkill -USR2 -x btop"; do
    check "did not run: $expected" grep -qxF "$expected" "$home/calls.log"
done
check "touched GTK or KDE settings" not grep -qE '^(gsettings|dbus-send) ' "$home/calls.log"
check "touched qt6ct.conf" test "$home/.config/qt6ct/qt6ct.conf" -ot "$home/.config/current-theme"

# 7. An unknown theme fails and writes nothing.
home="$work/home-unknown"
mkdir -p "$home"
check "unknown theme did not fail" not run_theme "$theme" "$home" "" nosuchtheme 2>/dev/null
check "unknown theme still wrote files" not test -e "$home/.config"

# 8. No argument lists the themes and marks the active one.
check "listing does not mark the active theme" \
    grep -qx "monochrome (active)" <(run_theme "$theme" "$work/home-monochrome" "")

# 9. A palette missing a colour is refused and leaves the old file alone.
fake_repo="$work/fake-repo"
mkdir -p "$fake_repo/bin/.local/bin"
cp -r "$repo/themes" "$fake_repo/"
cp "$theme" "$fake_repo/bin/.local/bin/theme"
grep -v '^primary =' "$repo/themes/palettes/monochrome.colors" >"$fake_repo/themes/palettes/broken.colors"
home="$work/home-broken"
mkdir -p "$home/.config/kitty"
echo "old" >"$home/.config/kitty/colors.conf"
check "a palette missing 'primary' was accepted" \
    not run_theme "$fake_repo/bin/.local/bin/theme" "$home" "" broken 2>/dev/null
check "a broken palette overwrote an existing file" same "$(cat "$home/.config/kitty/colors.conf")" old
check "a broken palette was recorded as active" not test -e "$home/.config/current-theme"
check "a broken palette still wrote other files" not test -e "$home/.config/waybar/colors.css"

# 10. No stow package ships a file the theme script writes (stow would clash).
while IFS= read -r rel; do
    for pkg in "$repo"/home/*/; do
        check "$(basename "$pkg")/$rel is in a stow package but is written by theme" not test -e "$pkg$rel"
    done
done < <(templates_list)

# 11. Through stow, the way it will really be installed: ~/.local/bin/theme is
#     a link into the repo, and the script still finds its templates.
if command -v stow >/dev/null; then
    home="$work/home-stow"
    mkdir -p "$home"
    check "stow could not link the bin package" stow -d "$repo/home" -t "$home" --no-folding bin
    check "theme via the stow link failed" run_theme "$home/.local/bin/theme" "$home" "" monochrome >/dev/null
    check "theme via the stow link wrote nothing" test -f "$home/.config/kitty/colors.conf"
else
    echo "skip: stow not installed"
fi

# 12. Material You is listed only when Matugen is installed.
#     The fake matugen behaves like the real one: it reads the [templates.*]
#     entries from --config and fills each with a fixed set of colours
#     (gruvbox's, in lower case like Matugen prints them). It logs its options.
mkdir -p "$work/fakematugen"
cat >"$work/fakematugen/matugen" <<'FAKE'
#!/usr/bin/env bash
echo "matugen $*" >>"$FAKE_LOG"
[[ -n ${FAKE_MATUGEN_FAIL:-} ]] && exit 1
# --dry-run -j hex (the Gruvbox accent pick): print the main colour as JSON,
# laid out over lines like the real one.
if [[ " $* " == *" --dry-run "* ]]; then
    printf '{\n  "colors": {\n    "primary": {\n      "dark": {\n        "color": "#%s"\n      }\n    }\n  }\n}\n' "${FAKE_MAIN:-fabd2f}"
    exit 0
fi
while [[ $# -gt 0 ]]; do [[ $1 == --config ]] && config=$2; shift; done
cp "$config" "$FAKE_LOG.toml"
rules=()
while read -r key _ hex; do
    rules+=(-e "s/{{colors\.$key\.default\.hex}}/${hex,,}/g" -e "s/{{colors\.$key\.default\.hex_stripped}}/${hex:1}/g")
done < <(grep -E '^[a-z_]+ = #' "$FAKE_PALETTE")
paste -d' ' <(sed -n "s/^input_path = '\(.*\)'$/\1/p" "$config") <(sed -n "s/^output_path = '\(.*\)'$/\1/p" "$config") |
    while read -r in out; do mkdir -p "$(dirname "$out")"; sed "${rules[@]}" "$in" >"$out"; done
FAKE
chmod +x "$work/fakematugen/matugen"
export FAKE_PALETTE="$repo/themes/palettes/gruvbox.colors"

home="$work/home-listing"
mkdir -p "$home"
check "material-you listed without matugen" not grep -qx material-you <(run_theme "$theme" "$home" "" --list)
check "material-you not listed with matugen" grep -qx material-you <(TEST_PATH="$work/fakematugen:$no_matugen_path" run_theme "$theme" "$home" "" --list)
check "material-you accepted without matugen" not run_theme "$theme" "$home" "" material-you 2>/dev/null
check "theme --current wrong" same "$(run_theme "$theme" "$work/home-monochrome" "" --current)" monochrome

# 13. Material You with the fake matugen: every template filled, from the
#     wallpaper, dark, without the interactive colour question.
#     make_walls: a made-up wallpaper folder, two pictures per theme. a.jpg
#     is a link, like the pictures stow puts in ~/Pictures/Wallpapers.
make_walls() {
    local t
    touch "$work/picture.jpg"
    for t in monochrome gruvbox material-you; do
        mkdir -p "$1/Pictures/Wallpapers/$t"
        touch "$1/Pictures/Wallpapers/$t/b.png"
        ln -s "$work/picture.jpg" "$1/Pictures/Wallpapers/$t/a.jpg"
    done
}
export TEST_PATH="$work/fakematugen:$no_matugen_path"
home="$work/home-my"
make_walls "$home"
walls="$home/Pictures/Wallpapers"
run_theme "$theme" "$home" "" monochrome >/dev/null
check "material-you failed with the fake matugen" run_theme "$theme" "$home" "mango waybar" material-you >/dev/null
check "material-you not recorded" same "$(cat "$home/.config/current-theme")" material-you
check "material-you did not move the wallpaper to its folder" same "$(cat "$home/.config/current-wallpaper")" "$walls/material-you/a.jpg"
check "matugen not run on the wallpaper" grep -qF "matugen image $walls/material-you/a.jpg --config " "$home/calls.log"
check "matugen not run dark, quiet, without the colour question" \
    grep -qE -- "--mode dark --source-color-index 0 --quiet$" "$home/calls.log"
check "matugen config lacks the custom colours" grep -qxF '[config.custom_colors]' "$home/calls.log.toml"
check "matugen config does not list every template once" \
    same "$(grep -c '^\[templates\.' "$home/calls.log.toml")" "$(templates_list | wc -l)"
check "matugen was told to write straight into the home folder" not grep -q "^output_path = '$home" "$home/calls.log.toml"
while IFS= read -r rel; do
    check "material-you: $rel was not written" test -f "$home/$rel"
    check "material-you: $rel still has a placeholder" not grep -q '{{' "$home/$rel"
done < <(templates_list)
check "material-you colours did not land" grep -qx '@define-color primary #fabd2f;' "$home/.config/waybar/colors.css"
check "material-you did not reload waybar" grep -qxF "pkill -USR2 -x waybar" "$home/calls.log"

# 13b. Gruvbox takes its accent family from the wallpaper's main colour
#      (themes/palettes/gruvbox.accents); other fixed themes don't ask.
home="$work/home-accent"
make_walls "$home"
FAKE_MAIN=82d3e0 run_theme "$theme" "$home" "" gruvbox >/dev/null
check "gruvbox: a teal wallpaper did not give the blue family" \
    grep -qx '@define-color primary #83A598;' "$home/.config/waybar/colors.css"
check "gruvbox: the blue family's second colour missing" \
    grep -qx '@define-color secondary #8EC07C;' "$home/.config/waybar/colors.css"
check "gruvbox: matugen not asked for the wallpaper's main colour" \
    grep -qF "matugen image $home/Pictures/Wallpapers/gruvbox/a.jpg --dry-run" "$home/calls.log"
FAKE_MAIN=ff5544 run_theme "$theme" "$home" "" gruvbox >/dev/null
check "gruvbox: a red wallpaper did not give orange (red is the error colour)" \
    grep -qx '@define-color primary #FE8019;' "$home/.config/waybar/colors.css"
FAKE_MAIN=808080 run_theme "$theme" "$home" "" gruvbox >/dev/null
check "gruvbox: a grey main colour did not keep the palette's yellow" \
    grep -qx '@define-color primary #FABD2F;' "$home/.config/waybar/colors.css"
TEST_PATH=$no_matugen_path run_theme "$theme" "$home" "" gruvbox >/dev/null
check "gruvbox without matugen did not keep the palette's yellow" \
    grep -qx '@define-color primary #FABD2F;' "$home/.config/waybar/colors.css"
: >"$home/calls.log"
run_theme "$theme" "$home" "" catppuccin >/dev/null
check "catppuccin (no accents file) asked matugen" not grep -q '^matugen' "$home/calls.log"
while read -r accent primary secondary tertiary container on_container _; do
    [[ $accent =~ ^[a-z]+$ ]] || continue
    for c in "$primary" "$secondary" "$tertiary" "$container" "$on_container"; do
        check "gruvbox.accents: $accent has a bad colour '$c'" grep -qE '^#[0-9A-F]{6}$' <<<"$c"
    done
done <"$repo/themes/palettes/gruvbox.accents"

# 14. Every placeholder the templates use is a name Matugen makes: one of its
#     standard colour names, or a custom colour from themes/matugen/config.toml.
custom=$(sed -n 's/^\([a-z_]*\) = "#.*/\1/p' "$repo/themes/matugen/config.toml" | tr '\n' ' ')
matugen_names=" primary on_primary primary_container on_primary_container secondary on_secondary
 tertiary on_tertiary error on_error surface surface_container_lowest surface_container_low
 surface_container surface_container_high surface_container_highest on_surface on_surface_variant
 outline outline_variant shadow $custom "
matugen_names=${matugen_names//$'\n'/ }
check "config.toml lost its three custom colours" same "$custom" "red green yellow "
# theme swaps blue, magenta and cyan for primary, secondary and tertiary.
matugen_names+=" blue magenta cyan "
while IFS= read -r key; do
    check "templates use $key, which Matugen does not make" eval "[[ '$matugen_names' == *' $key '* ]]"
done < <(grep -rhoE '[{][{]colors[.][a-z_]+[.]default[.]hex(_stripped)?[}][}]' "$templates" | sed -E 's/^[{][{]colors[.]([a-z_]+)[.].*/\1/' | sort -u)

# 15. Failures change nothing: no wallpaper at all, or matugen failing.
home="$work/home-my-nowall"
mkdir -p "$home"
check "material-you without a wallpaper did not fail" not run_theme "$theme" "$home" "" material-you 2>/dev/null
check "material-you without a wallpaper wrote files" not test -e "$home/.config/kitty"
home="$work/home-my-fail"
make_walls "$home"
run_theme "$theme" "$home" "" monochrome >/dev/null
cp "$home/.config/kitty/colors.conf" "$work/kitty-before"
export FAKE_MATUGEN_FAIL=1
check "a failing matugen was not reported" not run_theme "$theme" "$home" "" material-you 2>/dev/null
unset FAKE_MATUGEN_FAIL
check "a failing matugen changed kitty's colours" cmp -s "$work/kitty-before" "$home/.config/kitty/colors.conf"
check "a failing matugen changed the theme" same "$(cat "$home/.config/current-theme")" monochrome
check "a failing matugen changed the wallpaper" same "$(cat "$home/.config/current-wallpaper")" "$home/Pictures/Wallpapers/monochrome/a.jpg"

# 16. The wallpaper follows a theme change, and only a change.
home="$work/home-walls"
make_walls "$home"
walls="$home/Pictures/Wallpapers"
run_theme "$theme" "$home" "" monochrome >/dev/null
check "first theme did not pick its first wallpaper" same "$(cat "$home/.config/current-wallpaper")" "$walls/monochrome/a.jpg"
run_theme "$theme" "$home" "" gruvbox >/dev/null
check "switching to gruvbox did not move the wallpaper" same "$(cat "$home/.config/current-wallpaper")" "$walls/gruvbox/a.jpg"
echo "$walls/monochrome/b.png" >"$home/.config/current-wallpaper"
run_theme "$theme" "$home" "" gruvbox >/dev/null
check "re-applying a theme changed the wallpaper" same "$(cat "$home/.config/current-wallpaper")" "$walls/monochrome/b.png"
echo "$walls/gruvbox/b.png" >"$home/.config/current-wallpaper"
run_theme "$theme" "$home" "" catppuccin >/dev/null
check "a theme without a wallpaper folder changed the wallpaper" same "$(cat "$home/.config/current-wallpaper")" "$walls/gruvbox/b.png"

# 17. Folder icons: links in ~/.local/share/icons to the accent's Papirus
#     colour, so no password is needed. A tiny fake Papirus-Dark stands in for
#     the real one (folder-<colour>[-name].svg in two sizes, 48x48 a link into
#     Papirus like in the real package).
papirus="$work/papirus/Papirus-Dark"
mkdir -p "$papirus/22x22/places" "$work/papirus/Papirus/48x48/places"
ln -s ../Papirus/48x48 "$papirus/48x48"
# 96x96 like the real one: its places folder is a link to 48x48's.
mkdir -p "$papirus/96x96"
ln -s ../48x48/places "$papirus/96x96/places"
touch "$papirus/index.theme"
for c in grey yellow indigo blue bluegrey; do
    for d in "$papirus/22x22/places" "$work/papirus/Papirus/48x48/places"; do
        touch "$d/folder-$c.svg" "$d/folder-$c-music.svg" "$d/user-$c-home.svg"
    done
done
# Papirus's other names: links to links, ending at its default colour.
ln -s folder-blue.svg "$papirus/22x22/places/folder.svg"
ln -s folder.svg "$papirus/22x22/places/inode-directory.svg"
export PAPIRUS_DIR="$papirus"
home="$work/home-folders"
mkdir -p "$home/.cache"
make_walls "$home"
mine="$home/.local/share/icons/Papirus-Dark"
folder_is() { [[ $(readlink "$mine/$1/places/folder$2.svg") == "$3" ]]; }
touch "$home/.cache/icon-cache.kcache"
run_theme "$theme" "$home" "" monochrome >/dev/null
check "monochrome folders are not grey" folder_is 22x22 "" "$papirus/22x22/places/folder-grey.svg"
check "monochrome music folder is not grey" folder_is 48x48 -music "$work/papirus/Papirus/48x48/places/folder-grey-music.svg"
check "96x96 folders (Luciole's grid) are not grey" folder_is 96x96 "" "$work/papirus/Papirus/48x48/places/folder-grey.svg"
check "home folder icon not linked" test -L "$mine/22x22/places/user-home.svg"
check "plain folders (inode-directory, what file managers ask for) stay blue" \
    test "$(readlink -f "$mine/22x22/places/inode-directory.svg")" = "$papirus/22x22/places/folder-grey.svg"
check "index.theme not linked" test -L "$mine/index.theme"
check "KDE icon cache not dropped" not test -e "$home/.cache/icon-cache.kcache"
run_theme "$theme" "$home" "" gruvbox >/dev/null
check "gruvbox folders are not yellow" folder_is 22x22 "" "$papirus/22x22/places/folder-yellow.svg"
run_theme "$theme" "$home" "" catppuccin >/dev/null
check "catppuccin folders are not indigo" folder_is 22x22 -music "$papirus/22x22/places/folder-indigo-music.svg"
check "a grey link was left behind" not grep -q grey < <(find "$mine" -type l -exec readlink {} \;)
run_theme "$theme" "$home" "" material-you >/dev/null
check "material-you folders do not follow its accent (fake colours: yellow)" folder_is 22x22 "" "$papirus/22x22/places/folder-yellow.svg"
home="$work/home-own-icons"
mkdir -p "$home/.local/share/icons/Papirus-Dark"
echo mine >"$home/.local/share/icons/Papirus-Dark/keep"
run_theme "$theme" "$home" "" monochrome >/dev/null 2>&1
check "a Papirus-Dark folder not made by theme was replaced" test -f "$home/.local/share/icons/Papirus-Dark/keep"
unset PAPIRUS_DIR

# 18. The real Matugen, when installed: each Material You wallpaper in the
#     repo gives complete files with no placeholder left.
if [[ -n $real_matugen ]]; then
    TEST_PATH="$(dirname "$real_matugen"):$no_matugen_path"
    for wall in "$repo"/home/wallpapers/Pictures/Wallpapers/material-you/*; do
        home="$work/home-real-$(basename "$wall")"
        mkdir -p "$home/.config"
        echo "$wall" >"$home/.config/current-wallpaper"
        check "real matugen failed on $(basename "$wall")" run_theme "$theme" "$home" "" material-you >/dev/null
        while IFS= read -r rel; do
            check "real matugen: $rel was not written" test -f "$home/$rel"
            check "real matugen: $rel still has a placeholder" not grep -q '{{' "$home/$rel"
        done < <(templates_list)
        kitty="$home/.config/kitty/colors.conf"
        accent=$(awk '$1 == "cursor" {print $2}' "$kitty")
        check "real matugen: terminal blue is not the wallpaper's primary" \
            eval "[[ \$(awk '\$1 == \"color4\" {print \$2}' '$kitty') == '$accent' ]]"
    done
else
    echo "skip: matugen not installed, the real Material You run was not tried"
fi

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
