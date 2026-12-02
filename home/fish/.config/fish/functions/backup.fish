function backup --description 'Save and upload your config changes (same as: dots save)'
    # Kept so the old habit still works; `dots` does the real work.
    dots save $argv
end
