#!/usr/bin/env bash
# Checks pick-file (home/bin/.local/bin/pick-file) against a pretend desktop
# portal on a private D-Bus: the fake answers OpenFile like the real
# xdg-desktop-portal does (a Request object, then a Response signal) and
# writes down what it was asked. No window opens.
# Run from anywhere:  bash tests/pick-file-test.sh   (needs dbus-daemon and python-gobject)
# Passing here does NOT prove Luciole opens on the real desktop.

set -uo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
pick="$repo/home/bin/.local/bin/pick-file"
work=$(mktemp -d)

# A python that has Gio (the PC's python3; some test boxes only have it in one version).
py=""
for p in python3 python3.13 python3.12 python3.11; do
    if command -v "$p" >/dev/null && "$p" -c 'import gi; gi.require_version("Gio", "2.0"); from gi.repository import Gio' 2>/dev/null; then
        py=$p; break
    fi
done
if [[ -z $py ]] || ! command -v dbus-daemon >/dev/null; then
    echo "skip: needs dbus-daemon and python-gobject"; rm -rf "$work"; exit 0
fi

passes=0
failures=0
not() { ! "$@"; }
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}

cat >"$work/portal.py" <<'EOF'
import os, sys
from gi.repository import Gio, GLib
XML = """<node><interface name="org.freedesktop.portal.FileChooser">
<method name="OpenFile"><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method></interface></node>"""
log = sys.argv[1]
def call(conn, sender, path, iface, method, params, inv):
    parent, title, options = params.unpack()
    handle = "/org/freedesktop/portal/desktop/request/%s/%s" % (sender[1:].replace(".", "_"), options["handle_token"])
    with open(log, "a") as f:
        f.write("title=%s\n" % title)
        for k in sorted(options):
            v = options[k]
            if k == "current_folder":
                v = bytes(v).rstrip(b"\0").decode()
            f.write("%s=%r\n" % (k, v))
    inv.return_value(GLib.Variant("(o)", (handle,)))
    code = int(os.environ.get("FAKE_CODE", "0"))
    uris = [os.environ["FAKE_URI"]] if code == 0 else []
    def respond():
        conn.emit_signal(None, handle, "org.freedesktop.portal.Request", "Response",
                         GLib.Variant("(ua{sv})", (code, {"uris": GLib.Variant("as", uris)})))
        return False
    GLib.timeout_add(100, respond)
def got_bus(conn, name):
    conn.register_object("/org/freedesktop/portal/desktop", Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], call)
Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.portal.Desktop", 0, got_bus, None, None)
GLib.MainLoop().run()
EOF

bus_info=$(dbus-daemon --session --fork --print-address=1 --print-pid=1)
export DBUS_SESSION_BUS_ADDRESS=${bus_info%%$'\n'*}
bus_pid=${bus_info##*$'\n'}
trap 'kill "$bus_pid" "${portal_pid:-}" 2>/dev/null; rm -rf "$work"' EXIT

# Before the portal exists: exit 2 (scripts then ask in the terminal).
"$py" "$pick" >/dev/null 2>"$work/err"
check "no portal: exits 2" test $? -eq 2
check "no portal: says so" grep -q "portal didn't answer" "$work/err"
DBUS_SESSION_BUS_ADDRESS=unix:path=/nonexistent "$py" "$pick" >/dev/null 2>&1
check "no session bus: exits 2" test $? -eq 2

FAKE_URI="file://$work/My%20Games/setup.exe" "$py" "$work/portal.py" "$work/asked" &
portal_pid=$!
for _ in $(seq 50); do
    gdbus introspect --session --dest org.freedesktop.portal.Desktop --object-path /org/freedesktop/portal/desktop >/dev/null 2>&1 && break
    sleep 0.1
done

mkdir -p "$work/Downloads"
out=$(FAKE_URI="file://$work/My%20Games/setup.exe" timeout 10 "$py" "$pick" --title "Pick the installer" \
    --folder "$work/Downloads" --filter "Windows programs:*.exe")
check "chosen: exits 0" test $? -eq 0
check "chosen: prints the path, %20 decoded" test "$out" = "$work/My Games/setup.exe"
check "asked: title" grep -qx "title=Pick the installer" "$work/asked"
check "asked: start folder" grep -qxF "current_folder='$work/Downloads'" "$work/asked"
check "asked: exe filter ignores case" grep -qF "('Windows programs', [(0, '*.exe'), (0, '*.EXE')])" "$work/asked"
check "asked: All files offered too" grep -qF "('All files', [(0, '*')])" "$work/asked"
check "asked: a file, not a folder" not grep -q "^directory=" "$work/asked"

: >"$work/asked"
FAKE_URI="file://$work" timeout 10 "$py" "$pick" --directory >/dev/null
check "folder mode: asks for a directory" grep -qx "directory=True" "$work/asked"

kill "$portal_pid"; wait "$portal_pid" 2>/dev/null
FAKE_CODE=1 "$py" "$work/portal.py" "$work/asked" &
portal_pid=$!
for _ in $(seq 50); do
    gdbus introspect --session --dest org.freedesktop.portal.Desktop --object-path /org/freedesktop/portal/desktop >/dev/null 2>&1 && break
    sleep 0.1
done
out=$(timeout 10 "$py" "$pick")
check "cancelled: exits 1" test $? -eq 1
check "cancelled: prints nothing" test -z "$out"

echo "$passes passed, $failures failed"
[[ $failures -eq 0 ]]
