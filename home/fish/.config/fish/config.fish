# MangoWC Fish startup. Keep this file small; shortcuts live in
# conf.d/mango-shortcuts.fish.

# Disable Fish's default welcome greeting.
set -g fish_greeting

# Rust's cargo tools (termplay and others), only if Rust is installed.
if not contains -- $HOME/.cargo/bin $PATH
    if test -f $HOME/.cargo/env.fish
        source $HOME/.cargo/env.fish
    else if test -d $HOME/.cargo/bin
        fish_add_path --path --prepend $HOME/.cargo/bin
    end
end

# Remove duplicate PATH entries inherited from the session.
set -l deduped_path
for entry in $PATH
    if not contains -- $entry $deduped_path
        set -a deduped_path $entry
    end
end
set -gx PATH $deduped_path

# lazygit reads its settings, then the colours `theme` writes for it.
set -gx LG_CONFIG_FILE $HOME/.config/lazygit/config.yml,$HOME/.config/lazygit/theme.yml

# ~/.local/bin (theme, bar-layout, folder-sync) is added by conf.d/local-bin.fish.
# Mango's own scripts (night-light, caffeine) also work as plain commands:
if test -d $HOME/.config/mango/cli
    fish_add_path --path --prepend --move $HOME/.config/mango/cli
end

# starship (the prompt) and zoxide (`z`) each print a setup script for fish.
# Running them on every new terminal costs two extra programs, which is
# noticeable on this dual-core, so the scripts are saved in ~/.cache/fish and
# only made again when the program is updated. Each saved script gets its
# program's date, so any other date means an update ("newer" would miss some:
# a package's files are dated when it was built, not when it was installed).
function __mango_cached_init --argument-names name
    set -l bin (command -s $name); or return
    set -l cache ~/.cache/fish/$name-init.fish
    if not test -s $cache; or test (path mtime $bin) -ne (path mtime $cache)
        mkdir -p ~/.cache/fish
        # starship's short init runs starship again; --print-full-init does not.
        switch $name
            case starship
                starship init fish --print-full-init >$cache
            case '*'
                $name init fish >$cache
        end
        touch -r $bin $cache
    end
    source $cache
end
__mango_cached_init starship
__mango_cached_init zoxide
functions -e __mango_cached_init

# Fish saves history immediately, shares it across sessions, and removes
# duplicate entries by default. Existing Zsh history is deliberately untouched.
