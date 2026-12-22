#!/usr/bin/env bash
# Checks connect-panel (the Wi-Fi and Bluetooth panel) and the places that
# open it. Run from anywhere:  bash tests/connect-panel-test.sh
#
# 1. The plain helpers inside the script (signal fan, Wi-Fi channels,
#    security names, wrong-password detection, earbud card from budslink's
#    data), run with Python but without GTK or any real service.
# 2. Super+B, Super+Shift+W, the SwayNC Wi-Fi and Bluetooth tiles and the
#    bar's Bluetooth and Wi-Fi modules all open it, and the bars no longer
#    show the temperature (still defined in modules.jsonc).
# Passing here does NOT prove the panel works on the live desktop: that
# needs NetworkManager, BlueZ, budslink and gtk4-layer-shell for real.

set -uo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
panel="$repo/home/bin/.local/bin/connect-panel"
waybar="$repo/home/waybar/.config/waybar"

passes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }

check "script is executable" test -x "$panel"
check "script compiles" python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$panel"

# -- 1. helpers ------------------------------------------------------------
out=$(python3 - "$panel" <<'EOF' 2>&1
import importlib.machinery, importlib.util, json, sys
loader = importlib.machinery.SourceFileLoader("panel", sys.argv[1])
spec = importlib.util.spec_from_loader("panel", loader)
p = importlib.util.module_from_spec(spec)
loader.exec_module(p)          # main() only runs when started as a program

def ok(name, cond):
    print(("ok " if cond else "FAIL ") + name)

ok("fan: strong = 4 parts", p.signal_level(90) == 4)
ok("fan: weak = 1 part", p.signal_level(10) == 1)
ok("fan: middle", p.signal_level(50) == 3 and p.signal_level(30) == 2)
ok("channel 2.4 GHz", p.channel(2437) == ("2.4 GHz", 6))
ok("channel 5 GHz", p.channel(5220) == ("5 GHz", 44))
ok("channel 6 GHz", p.channel(5975) == ("6 GHz", 5))
ok("channel unknown", p.channel(900) == ("", 0))
ok("security open", p.security_name(False, 0, 0) == "")
ok("security WPA2", p.security_name(True, 0, 0x100) == "WPA2")
ok("security WPA3", p.security_name(True, 0, 0x400) == "WPA3")
ok("security WPA2/3 mixed shows WPA3", p.security_name(True, 0, 0x500) == "WPA3")
ok("security enterprise", p.security_name(True, 0x200, 0x200) == "Enterprise")
ok("security WEP", p.security_name(True, 0, 0) == "WEP")
# Bluetooth search: a stand-in adapter that only writes down the calls.
class Adapter(p.Bluetooth):
    available = powered = True
    searching = False      # BlueZ has not said so yet
    adapter = "/org/bluez/hci0"
    def __init__(self):
        self.changed, self.status, self.calls = (lambda: None), {}, []
        self.searching_wanted = False
    def call(self, path, iface, method, *_): self.calls.append(method)
    def set_prop(self, *_): pass
timers = []
import types
real_glib, p.GLib = p.GLib, types.SimpleNamespace(Variant=lambda *_: None)
real_later, p.later = p.later, lambda callback, ms=0: timers.append(callback)
bt = Adapter()
bt.search(True); bt.set_powered(True); bt.search(False); timers.pop()()
ok("Bluetooth: no search starts after the panel closed", bt.calls == ["StartDiscovery", "StopDiscovery"])
bt = Adapter()
bt.powered = False
bt.search(True); bt.set_powered(True); bt.powered = True; timers.pop()()
ok("Bluetooth: switching it on starts a search", bt.calls == ["StartDiscovery"])
bt = Adapter()
bt.search(False)
ok("Bluetooth: closing the Wi-Fi page leaves Bluetooth alone", bt.calls == [])
p.later, p.GLib = real_later, real_glib
aps = [{"ssid": "Home", "strength": 40}, {"ssid": "Home", "strength": 80},
       {"ssid": "", "strength": 99}, {"ssid": "cafe", "strength": 60}]
best = p.strongest_per_name(aps)
ok("one entry per name, strongest first, nameless dropped",
   [(a["ssid"], a["strength"]) for a in best] == [("Home", 80), ("cafe", 60)])
ok("wrong password from no secrets", p.failure_text(7, True) == "Wrong password")
ok("wrong password from handshake", p.failure_text(8, True) == "Wrong password")
ok("open network never 'wrong password'", p.failure_text(7, False) != "Wrong password")
ok("not found", p.failure_text(53, True) == "Network not found")
ok("bluez: out of reach", p.bluez_error_text("org.bluez.Error.Failed", "br-connection-page-timeout").startswith("Not reachable"))
ok("bluez: pairing failed", p.bluez_error_text("org.bluez.Error.AuthenticationFailed", "") == "Pairing failed")
ok("bluez: already connected is no error", p.bluez_error_text("org.bluez.Error.AlreadyConnected", "") == "")
ok("icon headphones", p.device_icon("audio-headset") == p.ICON["headphones"])
ok("icon mouse", p.device_icon("input-mouse") == p.ICON["mouse"])
ok("icon unknown", p.device_icon(None) == p.ICON["device"])
ok("kind phone", p.device_kind("phone") == "Phone")
ok("budslink path to BlueZ path",
   p.budslink_bluez_path("/io/github/maniacx/BudsLink/Devices/hci0/dev_AA_BB") == "/org/bluez/hci0/dev_AA_BB")

config = {"battery1Icon": "bbm-earbuds-left", "battery2Icon": "bbm-earbuds-right",
          "battery3Icon": "bbm-case", "toggle1Button1Name": "Off", "toggle1Button2Name": "Ambient",
          "optionsBox1": ["slider", "check-button"], "box1SliderTitle": "Ambient Level",
          "box1CheckButton": ["Focus on Voice"]}
state = {"battery1Level": 80, "battery2Level": 75, "battery3Level": 50,
         "battery1Status": "discharging", "battery2Status": "discharging",
         "battery3Status": "not-reported", "toggle1State": 2, "toggle1Visible": True,
         "optionsBoxVisible": 1, "box1SliderValue": 70, "box1CheckButton1State": 1}
card = p.parse_buds(json.dumps(config), json.dumps(state))
ok("buds: every battery keeps its tile, unreported case has no level",
   [(b["short"], b["level"]) for b in card["batteries"]] == [("L", 80), ("R", 75), ("Case", None)])
ok("buds: modes from budslink", card["modes"] == ["Off", "Ambient"] and card["mode"] == 2)
ok("buds: level slider", card["slider"] == {"key": "box1SliderValue", "title": "Ambient Level", "value": 70})
ok("buds: Focus on Voice", card["checks"] == [{"key": "box1CheckButton1State", "title": "Focus on Voice", "on": True}])
state.update(battery3Status="charging", optionsBoxVisible=0)
card = p.parse_buds(json.dumps(config), json.dumps(state))
ok("buds: case level while it reports", [b["level"] for b in card["batteries"]] == [80, 75, 50])
state.update(battery1Level=0, battery1Status="charging")
card = p.parse_buds(json.dumps(config), json.dumps(state))
ok("buds: an earbud reading 0 (in the case) shows no level", card["batteries"][0]["level"] is None)
ok("buds: no slider while ambient is off", card["slider"] is None and card["checks"] == [])
ok("buds: broken data is ignored", p.parse_buds("{", "{}") is None)
ok("wired: connected", p.wired_status(100, True) == "Connected")
ok("wired: connecting", p.wired_status(70, True) == "Connecting…")
ok("wired: no cable", p.wired_status(20, False) == "Cable unplugged")
ok("wired: cable but off", p.wired_status(30, True) == "Not connected")
ok("wired: failed", p.wired_status(120, True) == "Couldn't connect")
seen = {}
first = p.stable_order([{"key": "a"}, {"key": "b"}], seen)
later = p.stable_order([{"key": "c"}, {"key": "b"}, {"key": "a"}], seen)
ok("stable order: nothing re-sorts, new ones go last", [i["key"] for i in later] == ["a", "b", "c"])
ok("level snaps to steps of 5", [p.snap5(v) for v in (0, 2, 3, 47, 52.4, 99, 120, -4)] == [0, 0, 5, 45, 50, 100, 100, 0])
ok("page: bluetooth", p.page_from_args(["bluetooth"]) == "bluetooth" and p.page_from_args(["--demo", "bt"]) == "bluetooth")
ok("page: Wi-Fi is the default", p.page_from_args([]) == "wifi" and p.page_from_args(["wifi", "--demo"]) == "wifi")
EOF
)
while IFS= read -r line; do
    case $line in
        "ok "*) passes=$((passes + 1)) ;;
        *) failures=$((failures + 1)); echo "FAIL: ${line#FAIL }" ;;
    esac
done <<<"$out"

check "a click outside closes it (backdrop layer)" grep -q 'click.connect("pressed", self.on_backdrop_click)' "$panel"
check "backdrop is drawn (fully transparent never maps)" grep -q 'window.connect-backdrop { background: alpha(black, 0.01); }' "$panel"
check "mouse leaving does not close it" not grep -q 'notify::is-active' "$panel"

check "takes the keyboard while open (Esc works)" grep -q 'KeyboardMode.EXCLUSIVE)' "$panel"
check "later opens skip GTK (socket fast path)" grep -q 'if send_to_running(page_from_args(sys.argv\[1:\]), demo):' "$panel"

# -- 2. what opens it ----------------------------------------------------------
keys="$repo/home/mango/.config/mango/config.d/keybinds.conf"
check "Super+B opens the Bluetooth panel" grep -qx 'bind=SUPER,b,spawn,$HOME/.local/bin/connect-panel bluetooth' "$keys"
check "Super+Shift+W opens the Wi-Fi panel" grep -qx 'bind=SUPER+SHIFT,w,spawn,$HOME/.local/bin/connect-panel wifi' "$keys"
check "cheat sheet names the Wi-Fi panel" grep -qF '*"/connect-panel wifi") echo "Menus|Wi-Fi panel"' \
    "$repo/home/rofi/.config/rofi/rofi-keys.sh"
check "cheat sheet names the Bluetooth panel" grep -qF '*"/connect-panel bluetooth") echo "Menus|Bluetooth and earbuds panel"' \
    "$repo/home/rofi/.config/rofi/rofi-keys.sh"
check "SwayNC Wi-Fi tile opens the Wi-Fi panel" grep -qF 'close-panel >/dev/null; $HOME/.local/bin/connect-panel wifi"' \
    "$repo/home/swaync/.config/swaync/config.json"
check "SwayNC Bluetooth tile opens the Bluetooth panel" grep -qF 'close-panel >/dev/null; $HOME/.local/bin/connect-panel bluetooth"' \
    "$repo/home/swaync/.config/swaync/config.json"
check "SwayNC config is still valid JSON" python3 -c "import json,sys; json.load(open(sys.argv[1]))" \
    "$repo/home/swaync/.config/swaync/config.json"
check "bar Bluetooth click opens it" python3 - "$waybar/modules.jsonc" <<'EOF'
import json, re, sys
text = re.sub(r"^\s*//.*$", "", open(sys.argv[1]).read(), flags=re.M)
m = json.loads(text)
assert m["bluetooth"]["on-click"].endswith("/connect-panel bluetooth")
assert m["network"]["on-click"].endswith("/connect-panel wifi")
assert "temperature" in m          # kept for later
EOF
for layout in minimal floating islands; do
    conf="$waybar/layouts/$layout/config.jsonc"
    check "$layout bar: Wi-Fi right after Bluetooth" \
        grep -Pzq '"bluetooth",\n\s*"network",' "$conf"
    check "$layout bar: no temperature" not grep -q '"temperature"' "$conf"
done
check "notch bar: no temperature" not grep -q '"temperature"' "$waybar/layouts/notch/config.jsonc"
check "Wi-Fi module styled like the others" grep -qx '#network,' "$waybar/common.css"
check "gtk4-layer-shell in the package list" grep -q '^gtk4-layer-shell ' "$repo/packages/pacman.txt"

echo "connect-panel: $passes passed, $failures failed"
((failures == 0))
