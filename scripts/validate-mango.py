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
SPEC = importlib.util.spec_from_file_location("mango_deploy", REPO / "scripts/mango-deploy.py")
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)
sys.path.insert(0, str(REPO / "scripts"))
from lib.theme import load_palette, render_template  # noqa: E402


def parser_check(config: Path) -> tuple[bool, str]:
    result = subprocess.run(["mango", "-c", str(config), "-p"], text=True, capture_output=True)
    output = result.stdout + result.stderr
    # Mango may return zero on parser errors, so inspect diagnostics too.
    valid = result.returncode == 0 and "[ERROR]" not in output and "Failed to open config file" not in output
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
        "bind=SUPER,q,killclient",
        "bind=SUPER,f,togglefullscreen",
        "bind=SUPER,v,togglefloating",
        "bind=SUPER,Left,focusdir,left",
        "bind=SUPER+SHIFT,Left,move_client,left",
        "bind=SUPER+SHIFT,r,reload_config",
        "mousebind=SUPER,btn_left,moveresize,curmove",
        "mousebind=SUPER,btn_right,moveresize,curresize",
    }
    controls_ok = required_bindings.issubset(set(keybinds_source.splitlines()))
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
                txid = deploy.apply_plan(profile, root)
                config = root / "config/mango/config.conf"
                valid, output = parser_check(config)
                missing_optional_ok = valid
                generated = root / "config/mango/generated/colors.conf"
                generated.parent.mkdir(parents=True, exist_ok=True)
                palette = load_palette(REPO / "themes/palettes/monochrome.toml")
                generated.write_text(render_template((REPO / "themes/templates/apps/mango/colors.conf.in").read_text(), palette))
                generated_valid, generated_output = parser_check(config)
                launch = (root / "config/mango/launch.conf").read_text()
                if profile == "coexist":
                    launch_ok = "rofi -config" in launch and "kitty --config" in launch
                    launch_ok &= str(root / "config/rofi/mango.rasi") in launch
                    launch_ok &= str(root / "config/kitty/mango.conf") in launch
                else:
                    launch_ok = "spawn,rofi -show drun" in launch and "spawn,kitty" in launch
                    launch_ok &= "--config" not in launch and "-config" not in launch
                if missing_optional_ok and generated_valid and launch_ok and binding_ok and settings_ok and controls_ok:
                    print(f"PASS {profile}: import chain parses with generated palette absent and present, output rules, workspace and window controls, launch rendering (tx {txid})")
                else:
                    failed = True
                    print(f"FAIL {profile}: parser or launch rendering")
                    print(output + generated_output)
            except (deploy.DeployError, OSError, ValueError) as exc:
                failed = True
                print(f"FAIL {profile}: {exc}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
