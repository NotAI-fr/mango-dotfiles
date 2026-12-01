function backup --description 'Snapshot and publish the live configuration'
    set -l config_home $HOME/.config
    if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"
        set config_home $XDG_CONFIG_HOME
    end
    set -l helper $config_home/mango/cli/backup
    if not test -x $helper
        printf 'backup: installed helper not found or not executable: %s\n' $helper >&2
        return 1
    end
    command $helper --publish $argv
end
