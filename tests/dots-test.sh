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
    "$repo/home/wallpapers/Pictures/Wallpapers/gruvbox" "$repo/themes/templates/.config/kitty" "$home"
cp "$real_repo/home/bin/.local/bin/dots" "$repo/home/bin/.local/bin/dots"
echo "font_size 12" >"$repo/home/kitty/.config/kitty/kitty.conf"
echo "include colors.conf" >"$repo/home/kitty/.config/kitty/theme.conf"
echo "picture" >"$repo/home/wallpapers/Pictures/Wallpapers/gruvbox/a.jpg"
echo "{{colors.primary.default.hex}}" >"$repo/themes/templates/.config/kitty/colors.conf"
git init -q -b main "$repo"
git -C "$repo" -c user.name=t -c user.email=t@t add -A
git -C "$repo" -c user.name=t -c user.email=t@t commit -q -m start
git init -q --bare "$work/github.git"
git -C "$repo" remote add origin "$work/github.git"
git -C "$repo" push -q -u origin main
git -C "$repo" config user.name t
git -C "$repo" config user.email t@t
for pkg in bin kitty wallpapers; do stow --no-folding -d "$repo/home" -t "$home" "$pkg"; done
dots() { HOME="$home" "$home/.local/bin/dots" "$@"; }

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
status=$(dots status)
for want in .config/kitty/keys.conf .local/bin/hello Pictures/Wallpapers/gruvbox/b.jpg; do
    check "status does not list new $want" grep -qF "~/$want" <<<"$status"
done
for unwanted in colors.conf old.conf.bak discord-token compiled other/x.conf mimeapps.list; do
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

# 7. No network: committed locally, says so.
git -C "$repo" remote set-url origin "$work/nowhere.git"
echo "font_size 15" >"$home/.config/kitty/kitty.conf"
out=$(echo y | dots save)
check "offline save did not explain: $out" grep -q "uploading failed" <<<"$out"
check "offline save did not commit" test -z "$(git -C "$repo" status --porcelain)"

if command -v shellcheck >/dev/null; then
    check "shellcheck found problems" shellcheck "$real_repo/home/bin/.local/bin/dots"
else
    echo "skip: shellcheck not installed"
fi

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
