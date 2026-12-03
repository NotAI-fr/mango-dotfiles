# Start Mango when you log in on the first text screen (tty1).
# The normal way in is the ly login screen (on tty2, picks the "Mango"
# session). This file is the spare: if ly ever breaks, Ctrl+Alt+F1, type your
# name and password, and this starts the desktop. The other text screens
# (Ctrl+Alt+F3 and so on) stay plain logins, handy if Mango won't start.
#
# Mango's messages go to ~/.cache/mango.log. Quitting Mango logs you out.

if status is-login; and test -z "$WAYLAND_DISPLAY"; and test "$XDG_VTNR" = 1
    # Tell apps and the desktop portal which desktop this is. The portal then
    # reads ~/.config/xdg-desktop-portal/mango-portals.conf.
    set -gx XDG_CURRENT_DESKTOP mango
    set -gx XDG_SESSION_DESKTOP mango
    set -gx XDG_SESSION_TYPE wayland
    mkdir -p ~/.cache
    exec mango >~/.cache/mango.log 2>&1
end
