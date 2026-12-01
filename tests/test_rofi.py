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


def material_fixture() -> dict:
    palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
    derived = {"success", "on_success", "warning", "on_warning", "info", "on_info", "muted", "hover", "on_hover"}
    standard = {role: value for role, value in palette["colors"].items() if role not in derived}
    standard["surface_variant"] = palette["colors"]["surface_container_high"]
    return matugen_palette(json.dumps({"colors": {"dark": standard}}))


class RofiIntegrationTests(unittest.TestCase):
    def validate_rofi(self, config: Path) -> str:
        parsed = subprocess.run(
            ["rofi", "-rasi-validate", str(config)], capture_output=True, text=True
        )
        self.assertEqual(parsed.returncode, 0, parsed.stderr or parsed.stdout)
        dumped = subprocess.run(
            ["rofi", "-dump-theme", "-config", str(config)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(dumped.returncode, 0, dumped.stderr or dumped.stdout)
        self.assertIn('"FiraMono Nerd Font 12"', dumped.stdout)
        self.assertIn("620px", dumped.stdout)
        self.assertIn("element selected.normal", dumped.stdout)
        self.assertNotIn("{{", dumped.stdout)
        return dumped.stdout

    def test_both_profiles_load_each_palette_with_installed_rofi(self):
        # Exercise the actual installer renderer in temporary XDG roots for
        # static themes, then the same shared adapter with a Matugen fixture.
        for profile in ("coexist", "standalone"):
            for theme in ("monochrome", "catppuccin", "gruvbox"):
                with self.subTest(profile=profile, theme=theme), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "scripts/install.py"),
                            "--profile",
                            profile,
                            "--theme",
                            theme,
                            "--root",
                            str(root),
                        ],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
                    config_name = "mango.rasi" if profile == "coexist" else "config.rasi"
                    self.validate_rofi(root / "config/rofi" / config_name)

            with self.subTest(profile=profile, theme="material_you"), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                rofi_dir = root / "config/rofi"
                color_dir = rofi_dir / ("mango-generated" if profile == "coexist" else "generated")
                color_dir.mkdir(parents=True)
                colors = render_template(
                    (ROOT / "themes/templates/apps/rofi/colors.rasi.in").read_text(),
                    material_fixture(),
                )
                self.assertNotIn("{{", colors)
                self.assertNotIn("}}", colors)
                for value in __import__("re").findall(r":\s*(#[0-9A-Fa-f]+);", colors):
                    self.assertIn(len(value), (7, 9), value)
                color_path = color_dir / "colors.rasi"
                color_path.write_text(colors)
                source = (ROOT / "config/rofi/config.rasi.in").read_text()
                source = source.replace("@ROFI_THEME_COLORS@", str(color_path))
                config_name = "mango.rasi" if profile == "coexist" else "config.rasi"
                config = rofi_dir / config_name
                config.parent.mkdir(parents=True, exist_ok=True)
                config.write_text(source)
                self.validate_rofi(config)

    def validate_wallpaper_rofi(self, config: Path) -> None:
        parsed = subprocess.run(
            ["rofi", "-rasi-validate", str(config)], capture_output=True, text=True
        )
        self.assertEqual(parsed.returncode, 0, parsed.stderr or parsed.stdout)
        dumped = subprocess.run(
            ["rofi", "-dump-theme", "-config", str(config)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(dumped.returncode, 0, dumped.stderr or dumped.stdout)
        self.assertRegex(dumped.stdout, r"width:\s+700px")
        self.assertRegex(dumped.stdout, r"height:\s+600px")
        self.assertRegex(dumped.stdout, r"columns:\s+3;")
        self.assertRegex(dumped.stdout, r"lines:\s+3;")
        self.assertRegex(dumped.stdout, r"size:\s+160px")
        self.assertIn("element selected.normal", dumped.stdout)
        self.assertIn("message", dumped.stdout)

    def test_wallpaper_picker_theme_loads_in_both_profiles(self):
        for profile in ("coexist", "standalone"):
            for theme in ("monochrome", "catppuccin", "gruvbox"):
                with self.subTest(profile=profile, theme=theme), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "scripts/install.py"),
                            "--profile",
                            profile,
                            "--theme",
                            theme,
                            "--root",
                            str(root),
                        ],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
                    self.validate_wallpaper_rofi(root / "config/rofi/mango-wallpaper.rasi")

            with self.subTest(profile=profile, theme="material_you"), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                rofi_dir = root / "config/rofi"
                color_dir = rofi_dir / ("mango-generated" if profile == "coexist" else "generated")
                color_dir.mkdir(parents=True)
                colors = render_template(
                    (ROOT / "themes/templates/apps/rofi/colors.rasi.in").read_text(),
                    material_fixture(),
                )
                color_path = color_dir / "colors.rasi"
                color_path.write_text(colors)
                source = (ROOT / "config/rofi/wallpaper.rasi.in").read_text()
                config = rofi_dir / "mango-wallpaper.rasi"
                config.write_text(source.replace("@ROFI_THEME_COLORS@", str(color_path)))
                self.validate_wallpaper_rofi(config)

    def test_launcher_and_calculator_commands_remain_available(self):
        manifest = yaml.safe_load((ROOT / "profiles/deployment-map.yaml").read_text())
        launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
        self.assertIn("rofi -config", launch["profile_values"]["coexist"]["rofi_dispatch"])
        self.assertIn("-show drun", launch["profile_values"]["coexist"]["rofi_dispatch"])
        self.assertEqual(launch["profile_values"]["standalone"]["rofi_dispatch"], "spawn,rofi -show drun")

        package_manifest = yaml.safe_load((ROOT / "profiles/packages.yaml").read_text())
        self.assertEqual(
            package_manifest["package_sources"]["official_arch"]["rofi-calc"]["repository"],
            "extra",
        )
        for profile in ("coexist", "standalone"):
            self.assertIn("calculator", package_manifest["profiles"][profile]["required_feature_dependencies"])
        if not Path("/usr/lib/rofi/libcalc.so").exists():
            self.skipTest("rofi-calc plugin is not installed on this host")
        result = subprocess.run(
            ["rofi", "-no-config", "-modi", "calc", "-show", "calc", "-dump-config"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn('modes: "calc"', result.stdout)


if __name__ == "__main__":
    unittest.main()
