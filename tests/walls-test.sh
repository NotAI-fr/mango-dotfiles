#!/usr/bin/env bash
# shellcheck disable=SC2016  # fakes are single-quoted code
# Checks the `walls` command (home/bin/.local/bin/walls) in a throwaway home
# and a throwaway copy of the repo's layout.
# Run from anywhere:  bash tests/walls-test.sh
#
# fzf, stow, magick, dots, theme, wallpaper and pick-file are fakes:
# - fzf picks every line matching the next answer in $FAKE_FZF ("KEY|PATTERN";
#   ESC means Esc). It saves the list it was shown.
# - stow links every file of the package into the home, like stow does.
# - magick copies the picture (fails for pictures named bad.*).
# - dots, wallpaper and pick-file write down how they were called.
# Passing here does NOT prove the previews draw in kitty or that the real
# fzf, stow and dots behave the same on David's PC.

set -uo pipefail
unset WAYLAND_DISPLAY KITTY_WINDOW_ID

src=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)/home/bin/.local/bin/walls
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

passes=0
homes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }
logged() { grep -qF -- "$1" "$log"; }
said() { grep -qF -- "$1" "$out"; }
is() { [[ $(cat "$1" 2>/dev/null) == "$2" ]]; }

fakes="$work/fakes"
mkdir -p "$fakes"
fake() { printf '#!/usr/bin/env bash\n%s\n' "$2" >"$1"; chmod +x "$1"; }
fake "$fakes/fzf" '
n=$(( $(cat "$FAKE_FZF.n" 2>/dev/null || echo 0) + 1 ))
echo "$n" >"$FAKE_FZF.n"
cat >"$FAKE_FZF.list$n"
answer=$(sed -n "${n}p" "$FAKE_FZF")
key=${answer%%|*}
pattern=${answer#*|}
[[ $pattern == ESC || -z $answer ]] && exit 130
[[ " $* " == *" --expect "* ]] && echo "$key"
grep -E -- "$pattern" "$FAKE_FZF.list$n" || exit 1'
fake "$fakes/stow" '
echo "stow $*" >>"$FAKE_LOG"
while (($#)); do case $1 in -d) d=$2; shift 2 ;; -t) t=$2; shift 2 ;; --*) shift ;; *) p=$1; shift ;; esac; done
(cd "$d/$p" && find . -type f -printf "%P\n") | while IFS= read -r f; do
    mkdir -p "$t/$(dirname "$f")"; ln -sfn "$d/$p/$f" "$t/$f"
done'
fake "$fakes/magick" '
echo "magick $*" >>"$FAKE_LOG"
src=${1%\[0\]}
[[ ${src##*/} == bad.* ]] && exit 1
dest=${!#}
cp "$src" "${dest#jpg:}"'

# A fresh home and repo for each scenario: material-you walls 1-5 ("w1"…),
# each a link into the repo, like stow leaves them.
new_home() {
    home="$work/home$((++homes))"
    repo="$home/mango-dotfiles"
    bin="$repo/home/bin/.local/bin"
    stored="$repo/home/wallpapers/Pictures/Wallpapers/material-you"
    folder="$home/Pictures/Wallpapers/material-you"
    log="$home/calls.log"
    out="$home/out"
    mkdir -p "$bin" "$stored" "$folder" "$home/Pictures/new-walls" "$home/.config" "$home/.cache/wallpaper-strip"
    mkdir -p "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox"
    cp "$src" "$bin/walls"
    fake "$bin/theme" 'echo "${FAKE_THEME:-material-you}"'
    fake "$bin/dots" 'echo "dots $*" >>"$FAKE_LOG"'
    fake "$bin/wallpaper" 'echo "wallpaper $*" >>"$FAKE_LOG"; echo "$1" >"$HOME/.config/current-wallpaper"'
    fake "$bin/pick-file" 'echo "pick-file $*" >>"$FAKE_LOG"; [[ -n ${FAKE_PICK:-} ]] || exit 1; echo "$FAKE_PICK"'
    for i in 1 2 3 4 5; do
        echo "w$i" >"$stored/$i.jpg"
        ln -s "$stored/$i.jpg" "$folder/$i.jpg"
        touch "$home/.cache/wallpaper-strip/Pictures%Wallpapers%material-you%$i.jpg.jpg"
    done
    : >"$log"
    rm -f "$work/fzf"*
    : >"$work/fzf"
}
# run "STDIN" ARGS…: run walls with the fakes; fzf answers come from $work/fzf.
run() {
    local input=$1
    shift
    printf '%s\n' "$input" | HOME="$home" PATH="$fakes:$PATH" FAKE_LOG="$log" FAKE_FZF="$work/fzf" \
        "$bin/walls" "$@" >"$out" 2>&1
}
answers() { printf '%s\n' "$@" >"$work/fzf"; }

# --- Remove ---------------------------------------------------------------------

new_home
echo "$folder/4.jpg" >"$home/.config/current-wallpaper"
answers '|/2\.jpg$'
run n remove
check "remove: lists the walls in number order" is "$work/fzf.list1" "$(printf "$folder/%s.jpg\n" 1 2 3 4 5)"
check "remove: shows the plan" said "Removing from ~/Pictures/Wallpapers/material-you:"
check "remove: says which move down" said "5.jpg -> 4.jpg"
check "remove: answering no deletes nothing" test -f "$stored/2.jpg"
check "remove: answering no saves nothing" not logged "dots"

new_home
echo "$folder/4.jpg" >"$home/.config/current-wallpaper"
answers '|/(2|3)\.jpg$'
run y remove
check "remove: 2 and 3 are gone, 4 and 5 move down" \
    eval '[[ $(cat "$stored/1.jpg" "$stored/2.jpg" "$stored/3.jpg") == $(printf "w1\nw4\nw5") ]]'
check "remove: no wall left at 4 or 5" not test -e "$stored/4.jpg" -o -e "$stored/5.jpg"
check "remove: every wall in ~ is a link to the right file" is "$folder/3.jpg" w5
check "remove: no links left pointing at nothing" test -z "$(find "$folder" -xtype l)"
check "remove: links again with stow" logged "stow --no-folding -d $repo/home -t $home --restow wallpapers"
check "remove: the wall on the desktop (4) is now called 2" is "$home/.config/current-wallpaper" "$folder/2.jpg"
check "remove: a renamed wall is not set again (no re-colouring)" not logged "wallpaper "
check "remove: old previews forgotten" test -z "$(ls "$home/.cache/wallpaper-strip")"
check "remove: saves with dots" logged "dots save Walls (material-you): 2 removed"

new_home
echo "$folder/3.jpg" >"$home/.config/current-wallpaper"
answers '|/3\.jpg$'
run y remove
check "remove: the current wall going is announced" said "3.jpg is on your desktop now; 3.jpg takes its place."
check "remove: the next wall (old 4, now 3) is shown" logged "wallpaper $folder/3.jpg"
check "remove: …and it is the old 4" is "$folder/3.jpg" w4

new_home
echo "$folder/5.jpg" >"$home/.config/current-wallpaper"
answers '|/(4|5)\.jpg$'
run y remove
check "remove: when the last one goes, the one before is shown" logged "wallpaper $folder/3.jpg"
check "remove: nothing renamed when the last walls go" test "$(find "$stored" -type f -printf '%f\n' | sort -V | tr '\n' ' ')" = "1.jpg 2.jpg 3.jpg "

new_home
answers '|.'
run y remove
check "remove: all walls can go" test -z "$(ls "$stored")"
check "remove: says when no wall is left" not logged "wallpaper "

new_home
answers 'ESC'
run y remove
check "remove: Esc changes nothing" test -f "$stored/5.jpg"
check "remove: Esc saves nothing" not logged "dots"

new_home
echo unsaved >"$folder/9.jpg"
answers '|/2\.jpg$'
run y remove
check "remove: refuses while a wall in the folder is not saved" said "run  dots save  first"
check "remove: …and changes nothing" test -f "$stored/2.jpg"

new_home
echo g >"$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/1.jpg"
answers '|/1\.jpg$'
FAKE_THEME=gruvbox run y remove
check "remove: works on the theme you are on" not test -e "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/1.jpg"
check "remove: leaves other themes alone" test -f "$stored/1.jpg"

# --- Add -------------------------------------------------------------------------

new_home
for f in a-sky.png b-sea.JPG "c city.webp" d-notes.txt; do echo "$f" >"$home/Pictures/new-walls/$f"; done
run n add
check "add: numbers after the highest wall" said "a-sky.png  ->  6.jpg  (made into a JPG)"
check "add: a JPG is kept as it is" said "b-sea.JPG  ->  7.jpg  (kept as it is)"
check "add: skips files that are not pictures" said "Skipping d-notes.txt"
check "add: answering no converts nothing" not logged "magick"
check "add: answering no keeps the originals" test -f "$home/Pictures/new-walls/a-sky.png"
run y add
check "add: converts at quality 92" logged "magick $home/Pictures/new-walls/a-sky.png[0] -auto-orient -quality 92"
check "add: PNG becomes 6.jpg in the repo" is "$stored/6.jpg" a-sky.png
check "add: JPG copied unchanged to 7.jpg" is "$stored/7.jpg" b-sea.JPG
check "add: JPG is not re-encoded" not logged "b-sea.JPG"
check "add: a name with a space works" is "$stored/8.jpg" "c city.webp"
check "add: linked into ~ straight away" is "$folder/8.jpg" "c city.webp"
check "add: originals leave new-walls" not test -e "$home/Pictures/new-walls/b-sea.JPG"
check "add: non-pictures left alone" test -f "$home/Pictures/new-walls/d-notes.txt"
check "add: no half-written files" test -z "$(find "$stored" -name '.*')"
check "add: saves with dots" logged "dots save Walls (material-you): 3 added"

new_home
echo bad >"$home/Pictures/new-walls/bad.png"
run y add
status=$?
check "add: a failed conversion keeps its original" test -f "$home/Pictures/new-walls/bad.png"
check "add: a failed conversion leaves no file" test -z "$(find "$stored" -name '6*' -o -name '.*')"
check "add: a failed conversion is reported" said "bad.png: could not be converted"
check "add: a failure exits with an error" test "$status" -ne 0
check "add: nothing added, nothing saved" not logged "dots"

new_home
echo picked >"$home/elsewhere.png"
run y add "$home/elsewhere.png"
check "add FILE: a picture from elsewhere is copied in" is "$stored/6.jpg" picked
check "add FILE: …and the original stays" test -f "$home/elsewhere.png"

# --- The menu ----------------------------------------------------------------------

new_home
echo picked >"$home/pic.webp"
answers '|^pick' 'ESC'
FAKE_PICK="$home/pic.webp" run y
check "menu: offers try, add, pick and remove" test "$(cut -f1 "$work/fzf.list1" | tr '\n' ' ')" = "try add pick remove "
check "menu: shows the next number" grep -q "material-you walls 6, 7" "$work/fzf.list1"
check "menu: the file window is asked" logged "pick-file --title Pick a wall to add to material-you"
check "menu: the picked picture is added" is "$stored/6.jpg" picked
check "menu: comes back after a job" test -f "$work/fzf.list2"

# --- Try ---------------------------------------------------------------------------

new_home
for f in one.png two.jpg notes.txt; do echo "$f" >"$home/Pictures/new-walls/$f"; done
answers '|one' 'del|two' 'ESC'
run "" try
check "try: lists only pictures" not grep -q notes "$work/fzf.list1"
check "try: Enter shows it on the desktop" logged "wallpaper $home/Pictures/new-walls/one.png"
check "try: Del throws it away" not test -e "$home/Pictures/new-walls/two.jpg"
check "try: the kept one stays" test -f "$home/Pictures/new-walls/one.png"
check "try: the list is shown again after each" not grep -q two "$work/fzf.list3"
check "try: nothing is saved" not logged "dots"

echo "walls: $passes passed, $failures failed"
((failures == 0))
