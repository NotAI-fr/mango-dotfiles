#!/usr/bin/env bash
# shellcheck disable=SC2016  # literal $HOME is meant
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

# Fake rofi. Call number N saves its rows to $FAKE_LOG.menuN (rofi's hidden
# "\0options" turned into " {options}" so they can be checked) and answers
# with line N of $FAKE_ANSWERS: "ROW STATUS", where ROW is a number or a
# word to look for (the first non-header row holding it), and STATUS is 0 (Enter),
# 10 (Alt+Enter) or 1 (Esc).
mkdir -p "$work/fakebin"
cat >"$work/fakebin/rofi" <<'FAKE'
#!/usr/bin/env bash
n=$(( $(cat "$FAKE_LOG.n" 2>/dev/null || echo 0) + 1 ))
echo "$n" >"$FAKE_LOG.n"
echo "rofi $*" >>"$FAKE_LOG"
tr '\000\037' '{|' >"$FAKE_LOG.menu$n"
read -r want status < <(sed -n "${n}p" "$FAKE_ANSWERS")
if [[ $want =~ ^[0-9]+$ ]]; then echo "$want"
elif [[ -n $want ]]; then echo $(( $(grep -nF -- "$want" "$FAKE_LOG.menu$n" | grep -v nonselectable | head -n 1 | cut -d: -f1) - 1 )); fi
exit "${status:-1}"
FAKE
for cmd in kitty kate; do
    printf '#!/usr/bin/env bash\necho "%s $*" >>"$FAKE_LOG"\n' "$cmd" >"$work/fakebin/$cmd"
done
printf '#!/usr/bin/env bash\n[[ $1 == -f ]] && shift\n"$@"\n' >"$work/fakebin/setsid"
chmod +x "$work/fakebin"/*
export PATH="$work/fakebin:$PATH" FAKE_LOG="$work/log" FAKE_ANSWERS="$work/answers"

# run "ROW STATUS" ...: one answer per rofi call.
run() {
    : >"$FAKE_LOG"; rm -f "$FAKE_LOG".n "$FAKE_LOG".menu*
    printf '%s\n' "$@" >"$FAKE_ANSWERS"
    bash "$menu"
}
calls() { cat "$FAKE_LOG.n" 2>/dev/null || echo 0; }
opened() { grep -E '^(kitty|kate) ' "$FAKE_LOG"; }

# The app list.
run "" ; top=$(cat "$FAKE_LOG.menu1")
check "rofi is a searchable dmenu returning the row number" grep -q -- "-dmenu -i .*-format i" "$FAKE_LOG"
check "it uses the shared list look" grep -q -- "-theme .*/rofi/list.rasi" "$FAKE_LOG"
check "Alt+Enter is the Kate key" grep -q -- "-kb-custom-1 Alt+Return" "$FAKE_LOG"
check "the first row is the Desktop header" grep -q 'DESKTOP{nonselectable|true|meta|Desktop' <(head -n 1 <<<"$top")
check "headers are rofi 'active' rows (-a), the first one row 0" grep -qE -- "-a 0,[0-9]" "$FAKE_LOG"
header_rows=$(grep -n 'nonselectable' <<<"$top" | cut -d: -f1 | awk '{ printf "%s%d", (NR > 1 ? "," : ""), $1 - 1 }')
check "-a names exactly the header rows" grep -qF -- "-a $header_rows" "$FAKE_LOG"
for s in DESKTOP TERMINAL "MUSIC & VIDEO" APPS COLOURS "MY COMMANDS"; do
    check "section $s is shown" grep -q " $s{nonselectable" <<<"$top"
done
check "sections come in order (Desktop before Terminal before My commands)" \
    test "$(grep -n 'DESKTOP{' <<<"$top" | cut -d: -f1)" -lt "$(grep -n 'TERMINAL{' <<<"$top" | cut -d: -f1)"
check "the Terminal header also matches its apps (stays above search results)" grep -qE 'TERMINAL\{nonselectable\|true\|meta\|Terminal .*kitty' <<<"$top"
check "My commands' header matches command names" grep -qE 'MY COMMANDS\{.*meta\|My commands .* dots( |$)' <<<"$top"
check "kitty is one row with its 2 files, searchable as Terminal" grep -qE '^ +󰄛  kitty +2 files\{meta\|Terminal$' <<<"$top"
check "waybar sits in Desktop" grep -qE 'waybar .*\{meta\|Desktop$' <<<"$top"
check "home/bin commands are in My commands under their own name" grep -qE ' dots +\{meta\|My commands$' <<<"$top"
check "kde gets the KDE colour templates" grep -qE ' kde +3 files' <<<"$top"
check "palettes are in Colours" grep -qE ' palettes +4 files\{meta\|Colours$' <<<"$top"
check "wallpapers are not listed" not grep -qi 'wallpapers ' <<<"$top"
check "no app lands in Other today" not grep -q 'OTHER{' <<<"$top"
check "Esc opens nothing" test -z "$(opened)"

# kitty: Enter shows its files, normal ones first, colour files last.
run "kitty 0" "kitty.conf 0"
sub=$(cat "$FAKE_LOG.menu2")
check "the kitty list starts with a way back" grep -q 'back to all apps' <(head -n 1 <<<"$sub")
check "kitty.conf comes before the colour template" grep -q 'kitty/kitty.conf$' <(sed -n 2p <<<"$sub")
check "the colour template is marked (colours)" grep -q 'kitty/colors.conf  (colours)$' <(sed -n 3p <<<"$sub")
check "the file list is titled with the app" grep -q -- '-p 󰄛 kitty ' "$FAKE_LOG"
check "Enter opens the repo's kitty.conf in ox" grep -qxF "kitty -e ox $repo/home/kitty/.config/kitty/kitty.conf" "$FAKE_LOG"
check "Enter does not open Kate" not grep -q '^kate ' "$FAKE_LOG"

# Alt+Enter on the kitty colour template opens the template in Kate.
run "kitty 0" "colors.conf 10"
check "Alt+Enter opens the theme template in Kate" grep -qxF "kate $repo/themes/templates/.config/kitty/colors.conf" "$FAKE_LOG"

# An app with one file opens straight away (no second list).
run "  dots  0"
check "a one-file app opens at once" grep -qxF "kitty -e ox $repo/home/bin/.local/bin/dots" "$FAKE_LOG"
check "... without a second list" test "$(calls)" = 1
run "  dots  10"
check "Alt+Enter on a one-file app opens Kate" grep -qxF "kate $repo/home/bin/.local/bin/dots" "$FAKE_LOG"

# Esc or "back" in the file list returns to the app list, on the same app.
run "kitty 0" "x 1" ""
check "Esc in the file list goes back to the app list" test "$(calls)" = 3
kitty_row=$(( $(grep -n ' kitty ' "$FAKE_LOG.menu1" | grep -v nonselectable | cut -d: -f1) - 1 ))
check "... with kitty still selected" grep -q -- "-selected-row $kitty_row " <(sed -n 3p "$FAKE_LOG")
check "... and nothing opened" test -z "$(opened)"
run "kitty 0" "back 0" ""
check "'back' goes back to the app list" test "$(calls)" = 3
check "... and opens nothing" test -z "$(opened)"

# Picking a header just shows the list again; nonsense opens nothing.
run "0 0" ""
check "a header pick shows the list again" test "$(calls)" = 2
check "... and opens nothing" test -z "$(opened)"
run "abc 0"
check "a non-number answer opens nothing" test -z "$(opened)"

# The keybind exists.
check "Super+Comma opens the menu" grep -qxF 'bind=SUPER,comma,spawn,$HOME/.config/rofi/rofi-configs.sh' "$repo/home/mango/.config/mango/config.d/keybinds.conf"

echo "config menu: $passes passed, $failures failed"
[[ $failures -eq 0 ]]
