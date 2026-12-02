# MangoWC Fish startup. Keep this file small; reusable commands live in
# functions/ and simple shortcuts in conf.d/mango-shortcuts.fish.

# Disable Fish's default welcome greeting.
set -g fish_greeting

# Cargo may already be initialized by conf.d/termplay.env.fish, which Fish
# sources before this file. Only fall back when Cargo is not on PATH yet.
if not contains -- $HOME/.cargo/bin $PATH
    if test -f $HOME/.cargo/env.fish
        source $HOME/.cargo/env.fish
    else if test -d $HOME/.cargo/bin
        fish_add_path --path --prepend $HOME/.cargo/bin
    end
end

# Remove duplicate PATH entries inherited from the session. Add the Mango
# runtime before system paths. The runtime contains the `mango` CLI, which
# intentionally shadows /usr/sbin/mango in interactive Fish; the graphical
# session still starts the packaged compositor itself.
set -l config_home $HOME/.config
if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"
    set config_home $XDG_CONFIG_HOME
end

set -l deduped_path
for entry in $PATH
    if not contains -- $entry $deduped_path
        set -a deduped_path $entry
    end
end
set -gx PATH $deduped_path

if test -d $HOME/.local/bin
    fish_add_path --path --prepend $HOME/.local/bin
end
if test -d $config_home/mango/cli
    fish_add_path --path --prepend --move $config_home/mango/cli
end

if command -q starship
    starship init fish | source
end
if command -q zoxide
    zoxide init fish | source
end

# Fish saves history immediately, shares it across sessions, and removes
# duplicate entries by default. Existing Zsh history is deliberately untouched.
