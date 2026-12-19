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
# - magick copies the picture (fails for pictures named bad.*); with -resize
#   it writes "small 000…" (106 bytes) instead. `magick identify` reads the size from a file
#   whose first word is WxH (else 1920x1080), and logs as "identify".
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
if [[ $1 == identify ]]; then
    echo "identify $*" >>"$FAKE_LOG"
    f=${!#}; read -r size _ <"${f%\[0\]}"
    [[ $size =~ ^([0-9]+)x([0-9]+)$ ]] || size=1920x1080
    [[ " $* " == *" %wx%h "* ]] && printf %s "$size" || echo "${size/x/ }"; exit 0
fi
echo "magick $*" >>"$FAKE_LOG"
for a in "$@"; do [[ $a == *"[0]" ]] && src=${a%\[0\]}; done
[[ ${src##*/} == bad.* ]] && exit 1
dest=${!#}
if [[ " $* " == *" -resize "* && $(head -c 9 "$src") =~ ^[0-9]+x ]]; then echo "small $(printf "%0100d" 0)" >"${dest#jpg:}"; else cp "$src" "${dest#jpg:}"; fi'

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
check "remove: the current wall going is announced" said "3.jpg was on your desktop; 3.jpg takes its place."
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

# Past 9: numbers sort as numbers (2 before 10), so renumbering never mixes
# up 10, 11, 12 with 1, 2, and no picture is lost on the way.
more_walls() {   # more_walls N: walls 6..N on top of new_home's 1-5
    local i
    for ((i = 6; i <= $1; i++)); do
        echo "w$i" >"$stored/$i.jpg"
        ln -s "$stored/$i.jpg" "$folder/$i.jpg"
    done
}
new_home
more_walls 12
echo "$folder/11.jpg" >"$home/.config/current-wallpaper"
answers '|/(2|10)\.jpg$'
run y remove
check "remove past 9: listed 1 to 12 in number order" is "$work/fzf.list1" "$(printf "$folder/%s.jpg\n" {1..12})"
check "remove past 9: 10 walls left" test "$(find "$stored" -type f | wc -l)" = 10
check "remove past 9: every kept picture, in order, numbered 1-10" \
    eval '[[ $(for i in {1..10}; do cat "$stored/$i.jpg"; done | tr "\n" " ") == "w1 w3 w4 w5 w6 w7 w8 w9 w11 w12 " ]]'
check "remove past 9: no 11 or 12 left" not test -e "$stored/11.jpg" -o -e "$stored/12.jpg"
check "remove past 9: links in ~ match" is "$folder/10.jpg" w12
check "remove past 9: no links left pointing at nothing" test -z "$(find "$folder" -xtype l)"
check "remove past 9: the desktop wall (11) is now called 9" is "$home/.config/current-wallpaper" "$folder/9.jpg"
echo picked >"$home/elsewhere.png"
run n add "$home/elsewhere.png"
check "add past 9: the next number is 11, not 2 or 10" said "elsewhere.png  ->  11.jpg"

# A wall named other than a number keeps its name; other kinds of picture
# keep their ending when they move down; nothing is overwritten.
new_home
echo "s" >"$stored/sunset.jpg"; ln -s "$stored/sunset.jpg" "$folder/sunset.jpg"
echo "p6" >"$stored/6.png"; ln -s "$stored/6.png" "$folder/6.png"
answers '|/1\.jpg$'
run y remove
check "remove: a named wall keeps its name" is "$stored/sunset.jpg" s
check "remove: a PNG moves down as a PNG" is "$stored/5.png" p6
check "remove: …and nothing is left at 6" not test -e "$stored/6.png"
check "remove: the others move down" eval '[[ $(cat "$stored/1.jpg" "$stored/4.jpg") == $(printf "w2\nw5") ]]'
check "remove: 6 pictures left" test "$(find "$stored" -type f | wc -l)" = 6

# --- Tidy (walls deleted by hand) ---------------------------------------------------

new_home
echo "$folder/2.jpg" >"$home/.config/current-wallpaper"
rm "$folder/2.jpg"   # deleted in the file manager: only the link goes
run n tidy
check "tidy: lists the wall deleted by hand" said "   2.jpg"
check "tidy: answering no changes nothing" test -f "$stored/2.jpg"
check "tidy: answering no saves nothing" not logged "dots"
run y tidy
check "tidy: the deleted wall leaves the repo, the rest move down" \
    eval '[[ $(cat "$stored/1.jpg" "$stored/2.jpg" "$stored/3.jpg" "$stored/4.jpg") == $(printf "w1\nw3\nw4\nw5") ]]'
check "tidy: no 5 left" not test -e "$stored/5.jpg"
check "tidy: every wall linked again" is "$folder/4.jpg" w5
check "tidy: no links left pointing at nothing" test -z "$(find "$folder" -xtype l)"
check "tidy: the deleted desktop wall is replaced by the next one" logged "wallpaper $folder/2.jpg"
check "tidy: saves once" test "$(grep -c "dots save" "$log")" = 1
check "tidy: save message" logged "dots save Walls: tidied (1 deleted by hand)"

new_home
rm "$stored/4.jpg" "$folder/4.jpg"   # a gap, e.g. dots save already deleted it
echo "$folder/5.jpg" >"$home/.config/current-wallpaper"
run y tidy
check "tidy: closes a gap" is "$stored/4.jpg" w5
check "tidy: the desktop wall's new name is saved" is "$home/.config/current-wallpaper" "$folder/4.jpg"
check "tidy: a renamed desktop wall is not set again" not logged "wallpaper "

new_home
run y tidy
check "tidy: says when all is tidy" said "Everything is tidy"
check "tidy: nothing to do, nothing saved" not logged "dots"

new_home
gr="$repo/home/wallpapers/Pictures/Wallpapers/gruvbox"
mkdir -p "$home/Pictures/Wallpapers/gruvbox"
for i in 1 2 3; do echo "g$i" >"$gr/$i.jpg"; ln -s "$gr/$i.jpg" "$home/Pictures/Wallpapers/gruvbox/$i.jpg"; done
rm "$home/Pictures/Wallpapers/gruvbox/1.jpg"
run y tidy
check "tidy: tidies other themes too" eval '[[ $(cat "$gr/1.jpg" "$gr/2.jpg") == $(printf "g2\ng3") ]]'
check "tidy: other theme's 3 is gone" not test -e "$gr/3.jpg"
check "tidy: the theme you are on is left alone when tidy" is "$stored/5.jpg" w5

new_home
gr="$repo/home/wallpapers/Pictures/Wallpapers/gruvbox"
mkdir -p "$home/Pictures/Wallpapers/gruvbox"
for i in 1 2; do echo "g$i" >"$gr/$i.jpg"; ln -s "$gr/$i.jpg" "$home/Pictures/Wallpapers/gruvbox/$i.jpg"; done
rm "$home/Pictures/Wallpapers/gruvbox/2.jpg" "$folder/1.jpg"
run y tidy
check "tidy: deletions in two themes both leave the repo" not test -e "$gr/2.jpg" -o -e "$stored/5.jpg"
check "tidy: …and the right walls stay" eval '[[ $(cat "$gr/1.jpg" "$stored/1.jpg") == $(printf "g1\nw2") ]]'

new_home
echo g >"$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/1.jpg"   # never linked in ~
run y tidy
check "tidy: a theme folder never linked is not a deletion" test -f "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/1.jpg"

new_home
rm "$folder/3.jpg"
echo unsaved >"$folder/9.jpg"
run y tidy
check "tidy: skips a folder with walls not saved yet" said "Skipping material-you"
check "tidy: …and changes nothing there" test -f "$stored/3.jpg"

new_home
rm "$folder/1.jpg"
answers 'ESC'
run y
check "menu: offers to tidy first" said "Tidy them up and save to GitHub?"
check "menu: tidied before the menu" is "$stored/1.jpg" w2
check "menu: the menu still opens after tidying" test -f "$work/fzf.list1"

new_home
rm "$folder/1.jpg"
answers 'ESC'
run n
check "menu: answering no to tidy still opens the menu" test -f "$work/fzf.list1"
check "menu: …and changes nothing" test -f "$stored/1.jpg"

new_home
rm "$folder/1.jpg"
answers '|/1\.jpg$'
run "$(printf 'y\ny')" remove
check "remove: tidies first, then lists the tidied walls" is "$work/fzf.list1" "$(printf "$folder/%s.jpg\n" 1 2 3 4)"
check "remove: then removes the pick" eval '[[ $(cat "$stored/1.jpg" "$stored/2.jpg" "$stored/3.jpg") == $(printf "w3\nw4\nw5") ]]'
check "remove: saved twice (tidy, then remove)" test "$(grep -c "dots save" "$log")" = 2

# --- Add -------------------------------------------------------------------------

new_home
for f in a-sky.png b-sea.JPG "c city.webp" d-notes.txt; do echo "$f" >"$home/Pictures/new-walls/$f"; done
run n add
check "add: numbers after the highest wall" said "a-sky.png  ->  6.jpg  (made into a JPG)"
check "add: a JPG is kept as it is" said "b-sea.JPG  ->  7.jpg  (kept as it is"
check "add: skips files that are not pictures" said "Skipping d-notes.txt"
check "add: answering no converts nothing" not logged "magick"
check "add: answering no keeps the originals" test -f "$home/Pictures/new-walls/a-sky.png"
run y add
check "add: converts at quality 90, never over 1440p" logged "magick -define jpeg:size=2560x1440 $home/Pictures/new-walls/a-sky.png[0] -auto-orient -resize 2560x1440^> -strip -quality 90"
check "add: PNG becomes 6.jpg in the repo" is "$stored/6.jpg" a-sky.png
check "add: JPG copied unchanged to 7.jpg" is "$stored/7.jpg" b-sea.JPG
check "add: JPG is not re-encoded" not logged "magick -define jpeg:size=2560x1440 $home/Pictures/new-walls/b-sea.JPG"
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
check "menu: offers try, add, pick and remove" test "$(cut -f1 "$work/fzf.list1" | tr '\n' ' ')" = "try add pick remove shrink "
check "menu: shows the next number" grep -q "material-you walls 6, 7" "$work/fzf.list1"
check "menu: the file window is asked" logged "pick-file --title Pick a wall to add to material-you"
check "menu: the picked picture is added" is "$stored/6.jpg" picked
check "menu: comes back after a job" test -f "$work/fzf.list2"

# --- Shrink ------------------------------------------------------------------------

big="4000x3000 $(printf '%0200d' 0)"   # a big wall: its size, then bytes
small="small $(printf '%0100d' 0)"     # what the fake makes of it
new_home
echo "$big" >"$stored/2.jpg"
echo "3000x1300 $(printf '%0200d' 0)" >"$stored/3.jpg"   # wide but under 1440 tall
echo "$big" >"$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/1.jpg"
run "" shrink -n
check "shrink -n: lists a big wall in this theme" said "material-you/2.jpg: 4000x3000"
check "shrink -n: and in other themes" said "gruvbox/1.jpg: 4000x3000"
check "shrink -n: leaves small walls out" not said "material-you/1.jpg"
check "shrink -n: never shrinks below 1440 tall" not said "material-you/3.jpg"
check "shrink -n: counts them" said "2 wall(s) can shrink"
check "shrink -n: changes nothing" is "$stored/2.jpg" "$big"
check "shrink -n: leaves no half-written files" test -z "$(find "$repo/home/wallpapers" -name '.*')"
check "shrink -n: does not save" not logged "dots"
run n shrink
check "shrink: answering no changes nothing" is "$stored/2.jpg" "$big"
check "shrink: answering no leaves no files" test -z "$(find "$repo/home/wallpapers" -name '.*')"
check "shrink: answering no does not save" not logged "dots"
run y shrink
check "shrink: replaces the big wall, same name" is "$stored/2.jpg" "$small"
check "shrink: in every theme" is "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/1.jpg" "$small"
check "shrink: small walls untouched" is "$stored/1.jpg" w1
check "shrink: the link still works" is "$folder/2.jpg" "$small"
check "shrink: covers 1440p, never enlarges" logged "-resize 2560x1440^>"
check "shrink: saves once" logged "dots save Walls: 2 shrunk to 1440p"
check "shrink: no half-written files" test -z "$(find "$repo/home/wallpapers" -name '.*')"

new_home
echo "$big" >"$home/Pictures/new-walls/huge.jpg"
run y add
check "add: a JPG over 1440p is made 1440p" is "$stored/6.jpg" "$small"

new_home
echo "4000x3000 x" >"$stored/2.jpg"   # tiny already: shrinking would not help
run y shrink
check "shrink: a wall that would not get smaller is left" is "$stored/2.jpg" "4000x3000 x"
check "shrink: says so" said "already small enough"
check "shrink: nothing to do, nothing saved" not logged "dots"

new_home
answers '|Shrink' 'ESC'
run "" 
check "menu: offers Shrink" grep -q "Shrink big walls" "$work/fzf.list1"
check "menu: Shrink runs" said "No wall is bigger than 1440p"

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
