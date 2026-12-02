#!/usr/bin/env bash
# Checks the `theme` script without touching your real home folder or apps.
# Run from anywhere:  bash tests/theme-test.sh
#
# It runs `theme` with HOME pointing at a throwaway folder and with fake
# pgrep, pkill, mmsg, swaync-client, gsettings and dbus-send, so no real app
# gets a signal and your real GTK settings are not touched.
# Passing here does NOT prove the desktop looks right or reloads live.

set -uo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
theme="$repo/bin/.local/bin/theme"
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
    HOME="$home" PATH="$work/fakebin:$PATH" FAKE_LOG="$home/calls.log" FAKE_RUNNING="$apps" "$script" "$@"
}

templates_list() { (cd "$templates" && find . -type f | sed 's|^\./||' | sort); }

# 1. shellcheck, when it is installed.
if command -v shellcheck >/dev/null; then
    check "shellcheck found problems" shellcheck "$theme" "$repo/tests/theme-test.sh"
else
    echo "skip: shellcheck not installed"
fi

# 2. Every palette has the same colour names as monochrome.
names() { grep -oE '^[a-z_]+' "$1" | sort; }
for palette in "$repo"/themes/palettes/*.colors; do
    check "$(basename "$palette") does not have the same colour names as monochrome.colors" \
        same "$(names "$palette")" "$(names "$repo/themes/palettes/monochrome.colors")"
done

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
    check "$name: tried to reload apps that were not running" not grep -qvE "^(pgrep|gsettings|dbus-send) " "$home/calls.log"
done

# 4. A value really lands: monochrome's accent is #FFFFFF.
home="$work/home-monochrome"
check "mango focus colour is wrong" grep -qx 'focus_color=0xFFFFFFff' "$home/.config/mango/config.d/colors.conf"
check "waybar primary is wrong" grep -qx '@define-color primary #FFFFFF;' "$home/.config/waybar/colors.css"
check "hyprlock accent is wrong" grep -qxF "\$accent = rgb(FFFFFF)" "$home/.config/hypr/colors.conf"
check "qt6ct line does not have 21 colours" same "$(grep '^active_colors=' "$home/.config/qt6ct/colors/theme.conf" | tr ',' '\n' | grep -c '#ff[0-9A-F]\{6\}')" 21

# 5. GTK 3 and GTK 4 templates stay identical.
check "the two gtk.css templates differ" cmp -s "$templates/.config/gtk-3.0/gtk.css" "$templates/.config/gtk-4.0/gtk.css"

# 6. Running apps are told to reload.
home="$work/home-running"
mkdir -p "$home/.config/qt6ct"
touch -d '2020-01-01' "$home/.config/qt6ct/qt6ct.conf"
run_theme "$theme" "$home" "mango waybar swaync kitty" monochrome >/dev/null
for expected in \
    "mmsg dispatch reload_config" \
    "pkill -USR2 -x waybar" \
    "swaync-client --reload-css" \
    "pkill -USR1 -x kitty" \
    "gsettings set org.gnome.desktop.interface gtk-theme Adwaita" \
    "gsettings set org.gnome.desktop.interface color-scheme prefer-light" \
    "dbus-send --session --type=signal /KGlobalSettings org.kde.KGlobalSettings.notifyChange int32:0 int32:0"; do
    check "did not run: $expected" grep -qxF "$expected" "$home/calls.log"
done
# The GTK settings must end on the values this desktop wants.
check "GTK theme not set back to adw-gtk3-dark" \
    same "$(grep 'gtk-theme' "$home/calls.log" | tail -1)" "gsettings set org.gnome.desktop.interface gtk-theme adw-gtk3-dark"
check "colour scheme not set back to dark" \
    same "$(grep 'color-scheme' "$home/calls.log" | tail -1)" "gsettings set org.gnome.desktop.interface color-scheme prefer-dark"
check "qt6ct.conf was not touched" not test "$home/.config/qt6ct/qt6ct.conf" -ot "$home/.config/current-theme"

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
    for pkg in "$repo"/*/; do
        check "$(basename "$pkg")/$rel is in a stow package but is written by theme" not test -e "$pkg$rel"
    done
done < <(templates_list)

# 11. Through stow, the way it will really be installed: ~/.local/bin/theme is
#     a link into the repo, and the script still finds its templates.
if command -v stow >/dev/null; then
    home="$work/home-stow"
    mkdir -p "$home"
    check "stow could not link the bin package" stow -d "$repo" -t "$home" --no-folding bin
    check "theme via the stow link failed" run_theme "$home/.local/bin/theme" "$home" "" monochrome >/dev/null
    check "theme via the stow link wrote nothing" test -f "$home/.config/kitty/colors.conf"
else
    echo "skip: stow not installed"
fi

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
