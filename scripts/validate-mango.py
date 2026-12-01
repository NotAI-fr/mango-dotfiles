#!/usr/bin/env python3
"""Validate Mango source imports/profile rendering in isolated temporary roots."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
MINIMUM_MANGO_VERSION = (0, 19, 5)
SPEC = importlib.util.spec_from_file_location("mango_install", REPO / "scripts/install.py")
install = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = install
SPEC.loader.exec_module(install)


def parser_check(config: Path) -> tuple[bool, str]:
    result = subprocess.run(["mango", "-c", str(config), "-p"], text=True, capture_output=True)
    output = result.stdout + result.stderr
    # Mango may return zero on parser errors, so inspect diagnostics too.
    valid = (
        result.returncode == 0
        and "[ERROR]" not in output
        and "Key binding conflict" not in output
        and "Failed to open config file" not in output
    )
    return valid, output


def parsed_version(text: str) -> tuple[int, ...]:
    match = re.search(r"\bmango\s+(\d+(?:\.\d+)+)", text, re.IGNORECASE)
    if not match:
        raise ValueError(f"cannot parse Mango version: {text.strip()!r}")
    return tuple(int(part) for part in match.group(1).split("."))


def main() -> int:
    version = subprocess.run(["mango", "-v"], text=True, capture_output=True, check=True).stdout.strip()
    print(f"Installed compositor: {version}")
    installed_version = parsed_version(version)
    failed = installed_version < MINIMUM_MANGO_VERSION
    if failed:
        print("FAIL: required Mango version is >= 0.19.5 for toggleworkspaceoverview")
    else:
        print("PASS: installed Mango meets minimum version 0.19.5")
    keybinds_source = (REPO / "config/mango/config.d/keybinds.conf").read_text()
    required_binding = "bind=SUPER,Tab,toggleworkspaceoverview,all"
    binding_ok = keybinds_source.splitlines().count(required_binding) == 1
    if not binding_ok:
        failed = True
        print("FAIL: expected exactly one Super+Tab all-workspaces overview binding")
    settings_source = (REPO / "config/mango/config.d/settings.conf").read_text().splitlines()
    required_settings = {
        "monitor_rule=name:^HDMI-A-2$,width:1920,height:1080,refresh:60,x:0,y:0,scale:1,primary:1",
        "monitor_rule=name:^eDP-1$,disable:1",
    }
    settings_ok = required_settings.issubset(settings_source)
    required_bindings = {
        "bind=SUPER,c,killclient",
        "bind=SUPER,f,togglefullscreen",
        "bind=SUPER,v,togglefloating",
        "bind=SUPER,Left,focusdir,left",
        "bind=SUPER+SHIFT,Left,move_client,left",
        "bind=SUPER+SHIFT,r,reload_config",
        "mousebind=SUPER,btn_left,moveresize,curmove",
        "mousebind=SUPER,btn_right,moveresize,curresize",
    }
    controls_ok = required_bindings.issubset(set(keybinds_source.splitlines()))
    forbidden_bindings = {
        "bind=SUPER,q,killclient",
        "bind=SUPER,Return,",
        "bind=SUPER+SHIFT,n,",
    }
    bindings_clean = not any(
        line.startswith("bind=")
        and (line.startswith(tuple(forbidden_bindings)) or "switch_layout" in line)
        for line in keybinds_source.splitlines()
    )
    if not bindings_clean:
        failed = True
        print("FAIL: obsolete close, Kitty, SwayNC, or layout-switch bindings remain")
    if not settings_ok:
        failed = True
        print("FAIL: required exact-name HDMI-A-2/eDP-1 output rules missing")
    if not controls_ok:
        failed = True
        print("FAIL: one or more essential window controls are missing")
    for profile in ("coexist", "standalone"):
        with tempfile.TemporaryDirectory(prefix=f"mango-{profile}-validate-") as temp:
            root = Path(temp) / "sandbox"
            try:
                install.install(profile, root=root, theme_name="monochrome")
                config = root / "config/mango/config.conf"
                generated = root / "config/mango/generated/colors.conf"
                if not generated.is_file():
                    raise ValueError("installer did not create the generated Mango palette")
                present_valid, present_output = parser_check(config)
                generated.unlink()
                absent_valid, absent_output = parser_check(config)
                launch = (root / "config/mango/launch.conf").read_text()
                cli = str(root / "config/mango/cli/mango")
                launch_ok = "bind=SUPER,Return," not in launch
                launch_ok &= "switch_layout" not in launch
                launch_ok &= f"bind=SUPER,w,spawn_shell,exec {cli} wallpaper pick" in launch
                launch_ok &= f"bind=SUPER,t,spawn_shell,exec {cli} theme pick" in launch
                launch_ok &= "bind=SUPER,n,spawn,swaync-client --toggle-panel" in launch
                launch_ok &= launch.count("exec_once=sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE; systemctl --user start mango-session.target; systemctl --user stop dunst.service 2>/dev/null || true; systemctl --user restart swaync.service'") == 1
                launch_ok &= "exec_once=swaync" not in launch
                if profile == "coexist":
                    launch_ok &= "bind=SUPER,q,spawn_shell,exec kitty --config" in launch
                    launch_ok &= str(root / "config/rofi/mango.rasi") in launch
                    launch_ok &= str(root / "config/kitty/mango.conf") in launch
                else:
                    launch_ok &= "bind=SUPER,q,spawn,kitty" in launch
                    launch_ok &= "spawn,rofi -show drun" in launch
                    launch_ok &= "--config" not in launch and "-config" not in launch
                if present_valid and absent_valid and launch_ok and binding_ok and settings_ok and controls_ok and bindings_clean:
                    print(f"PASS {profile}: import chain parses with generated palette present and absent, output rules, workspace and window controls, final launch bindings")
                else:
                    failed = True
                    print(f"FAIL {profile}: parser or launch rendering")
                    print(present_output + absent_output)
            except (install.InstallError, OSError, ValueError) as exc:
                failed = True
                print(f"FAIL {profile}: {exc}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
