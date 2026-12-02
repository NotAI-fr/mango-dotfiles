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

function r --description 'Remove packages with paru'
    paru -Rs $argv
end

function c --description 'Clear the terminal'
    clear $argv
end
