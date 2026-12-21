#!/usr/bin/env bash
# Checks the `dots` command against a throwaway home folder, a throwaway copy
# of a tiny repo and a throwaway "GitHub" (a bare git repo). Real git and
# stow are used; nothing outside the temporary folder is touched.
# Run from anywhere:  bash tests/dots-test.sh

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

# A tiny repo shaped like the real one: dots itself, a kitty package, a
# wallpaper folder and one theme template (kitty's colours).
repo="$work/mango-dotfiles"
home="$work/home"
mkdir -p "$repo/home/bin/.local/bin" "$repo/home/kitty/.config/kitty" \
    "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox" "$repo/themes/templates/.config/kitty" "$home" \
    "$repo/home/keyring/.local/share/applications"
cp "$real_repo/home/bin/.local/bin/dots" "$repo/home/bin/.local/bin/dots"
echo "font_size 12" >"$repo/home/kitty/.config/kitty/kitty.conf"
echo "include colors.conf" >"$repo/home/kitty/.config/kitty/theme.conf"
echo "picture" >"$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/a.jpg"
echo "{{colors.primary.default.hex}}" >"$repo/themes/templates/.config/kitty/colors.conf"
echo "[Desktop Entry]" >"$repo/home/keyring/.local/share/applications/proton-pass.desktop"
git init -q -b main "$repo"
git -C "$repo" -c user.name=t -c user.email=t@t add -A
git -C "$repo" -c user.name=t -c user.email=t@t commit -q -m start
git init -q --bare "$work/github.git"
git -C "$repo" remote add origin "$work/github.git"
git -C "$repo" push -q -u origin main
git -C "$repo" config user.name t
git -C "$repo" config user.email t@t
for pkg in bin kitty wallpapers keyring; do stow --no-folding -d "$repo/home" -t "$home" "$pkg"; done
dots() { HOME="$home" WAYLAND_DISPLAY="" "$home/.local/bin/dots" "$@"; }

# 1. Nothing changed.
check "fresh repo: status not empty-handed" eval 'dots status | grep -q "nothing"'
check "fresh repo: save did something" eval 'dots save </dev/null | grep -q "Nothing to save"'

# 2. New files: adopted only where they belong.
echo "map ctrl+t new_tab" >"$home/.config/kitty/keys.conf"          # new config: adopt
echo "#123456" >"$home/.config/kitty/colors.conf"                    # theme output: skip
echo "x" >"$home/.config/kitty/old.conf.bak"                         # backup: skip
echo "token=abc" >"$home/.config/kitty/discord-token"                # secret-looking: skip
printf '\177ELFbinary' >"$home/.local/bin/compiled"                  # program: skip
printf '#!/bin/sh\necho hi\n' >"$home/.local/bin/hello"               # new script: adopt
echo "new picture" >"$home/Pictures/Wallpapers/gruvbox/b.jpg"        # new wallpaper: adopt
mkdir -p "$home/.config/other"; echo x >"$home/.config/other/x.conf" # not managed: skip
echo x >"$home/.config/mimeapps.list"                                # shared folder: skip
echo x >"$home/.local/share/applications/webapp.desktop"             # app's own launcher: skip
echo x >"$home/.config/kitty/savedState.conf"                        # qimgv-style window state: skip
status=$(dots status)
for want in .config/kitty/keys.conf .local/bin/hello Pictures/Wallpapers/gruvbox/b.jpg; do
    check "status does not list new $want" grep -qF "~/$want" <<<"$status"
done
for unwanted in colors.conf old.conf.bak discord-token compiled other/x.conf mimeapps.list webapp.desktop savedState.conf; do
    check "status wants to adopt $unwanted" not grep -qF "$unwanted" <<<"$status"
done

# 3. Answering no saves nothing.
echo n | dots save >/dev/null
check "answering no moved a file" test ! -L "$home/.config/kitty/keys.conf"
check "answering no committed" test "$(git -C "$repo" rev-list --count HEAD)" -eq 1

# 4. Changing a linked file, then saving with yes: adopt, link, commit, push.
echo "font_size 14" >"$home/.config/kitty/kitty.conf"
out=$(echo y | dots save "my message")
check "save did not say it uploaded: $out" grep -q "Saved and uploaded" <<<"$out"
for f in .config/kitty/keys.conf .local/bin/hello Pictures/Wallpapers/gruvbox/b.jpg; do
    check "$f is not a link into the repo now" eval "[[ -L '$home/$f' && \$(readlink -f '$home/$f') == '$repo'/home/* ]]"
done
check "the new script lost its content" grep -q "echo hi" "$repo/home/bin/.local/bin/hello"
check "the new wallpaper is not in the wallpapers package" test -f "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/b.jpg"
check "the theme's colour file was moved" eval "[[ -f '$home/.config/kitty/colors.conf' && ! -L '$home/.config/kitty/colors.conf' ]]"
check "the compiled program was moved" eval "[[ ! -L '$home/.local/bin/compiled' ]]"
check "commit message not used" test "$(git -C "$repo" log -1 --format=%s)" = "my message"
check "commit not pushed" test "$(git -C "$work/github.git" rev-parse main)" = "$(git -C "$repo" rev-parse HEAD)"
check "the edit to kitty.conf was not committed" eval "git -C '$repo' show HEAD:home/kitty/.config/kitty/kitty.conf | grep -q 14"

# 4b. A file put straight into the repo gets its link on save.
echo "pic" >"$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/c.jpg"
echo y | dots save >/dev/null
check "a wallpaper added in the repo was not linked into ~" test -L "$home/Pictures/Wallpapers/gruvbox/c.jpg"

# 5. Undo, picking one of two changed files by number.
echo "font_size 99" >"$home/.config/kitty/kitty.conf"
echo "broken" >"$home/.config/kitty/theme.conf"
out=$(printf '2\n' | dots undo 2>&1)
check "undo did not put theme.conf back" grep -qx "include colors.conf" "$home/.config/kitty/theme.conf"
check "undo touched kitty.conf, which was not picked" grep -qx "font_size 99" "$home/.config/kitty/kitty.conf"
check "undo changed the link into a file" test -L "$home/.config/kitty/theme.conf"

# 6. Undo --all asks, then puts everything back, deleted files too.
rm "$home/.config/kitty/keys.conf"   # the link goes
rm "$repo/home/kitty/.config/kitty/keys.conf"   # and the file in the repo
echo n | dots undo --all >/dev/null
check "undo --all without yes changed something" grep -qx "font_size 99" "$home/.config/kitty/kitty.conf"
echo y | dots undo --all >/dev/null
check "undo --all did not restore kitty.conf" grep -qx "font_size 14" "$home/.config/kitty/kitty.conf"
check "undo --all did not bring back a deleted file" test -f "$repo/home/kitty/.config/kitty/keys.conf"
check "undo --all did not bring back the link" test -L "$home/.config/kitty/keys.conf"
check "nothing left to undo" eval 'dots undo | grep -q "Nothing to undo"'

# 6b. Deleting: a link deleted in ~ deletes the file from the repo; a file
#     deleted in the repo loses its link; other links are never touched.
rm "$home/Pictures/Wallpapers/gruvbox/b.jpg"                     # deleted in ~
rm "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/c.jpg"      # deleted in the repo
ln -s "$work/elsewhere.jpg" "$home/Pictures/Wallpapers/gruvbox/mine.jpg"   # not ours
mkdir -p "$repo/home/extra/.config/extra"; echo x >"$repo/home/extra/.config/extra/e.conf"
git -C "$repo" add -A && git -C "$repo" commit -q -m "a package never linked here"
status=$(dots status)
check "status does not say b.jpg was deleted in ~" grep -qF "~/Pictures/Wallpapers/gruvbox/b.jpg" <<<"$(sed -n '/Missing in ~/,$p' <<<"$status")"
check "status does not list the dead link to c.jpg" grep -qF "~/Pictures/Wallpapers/gruvbox/c.jpg" <<<"$(sed -n '/Links to files that are gone/,$p' <<<"$status")"
check "status takes an unlinked package for deletions" not grep -qF "e.conf" <<<"$status"
out=$(printf 'y\ny\n' | dots save)
check "save did not delete b.jpg from the repo" test ! -e "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/b.jpg"
check "b.jpg's deletion was not committed" not eval "git -C '$repo' ls-files | grep -q gruvbox/b.jpg"
check "c.jpg's dead link is still there" test ! -L "$home/Pictures/Wallpapers/gruvbox/c.jpg"
check "save did not say it removed the dead link" grep -qF "removed the dead link ~/Pictures/Wallpapers/gruvbox/c.jpg" <<<"$out"
check "a link that is not into the repo was removed" test -L "$home/Pictures/Wallpapers/gruvbox/mine.jpg"
check "the unlinked package lost a file" test -f "$repo/home/extra/.config/extra/e.conf"
check "a.jpg's link went too" test -L "$home/Pictures/Wallpapers/gruvbox/a.jpg"
rm "$home/Pictures/Wallpapers/gruvbox/mine.jpg"
# Answering no to the delete question links the file back instead.
rm "$home/.config/kitty/theme.conf"
out=$(printf 'y\nn\n' | dots save 2>&1)
check "no to deleting ended in an error: $out" not grep -q "dots:" <<<"$out"
check "no to deleting did not link theme.conf back" test -L "$home/.config/kitty/theme.conf"
check "no to deleting still deleted theme.conf" test -f "$repo/home/kitty/.config/kitty/theme.conf"

# 6c. Pull: changes made elsewhere (a second copy stands in for GitHub's
#     web editor or another PC) come down, get linked, and never overwrite
#     unsaved work.
other="$work/other"
git clone -q -b main "$work/github.git" "$other"
git -C "$other" config user.name o
git -C "$other" config user.email o@o
edit_elsewhere() {   # edit_elsewhere MESSAGE: commit and push what is in $other
    git -C "$other" add -A && git -C "$other" commit -q -m "$1" && git -C "$other" push -q
}
check "a clean repo did not start the pull tests" test -z "$(git -C "$repo" status --porcelain)"
out=$(dots pull)
check "pull with nothing new did not say so: $out" grep -q "Already up to date" <<<"$out"

echo "font_size 20" >"$other/home/kitty/.config/kitty/kitty.conf"
echo "map ctrl+w close_tab" >"$other/home/kitty/.config/kitty/tabs.conf"
git -C "$other" rm -q home/wallpapers/Pictures/Wallpapers/gruvbox/a.jpg
mkdir -p "$other/home/newapp/.config/newapp" "$other/packages"
echo "x = 1" >"$other/home/newapp/.config/newapp/newapp.conf"
printf 'kitty\nnewapp  # the new app\n' >"$other/packages/pacman.txt"
edit_elsewhere "Edited on GitHub"
git -C "$other" pull -q   # nothing; keeps $other in step for later edits
echo "font_size 30" >"$home/.config/kitty/kitty.conf"   # unsaved here
head_before=$(git -C "$repo" rev-parse HEAD)
out=$(dots pull)
check "pull over unsaved work did not refuse: $out" grep -q "not saved yet" <<<"$out"
check "pull over unsaved work moved the repo" test "$(git -C "$repo" rev-parse HEAD)" = "$head_before"
check "pull over unsaved work lost the edit" grep -qx "font_size 30" "$home/.config/kitty/kitty.conf"
dots undo --all <<<y >/dev/null
out=$(dots pull)
check "pull did not list the commit: $out" grep -q "Edited on GitHub" <<<"$out"
check "pull did not report kitty.conf changed" grep -qE "changed +~/.config/kitty/kitty.conf" <<<"$out"
check "pull did not report a.jpg deleted" grep -qE "deleted +~/Pictures/Wallpapers/gruvbox/a.jpg" <<<"$out"
check "pull did not bring the edit" grep -qx "font_size 20" "$home/.config/kitty/kitty.conf"
check "a new file from GitHub is not linked into ~" test -L "$home/.config/kitty/tabs.conf"
check "a new package from GitHub is not linked into ~" test -L "$home/.config/newapp/newapp.conf"
check "a file deleted on GitHub left a dead link" not test -L "$home/Pictures/Wallpapers/gruvbox/a.jpg"
check "pull did not say how to install the new app: $out" grep -qF "paru -S --needed kitty newapp" <<<"$out"
check "pull left the repo with changes" test -z "$(git -C "$repo" status --porcelain)"

# In a real terminal git shows long output through a pager (less). A PC
# without less got "cannot run less" from `dots pull` (2026-12-05), so dots
# must never start one. `script` gives dots a terminal; the pager is missing.
if command -v script >/dev/null; then
    echo "font_size 23" >"$other/home/kitty/.config/kitty/kitty.conf"
    edit_elsewhere "Edited in a terminal"
    git -C "$other" pull -q
    out=$(HOME="$home" WAYLAND_DISPLAY="" GIT_PAGER=no-such-pager \
        script -qec "$home/.local/bin/dots pull" /dev/null </dev/null 2>&1)
    check "pull in a terminal tried to start a pager: $out" not grep -q "pager" <<<"$out"
    check "pull in a terminal did not list the commit: $out" grep -q "Edited in a terminal" <<<"$out"
else
    echo "skip: script not installed (pager check)"
fi
check "kitty.conf stopped being a link" test -L "$home/.config/kitty/kitty.conf"

# A save here while GitHub moved on: save explains, pull joins and uploads.
echo "edited on GitHub" >"$other/home/kitty/.config/kitty/theme.conf"
edit_elsewhere "Theme edit on GitHub"
echo "font_size 21" >"$home/.config/kitty/kitty.conf"
out=$(echo y | dots save "Font here")
check "save behind GitHub did not point to pull: $out" grep -q "dots pull" <<<"$out"
out=$(dots pull)
check "pull did not join both saves: $out" eval "grep -qx 'font_size 21' '$home/.config/kitty/kitty.conf' && grep -qx 'edited on GitHub' '$home/.config/kitty/theme.conf'"
check "pull did not upload the save made here" test "$(git -C "$work/github.git" rev-parse main)" = "$(git -C "$repo" rev-parse HEAD)"

# The same line changed in both places: nothing changes, it says so.
git -C "$other" pull -q
echo "font_size 40" >"$other/home/kitty/.config/kitty/kitty.conf"
edit_elsewhere "Clash on GitHub"
echo "font_size 41" >"$home/.config/kitty/kitty.conf"
echo y | dots save "Clash here" >/dev/null
head_before=$(git -C "$repo" rev-parse HEAD)
out=$(dots pull)
check "a clash did not explain itself: $out" grep -q "same place" <<<"$out"
check "a clash moved the repo" test "$(git -C "$repo" rev-parse HEAD)" = "$head_before"
check "a clash left the repo half-joined" test -z "$(git -C "$repo" status --porcelain)"
check "a clash lost the edit here" grep -qx "font_size 41" "$home/.config/kitty/kitty.conf"
# Leave GitHub matching this PC for the offline test below.
git -C "$repo" push -q -f origin main

# An app wrote a real file over one of its links (seen 2026-12-04 with
# ~/.local/bin/mpd-discord-art), and GitHub then added a file to the same
# folder. Pull must not leave the new file unlinked, or the next save lists
# it as deleted in ~.
git -C "$other" fetch -q && git -C "$other" reset -q --hard origin/main
echo "real copy" >"$home/.config/kitty/theme.conf.tmp"
mv -f "$home/.config/kitty/theme.conf.tmp" "$home/.config/kitty/theme.conf"   # link -> real file
echo "new from GitHub" >"$other/home/kitty/.config/kitty/extra.conf"
edit_elsewhere "New kitty file on GitHub"
head_before=$(git -C "$repo" rev-parse HEAD)
out=$(dots pull)
check "pull over a real file where a link was did not refuse: $out" grep -q "not saved yet" <<<"$out"
check "pull did not name the real file: $out" grep -qF "~/.config/kitty/theme.conf" <<<"$out"
check "the refused pull moved the repo" test "$(git -C "$repo" rev-parse HEAD)" = "$head_before"
echo y | dots save "Adopt theme.conf" >/dev/null
out=$(dots pull)
check "pull after the save did not link the new file: $out" test -L "$home/.config/kitty/extra.conf"
check "the adopted file is a link again" test -L "$home/.config/kitty/theme.conf"
out=$(dots status)
check "a file from GitHub shows as missing in ~: $out" not grep -q "Missing in ~" <<<"$out"
git -C "$repo" push -q -f origin main

# 7. No network: committed locally, says so.
git -C "$repo" remote set-url origin "$work/nowhere.git"
echo "font_size 15" >"$home/.config/kitty/kitty.conf"
out=$(echo y | dots save)
check "offline save did not explain: $out" grep -q "uploading failed" <<<"$out"
check "offline save did not commit" test -z "$(git -C "$repo" status --porcelain)"

# 8. Study (~/Study, its own repo): pull brings it forward only as a plain
# step forward, never changes its files or history otherwise, and checks the
# `study` link. A fake Study repo and a fake "GitHub" for it.
git -C "$repo" remote set-url origin "$work/github.git"
git -C "$repo" push -q origin main 2>/dev/null
sgit() { git -C "$home/Study" "$@"; }
git init -q --bare -b main "$work/study.git"
git init -q -b main "$work/study-src"
printf '#!/usr/bin/env python3\nprint("study")\n' >"$work/study-src/study.py"
chmod +x "$work/study-src/study.py"
echo "# log" >"$work/study-src/reviews.log"
git -C "$work/study-src" -c user.name=t -c user.email=t@t add -A
git -C "$work/study-src" -c user.name=t -c user.email=t@t commit -q -m "Study start"
git -C "$work/study-src" push -q "$work/study.git" main
git clone -q "$work/study.git" "$home/Study"
git -C "$work/study-src" remote add origin "$work/study.git"
git -C "$work/study-src" fetch -q origin && git -C "$work/study-src" branch -q -u origin/main
study_elsewhere() {   # study_elsewhere MESSAGE: a change made on another device
    echo "$1" >>"$work/study-src/reviews.log"
    git -C "$work/study-src" -c user.name=t -c user.email=t@t commit -qam "$1"
    git -C "$work/study-src" push -q origin main
}
check "dotfiles not clean before the Study tests" test -z "$(git -C "$repo" status --porcelain)"

out=$(dots pull)
check "Study up to date not said: $out" grep -q "Study: already up to date" <<<"$out"
check "a good Study was complained about: $out" not grep -q "study.py is gone" <<<"$out"

study_elsewhere "Review: 3 cards"
out=$(dots pull)
check "Study change not brought in: $out" grep -q "Study: brought in 1 new change" <<<"$out"
check "Study commit not listed: $out" grep -q "Review: 3 cards" <<<"$out"
check "Study not at GitHub's version" test "$(sgit rev-parse HEAD)" = "$(git -C "$work/study.git" rev-parse main)"

# Unsaved study work: left alone, file untouched.
study_elsewhere "Review: 4 cards"
echo "my answer" >>"$home/Study/reviews.log"
head_before=$(sgit rev-parse HEAD)
out=$(dots pull)
check "Study with unsaved work not skipped: $out" grep -q "Study: left alone, it has changes" <<<"$out"
check "Study moved over unsaved work" test "$(sgit rev-parse HEAD)" = "$head_before"
check "Study unsaved work was changed" eval "tail -n1 '$home/Study/reviews.log' | grep -qx 'my answer'"
check "Study stash or commit made" test -z "$(sgit stash list)"
sgit checkout -q -- reviews.log

# A new untracked note counts as unsaved too.
echo "note" >"$home/Study/new-note.md"
out=$(dots pull)
check "Study with a new note not skipped: $out" grep -q "Study: left alone, it has changes" <<<"$out"
check "the new note was touched" test -f "$home/Study/new-note.md"
rm "$home/Study/new-note.md"

# Results committed here but not uploaded, while GitHub moved on: left alone
# (no merge, no rebase, no push); the study app joins them itself.
sgit -c user.name=t -c user.email=t@t commit -q --allow-empty -m "Review here"
head_before=$(sgit rev-parse HEAD)
github_before=$(git -C "$work/study.git" rev-parse main)
out=$(dots pull)
check "Study with unuploaded results not skipped: $out" grep -q "GitHub doesn't have yet" <<<"$out"
check "Study history was changed" test "$(sgit rev-parse HEAD)" = "$head_before"
check "Study was pushed by dots" test "$(git -C "$work/study.git" rev-parse main)" = "$github_before"
sgit reset -q --hard origin/main

# No network for Study: says so, dots pull itself still fine.
sgit remote set-url origin "$work/nowhere.git"
out=$(dots pull)
check "offline Study not explained: $out" grep -q "Study: could not reach GitHub" <<<"$out"
sgit remote set-url origin "$work/study.git"

# Not on a branch: left alone.
sgit checkout -q --detach
head_before=$(sgit rev-parse HEAD)
out=$(dots pull)
check "detached Study not skipped: $out" grep -q "not on a branch" <<<"$out"
check "detached Study moved" test "$(sgit rev-parse HEAD)" = "$head_before"
sgit checkout -q main
dots pull >/dev/null

# A refused dotfiles pull still updates Study, and keeps its failure code.
study_elsewhere "Review: 5 cards"
echo "font_size 31" >"$home/.config/kitty/kitty.conf"
out=$(dots pull); code=$?
check "refused dotfiles pull did not fail" test "$code" -ne 0
check "Study not updated after a refused dotfiles pull: $out" grep -q "Study: brought in" <<<"$out"
git -C "$repo" checkout -q -- .

# study.py gone: reported (the `study` command runs it), nothing changed.
mv "$home/Study/study.py" "$home/Study/moved.py"
out=$(dots pull)
check "a missing study.py not reported: $out" grep -q "study.py is gone" <<<"$out"
check "dots put study.py back itself" test ! -e "$home/Study/study.py"
mv "$home/Study/moved.py" "$home/Study/study.py"

# No ~/Study at all: nothing about Study is said.
mv "$home/Study" "$work/Study-away"
out=$(dots pull)
check "Study talked about without ~/Study: $out" not grep -q "Study" <<<"$out"
mv "$work/Study-away" "$home/Study"

# 9. Names with spaces and accents. git puts such names in quotes in its
# status list, and `dots undo` then asked git for a file called
# '"home/.../my theme.conf"', which does not exist (fixed 2026-12-19).
git -C "$other" fetch -q && git -C "$other" reset -q --hard origin/main
check "dotfiles not clean before the names tests" test -z "$(git -C "$repo" status --porcelain)"
echo "background #000000" >"$home/.config/kitty/my theme.conf"
echo "x" >"$home/.config/kitty/café.conf"
status=$(dots status)
check "status does not list a new name with a space: $status" grep -qF "~/.config/kitty/my theme.conf" <<<"$status"
check "status does not list a new name with an accent: $status" grep -qF "~/.config/kitty/café.conf" <<<"$status"
echo y | dots save "Names" >/dev/null
check "a name with a space was not adopted" test -L "$home/.config/kitty/my theme.conf"
check "a name with an accent was not adopted" test -L "$home/.config/kitty/café.conf"
check "the names were not committed" eval "git -C '$repo' ls-files -z | tr '\0' '\n' | grep -qx 'home/kitty/.config/kitty/my theme.conf'"
echo "background #ffffff" >"$home/.config/kitty/my theme.conf"
echo "y" >"$home/.config/kitty/café.conf"
status=$(dots status)
check "status quotes or mangles a changed name: $status" grep -qE '^  changed   ~/.config/kitty/my theme.conf$' <<<"$status"
check "status shows an accent as a code: $status" grep -qE '^  changed   ~/.config/kitty/café.conf$' <<<"$status"
out=$(printf '1 2\n' | dots undo 2>&1)
check "undo failed on names with a space or accent: $out" not grep -q "dots:" <<<"$out"
check "undo did not put the name with a space back" grep -qx "background #000000" "$home/.config/kitty/my theme.conf"
check "undo did not put the name with an accent back" grep -qx "x" "$home/.config/kitty/café.conf"
check "undo changed the spaced link into a file" test -L "$home/.config/kitty/my theme.conf"
# Deleting one in ~ deletes it from the repo too.
rm "$home/.config/kitty/my theme.conf"
out=$(printf 'y\ny\n' | dots save 2>&1)
check "a deleted name with a space stayed in the repo: $out" test ! -e "$repo/home/kitty/.config/kitty/my theme.conf"
check "the café link went with it" test -L "$home/.config/kitty/café.conf"
# One added on GitHub gets its link on pull.
git -C "$other" fetch -q && git -C "$other" reset -q --hard origin/main
echo "z" >"$other/home/kitty/.config/kitty/tab bar.conf"
edit_elsewhere "Spaced name on GitHub"
out=$(dots pull)
check "pull did not link a name with a space: $out" test -L "$home/.config/kitty/tab bar.conf"
check "pull showed the name in quotes: $out" grep -qE '^  new +~/.config/kitty/tab bar.conf$' <<<"$out"

# 10. A whole package folder deleted in the repo: its links go, nothing else.
# Before 2026-12-19 save stopped with "stow could not link newapp".
check "newapp was not linked before the test" test -L "$home/.config/newapp/newapp.conf"
rm -r "$repo/home/newapp"
echo "mine" >"$home/.config/newapp/notes.txt"   # the app's own file, not ours
out=$(dots status)
check "status does not list the dead newapp link: $out" grep -qF "~/.config/newapp/newapp.conf" <<<"$out"
out=$(echo y | dots save 2>&1)
check "save stopped over a package folder deleted whole: $out" not grep -q "dots:" <<<"$out"
check "the dead newapp link is still there" not test -L "$home/.config/newapp/newapp.conf"
check "a file of the app's own next to it was removed" test -f "$home/.config/newapp/notes.txt"
check "kitty's links went too" test -L "$home/.config/kitty/kitty.conf"

# 11. Pull where a real file the repo never had (one dots skips, like a
# log) sits where GitHub adds a file: it says so and never overwrites it.
git -C "$other" fetch -q && git -C "$other" reset -q --hard origin/main
echo "my own log" >"$home/.config/kitty/session.log"
echo "from GitHub" >"$other/home/kitty/.config/kitty/session.log"
edit_elsewhere "Log file on GitHub"
out=$(dots pull 2>&1)
check "pull did not say kitty could not be linked: $out" grep -q "COULD NOT LINK kitty" <<<"$out"
check "pull overwrote a real file in ~" grep -qx "my own log" "$home/.config/kitty/session.log"
check "pull broke kitty's other links" test -L "$home/.config/kitty/kitty.conf"
rm "$home/.config/kitty/session.log"
stow --no-folding -d "$repo/home" -t "$home" --restow kitty

# 12. Save records the installed apps in packages/my-pc.txt; the installer's
# own lists stay as they are. pacman is a fake here.
echo y | dots save >/dev/null 2>&1
mkdir -p "$work/pac"
cat >"$work/pac/pacman" <<'EOF'
#!/bin/sh
[ "$PACFAIL" = 1 ] && exit 1
case "$1" in -Qqen) printf 'kitty\ntryme\n' ;; -Qqem) echo ox-bin ;; esac
EOF
chmod +x "$work/pac/pacman"
pdots() { PATH="$work/pac:$PATH" dots "$@"; }
mine="$repo/packages/my-pc.txt"
installer=$(cat "$repo/packages/pacman.txt")
echo y | pdots save >/dev/null 2>&1
check "save did not record the installed apps" test "$(grep -v '^#' "$mine" | xargs)" = "kitty tryme ox-bin"
check "my-pc.txt was not committed" git -C "$repo" ls-files --error-unmatch packages/my-pc.txt >/dev/null
check "save changed the installer's list" test "$(cat "$repo/packages/pacman.txt")" = "$installer"
check "same apps: save found something to do" eval 'pdots save </dev/null | grep -q "Nothing to save"'
check "pacman failing emptied the list" eval 'PACFAIL=1 pdots save </dev/null | grep -q "Nothing to save"'
sed -i 's/tryme/other/' "$work/pac/pacman"
echo n | pdots save >/dev/null 2>&1
check "answering no left my-pc.txt changed (dots pull would refuse)" test -z "$(git -C "$repo" status --porcelain)"

# An app replaces the link of a file that sits right in ~/.config (choosing a
# default app does this to mimeapps.list) or of a launcher with its own file.
mkdir -p "$repo/home/xdg/.config"
echo "image/png=qimgv.desktop" >"$repo/home/xdg/.config/mimeapps.list"
rm -f "$home/.config/mimeapps.list"
stow --no-folding -d "$repo/home" -t "$home" xdg
echo y | dots save >/dev/null 2>&1
check "linked mimeapps.list listed as replaced" not grep -q mimeapps <(dots status)
rm "$home/.config/mimeapps.list"
echo "image/png=other.desktop" >"$home/.config/mimeapps.list"
rm "$home/.local/share/applications/proton-pass.desktop"
echo "[Desktop Entry] mine" >"$home/.local/share/applications/proton-pass.desktop"
check "status misses a replaced ~/.config file" test "$(dots status | grep -c mimeapps)" -eq 1
check "status misses a replaced launcher" grep -q proton-pass <(dots status)
check "pull does not stop for a replaced file" grep -q "Nothing was changed" <(dots pull)
echo y | dots save >/dev/null 2>&1
check "save did not link the replaced file again" test -L "$home/.config/mimeapps.list"
check "save lost the app's version" grep -q other.desktop "$repo/home/xdg/.config/mimeapps.list"
check "save left something unsaved" test -z "$(git -C "$repo" status --porcelain)"
check "a file the repo never had is adopted" not grep -q webapp <(git -C "$repo" ls-files)

if command -v shellcheck >/dev/null; then
    check "shellcheck found problems" shellcheck "$real_repo/home/bin/.local/bin/dots"
else
    echo "skip: shellcheck not installed"
fi

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
