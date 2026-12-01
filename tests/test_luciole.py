from __future__ import annotations

import configparser
import json
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lib.theme as theme  # noqa: E402


# The exact 28 roles in Luciole's colors.toml parser. The canonical palette
# carries extra status roles that Luciole does not consume.
LUCIOLE_ROLES = {
    "primary", "on_primary", "primary_container", "on_primary_container",
    "secondary", "on_secondary", "secondary_container", "on_secondary_container",
    "tertiary", "on_tertiary", "tertiary_container", "on_tertiary_container",
    "error", "on_error", "error_container", "on_error_container",
    "surface", "on_surface", "on_surface_variant", "surface_container_low",
    "surface_container", "surface_container_high", "surface_container_highest",
    "outline_variant", "shadow", "scrim", "hover", "on_hover",
}

# Documented [browser] keys accepted by Luciole's configuration parser. Values
# in config.toml are checked separately; this set catches invented keys.
DOCUMENTED_BROWSER_KEYS = {
    "view_mode", "remember_folder_views", "grid_icon_size", "list_icon_size",
    "miller_icon_size", "density", "filename_truncation", "show_size_caption",
    "show_type_caption", "show_modified_caption", "show_emblems",
    "selection_gutters", "show_hidden", "show_backups", "always_show_tab_bar",
    "center_tabs", "always_show_status_bar", "compact_menus",
    "context_menu_icons", "show_close_buttons", "show_sidebar_button",
    "show_parent_button", "show_new_folder_button", "show_sort_button",
    "show_view_switch", "operations_button", "toolbar_order",
    "reduce_animations", "use_ssd", "show_folder_in_title", "color_scheme",
    "background_opacity", "corner_radius_scale", "sort_by", "sort_descending",
    "directories_first", "hidden_last", "group_by", "sidebar_width",
    "show_sidebar", "sidebar_tree", "show_drives", "show_network",
    "show_recent", "remember_recent", "expandable_folders",
    "calculate_folder_sizes", "folder_size_limit", "disk_usage_limit",
    "show_preview", "chooser_show_preview", "chooser_start_folder",
    "chooser_view_mode", "chooser_sort_by", "chooser_sort_descending",
    "chooser_directories_first", "chooser_hidden_last", "chooser_show_hidden",
    "chooser_grid_icon_size", "chooser_list_icon_size", "preview_width",
    "miller_column_width", "miller_show_parents", "column_order",
    "name_column_width", "type_column_width", "size_column_width",
    "modified_column_width", "accessed_column_width", "created_column_width",
    "owner_column_width", "group_column_width", "permissions_column_width",
    "location_column_width", "thumbnail_policy", "thumbnail_max_file_mib",
    "thumbnail_cache_mib", "terminal_command", "keybinds", "confirm_drive_removal",
    "confirm_permanent_deletion", "switch_to_new_tab",
}


def make_env(root: Path) -> dict[str, str]:
    return {
        "HOME": str(root / "home"),
        "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_DATA_HOME": str(root / "data"),
        "XDG_STATE_HOME": str(root / "state"),
        "XDG_CACHE_HOME": str(root / "cache"),
    }


def material_palette() -> dict:
    palette = theme.load_palette(ROOT / "themes/palettes/monochrome.toml")
    standard = set(theme.COLOR_ROLES) - {
        "success", "on_success", "warning", "on_warning", "info", "on_info",
        "muted", "hover", "on_hover",
    }
    colors = {role: value for role, value in palette["colors"].items() if role in standard}
    colors["surface_variant"] = palette["colors"]["surface_container_high"]
    return theme.matugen_palette(json.dumps({"colors": {"dark": colors}}))


class LucioleConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = tomllib.loads((ROOT / "config/luciole/config.toml").read_text())

    def test_base_config_uses_only_documented_supported_keys(self):
        self.assertEqual(self.config["schema_version"], 1)
        self.assertEqual(set(self.config), {"schema_version", "browser"})
        browser = self.config["browser"]
        self.assertLessEqual(set(browser), DOCUMENTED_BROWSER_KEYS)
        self.assertNotIn("font", browser)
        self.assertNotIn("font_name", browser)

    def test_compact_dark_preview_and_navigation_values(self):
        browser = self.config["browser"]
        expected = {
            "view_mode": "grid",
            "grid_icon_size": 80,
            "density": "compact",
            "show_hidden": False,
            "directories_first": True,
            "sort_by": "name",
            "group_by": "none",
            "show_preview": True,
            "chooser_show_preview": True,
            "preview_width": 320,
            "thumbnail_policy": "local",
            "thumbnail_max_file_mib": 64,
            "always_show_tab_bar": True,
            "switch_to_new_tab": True,
            "show_sidebar": True,
            "sidebar_width": 206,
            "show_drives": True,
            "show_network": True,
            "show_recent": True,
            "color_scheme": "dark",
            "background_opacity": 1.0,
            "compact_menus": True,
            "reduce_animations": True,
            "calculate_folder_sizes": False,
            "confirm_permanent_deletion": True,
            "confirm_drive_removal": True,
        }
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertEqual(browser[key], value)
        self.assertGreaterEqual(browser["sidebar_width"], 160)
        self.assertLessEqual(browser["sidebar_width"], 400)
        self.assertGreaterEqual(browser["preview_width"], 208)
        self.assertLessEqual(browser["preview_width"], 800)


class LuciolePaletteTests(unittest.TestCase):
    def outputs_for(self, palette: dict, profile: str):
        with tempfile.TemporaryDirectory() as temporary:
            env = make_env(Path(temporary))
            outputs, uris = theme.generated_outputs(palette, profile, env=env)
            target = Path(env["XDG_CONFIG_HOME"]) / "luciole/colors.toml"
            self.assertIn(target, outputs)
            self.assertEqual(uris[target], "xdg_config://luciole/colors.toml")
            return tomllib.loads(outputs[target].decode())

    def test_all_four_palettes_map_every_role_into_all_tables(self):
        palettes = {
            slug: theme.load_palette(ROOT / f"themes/palettes/{slug}.toml")
            for slug in ("monochrome", "catppuccin", "gruvbox")
        }
        palettes["material_you"] = material_palette()
        for slug, palette in palettes.items():
            for profile in ("coexist", "standalone"):
                with self.subTest(theme=slug, profile=profile):
                    rendered = self.outputs_for(palette, profile)
                    self.assertEqual(set(rendered), {"colors", "dark", "light"})
                    expected = {role: palette["colors"][role] for role in LUCIOLE_ROLES}
                    for table in ("colors", "dark", "light"):
                        self.assertEqual(set(rendered[table]), LUCIOLE_ROLES)
                        self.assertEqual(rendered[table], expected)

    def test_template_has_no_unsupported_color_roles(self):
        source = (ROOT / "themes/templates/apps/luciole/colors.toml.in").read_text()
        palette = theme.load_palette(ROOT / "themes/palettes/monochrome.toml")
        rendered = tomllib.loads(theme.render_template(source, palette))
        for table in ("colors", "dark", "light"):
            self.assertEqual(set(rendered[table]), LUCIOLE_ROLES)


class PortalTests(unittest.TestCase):
    def test_mango_portal_override_preserves_capture_and_adds_luciole(self):
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(ROOT / "config/xdg-desktop-portal/mango-portals.conf")
        self.assertEqual(set(parser.sections()), {"preferred"})
        preferred = parser["preferred"]
        self.assertEqual(preferred["default"], "gtk")
        self.assertEqual(preferred["org.freedesktop.impl.portal.ScreenCast"], "wlr")
        self.assertEqual(preferred["org.freedesktop.impl.portal.Screenshot"], "wlr")
        self.assertEqual(preferred["org.freedesktop.impl.portal.Inhibit"], "none")
        self.assertEqual(
            preferred["org.freedesktop.impl.portal.FileChooser"], "luciole;gtk"
        )


class PackageManifestTests(unittest.TestCase):
    def setUp(self):
        self.packages = yaml.safe_load((ROOT / "profiles/packages.yaml").read_text())

    def test_luciole_is_required_standalone_and_optional_coexist(self):
        standalone = self.packages["profiles"]["standalone"]
        coexist = self.packages["profiles"]["coexist"]
        self.assertIn("luciole-git", standalone["required_applications"]["aur"])
        self.assertIn("luciole_file_picker", standalone["required_feature_dependencies"])
        self.assertNotIn("luciole-git", coexist["required_applications"]["aur"])
        self.assertNotIn(
            "luciole-git", self.packages["groups"]["required_applications"]["aur"]
        )
        self.assertIn("luciole-git", coexist["optional_applications"])
        self.assertIn("luciole_file_picker", coexist["optional_features"])

    def test_gvfs_is_a_required_file_manager_feature_dependency(self):
        groups = self.packages["groups"]
        features = groups["required_feature_dependencies"]
        self.assertIn("gvfs", features["luciole_file_picker"])
        self.assertNotIn("gvfs", groups["optional_utilities"])
        self.assertEqual(
            self.packages["package_sources"]["official_arch"]["gvfs"]["purpose"],
            "required-Luciole-trash-and-remote-files",
        )
        sources = self.packages["package_sources"]["official_arch"]
        for package in ("gvfs-smb", "gvfs-dnssd", "glib-networking"):
            with self.subTest(package=package):
                self.assertIn(package, groups["optional_utilities"])
                self.assertTrue(
                    sources[package]["purpose"].startswith("optional-Luciole")
                )


if __name__ == "__main__":
    unittest.main()
