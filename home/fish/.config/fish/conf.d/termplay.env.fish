# Rust's cargo tools (termplay and others). Only if Rust is installed, so a
# fresh install without it starts fish without an error.
if test -f "$HOME/.cargo/env.fish"
    source "$HOME/.cargo/env.fish"
end
