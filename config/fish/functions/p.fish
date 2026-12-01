function p --description 'Preview and remove old cached package versions'
    if not command -q paccache
        printf 'p: paccache is not installed; nothing was changed.\n' >&2
        return 127
    end
    if not command -q pacman
        printf 'p: pacman is not available; nothing was changed.\n' >&2
        return 127
    end

    set -l installed (command pacman -Qq)
    set -l list_status $status
    if test $list_status -ne 0
        printf 'p: could not list installed packages; nothing was changed.\n' >&2
        return $list_status
    end
    if test (count $installed) -eq 0
        printf 'p: no installed packages found; nothing was changed.\n'
        return 0
    end

    printf 'Previewing cached versions older than the newest three per installed package...\n'
    set -l preview (command paccache -d -k 3 -- $installed 2>&1)
    set -l preview_status $status
    if test $preview_status -ne 0
        printf '%s\n' $preview >&2
        printf 'p: paccache preview failed; nothing was changed.\n' >&2
        return $preview_status
    end
    printf '%s\n' $preview
    if string match -q '*no candidate packages found*' -- $preview
        printf 'p: no cached versions need cleaning.\n'
        return 0
    end

    printf 'Remove these cached versions? [y/N] '
    read -l answer
    switch (string lower -- $answer)
        case y yes
            if command paccache -r -k 3 -- $installed
                printf 'p: cache cleanup completed.\n'
            else
                printf 'p: cache cleanup failed; review the output above.\n' >&2
                return 1
            end
        case '*'
            printf 'p: cancelled; nothing was removed.\n'
    end
end
