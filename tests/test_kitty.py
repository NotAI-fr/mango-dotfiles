from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lib.theme import load_palette, matugen_palette, render_template  # noqa: E402

# Kitty ships this parser with its Arch package. Using it directly checks the
# installed configuration grammar and key-map parser without creating a window.
KITTY_LIB = Path("/usr/lib/kitty")
sys.path.insert(0, str(KITTY_LIB))
from kitty.config import load_config as kitty_load_config  # noqa: E402


def matugen_fixture() -> dict:
    palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
    derived = {
        "success", "on_success", "warning", "on_warning", "info", "on_info",
        "muted", "hover", "on_hover",
    }
    colors = {key: value for key, value in palette["colors"].items() if key not in derived}
    colors["surface_variant"] = palette["colors"]["surface_container_high"]
    return matugen_palette(json.dumps({"colors": {"dark": colors}}))


class KittyConfigurationTests(unittest.TestCase):
    def parse_config(self, path: Path):
        errors = []
        options = kitty_load_config(str(path), accumulate_bad_lines=errors)
        self.assertEqual(errors, [], "Kitty config parser reported invalid settings")
        return options

    def assert_settings(self, options):
        self.assertEqual(options.font_size, 14)
        self.assertEqual(options.font_family.family, "FiraMono Nerd Font")
        self.assertEqual(options.font_family.postscript_name, "FiraMonoNF-Regular")
        self.assertEqual(options.initial_window_width, (140, "cells"))
        self.assertEqual(options.initial_window_height, (35, "cells"))
        self.assertEqual(options.background_opacity, 0.85)
        self.assertEqual(options.scrollbar, "never")
        self.assertEqual(options.hide_window_decorations, 1)
        self.assertEqual(options.cursor_shape, 2)  # Kitty parser enum for beam.
        self.assertEqual(tuple(options.window_margin_width), (5, 5, 5, 5))
        self.assertEqual(tuple(options.window_padding_width), (3, 3, 3, 3))
        self.assertEqual(options.allow_remote_control, "yes")
        self.assertEqual(options.cursor_beam_thickness, 1.5)
        self.assertAlmostEqual(options.cursor_blink_interval[0], 0.5)

        control_v = [
            definition
            for key, definitions in options.keyboard_modes[""].keymap.items()
            if key.key == ord("v") and key.mods == 4
            for definition in definitions
        ]
        self.assertTrue(any(item.definition == "paste_from_clipboard" for item in control_v))

    def test_both_profiles_and_all_theme_outputs_parse_without_a_window(self):
        for profile in ("coexist", "standalone"):
            for theme_name in ("monochrome", "catppuccin", "gruvbox", "material_you"):
                with self.subTest(profile=profile, theme=theme_name), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    if profile == "coexist":
                        # Model an existing user Kitty config and prove that the
                        # rendered Mango entrypoint includes it read-only.
                        kitty_dir = root / "config/kitty"
                        kitty_dir.mkdir(parents=True)
                        (kitty_dir / "kitty.conf").write_text(
                            f"include {kitty_dir / 'mango-base.conf'}\n"
                        )

                    install_theme = "monochrome" if theme_name == "material_you" else theme_name
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "scripts/install.py"),
                            "--profile",
                            profile,
                            "--theme",
                            install_theme,
                            "--root",
                            str(root),
                        ],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

                    config = root / "config/kitty" / ("mango.conf" if profile == "coexist" else "kitty.conf")
                    color_file = root / "config/kitty" / (
                        "mango-generated/colors.conf" if profile == "coexist" else "generated/colors.conf"
                    )
                    if theme_name == "material_you":
                        palette = matugen_fixture()
                        generated = render_template(
                            (ROOT / "themes/templates/apps/kitty/colors.conf.in").read_text(),
                            palette,
                        )
                        self.assertNotIn("{{", generated)
                        self.assertNotIn("}}", generated)
                        color_file.write_text(generated)

                    options = self.parse_config(config)
                    self.assert_settings(options)
                    generated = color_file.read_text()
                    ansi = re.findall(r"^(color(?:[0-9]|1[0-5]))\s+(#[0-9A-Fa-f]{6})$", generated, re.M)
                    self.assertEqual({key for key, _ in ansi}, {f"color{i}" for i in range(16)})
                    for key, value in ansi:
                        color = getattr(options, key)
                        self.assertEqual(
                            (color.red, color.green, color.blue),
                            tuple(int(value[index:index + 2], 16) for index in (1, 3, 5)),
                        )

    def test_firamono_nerd_font_is_declared_for_clean_profiles(self):
        manifest = yaml.safe_load((ROOT / "profiles/packages.yaml").read_text())
        self.assertEqual(
            manifest["package_sources"]["official_arch"]["otf-firamono-nerd"]["repository"],
            "extra",
        )
        for profile in ("coexist", "standalone"):
            self.assertIn("otf-firamono-nerd", manifest["profiles"][profile]["required_core_runtime"])


if __name__ == "__main__":
    unittest.main()
