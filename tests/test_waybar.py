from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("validate_waybar", REPO / "scripts/validate-waybar.py")
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


class WaybarConfigurationTests(unittest.TestCase):
    def test_jsonc_parser_handles_comments_trailing_commas_and_string_literals(self):
        parsed = validator.parse_jsonc(
            '{\n'
            '  // comment\n'
            '  "url": "https://host/path//segment",\n'
            '  "nested": [1, 2,], /* trailing comma is allowed */\n'
            '}\n'
        )
        self.assertEqual(parsed, {"url": "https://host/path//segment", "nested": [1, 2]})

    def test_both_profile_layouts_resolve_the_shared_absolute_include(self):
        entries = validator.manifest_entries()
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                config_home = Path(temporary) / "config-root"
                modules = validator.resolve_xdg_uri(
                    entries["waybar-module-definitions"]["profiles"][profile], config_home
                )
                for layout, source in validator.LAYOUTS.items():
                    destination = validator.PROFILE_DESTINATIONS[profile][layout]
                    config = validator.render_layout(REPO / source, modules)
                    self.assertEqual(config["include"], [str(modules)])
                    self.assertTrue(Path(config["include"][0]).is_absolute())
                    resolved_destination = validator.resolve_xdg_uri(destination, config_home)
                    self.assertEqual(resolved_destination.parent, modules.parent)
                    self.assertEqual(config["name"], layout)
                if profile == "coexist":
                    self.assertTrue(
                        validator.PROFILE_DESTINATIONS[profile]["minimal"].startswith(
                            "xdg_config://waybar/mango/"
                        )
                    )
                else:
                    self.assertEqual(
                        validator.PROFILE_DESTINATIONS[profile]["minimal"],
                        "xdg_config://waybar/config.jsonc",
                    )

    def test_manifest_waybar_entrypoints_and_theme_outputs_are_separate(self):
        entries = validator.manifest_entries()
        maintained = (
            "waybar-entrypoint",
            "waybar-entrypoint-floating",
            "waybar-module-definitions",
            "waybar-style",
        )
        for entry_id in maintained:
            entry = entries[entry_id]
            self.assertNotIn("theme_output", entry)
            self.assertNotIn("deployment_group", entry)
            self.assertNotIn("ownership", entry)
        colors = entries["waybar-generated-colors"]
        self.assertNotIn("deployment_group", colors)
        self.assertNotIn("ownership", colors)
        self.assertIs(colors["theme_output"], True)
        self.assertEqual(
            colors["profiles"]["coexist"],
            "xdg_config://waybar/mango/generated/colors.css",
        )
        self.assertEqual(
            colors["profiles"]["standalone"],
            "xdg_config://waybar/generated/colors.css",
        )

    def test_stylesheet_import_resolves_to_theme_colors_in_both_profiles(self):
        source = (REPO / "config/waybar/style.css").read_text()
        imports = re.findall(r'@import\s+"([^"]+)"', source)
        self.assertEqual(imports, ["generated/colors.css"])
        with tempfile.TemporaryDirectory() as temporary:
            config_home = Path(temporary)
            for profile in ("coexist", "standalone"):
                style = validator.resolve_xdg_uri(
                    validator.PROFILE_DESTINATIONS[profile]["style"], config_home
                )
                colors = validator.resolve_xdg_uri(
                    validator.PROFILE_DESTINATIONS[profile]["colors"], config_home
                )
                self.assertEqual(style.parent / imports[0], colors)

    def test_shared_modules_use_native_mango_and_arch_modules(self):
        modules = validator.parse_jsonc((REPO / "config/waybar/modules.jsonc").read_text())
        self.assertEqual(modules["modules-left"], ["mango/workspaces", "custom/weather", "tray"])
        self.assertEqual(modules["modules-center"], ["mpd"])
        self.assertEqual(
            modules["modules-right"],
            ["network", "bluetooth", "wireplumber", "temperature", "clock", "custom/power"],
        )
        self.assertEqual(
            modules["custom/power"],
            {"format": "󰐥", "tooltip": False, "on-click": "wlogout"},
        )
        self.assertTrue({"mango/layout", "cpu", "memory", "battery"} <= set(modules))
        module_names = set(modules) - {"modules-left", "modules-center", "modules-right"}
        self.assertFalse(any("psn" in name.lower() for name in module_names))
        self.assertFalse(any("extras" in name.lower() for name in module_names))
        workspaces = modules["mango/workspaces"]
        self.assertFalse(workspaces["current-only"])
        self.assertFalse(workspaces["hide-empty"])
        self.assertEqual(workspaces["on-click"], "activate")
        self.assertNotIn("hwmon-path", modules["temperature"])
        self.assertEqual(modules["mpd"]["server"], "127.0.0.1")
        self.assertEqual(modules["mpd"]["port"], 6600)
        self.assertNotIn("password", modules["mpd"])
        self.assertEqual(modules["mpd"]["format-stopped"], "")
        self.assertEqual(modules["mpd"]["format-disconnected"], "")
        self.assertEqual(
            modules["mpd"]["tooltip-format"],
            "{artist}\n{albumArtist}\n{album} ({date})\n{title}\n{elapsedTime}/{totalTime}\n{uri}",
        )
        self.assertEqual(
            modules["network"]["tooltip-format-wifi"],
            "{essid}\n{signalStrength}% ({signalStrengthApp})\nIP {ipaddr}\nGateway {gwaddr}",
        )
        self.assertEqual(modules["bluetooth"]["tooltip-format-connected"], "{device_alias}")
        for module in ("wireplumber", "cpu", "memory", "temperature", "battery", "custom/weather", "custom/power", "clock", "tray"):
            self.assertIs(modules[module]["tooltip"], False, module)
        self.assertIn("weather-tui.sh", modules["custom/weather"]["on-click"])
        self.assertEqual(modules["custom/weather"]["exec"], "curl -s --max-time 10 'https://wttr.in/Crewe?format=%t'")
        self.assertEqual(modules["mpd"]["on-scroll-up"], "mpc next")
        self.assertEqual(modules["mpd"]["on-scroll-down"], "mpc prev")
        self.assertEqual(modules["cpu"]["interval"], 10)
        self.assertEqual(modules["memory"]["interval"], 30)
        self.assertEqual(modules["battery"]["interval"], 60)

    def test_five_persistent_workspaces_back_the_native_workspace_module(self):
        layout = (REPO / "config/mango/config.d/layout.conf").read_text().splitlines()
        self.assertEqual(sum(line == "tag_num=5" for line in layout), 1)
        rules = [line for line in layout if line.startswith("tag_rule=")]
        self.assertEqual(len(rules), 5)
        for index in range(1, 6):
            rule = next(line for line in rules if line.startswith(f"tag_rule=id:{index},"))
            self.assertIn("no_hide:1", rule)
            self.assertIn("layout_name:dwindle", rule)

    def test_theme_template_uses_canonical_palette_and_separate_opacity(self):
        adapter = (REPO / "themes/templates/apps/waybar/colors.css.in").read_text()
        for role in (
            "surface", "on_surface", "on_surface_variant", "outline_variant",
            "hover", "on_hover", "surface_container", "primary", "secondary",
            "success", "error",
        ):
            self.assertIn(f"{{{{ palette.{role} }}}}", adapter)
        for opacity in ("panel_surface", "floating_surface", "active_indicator", "divider", "disabled_content"):
            self.assertIn(f"{{{{ css.{opacity} }}}}", adapter)
        self.assertNotIn(":hover", (REPO / "config/waybar/style.css").read_text())
        self.assertIn('@import "generated/colors.css";', (REPO / "config/waybar/style.css").read_text())
        manifest = validator.manifest_entries()["waybar-generated-colors"]
        self.assertEqual(manifest["file_type"], "rendered")
        self.assertEqual(
            manifest["profiles"]["standalone"],
            "xdg_config://waybar/generated/colors.css",
        )

    def test_minimal_is_default_and_waybar_has_one_mango_autostart(self):
        config = (REPO / "config/mango/config.conf").read_text().splitlines()
        self.assertNotIn("exec_once=waybar", config)
        self.assertIn("source=./launch.conf", config)
        self.assertFalse(any(line.startswith("exec_once=") for line in config))
        self.assertNotIn("waybar.service", "\n".join(config))
        launch_source = (REPO / "config/mango/launch.conf.in").read_text()
        self.assertEqual(launch_source.splitlines().count("exec_once=@WAYBAR_DISPATCH@"), 1)
        entries = validator.manifest_entries()
        launch = entries["mango-profile-launch-include"]
        self.assertEqual(
            launch["profile_values"]["standalone"]["waybar_dispatch"], "waybar"
        )
        self.assertEqual(
            launch["profile_values"]["coexist"]["waybar_dispatch"],
            "waybar --config xdg_config://waybar/mango/config.jsonc "
            "--style xdg_config://waybar/mango/style.css",
        )
        minimal_source = REPO / validator.LAYOUTS["minimal"]
        minimal = validator.parse_jsonc(
            minimal_source.read_text().replace(
                "@WAYBAR_MODULES_CONFIG@", json.dumps("/tmp/config/waybar/modules.jsonc")[1:-1]
            )
        )
        self.assertNotIn("width", minimal)
        self.assertEqual(minimal["height"], 34)
        floating = validator.parse_jsonc(
            (REPO / validator.LAYOUTS["floating"]).read_text().replace(
                "@WAYBAR_MODULES_CONFIG@", json.dumps("/tmp/config/waybar/modules.jsonc")[1:-1]
            )
        )
        self.assertEqual(floating["output"], "HDMI-A-2")

    def test_mpd_polling_interval_and_wireplumber_muted_option_are_exact(self):
        modules = validator.parse_jsonc((REPO / "config/waybar/modules.jsonc").read_text())
        self.assertEqual(modules["mpd"]["playing-interval"], 2000)
        self.assertIn("format-bluetooth-muted", validator.MODULE_OPTIONS["wireplumber"])
        self.assertNotIn("format-bluetooth-muted", validator.MODULE_OPTIONS["bluetooth"])

    def test_arch_package_minimum_and_installed_waybar_module_docs(self):
        errors = validator.validate()
        self.assertEqual(errors, [])
        package = yaml.safe_load((REPO / "profiles/packages.yaml").read_text())
        waybar = package["package_sources"]["official_arch"]["waybar"]
        self.assertEqual(waybar["repository"], "extra")
        self.assertEqual(waybar["minimum_version"], "0.16.0")
        self.assertGreaterEqual(validator.installed_waybar_version(), (0, 16, 0))
        self.assertTrue(all((Path("/usr/share/man/man5") / doc).is_file() for doc in validator.MODULE_DOCS.values()))


if __name__ == "__main__":
    unittest.main()
