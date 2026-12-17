#!/usr/bin/env bash
# Checks `dots doctor` against a throwaway home folder and a tiny copy of the
# repo. pacman and `theme` are fakes; real stow and git are used. Nothing
# outside the temporary folder is touched.
# Run from anywhere:  bash tests/dots-doctor-test.sh

# "~/" in expected messages is text, not a path.
# shellcheck disable=SC2088
set -uo pipefail

real_repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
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

if ! command -v stow >/dev/null; then echo "skip: stow not installed"; exit 0; fi

repo="$work/mango-dotfiles"
home="$work/home"
fakes="$work/fakes"
mkdir -p "$repo/home/bin/.local/bin" "$repo/home/kitty/.config/kitty" "$repo/home/rofi/.config/rofi" \
    "$repo/themes/templates/.config/kitty" "$repo/packages" "$home" "$fakes"
cp "$real_repo/home/bin/.local/bin/dots" "$repo/home/bin/.local/bin/dots"
# Fake theme: knows two themes and reads the active one like the real one.
cat >"$repo/home/bin/.local/bin/theme" <<'EOF'
#!/usr/bin/env bash
case $1 in
    --list) printf 'gruvbox\nmonochrome\n' ;;
    --current) [[ -f $HOME/.config/current-theme ]] && cat "$HOME/.config/current-theme" ;;
esac
EOF
chmod +x "$repo/home/bin/.local/bin/theme"
cp "$real_repo/home/bin/.local/bin/study" "$repo/home/bin/.local/bin/study"
echo "font_size 12" >"$repo/home/kitty/.config/kitty/kitty.conf"
echo "include colors.conf" >"$repo/home/kitty/.config/kitty/theme.conf"
echo "x" >"$repo/home/rofi/.config/rofi/config.rasi"
echo "{{colors.primary.default.hex}}" >"$repo/themes/templates/.config/kitty/colors.conf"
printf 'kitty  # terminal\n\nstow\n' >"$repo/packages/pacman.txt"
printf '# AUR\nox-bin\n' >"$repo/packages/aur.txt"
git init -q -b main "$repo"
git -C "$repo" -c user.name=t -c user.email=t@t add -A
git -C "$repo" -c user.name=t -c user.email=t@t commit -q -m start
for pkg in bin kitty rofi; do stow --no-folding -d "$repo/home" -t "$home" "$pkg"; done

# Fake pacman -T: prints the names not listed in $fakes/installed.
cat >"$fakes/pacman" <<'EOF'
#!/usr/bin/env bash
[[ $1 == -T ]] || exit 1
shift
status=0
for name; do grep -qxF "$name" "$(dirname "$0")/installed" || { echo "$name"; status=127; }; done
exit $status
EOF
chmod +x "$fakes/pacman"
printf 'kitty\nstow\nox-bin\n' >"$fakes/installed"

# A healthy setup: theme applied, Study cloned (the `study` command is the
# repo's own script, linked by stow like the rest).
echo gruvbox >"$home/.config/current-theme"
echo "#123456" >"$home/.config/kitty/colors.conf"
mkdir -p "$home/Study/.git"
printf '#!/usr/bin/env python3\n' >"$home/Study/study.py"

doctor() { HOME="$home" PATH="$fakes:$PATH" "$home/.local/bin/dots" doctor 2>&1; }
snapshot() { (cd "$work" && find home mango-dotfiles -not -path '*/.git/*' -printf '%p %l %s\n' | sort; git -C "$repo" status --porcelain); }

# 1. All good.
out=$(doctor)
check "healthy setup is not all good: $out" grep -q "All good" <<<"$out"
check "healthy setup returned failure" eval 'doctor >/dev/null'
check "healthy setup reported a problem: $out" not grep -q "✗" <<<"$out"

# 2. Break one thing of each kind.
rm "$home/.config/kitty/kitty.conf"                                   # missing link
rm "$home/.config/kitty/theme.conf"; echo real >"$home/.config/kitty/theme.conf"   # real file over a link
for f in "$home"/.config/rofi/*; do rm "$f"; done                     # package not linked at all
ln -s "$repo/home/kitty/.config/kitty/gone.conf" "$home/.config/kitty/gone.conf"   # dead link
printf 'kitty\nstow\n' >"$fakes/installed"                            # ox-bin not installed
echo "{{colors.primary.default.hex}}" >"$home/.config/kitty/colors.conf"   # unfilled colours
rm "$home/.local/bin/study"                                           # study command's link gone

before=$(snapshot)
out=$(doctor)
status=$?
check "broken setup returned success" test "$status" -ne 0
check "doctor changed something" test "$before" = "$(snapshot)"
check "missing link not reported: $out" grep -qF "~/.config/kitty/kitty.conf is missing" <<<"$out"
check "real file not reported: $out" grep -qF "~/.config/kitty/theme.conf is a real file" <<<"$out"
check "unlinked package not reported: $out" grep -q "rofi is not linked at all" <<<"$out"
check "unlinked package listed file by file: $out" not grep -qF "config.rasi" <<<"$out"
check "dead link not reported: $out" grep -qF "~/.config/kitty/gone.conf points at a file that is gone" <<<"$out"
check "missing app not reported: $out" grep -q "not installed: ox-bin" <<<"$out"
check "installed app reported as missing: $out" not grep -qE "not installed:.*(kitty|stow)" <<<"$out"
check "no install hint: $out" grep -qF "paru -S --needed ox-bin" <<<"$out"
check "unfilled colours not reported: $out" grep -q "unfilled" <<<"$out"
check "no theme fix hint: $out" grep -qF "fix: theme gruvbox" <<<"$out"
check "missing study command not reported: $out" grep -qF "~/.local/bin/study is missing" <<<"$out"
check "every problem lacks a fix line: $out" test "$(grep -c '✗' <<<"$out")" -eq "$(grep -c 'fix:' <<<"$out")"
check "problem count wrong: $out" grep -q "^7 problem(s) found" <<<"$out"

# 3. The real setup on archtop (2026-12-16): ~/.local/bin/study is stow's
#    link to the repo's script. That is fine, not a problem.
stow --no-folding -d "$repo/home" -t "$home" --restow bin
out=$(doctor)
check "the repo's study script was flagged: $out" not grep -q "study.*points at\|study is missing" <<<"$out"
check "study section not happy: $out" grep -qF "~/Study/study.py is there" <<<"$out"
mv "$home/Study/study.py" "$home/Study/moved.py"
out=$(doctor)
check "missing study.py not reported: $out" grep -qF "~/Study/study.py is missing" <<<"$out"
rm -rf "$home/Study"
out=$(doctor)
check "missing ~/Study not reported: $out" grep -qF "~/Study is not there" <<<"$out"

# 4. No theme set, or one that doesn't exist.
rm "$home/.config/current-theme"
out=$(doctor)
check "no theme not reported: $out" grep -q "no theme is set" <<<"$out"
echo neon >"$home/.config/current-theme"
out=$(doctor)
check "unknown theme not reported: $out" grep -q "'neon', does not exist" <<<"$out"

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
