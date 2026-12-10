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

function ss --description 'Search for packages with paru'
    paru -Ss $argv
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

# rf and sf: search lists for removing and installing. Type to filter,
# Tab picks several, the right pane shows details of the highlighted one,
# Enter hands the picked ones to r or s. paru then runs in the same
# window (it asks for your password there and lists what it will do), you
# press Enter, and the list comes back up to date. Esc leaves.
# fzf can't show a password box itself; sudo remembers your password for
# about 5 minutes, so the next one in a row usually doesn't ask.

# rf ("remove, find"): every package you installed yourself (pacman -Qqe:
# official and AUR, not the dependencies they pulled in). `rf disc` starts
# with "disc" typed in.
function rf --description 'Search your installed packages and remove the picked ones with r'
    set -l query "$argv"
    while true
        set -l picked (pacman -Qqe | fzf --multi --query "$query" \
            --header 'Remove   Type to search   Tab: pick   Enter: remove picked   Esc: leave' \
            --preview 'pacman -Qi {}')
        test -n "$picked"; or return 0
        r $picked
        read -P 'Press Enter to go back to the list ' -l answer; or return 0
        set query ''
    end
end

# sf ("search, find"): every package in the official repos and the AUR
# (paru -Sl: repo, name, version, [installed]). Installs with s, so new
# names land in the package lists.
function sf --description 'Search the official repos and the AUR and install the picked ones with s'
    set -l query "$argv"
    while true
        set -l picked (paru -Sl | fzf --multi --query "$query" \
            --header 'Install   Type to search   Tab: pick   Enter: install picked   Esc: leave' \
            --preview 'paru -Si {2}')
        test -n "$picked"; or return 0
        s (string split -f2 ' ' -- $picked)
        read -P 'Press Enter to go back to the list ' -l answer; or return 0
        set query ''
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
