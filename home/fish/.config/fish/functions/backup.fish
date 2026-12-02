function backup --description 'Save and upload your config changes (the dotfiles repo)'
    # With stow, your live configs ARE the files in the repo, so a backup is
    # just: commit what changed and push it to GitHub.
    set -l repo $HOME/mango-dotfiles
    if not test -d $repo/.git
        printf 'backup: no repo at %s\n' $repo >&2
        return 1
    end
    set -l changes (git -C $repo status --short)
    if test (count $changes) -eq 0
        printf 'backup: nothing changed since the last backup.\n'
        return 0
    end
    printf '%s\n' $changes
    printf 'Save and upload these changes? [y/N] '
    read -l answer
    switch (string lower -- $answer)
        case y yes
            set -l message "Backup "(date '+%Y-%m-%d %H:%M')
            if set -q argv[1]
                set message "$argv"
            end
            git -C $repo add -A
            and git -C $repo commit -q -m "$message"
            and git -C $repo push -q
            and printf 'backup: saved and uploaded.\n'
        case '*'
            printf 'backup: cancelled; nothing was saved.\n'
    end
end
