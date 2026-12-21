# Traditional command shortcuts. These are functions rather than
# abbreviations so the shortcut itself stays in the command line and history.
# $argv forwards every argument unchanged.

function f --description 'Run fastfetch'
    fastfetch $argv
end

# s: install with paru, then add each new name to the repo's package lists
# (aur.txt for AUR packages, pacman.txt for the rest), so a fresh install
# brings it back. The mirror of r below. Names already listed, flags, and
# names that aren't an installed package (groups like `plasma`) are skipped.
# `dots save` uploads the change.
function s --description 'Install packages with paru and add them to the package lists'
    paru -S $argv; or return
    set -l dir ~/mango-dotfiles/packages
    test -d $dir; or return 0
    for name in $argv
        string match -q -- '-*' $name; and continue
        pacman -Qq -- $name >/dev/null 2>&1; or continue
        cat $dir/pacman.txt $dir/aur.txt 2>/dev/null | grep -qE "^$name([[:space:]]|\$)"; and continue
        set -l list pacman.txt
        pacman -Qqm -- $name >/dev/null 2>&1; and set list aur.txt
        echo $name >>$dir/$list
        echo "Added $name to $list"
    end
end

function syu --description 'Upgrade the system with paru'
    paru -Syu $argv
end

# r: remove packages and what came with them. -R removes, -s also removes
# dependencies nothing else needs any more, -n also deletes the package's
# saved system settings (the .pacsave copies pacman would otherwise keep in
# /etc). Your own settings in ~ (~/.config/APP) are never touched by pacman.
# Then the names come out of the repo's package lists too, so a reinstall
# doesn't bring them back (`dots save` uploads that).
function r --description 'Remove packages, their unneeded dependencies and saved settings'
    paru -Rns $argv; or return
    set -l lists ~/mango-dotfiles/packages/pacman.txt ~/mango-dotfiles/packages/aur.txt
    for name in $argv
        string match -q -- '-*' $name; and continue
        for list in $lists
            if test -f $list; and grep -qE "^$name([[:space:]]|\$)" $list
                sed -i -E "/^$name([[:space:]]|\$)/d" $list
                echo "Removed $name from "(path basename $list)
            end
        end
    end
end

# rf and sf: search lists for removing and installing. Each row is
# "repo name version". Type to filter, Tab picks several, Ctrl-R steps
# through the repos (core, extra, aur, all...), the right pane shows details
# of the highlighted one, Enter hands the picked ones to r or s. paru then
# runs in the same window (it asks for your password there and lists what it
# will do), you press Enter, and the list comes back up to date. Esc leaves.
# fzf can't show a password box itself; sudo remembers your password for
# about 5 minutes, so the next one in a row usually doesn't ask.

# The fzf window both share: __pkg_pick QUERY Remove|Install PREVIEW, rows on stdin,
# picked names out. Ctrl-R only changes the search text: "^aur " in front
# means "rows starting with aur" (you can type that yourself too), so what
# you typed and picked stays. The repos are the ones switched on in
# /etc/pacman.conf, plus aur.
function __pkg_pick
    set -l repos (pacman-conf --repo-list) aur
    # Small sh script, run by fzf on Ctrl-R: take the current "^repo " off
    # the search and put the next one on (after the last: none, so all).
    set -l next_repo 'text=$FZF_QUERY; set -- '"$repos"'; next=$1
        for repo in "$@"; do
            shift
            case "$text " in "^$repo "*) text=${text#"^$repo"}; text=${text# }; next=$1; break ;; esac
        done
        printf "%s\n" "${next:+^$next }$text"'
    fzf --multi --query "$argv[1]" --with-shell 'sh -c' \
        --header "$argv[2]: type to search"\n"Tab: pick   Enter: "(string lower $argv[2])" picked   Ctrl-R: next repo   Esc: leave" \
        --bind "ctrl-r:transform-query:$next_repo" \
        --preview "$argv[3]" | string split -f2 ' '
end

# rf ("remove, find"): every package you installed yourself (pacman -Qe:
# official and AUR, not the dependencies they pulled in). pacman -Sl says
# which repo each one is in; not in any means it came from the AUR (or was
# built by hand). `rf disc` starts with "disc" typed in.
function rf --description 'Search your installed packages and remove the picked ones with r'
    set -l query "$argv"
    while true
        # -Sl rows are "repo name version", -Qe rows only "name version".
        set -l picked (begin; pacman -Sl; pacman -Qe; end \
            | awk 'NF > 2 { if (!($2 in repo)) repo[$2] = $1; next }
                   { print ($1 in repo ? repo[$1] : "aur"), $1, $2 }' \
            | __pkg_pick "$query" Remove 'pacman -Qi {2}')
        test -n "$picked"; or return 0
        r $picked
        read -P 'Press Enter to go back to the list ' -l answer; or return 0
        set query ''
    end
end

# sf ("search, find"): every package in the official repos and the AUR
# (paru -Sl: repo, name, version, [installed]). Installs with s, so new
# names land in the package lists. paru has no versions for AUR rows (it
# prints "unknown-version"), so they are filled in from __aur_versions.
function sf --description 'Search the official repos and the AUR and install the picked ones with s'
    set -l query "$argv"
    set -l versions (__aur_versions)
    while true
        set -l picked (paru -Sl \
            | awk -v file="$versions" '
                BEGIN { while ((getline line < file) > 0) { split(line, a, " "); version[a[1]] = a[2] } }
                $3 == "unknown-version" && ($2 in version) { $3 = version[$2] }
                { print }' \
            | __pkg_pick "$query" Install 'paru -Si {2}')
        test -n "$picked"; or return 0
        s $picked
        read -P 'Press Enter to go back to the list ' -l answer; or return 0
        set query ''
    end
end

# Prints the path of a "name version" list of the whole AUR. The AUR puts
# all of it in one file, so this is one download, at most once a day, and no
# lookup per package. If the download fails, the old list stays in use (or
# there is none, and sf just shows "unknown-version" again).
function __aur_versions
    set -l list ~/.cache/sf/aur-versions
    echo $list
    test -n "$(find $list -mmin -1440 2>/dev/null)"; and return
    mkdir -p (path dirname $list)
    echo 'Getting the AUR version list (once a day)...' >&2
    curl -sSfL --connect-timeout 5 --max-time 60 https://aur.archlinux.org/packages-meta-v1.json.gz \
        | gzip -dc \
        | sed -nE 's/^\{"ID":[0-9]+,"Name":"([^"]+)","PackageBaseID":[0-9]+,"PackageBase":"[^"]+","Version":"([^"]+)".*/\1 \2/p' >$list.new
    # Only a complete download replaces the old list.
    if test "$pipestatus" = '0 0 0' -a -s $list.new
        mv $list.new $list
    else
        rm -f $list.new
    end
end

function c --description 'Clear the terminal'
    clear $argv
end

# cc: free disk space taken by package caches (see ~/.local/bin/cache-clean).
# Note: "cc" is normally the name of the C compiler. This shortcut only
# exists in your own fish terminal; programs that build software (makepkg,
# paru) still find the real compiler, so AUR builds are unaffected.
function cc --description 'Clean package caches (cache-clean)'
    cache-clean $argv
end
