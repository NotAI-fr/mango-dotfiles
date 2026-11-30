#!/usr/bin/env python3
"""Statically validate the Waybar sources and their profile manifest paths."""

from __future__ import annotations

import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[1]
MINIMUM_VERSION = (0, 16, 0)
WAYBAR_IDS = {
    "waybar-entrypoint",
    "waybar-entrypoint-floating",
    "waybar-module-definitions",
    "waybar-style",
}
LAYOUTS = {
    "minimal": "config/waybar/config.jsonc.in",
    "floating": "config/waybar/config.floating.jsonc.in",
}
# Coexist must not take over an ordinary user Waybar configuration. Its files
# live under a dedicated mango/ directory and Mango launches them explicitly.
PROFILE_DESTINATIONS = {
    "coexist": {
        "minimal": "xdg_config://waybar/mango/config.jsonc",
        "floating": "xdg_config://waybar/mango/config.floating.jsonc",
        "modules": "xdg_config://waybar/mango/modules.jsonc",
        "style": "xdg_config://waybar/mango/style.css",
        "colors": "xdg_config://waybar/mango/generated/colors.css",
    },
    "standalone": {
        "minimal": "xdg_config://waybar/config.jsonc",
        "floating": "xdg_config://waybar/config.floating.jsonc",
        "modules": "xdg_config://waybar/modules.jsonc",
        "style": "xdg_config://waybar/style.css",
        "colors": "xdg_config://waybar/generated/colors.css",
    },
}
MODULE_DOCS = {
    "mango/workspaces": "waybar-mango-workspaces.5.gz",
    "mango/layout": "waybar-mango-layout.5.gz",
    "mpd": "waybar-mpd.5.gz",
    "network": "waybar-network.5.gz",
    "bluetooth": "waybar-bluetooth.5.gz",
    "wireplumber": "waybar-wireplumber.5.gz",
    "cpu": "waybar-cpu.5.gz",
    "memory": "waybar-memory.5.gz",
    "battery": "waybar-battery.5.gz",
    "temperature": "waybar-temperature.5.gz",
    "custom/weather": "waybar-custom.5.gz",
    "custom/power": "waybar-custom.5.gz",
    "clock": "waybar-clock.5.gz",
    "tray": "waybar-tray.5.gz",
}
MODULE_OPTIONS = {
    "mango/workspaces": ("format", "current-only", "hide-empty", "on-click"),
    "mango/layout": ("format",),
    "mpd": ("format", "format-paused", "format-stopped", "format-disconnected", "artist-len", "title-len", "max-length", "interval", "playing-interval", "tooltip", "tooltip-format", "on-click", "on-click-right", "on-scroll-up", "on-scroll-down"),
    "network": ("format-wifi", "format-ethernet", "format-linked", "format-disconnected", "format-disabled", "tooltip", "tooltip-format", "tooltip-format-wifi", "tooltip-format-ethernet", "tooltip-format-disconnected", "tooltip-format-disabled", "on-click"),
    "bluetooth": ("format", "format-disabled", "format-off", "format-on", "format-connected", "format-no-controller", "tooltip", "tooltip-format", "tooltip-format-connected", "tooltip-format-disabled", "tooltip-format-off", "tooltip-format-on", "tooltip-format-no-controller", "on-click"),
    "wireplumber": ("format", "format-muted", "format-bluetooth", "format-bluetooth-muted", "format-icons", "tooltip", "on-click"),
    "cpu": ("format", "interval", "tooltip"),
    "memory": ("format", "interval", "tooltip"),
    "battery": ("format", "format-icons", "interval", "tooltip"),
    "temperature": ("format", "format-warning", "format-critical", "critical-threshold", "interval", "tooltip"),
    "custom/weather": ("exec", "interval", "format", "tooltip", "on-click"),
    "custom/power": ("format", "tooltip", "on-click"),
    "clock": ("format", "interval", "tooltip"),
    "tray": ("icon-size", "spacing", "tooltip"),
}


def parse_jsonc(text: str) -> dict:
    """Parse the JSONC subset used here, preserving comment-like strings."""
    output: list[str] = []
    i = 0
    quoted = False
    escaped = False
    while i < len(text):
        char = text[i]
        following = text[i + 1] if i + 1 < len(text) else ""
        if quoted:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            i += 1
            continue
        if char == '"':
            quoted = True
            output.append(char)
            i += 1
            continue
        if char == "/" and following == "/":
            i += 2
            while i < len(text) and text[i] not in "\r\n":
                i += 1
            continue
        if char == "/" and following == "*":
            i += 2
            while i + 1 < len(text) and text[i : i + 2] != "*/":
                if text[i] in "\r\n":
                    output.append(text[i])
                i += 1
            if i + 1 >= len(text):
                raise ValueError("unterminated JSONC block comment")
            i += 2
            continue
        output.append(char)
        i += 1

    cleaned = "".join(output)
    output.clear()
    i = 0
    quoted = escaped = False
    while i < len(cleaned):
        char = cleaned[i]
        if quoted:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            i += 1
            continue
        if char == '"':
            quoted = True
            output.append(char)
            i += 1
            continue
        if char == ",":
            lookahead = i + 1
            while lookahead < len(cleaned) and cleaned[lookahead].isspace():
                lookahead += 1
            if lookahead < len(cleaned) and cleaned[lookahead] in "]}":
                i += 1
                continue
        output.append(char)
        i += 1
    value = json.loads("".join(output))
    if not isinstance(value, dict):
        raise ValueError("Waybar configuration must be a JSON object")
    return value


def manifest_entries() -> dict[str, dict]:
    manifest = yaml.safe_load((REPO / "profiles/deployment-map.yaml").read_text())
    return {item["id"]: item for item in manifest["entries"]}


def installed_waybar_version() -> tuple[int, int, int]:
    result = subprocess.run(["waybar", "--version"], text=True, capture_output=True, check=True)
    match = re.search(r"Waybar v(\d+)\.(\d+)\.(\d+)", result.stdout + result.stderr)
    if not match:
        raise RuntimeError("could not parse installed Waybar version")
    return tuple(int(value) for value in match.groups())


def installed_arch_package_version() -> str:
    result = subprocess.run(["pacman", "-Q", "waybar"], text=True, capture_output=True, check=True)
    match = re.fullmatch(r"waybar\s+(\S+)\s*", result.stdout)
    if not match:
        raise RuntimeError("could not parse pacman Waybar package version")
    return match.group(1)


def resolve_xdg_uri(uri: str, config_home: Path) -> Path:
    prefix = "xdg_config://"
    if not uri.startswith(prefix):
        raise ValueError(f"expected XDG config URI, got {uri!r}")
    return config_home / uri.removeprefix(prefix)


def render_layout(template: Path, modules_path: Path) -> dict:
    text = template.read_text()
    if text.count("@WAYBAR_MODULES_CONFIG@") != 1:
        raise ValueError(f"{template.relative_to(REPO)} must contain exactly one module path token")
    # The token appears inside a quoted JSON value; preserve the existing
    # quotes and substitute only escaped string contents.
    rendered = text.replace(
        "@WAYBAR_MODULES_CONFIG@", json.dumps(str(modules_path), ensure_ascii=False)[1:-1]
    )
    return parse_jsonc(rendered)


def validate() -> list[str]:
    errors: list[str] = []
    try:
        version = installed_waybar_version()
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        return [f"Waybar version check failed: {exc}"]
    if version < MINIMUM_VERSION:
        errors.append(f"Waybar {version} is older than required 0.16.0")

    try:
        package_version = installed_arch_package_version()
        upstream_version = tuple(int(part) for part in package_version.split("-")[0].split("."))
        if upstream_version < MINIMUM_VERSION:
            errors.append(f"Arch Waybar package {package_version} is older than required 0.16.0")
    except (OSError, subprocess.CalledProcessError) as exc:
        errors.append(f"Arch package check failed: {exc}")
    except (ValueError, RuntimeError) as exc:
        errors.append(f"Arch package version check failed: {exc}")

    entries = manifest_entries()
    modules_source = REPO / "config/waybar/modules.jsonc"
    try:
        modules = parse_jsonc(modules_source.read_text())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [f"shared module JSONC is invalid: {exc}"]

    if not WAYBAR_IDS <= set(entries):
        errors.append(f"Waybar manifest entries are missing: {sorted(WAYBAR_IDS - set(entries))}")

    for profile in ("coexist", "standalone"):
        expected = PROFILE_DESTINATIONS[profile]
        seen_destinations: set[str] = set()
        for entry in entries.values():
            destination = entry.get("profiles", {}).get(profile)
            if isinstance(destination, str) and destination:
                if destination in seen_destinations:
                    errors.append(f"{profile}: duplicate destination {destination}")
                seen_destinations.add(destination)

        for entry_id, label in (
            ("waybar-entrypoint", "minimal"),
            ("waybar-entrypoint-floating", "floating"),
            ("waybar-module-definitions", "modules"),
            ("waybar-style", "style"),
        ):
            entry = entries.get(entry_id)
            if not entry:
                continue
            target = entry.get("profiles", {}).get(profile)
            if target != expected[label]:
                errors.append(f"{profile}/{label}: manifest destination mismatch")
            for obsolete in ("ownership", "deployment_group"):
                if obsolete in entry:
                    errors.append(f"{profile}/{label}: obsolete manifest field {obsolete}")
            if label in {"minimal", "floating"}:
                placement = entry.get("render_placeholders", {}).get(
                    "@WAYBAR_MODULES_CONFIG@"
                )
                mapping = placement.get(profile) if isinstance(placement, dict) else None
                if (
                    not isinstance(mapping, dict)
                    or mapping.get("destination") != expected["modules"]
                    or mapping.get("encoding") != "json-string"
                ):
                    errors.append(
                        f"{profile}/{label}: module placeholder must resolve to "
                        f"{expected['modules']} with JSON-string encoding"
                    )

        color_entry = entries["waybar-generated-colors"]
        color_target = color_entry.get("profiles", {}).get(profile)
        if color_entry.get("file_type") != "rendered":
            errors.append(f"{profile}/colors: generated Waybar colors must be a rendered output")
        if color_entry.get("theme_output") is not True:
            errors.append(f"{profile}/colors: generated Waybar colors are not explicitly theme outputs")
        for obsolete in ("ownership", "deployment_group"):
            if obsolete in color_entry:
                errors.append(f"{profile}/colors: obsolete manifest field {obsolete}")
        if color_target != expected["colors"]:
            errors.append(f"{profile}/colors: generated destination mismatch")

        try:
            with __import__("tempfile").TemporaryDirectory(prefix=f"waybar-{profile}-") as temporary:
                config_home = Path(temporary) / "xdg-config"
                modules_path = resolve_xdg_uri(expected["modules"], config_home)
                modules_path.parent.mkdir(parents=True)
                modules_path.write_text(modules_source.read_text())
                for layout, source in LAYOUTS.items():
                    entry_id = "waybar-entrypoint" if layout == "minimal" else "waybar-entrypoint-floating"
                    entry = entries[entry_id]
                    if entry["source"] != source:
                        errors.append(f"{profile}/{layout}: manifest source mismatch")
                    destination = expected[layout]
                    resolved = resolve_xdg_uri(destination, config_home)
                    rendered = render_layout(REPO / source, modules_path)
                    include = rendered.get("include")
                    if include != [str(modules_path)] or not Path(include[0]).is_absolute():
                        errors.append(f"{profile}/{layout}: include is not the resolved absolute module path")
                    if rendered.get("name") != layout:
                        errors.append(f"{profile}/{layout}: wrong CSS layout class")
                    if layout == "minimal" and ("width" in rendered or rendered.get("height") != 34):
                        errors.append("Minimal must be full width and 34 px high")
                    if layout == "floating" and (
                        rendered.get("width") != 1560
                        or rendered.get("height") != 34
                        or rendered.get("margin") != "8 180 0"
                    ):
                        errors.append("Floating must be 1560x34 with 8px top and 180px side margins")
                    if resolved.parent != modules_path.parent:
                        errors.append(f"{profile}/{layout}: destination did not resolve under XDG_CONFIG_HOME")

                style_path = resolve_xdg_uri(expected["style"], config_home)
                colors_path = resolve_xdg_uri(expected["colors"], config_home)
                style = (REPO / "config/waybar/style.css").read_text()
                imports = re.findall(r'@import\s+"([^"]+)"', style)
                if imports != ["generated/colors.css"]:
                    errors.append(f"{profile}: style must import exactly generated/colors.css")
                elif style_path.parent / imports[0] != colors_path:
                    errors.append(f"{profile}: stylesheet import does not resolve to the generated Waybar colors")
                if style_path.parent != modules_path.parent:
                    errors.append(f"{profile}: stylesheet and module definitions do not share the config directory")
        except (KeyError, OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{profile} deployment chain failed: {exc}")

    required_left = ["mango/workspaces", "custom/weather", "tray"]
    required_center = ["mpd"]
    required_right = [
        "network", "bluetooth", "wireplumber", "temperature", "clock",
        "custom/power",
    ]
    optional_modules = {"mango/layout", "cpu", "memory", "battery"}
    if modules.get("modules-left") != required_left:
        errors.append("shared left module order is incorrect")
    if modules.get("modules-center") != required_center:
        errors.append("shared center module order is incorrect")
    if modules.get("modules-right") != required_right:
        errors.append("shared right module order is incorrect")
    for name, manual in MODULE_DOCS.items():
        man_path = Path("/usr/share/man/man5") / manual
        if not man_path.is_file():
            errors.append(f"installed Waybar module manual is missing: {manual}")
        else:
            content = gzip.open(man_path, "rt", errors="replace").read().replace("\\-", "-")
            doc_name = "custom" if name.startswith("custom/") else name
            if doc_name not in content:
                errors.append(f"installed manual does not document expected module {name}")
            module_config = modules.get(name, {})
            for option in MODULE_OPTIONS.get(name, ()):
                if re.search(rf"\\fB{re.escape(option)}\\fR", content) is None:
                    errors.append(f"{name}: installed Waybar manual does not document option {option}")
                if option not in module_config:
                    errors.append(f"{name}: config is missing documented option {option}")
        if name not in required_left + required_center + required_right and name not in optional_modules:
            errors.append(f"unexpected module validation map entry: {name}")
    if not optional_modules <= set(modules):
        errors.append(f"shared config must retain optional module definitions: {sorted(optional_modules - set(modules))}")

    workspaces = modules.get("mango/workspaces", {})
    if workspaces.get("current-only") is not False or workspaces.get("hide-empty") is not False:
        errors.append("Mango workspaces must show inactive and empty tags")
    if workspaces.get("on-click") != "activate":
        errors.append("workspace clicks must use the native activate action")
    layout_text = (REPO / "config/mango/config.d/layout.conf").read_text().splitlines()
    if "tag_num=5" not in layout_text:
        errors.append("Mango must declare exactly five workspaces")
    tag_rules = [line for line in layout_text if line.startswith("tag_rule=")]
    expected_tags = {f"tag_rule=id:{index}," for index in range(1, 6)}
    if len(tag_rules) != 5 or not all(
        any(rule.startswith(prefix) and "no_hide:1" in rule and "layout_name:dwindle" in rule for rule in tag_rules)
        for prefix in expected_tags
    ):
        errors.append("all five Mango workspaces must persist and use dwindle")
    if "hwmon-path" in modules.get("temperature", {}):
        errors.append("temperature must use automatic sensor discovery")
    mpd = modules.get("mpd", {})
    if mpd.get("server") != "127.0.0.1" or mpd.get("port") != 6600 or "password" in mpd:
        errors.append("MPD must use the verified existing local endpoint without embedding a password")
    if mpd.get("playing-interval") != 2000:
        errors.append("MPD metadata polling must use the intended 2000 millisecond interval")
    if mpd.get("format-stopped") != "" or mpd.get("format-disconnected") != "":
        errors.append("MPD must hide when stopped or disconnected")

    # Tooltip policy: only information that is not already visible may open a
    # tooltip. Decorative clocks, tray icons, volume and temperature stay quiet.
    tooltip_policy = {
        "mpd": True, "network": True, "bluetooth": True,
        "wireplumber": False, "cpu": False, "memory": False, "battery": False,
        "temperature": False, "custom/weather": False,
        "custom/power": False, "clock": False, "tray": False,
    }
    for name, expected in tooltip_policy.items():
        if modules.get(name, {}).get("tooltip") is not expected:
            errors.append(f"{name}: tooltip policy must be {expected}")
    if modules.get("network", {}).get("tooltip-format-wifi") != "{essid}\n{signalStrength}% ({signalStrengthApp})\nIP {ipaddr}\nGateway {gwaddr}":
        errors.append("network Wi-Fi tooltip must show SSID, signal, IP, and gateway details")
    for option in ("tooltip-format", "tooltip-format-ethernet", "tooltip-format-disconnected", "tooltip-format-disabled"):
        if modules.get("network", {}).get(option) != "":
            errors.append(f"network {option} must stay empty")
    if modules.get("bluetooth", {}).get("tooltip-format-connected") != "{device_alias}":
        errors.append("Bluetooth tooltip must show only the connected device alias")
    for option in ("tooltip-format", "tooltip-format-disabled", "tooltip-format-off", "tooltip-format-on", "tooltip-format-no-controller"):
        if modules.get("bluetooth", {}).get(option) != "":
            errors.append(f"bluetooth {option} must stay empty")
    if modules.get("mpd", {}).get("tooltip-format") != "{artist}\n{albumArtist}\n{album} ({date})\n{title}\n{elapsedTime}/{totalTime}\n{uri}":
        errors.append("MPD tooltip must expose the full track metadata")
    if modules.get("mpd", {}).get("on-scroll-up") != "mpc next" or modules.get("mpd", {}).get("on-scroll-down") != "mpc prev":
        errors.append("MPD scroll controls must select next and previous tracks")
    if modules.get("mpd", {}).get("on-click") != "mpc toggle" or modules.get("mpd", {}).get("on-click-right") != "kitty -e rmpc":
        errors.append("MPD click controls must toggle playback and open rmpc")
    for name, interval in (("cpu", 10), ("memory", 30), ("battery", 60)):
        if modules.get(name, {}).get("interval") != interval:
            errors.append(f"{name}: expected a {interval} second polling interval")
        if modules.get(name, {}).get("tooltip") is not False:
            errors.append(f"{name}: tooltip must be disabled")
    weather = modules.get("custom/weather", {})
    if weather.get("exec") != "curl -s --max-time 10 'https://wttr.in/Crewe?format=%t'":
        errors.append("weather must display the wttr.in Crewe temperature")
    if "weather-tui.sh" not in weather.get("on-click", ""):
        errors.append("weather click must open the installed weather TUI")
    if "wthrr -f d,w" not in (REPO / "scripts/weather-tui.sh").read_text():
        errors.append("weather TUI must preserve the wthrr daily/weekly view")
    if modules.get("custom/power", {}).get("on-click") != "wlogout":
        errors.append("power module must launch wlogout on click")
    if modules.get("custom/power", {}).get("format") != "󰐥":
        errors.append("power module must use the simple Material Design power glyph")
    configured_modules = set(modules) - {"modules-left", "modules-center", "modules-right"}
    if any("psn" in name.lower() or "extras" in name.lower() for name in configured_modules):
        errors.append("PSN and Extras must not be configured as Waybar modules")

    mango_config = (REPO / "config/mango/config.conf").read_text()
    if "exec_once=" in mango_config:
        errors.append("Mango config entrypoint must not hard-code a profile-independent Waybar command")
    if "source=./launch.conf" not in mango_config.splitlines():
        errors.append("Mango config entrypoint must import the rendered launch include")
    if "waybar.service" in mango_config or "systemctl --user enable waybar" in mango_config:
        errors.append("do not enable a second Waybar systemd startup mechanism")
    launch_source = (REPO / "config/mango/launch.conf.in").read_text()
    if launch_source.splitlines().count("exec_once=@WAYBAR_DISPATCH@") != 1:
        errors.append("the launch template must declare exactly one profile-selected Waybar autostart")
    launch = entries.get("mango-profile-launch-include", {})
    for profile in ("coexist", "standalone"):
        value = launch.get("profile_values", {}).get(profile, {}).get("waybar_dispatch")
        expected_command = "waybar"
        if profile == "coexist":
            expected_command = (
                f"waybar --config {PROFILE_DESTINATIONS[profile]['minimal']} "
                f"--style {PROFILE_DESTINATIONS[profile]['style']}"
            )
        if value != expected_command:
            errors.append(f"{profile}: Mango Waybar autostart must select the intended Minimal configuration")
    if parse_jsonc((REPO / LAYOUTS["floating"]).read_text()).get("output") != "HDMI-A-2":
        errors.append("Floating layout must be restricted to HDMI-A-2")

    package_manifest = yaml.safe_load((REPO / "profiles/packages.yaml").read_text())
    waybar_package = package_manifest["package_sources"]["official_arch"].get("waybar", {})
    if waybar_package.get("repository") != "extra" or waybar_package.get("minimum_version") != "0.16.0":
        errors.append("Waybar package provenance or minimum version is incorrect")
    if "waybar" not in package_manifest["profiles"]["coexist"]["required_applications"]["official_arch"]:
        errors.append("coexist must require the official Waybar package")
    if "waybar" not in package_manifest["profiles"]["standalone"]["required_applications"]["official_arch"]:
        errors.append("standalone must require the official Waybar package")

    style = (REPO / "config/waybar/style.css").read_text()
    if '@import "generated/colors.css";' not in style:
        errors.append("shared Waybar CSS must import its generated palette adapter")
    adapter = (REPO / "themes/templates/apps/waybar/colors.css.in").read_text()
    expected_roles = (
        "surface", "on_surface", "on_surface_variant", "outline_variant",
        "hover", "on_hover", "surface_container", "primary", "secondary",
        "success", "error",
    )
    if not all(f"{{{{ palette.{role} }}}}" in adapter for role in expected_roles):
        errors.append("Waybar theme adapter is missing canonical semantic roles")
    if not all(f"{{{{ css.{role} }}}}" in adapter for role in ("panel_surface", "floating_surface", "active_indicator", "divider", "disabled_content")):
        errors.append("Waybar adapter must convert separate semantic opacity values to CSS rgba")
    if ":hover" in style:
        errors.append("shared Waybar CSS must not add hover-only affordances")

    color_entry = entries.get("waybar-generated-colors", {})
    if color_entry.get("file_type") != "rendered" or color_entry.get("theme_output") is not True:
        errors.append("generated Waybar colors must be a theme renderer output")
    if any(key in color_entry for key in ("ownership", "deployment_group")):
        errors.append("generated Waybar colors must not use installer framework fields")
    # Waybar 0.16.0 documents this as a muted Bluetooth sink option on
    # WirePlumber; it does not describe the Bluetooth controller module.
    if "format-bluetooth-muted" not in MODULE_OPTIONS["wireplumber"] or "format-bluetooth-muted" in MODULE_OPTIONS["bluetooth"]:
        errors.append("format-bluetooth-muted must be checked against the documented WirePlumber module")

    return errors


def main() -> int:
    errors = validate()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    version = ".".join(map(str, installed_waybar_version()))
    print(f"Waybar static validation passed (Waybar {version}; coexist and standalone; layouts: Minimal, Floating).")
    print("No Waybar process, Mango session, live config path, or service was started or modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
