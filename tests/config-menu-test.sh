#!/usr/bin/env bash
# shellcheck disable=SC2016,SC2088  # literal $HOME and ~ are meant
# Checks the config file menu (home/rofi/.config/rofi/rofi-configs.sh).
# Run from anywhere:  bash tests/config-menu-test.sh
#
# rofi, kitty, kate and setsid are fakes that only write down how they were
# called, so nothing opens on your screen. Passing here does NOT prove the
# menu looks right or opens files on the live desktop.

set -uo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
menu="$repo/home/rofi/.config/rofi/rofi-configs.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

passes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }

# Fake rofi: saves its menu, prints the row number in $FAKE_ROW (rofi -format
# i) and exits with $FAKE_STATUS (0 = Enter, 10 = Alt+Enter, 1 = Escape).
mkdir -p "$work/fakebin"
cat >"$work/fakebin/rofi" <<'FAKE'
#!/usr/bin/env bash
echo "rofi $*" >>"$FAKE_LOG"
cat >"$FAKE_LOG.menu"
[[ -n ${FAKE_ROW:-} ]] && echo "$FAKE_ROW"
exit "${FAKE_STATUS:-0}"
FAKE
for cmd in kitty kate; do
    printf '#!/usr/bin/env bash\necho "%s $*" >>"$FAKE_LOG"\n' "$cmd" >"$work/fakebin/$cmd"
done
# Fake setsid: drop -f and run the rest (the fake kitty/kate).
printf '#!/usr/bin/env bash\n[[ $1 == -f ]] && shift\n"$@"\n' >"$work/fakebin/setsid"
chmod +x "$work/fakebin"/*
export PATH="$work/fakebin:$PATH" FAKE_LOG="$work/log"

run() { : >"$FAKE_LOG"; FAKE_ROW=${1-} FAKE_STATUS=${2:-0} bash "$menu"; }
row_of() { grep -n -- "$1" "$FAKE_LOG.menu" | head -n 1 | cut -d: -f1; }

# The menu itself.
run "" 1
menu_text=$(cat "$FAKE_LOG.menu")
check "rofi is a searchable dmenu that returns the row number" grep -q -- "-dmenu -i .*-format i" "$FAKE_LOG"
check "Alt+Enter is set up as the Kate key" grep -q -- "-kb-custom-1 Alt+Return" "$FAKE_LOG"
check "kitty.conf is listed under kitty" grep -qE '^kitty +~/.config/kitty/kitty.conf$' <<<"$menu_text"
check "Mango keybinds are listed" grep -qE '^mango +~/.config/mango/config.d/keybinds.conf$' <<<"$menu_text"
check "home/bin commands are listed under their own name" grep -qE '^dots +~/.local/bin/dots$' <<<"$menu_text"
check "kitty's colour template is listed, marked as colours" grep -qE '^kitty +~/.config/kitty/colors.conf  \(colours\)$' <<<"$menu_text"
check "palettes are listed" grep -qE '^theme +palette: catppuccin.colors  \(colours\)$' <<<"$menu_text"
check "wallpapers are not listed" not grep -q 'Pictures/Wallpapers' <<<"$menu_text"
check "svg icons are not listed" not grep -q '\.svg' <<<"$menu_text"
check "every home/ text file has a row" test "$(grep -c '~/' <<<"$menu_text")" -ge 80
check "Escape opens nothing" not grep -qE '^(kitty|kate) ' "$FAKE_LOG"

# Enter on kitty.conf opens the repo file in ox inside kitty.
row=$(row_of 'kitty  *~/.config/kitty/kitty.conf')
run "$((row - 1))" 0
check "Enter opens the repo's kitty.conf in ox" grep -qxF "kitty -e ox $repo/home/kitty/.config/kitty/kitty.conf" "$FAKE_LOG"
check "Enter does not open Kate" not grep -q '^kate ' "$FAKE_LOG"

# Alt+Enter on the kitty colour template opens the template in Kate.
run "" 1
row=$(row_of '~/.config/kitty/colors.conf  (colours)')
run "$((row - 1))" 10
check "Alt+Enter opens the theme template in Kate" grep -qxF "kate $repo/themes/templates/.config/kitty/colors.conf" "$FAKE_LOG"

# Nonsense from rofi opens nothing.
run "abc" 0
check "a non-number answer opens nothing" not grep -qE '^(kitty|kate) ' "$FAKE_LOG"

# The keybind exists.
check "Super+Comma opens the menu" grep -qxF 'bind=SUPER,comma,spawn,$HOME/.config/rofi/rofi-configs.sh' "$repo/home/mango/.config/mango/config.d/keybinds.conf"

echo "config menu: $passes passed, $failures failed"
[[ $failures -eq 0 ]]
