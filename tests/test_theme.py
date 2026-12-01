from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lib.config as config  # noqa: E402
import lib.theme as theme  # noqa: E402
from lib.theme import (  # noqa: E402
    COLOR_ROLES, ThemeError, apply_outputs, generated_outputs, load_palette,
    load_selection, matugen_palette, render_template, resolve_destination,
    selection_path, serialize_palette, validate_palette,
)

ROOT = Path(__file__).resolve().parents[1]


def make_env(root: Path) -> dict[str, str]:
    return {
        "HOME": str(root / "home"),
        "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_DATA_HOME": str(root / "data"),
        "XDG_STATE_HOME": str(root / "state"),
        "XDG_CACHE_HOME": str(root / "cache"),
    }


def sample_matugen_fixture() -> str:
    palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
    standard = set(COLOR_ROLES) - {
        "success", "on_success", "warning", "on_warning", "info", "on_info",
        "muted", "hover", "on_hover",
    }
    colors = {role: value for role, value in palette["colors"].items() if role in standard}
    colors["surface_variant"] = palette["colors"]["surface_container_high"]
    return json.dumps({"colors": {"dark": {key: value.lower() for key, value in colors.items()}}})


def run_cli(*args: str, env: dict[str, str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    child_env = dict(env)
    child_env["PATH"] = os.environ.get("PATH", "/usr/bin:/bin")
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/mango-theme.py"), *args],
        cwd=cwd, env=child_env, text=True, capture_output=True,
    )


class CanonicalPaletteTests(unittest.TestCase):
    def test_json_schema_matches_runtime_role_contract(self):
        schema = json.loads((ROOT / "themes/palette.schema.json").read_text())
        self.assertEqual(set(schema["properties"]["colors"]["required"]), set(COLOR_ROLES))
        self.assertEqual(set(schema["properties"]["colors"]["properties"]), set(COLOR_ROLES))
        self.assertEqual(
            set(schema["properties"]["opacity"]["required"]), set(theme.OPACITY_ROLES),
        )
        self.assertIs(schema["additionalProperties"], False)
        self.assertIs(schema["properties"]["colors"]["additionalProperties"], False)

    def test_each_static_palette_validates_and_round_trips(self):
        for slug in ("monochrome", "catppuccin", "gruvbox"):
            with self.subTest(slug=slug):
                palette = load_palette(ROOT / f"themes/palettes/{slug}.toml")
                self.assertEqual(palette["theme"], slug)
                self.assertEqual(tomllib.loads(serialize_palette(palette)), palette)

    def test_rejects_missing_unknown_and_malformed_values(self):
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        bad = copy.deepcopy(palette)
        del bad["colors"]["primary"]
        with self.assertRaisesRegex(ThemeError, "missing"):
            validate_palette(bad)
        bad = copy.deepcopy(palette)
        bad["colors"]["made_up"] = "#ffffff"
        with self.assertRaisesRegex(ThemeError, "unknown"):
            validate_palette(bad)
        bad = copy.deepcopy(palette)
        bad["colors"]["primary"] = "#fff"
        with self.assertRaisesRegex(ThemeError, "#RRGGBB"):
            validate_palette(bad)
        bad = copy.deepcopy(palette)
        bad["opacity"]["panel"] = 1.1
        with self.assertRaisesRegex(ThemeError, "0..1"):
            validate_palette(bad)

    def test_material_you_fixture_uses_shared_schema_and_derived_roles(self):
        palette = matugen_palette(sample_matugen_fixture())
        self.assertEqual(palette["theme"], "material_you")
        self.assertEqual(palette["colors"]["success"], palette["colors"]["tertiary"])
        self.assertEqual(palette["colors"]["warning"], palette["colors"]["secondary"])
        self.assertEqual(palette["colors"]["muted"], palette["colors"]["on_surface_variant"])
        self.assertEqual(validate_palette(palette), palette)
        with self.assertRaisesRegex(ThemeError, "colors.dark"):
            matugen_palette('{"colors":{}}')

    def test_material_you_rejects_bad_role_values_instead_of_guessing(self):
        document = json.loads(sample_matugen_fixture())
        document["colors"]["dark"]["primary"] = "blue"
        with self.assertRaisesRegex(ThemeError, "missing role primary"):
            matugen_palette(json.dumps(document))

    def test_material_you_accepts_documented_default_hex_role_objects(self):
        document = json.loads(sample_matugen_fixture())
        document["colors"]["dark"] = {
            key: {"default": {"hex": value}} for key, value in document["colors"]["dark"].items()
        }
        palette = matugen_palette(json.dumps(document))
        self.assertEqual(palette["theme"], "material_you")
        self.assertEqual(palette["colors"]["primary"], load_palette(ROOT / "themes/palettes/monochrome.toml")["colors"]["primary"])

    def test_primary_accents_remain_distinct_and_match_original_focus_roles(self):
        expected = {
            "monochrome": ("#D3D3D3", "#888888", 0.75),
            "catppuccin": ("#B4BEFE", "#89B4FA", 0.80),
            "gruvbox": ("#FABD2F", "#A89984", 0.90),
        }
        for slug, (primary, secondary, panel_alpha) in expected.items():
            with self.subTest(slug=slug):
                palette = load_palette(ROOT / f"themes/palettes/{slug}.toml")
                colors = palette["colors"]
                self.assertEqual((colors["primary"], colors["secondary"]), (primary, secondary))
                self.assertNotEqual(colors["primary"], colors["secondary"])
                self.assertEqual(palette["opacity"]["panel"], panel_alpha)


class ManifestOutputTests(unittest.TestCase):
    def test_theme_outputs_are_explicit_and_only_for_integrated_apps(self):
        manifest = config.load_manifest()
        self.assertEqual(manifest["theme_selection"], "xdg_config://mango/theme.toml")
        entries = theme.theme_output_entries(manifest)
        self.assertEqual(
            {entry["id"] for entry in entries},
            {"mango-generated-colors", "waybar-generated-colors",
             "rofi-generated-colors", "kitty-generated-colors", "swaync-generated-colors",
             "luciole-generated-colors"},
        )
        for entry in entries:
            self.assertIs(entry["theme_output"], True)
            self.assertNotIn("ownership", entry)
            self.assertNotIn("deployment_group", entry)
            for profile in ("coexist", "standalone"):
                target = entry["profiles"][profile]
                self.assertIsInstance(target, str)
                self.assertTrue(target.startswith("xdg_config://"))
                self.assertNotIn("xdg_state", target)
                self.assertNotIn("xdg_data", target)

    def test_outputs_cover_both_profiles_and_integrated_apps(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
            expected = {
                "coexist": {
                    root / "config/mango/generated/colors.conf",
                    root / "config/waybar/mango/generated/colors.css",
                    root / "config/rofi/mango-generated/colors.rasi",
                    root / "config/kitty/mango-generated/colors.conf",
                    root / "config/swaync/generated/colors.css",
                    root / "config/luciole/colors.toml",
                },
                "standalone": {
                    root / "config/mango/generated/colors.conf",
                    root / "config/waybar/generated/colors.css",
                    root / "config/rofi/generated/colors.rasi",
                    root / "config/kitty/generated/colors.conf",
                    root / "config/swaync/generated/colors.css",
                    root / "config/luciole/colors.toml",
                },
            }
            for profile, destinations in expected.items():
                with self.subTest(profile=profile):
                    outputs, uris = generated_outputs(palette, profile, env)
                    self.assertEqual(set(outputs), destinations)
                    self.assertEqual(set(uris), destinations)
                    self.assertTrue(all(uri.startswith("xdg_config://") for uri in uris.values()))
                    self.assertFalse(any("xdg_state" in uri or "xdg_data" in uri for uri in uris.values()))

    def test_theme_entries_reject_installer_framework_fields(self):
        manifest = copy.deepcopy(config.load_manifest())
        entry = next(item for item in manifest["entries"] if item.get("theme_output") is True)
        entry["ownership"] = {"manager": "mango-dotfiles-theme-renderer"}
        with self.assertRaisesRegex(ThemeError, "installer framework fields"):
            theme.theme_output_entries(manifest)


class SharedRendererTests(unittest.TestCase):
    def test_rofi_and_waybar_derivations_preserve_opacity_and_semantic_roles(self):
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        output = render_template((ROOT / "themes/templates/apps/rofi/colors.rasi.in").read_text(), palette)
        self.assertIn("background: #1E1E1EBF", output)
        self.assertIn("background-alt: #2020208A", output)
        self.assertIn("selected: #88888849", output)
        self.assertIn("active: #D8DDD549", output)
        self.assertIn("urgent: #FF555549", output)
        waybar = render_template((ROOT / "themes/templates/apps/waybar/colors.css.in").read_text(), palette)
        self.assertIn("@define-color panel_surface rgba(30, 30, 30, 0.75)", waybar)
        self.assertIn("@define-color active_indicator rgba(211, 211, 211, 0.21)", waybar)
        self.assertIn("@define-color divider rgba(58, 58, 58, 0.29)", waybar)

    def test_every_app_template_renders_static_and_material_inputs(self):
        static = load_palette(ROOT / "themes/palettes/monochrome.toml")
        dynamic = matugen_palette(sample_matugen_fixture())
        templates = sorted((ROOT / "themes/templates/apps").glob("*/*.in"))
        self.assertGreaterEqual(len(templates), 8)
        for template in templates:
            source = template.read_text()
            for palette in (static, dynamic):
                with self.subTest(template=template.name, theme=palette["theme"]):
                    output = render_template(source, palette)
                    self.assertNotIn("{{", output)
                    self.assertNotIn("}}", output)
                    self.assertIn("#", output)
                    if template.parts[-2] == "luciole":
                        rendered = tomllib.loads(output)
                        self.assertIn("primary", rendered["colors"])
                        self.assertEqual(rendered["dark"]["surface"], palette["colors"]["surface"])
                    if template.parts[-2] == "rmpc":
                        self.assertIn("background_color:", output)
                        self.assertIn("highlighted_item_style:", output)
                        self.assertNotIn("foreground:", output)

    def test_unknown_and_unresolved_placeholders_fail(self):
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        with self.assertRaisesRegex(ThemeError, "unknown template placeholder"):
            render_template("{{ palette.not_a_role }}", palette)
        with self.assertRaisesRegex(ThemeError, "unresolved or malformed"):
            render_template("{{ palette.surface", palette)


class ThemeApplicationTests(unittest.TestCase):
    def assert_no_theme_state(self, root: Path, env: dict[str, str]) -> None:
        self.assertFalse(Path(env["XDG_STATE_HOME"]).exists())
        self.assertFalse((root / "data").exists())
        self.assertFalse((root / "cache").exists())
        if (root / "config").exists():
            forbidden = {"ownership.json", "transaction.json", "current-palette.toml", "selection.json"}
            for path in (root / "config").rglob("*"):
                self.assertNotIn(path.name, forbidden, path)
                self.assertNotIn("transactions", path.parts, path)
                self.assertNotIn("backups", path.parts, path)

    def test_static_apply_writes_every_app_and_updates_selection_last(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            calls = []
            original = theme.atomic_write
            def recording(path, data, mode):
                calls.append(path)
                return original(path, data, mode)
            with mock.patch.object(theme, "atomic_write", side_effect=recording):
                paths, selected = theme.apply_theme("monochrome", "coexist", env=env)
            self.assertEqual(len(paths), 6)
            self.assertEqual(len(calls), 7)
            self.assertEqual(calls[-1], selected)
            self.assertEqual(selected, root / "config/mango/theme.toml")
            self.assertEqual(tomllib.loads(selected.read_text()), {
                "profile": "coexist", "theme": "monochrome",
            })
            self.assertEqual(selected.stat().st_mode & 0o777, 0o644)
            self.assert_no_theme_state(root, env)

    def test_all_static_themes_render_every_integrated_app_for_both_profiles(self):
        for slug in ("monochrome", "catppuccin", "gruvbox"):
            palette = load_palette(ROOT / f"themes/palettes/{slug}.toml")
            for profile in ("coexist", "standalone"):
                with self.subTest(theme=slug, profile=profile), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    paths, _ = theme.apply_theme(slug, profile, env=make_env(root))
                    self.assertEqual(len(paths), 6)
                    for path in paths:
                        content = path.read_text()
                        self.assertNotIn("{{", content)
                        self.assertNotIn("}}", content)
                        self.assertTrue(content.strip())
                    kitty = next(path for path in paths if path.name == "colors.conf" and "kitty" in path.parts).read_text()
                    self.assertIn("color4 " + palette["colors"]["secondary"], kitty)
                    self.assertIn("color5 " + palette["colors"]["primary"], kitty)

    def test_material_fixture_runs_through_shared_apply_pipeline(self):
        palette = matugen_palette(sample_matugen_fixture())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            wallpaper = root / "wallpaper.png"
            wallpaper.write_bytes(b"fixture")
            with mock.patch.object(theme, "run_matugen", return_value=palette) as run:
                paths, selected = theme.apply_theme("material_you", "standalone", wallpaper, env=env)
            run.assert_called_once_with(wallpaper)
            self.assertEqual(len(paths), 6)
            self.assertEqual(tomllib.loads(selected.read_text())["theme"], "material_you")
            for path in paths:
                self.assertTrue(path.read_text().strip())

    def test_mango_and_waybar_parsers_accept_all_themes_and_profiles(self):
        try:
            import gi
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gtk
        except (ImportError, ValueError) as exc:
            self.skipTest(f"GTK 3 Python bindings unavailable for CSS parsing: {exc}")

        for profile in ("coexist", "standalone"):
            for slug in ("monochrome", "catppuccin", "gruvbox", "material_you"):
                with self.subTest(profile=profile, theme=slug), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    fallback = slug if slug != "material_you" else "monochrome"
                    installed = subprocess.run(
                        [sys.executable, str(ROOT / "scripts/install.py"), "--profile", profile,
                         "--theme", fallback, "--root", str(root)],
                        cwd=ROOT, text=True, capture_output=True,
                    )
                    self.assertEqual(installed.returncode, 0, installed.stderr or installed.stdout)
                    env = make_env(root)
                    if slug == "material_you":
                        palette = matugen_palette(sample_matugen_fixture())
                        outputs, uris = generated_outputs(palette, profile, env)
                        apply_outputs(outputs, uris=uris, env=env)

                    config_file = root / "config/mango/config.conf"
                    parsed = subprocess.run(
                        ["mango", "-c", str(config_file), "-p"], capture_output=True, text=True,
                    )
                    parser_output = parsed.stdout + parsed.stderr
                    self.assertEqual(parsed.returncode, 0, parser_output)
                    self.assertNotIn("[ERROR]", parser_output)

                    colors = root / "config/waybar" / (
                        "mango/generated/colors.css" if profile == "coexist" else "generated/colors.css"
                    )
                    provider = Gtk.CssProvider()
                    provider.load_from_path(str(colors))

    def test_generated_outputs_have_app_formats_and_no_placeholders(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            palette = load_palette(ROOT / "themes/palettes/catppuccin.toml")
            for profile in ("coexist", "standalone"):
                with self.subTest(profile=profile):
                    paths, _ = theme.apply_theme("catppuccin", profile, env=env)
                    text = {str(path): path.read_text() for path in paths}
                    for path, content in text.items():
                        self.assertNotIn("{{", content, path)
                        self.assertNotIn("}}", content, path)
                    mango = (root / "config/mango/generated/colors.conf").read_text()
                    self.assertIn("0x" + palette["colors"]["surface"][1:].upper() + "FF", mango)
                    waybar = (root / "config/waybar" / ("mango/generated/colors.css" if profile == "coexist" else "generated/colors.css")).read_text()
                    self.assertIn("@define-color surface " + palette["colors"]["surface"], waybar)
                    rofi = (root / "config/rofi" / ("mango-generated/colors.rasi" if profile == "coexist" else "generated/colors.rasi")).read_text()
                    expected_alpha = f"{round(palette['opacity']['panel'] * 255):02X}"
                    self.assertIn("background: " + palette["colors"]["surface"].upper() + expected_alpha, rofi)
                    self.assertIn("background-alt:", rofi)
                    self.assertIn("selected: " + palette["colors"]["secondary"].upper(), rofi)
                    self.assertIn("active: " + palette["colors"]["success"].upper(), rofi)
                    self.assertIn("urgent: " + palette["colors"]["error"].upper(), rofi)
                    kitty = (root / "config/kitty" / ("mango-generated/colors.conf" if profile == "coexist" else "generated/colors.conf")).read_text()
                    self.assertIn("background " + palette["colors"]["surface"], kitty)

    def test_reapply_and_theme_switch_update_ordinary_config_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            waybar = root / "config/waybar/generated/colors.css"
            theme.apply_theme("monochrome", "standalone", env=env)
            monochrome = waybar.read_text()
            theme.apply_theme("gruvbox", "standalone", env=env)
            gruvbox = waybar.read_text()
            self.assertNotEqual(monochrome, gruvbox)
            self.assertEqual(load_selection(env), {"profile": "standalone", "theme": "gruvbox"})
            theme.apply_theme("gruvbox", "standalone", env=env)
            self.assertEqual(waybar.read_text(), gruvbox)
            self.assert_no_theme_state(root, env)

    def test_dry_run_returns_outputs_without_creating_anything(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            paths, selected = theme.apply_theme("monochrome", "standalone", env=env, dry_run=True)
            self.assertEqual(len(paths), 6)
            self.assertEqual(selected, root / "config/mango/theme.toml")
            self.assertFalse((root / "config").exists())
            self.assertFalse(Path(env["XDG_STATE_HOME"]).exists())

    def test_material_you_renders_fixture_and_persists_wallpaper_reference(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            wallpaper = root / "wallpaper.png"
            wallpaper.write_bytes(b"not really an image")
            palette = matugen_palette(sample_matugen_fixture())
            with mock.patch.object(theme, "run_matugen", return_value=palette) as run:
                paths, selected = theme.apply_theme("material_you", "coexist", wallpaper, env=env)
            run.assert_called_once()
            self.assertEqual(len(paths), 6)
            self.assertEqual(load_selection(env), {
                "profile": "coexist", "theme": "material_you",
                "wallpaper": str(wallpaper.resolve()),
            })
            generated = (root / "config/mango/generated/colors.conf").read_text()
            self.assertIn("0x" + palette["colors"]["surface"][1:].upper() + "FF", generated)
            self.assert_no_theme_state(root, env)

    def test_material_you_requires_wallpaper_and_static_rejects_wallpaper(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            with self.assertRaisesRegex(ThemeError, "requires a wallpaper"):
                theme.apply_theme("material_you", "standalone", env=env)
            with self.assertRaisesRegex(ThemeError, "only valid for material_you"):
                theme.apply_theme("monochrome", "standalone", root / "wallpaper.png", env=env)
            self.assertFalse((root / "config").exists())

    def test_missing_matugen_has_an_actionable_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            wallpaper = Path(temporary) / "wallpaper.png"
            wallpaper.write_bytes(b"fixture")
            with mock.patch.object(theme, "matugen_version", side_effect=ThemeError(
                "Material You requires Matugen >= 4.2.0; install the official Arch Extra package"
            )):
                with self.assertRaisesRegex(ThemeError, "official Arch Extra package"):
                    theme.run_matugen(wallpaper)

    def test_matugen_invocation_uses_noninteractive_dark_json_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            wallpaper = Path(temporary) / "wallpaper.png"
            wallpaper.write_bytes(b"fixture")
            result = subprocess.CompletedProcess(
                args=["matugen"], returncode=0, stdout=sample_matugen_fixture(), stderr="",
            )
            with mock.patch.object(theme, "matugen_version", return_value=(4, 2, 0)), \
                    mock.patch.object(theme.subprocess, "run", return_value=result) as invoke:
                palette = theme.run_matugen(wallpaper)
            args = invoke.call_args.args[0]
            self.assertEqual(args[1:3], ["image", str(wallpaper.resolve())])
            self.assertIn("--mode", args)
            self.assertIn("dark", args)
            self.assertIn("--json", args)
            self.assertIn("--old-json-output", args)
            self.assertIn("--source-color-index", args)
            self.assertNotIn("-c", args)
            self.assertEqual(palette["theme"], "material_you")

    def test_invalid_palette_and_template_fail_before_app_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            bad = root / "bad-palette.toml"
            bad.write_text("[colors]\nprimary = '#fff'\n")
            with self.assertRaises(ThemeError):
                load_palette(bad)
            target = root / "config/kitty/mango-generated/colors.conf"
            target.parent.mkdir(parents=True)
            target.write_text("user colors\n")
            with mock.patch.object(theme, "render_template", side_effect=ThemeError("bad template")):
                with self.assertRaisesRegex(ThemeError, "bad template"):
                    theme.apply_theme("monochrome", "standalone", env=env)
            self.assertEqual(target.read_text(), "user colors\n")
            self.assertFalse((root / "config/mango/theme.toml").exists())

    def test_invalid_selection_is_rejected_before_color_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            selected = selection_path(env)
            selected.parent.mkdir(parents=True)
            selected.write_text("profile = 'nope'\ntheme = 'monochrome'\n")
            with self.assertRaisesRegex(ThemeError, "profile"):
                load_selection(env)
            result = run_cli("apply", "monochrome", "--profile", "standalone", env=env)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse((root / "config/mango/generated/colors.conf").exists())

    def test_symlinked_selection_is_rejected_before_color_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            selected = selection_path(env)
            selected.parent.mkdir(parents=True)
            outside = root / "outside.toml"
            outside.write_text("profile = 'standalone'\ntheme = 'monochrome'\n")
            selected.symlink_to(outside)
            with self.assertRaisesRegex(ThemeError, "symlink"):
                theme.apply_theme("monochrome", "standalone", env=env)
            self.assertFalse((root / "config/mango/generated/colors.conf").exists())


class PathSafetyTests(unittest.TestCase):
    def test_traversal_and_protected_namespaces_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            roots = theme.xdg_roots(make_env(Path(temporary)))
            for uri in (
                "xdg_config://../escape",
                "xdg_config://mango/../../escape",
                "xdg_config://i3/colors",
                "xdg_config://polybar/colors",
                "xdg_config://picom/colors",
                "xdg_config://dunst/colors",
            ):
                with self.subTest(uri=uri), self.assertRaises(ThemeError):
                    resolve_destination(uri, roots)

    def test_manifest_destination_traversal_is_rejected(self):
        manifest = copy.deepcopy(config.load_manifest())
        entry = next(item for item in manifest["entries"] if item.get("theme_output") is True)
        entry["profiles"]["standalone"] = "xdg_config://../escape"
        with tempfile.TemporaryDirectory() as temporary:
            env = make_env(Path(temporary))
            with self.assertRaisesRegex(ThemeError, "unsafe"):
                generated_outputs(load_palette(ROOT / "themes/palettes/monochrome.toml"), "standalone", env, manifest)

    def test_symlinked_destination_and_ancestor_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            roots = theme.xdg_roots(env)
            outside = root / "outside"
            outside.mkdir()
            (root / "config/rofi").mkdir(parents=True)
            (root / "config/rofi/mango-generated").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ThemeError, "symlink"):
                resolve_destination("xdg_config://rofi/mango-generated/colors.rasi", roots)
            (root / "config/kitty").mkdir(parents=True)
            (root / "config/kitty/generated").mkdir()
            target = root / "config/kitty/generated/colors.conf"
            target.symlink_to(outside / "colors.conf")
            with self.assertRaisesRegex(ThemeError, "symlink"):
                resolve_destination("xdg_config://kitty/generated/colors.conf", roots)

    def test_apply_outputs_preflights_every_destination_before_writing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            good = root / "config/app/good"
            bad = root / "escape"
            with self.assertRaises(ThemeError):
                apply_outputs(
                    {good: b"good\n", bad: b"bad\n"},
                    uris={good: "xdg_config://app/good", bad: "xdg_config://../escape"},
                    env=env,
                )
            self.assertFalse(good.exists())
            self.assertFalse(bad.exists())

    def test_apply_outputs_rejects_non_config_roots(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            target = root / "state/mango-dotfiles/colors"
            with self.assertRaisesRegex(ThemeError, "application config"):
                apply_outputs({target: b"x\n"}, uris={target: "xdg_state://mango-dotfiles/colors"}, env=env)
            self.assertFalse(target.exists())


class ThemeCliTests(unittest.TestCase):
    def test_list_and_validate_run_directly_from_the_repository(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = make_env(Path(temporary))
            listed = run_cli("list", env=env)
            self.assertEqual(listed.returncode, 0, listed.stderr)
            self.assertIn("monochrome", listed.stdout)
            self.assertIn("material_you", listed.stdout)
            checked = run_cli("validate", str(ROOT / "themes/palettes/monochrome.toml"), env=env)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertIn("monochrome", checked.stdout)

    def test_cli_apply_then_reapply_uses_ordinary_selection_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            first = run_cli("apply", "catppuccin", "--profile", "standalone", env=env, cwd=root)
            self.assertEqual(first.returncode, 0, first.stderr)
            colors = root / "config/waybar/generated/colors.css"
            before = colors.read_text()
            second = run_cli("apply", "--profile", "standalone", env=env)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(colors.read_text(), before)
            self.assertEqual(load_selection(env)["theme"], "catppuccin")
            self.assertFalse((root / "state").exists())

    def test_cli_dry_run_and_missing_profile_do_not_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            dry = run_cli("apply", "monochrome", "--profile", "standalone", "--dry-run", env=env)
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertFalse((root / "config").exists())
            missing = run_cli("apply", "monochrome", env=env)
            self.assertEqual(missing.returncode, 2)
            self.assertIn("--profile is required", missing.stderr)

    def test_cli_material_you_requires_wallpaper_and_has_no_rollback(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = make_env(Path(temporary))
            material = run_cli("apply", "material_you", "--profile", "standalone", env=env)
            self.assertEqual(material.returncode, 2)
            self.assertIn("requires --wallpaper", material.stderr)
            rollback = run_cli("rollback", "deadbeef", env=env)
            self.assertNotEqual(rollback.returncode, 0)

    def test_cli_rejects_invalid_palette(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            bad = root / "bad.toml"
            bad.write_text("schema_version = 1\ntheme = 'monochrome'\n")
            result = run_cli("validate", str(bad), env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("palette", result.stderr)


if __name__ == "__main__":
    unittest.main()
