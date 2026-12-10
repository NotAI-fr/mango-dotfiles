# Traditional command shortcuts. These are functions rather than
# abbreviations so the shortcut itself stays in the command line and history.
# $argv forwards every argument unchanged.

function f --description 'Run fastfetch'
    fastfetch $argv
end

function s --description 'Install packages with paru'
    paru -S $argv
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

# rf: "remove, find". A search list of every package you installed yourself
# (pacman -Qqe: official and AUR, not the dependencies they pulled in).
# Type to filter, Tab picks several, the right pane shows `pacman -Qi` for
# the highlighted one, Enter removes the picked ones with r above (same
# paru -Rns, same package-list cleanup). paru still lists them and asks
# [Y/n] before anything goes. `rf disc` starts with "disc" typed in.
function rf --description 'Search your installed packages and remove the picked ones with r'
    set -l picked (pacman -Qqe | fzf --multi --query "$argv" \
        --header 'Type to search   Tab: pick   Enter: remove picked   Esc: cancel' \
        --preview 'pacman -Qi {}')
    test -n "$picked"; or return
    r $picked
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
