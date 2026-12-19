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

# ~/.local/bin (theme, bar-layout, folder-sync) is added by conf.d/local-bin.fish.
# Mango's own scripts (night-light, caffeine) also work as plain commands:
if test -d $HOME/.config/mango/cli
    fish_add_path --path --prepend --move $HOME/.config/mango/cli
end

if command -q starship
    starship init fish | source
end
if command -q zoxide
    zoxide init fish | source
end

# Fish saves history immediately, shares it across sessions, and removes
# duplicate entries by default. Existing Zsh history is deliberately untouched.
