from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml


REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("mango_deploy", REPO / "scripts/mango-deploy.py")
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)
sys.path.insert(0, str(REPO / "scripts"))
import lib.theme as theme  # noqa: E402


class MangoDeployPrototypeTests(unittest.TestCase):
    def manifest_copy(self) -> dict:
        return json.loads(json.dumps(deploy.load_manifest()))

    def apply_manifest(self, manifest: dict, profile: str, root: Path) -> str:
        with mock.patch.object(deploy, "load_manifest", return_value=manifest):
            return deploy.apply_plan(profile, root)

    def assert_apply_fails_without_writes(
        self, manifest: dict, root: Path, pattern: str, profile: str = "coexist"
    ) -> None:
        sentinel = root / "config/mango/config.conf"
        sentinel.parent.mkdir(parents=True)
        sentinel.write_text("preexisting user file\n")
        with self.assertRaisesRegex(deploy.DeployError, pattern):
            self.apply_manifest(manifest, profile, root)
        self.assertEqual(sentinel.read_text(), "preexisting user file\n")
        self.assertFalse((root / "state").exists())
        self.assertFalse((root / "config/rofi").exists())
        self.assertFalse((root / "config/kitty").exists())
        self.assertFalse((root / "config/waybar").exists())

    def test_manifest_yaml_schema_and_profile_paths(self):
        manifest = deploy.load_manifest()
        packages = yaml.safe_load((REPO / "profiles/packages.yaml").read_text())
        self.assertEqual(len({e["id"] for e in manifest["entries"]}), len(manifest["entries"]))
        self.assertEqual(len({e["source"] for e in manifest["entries"]}), len(manifest["entries"]))
        self.assertEqual(set(manifest["schema"]["destination_roots"]), {"xdg_config", "xdg_data", "xdg_state", "xdg_cache"})
        for profile in ("coexist", "standalone"):
            destinations = set()
            for entry in manifest["entries"]:
                target = entry["profiles"][profile]
                if target["status"] in {"preserve-existing", "deferred-notification-provider-tests"}:
                    continue
                if target["destination"] is not None:
                    deploy.validate_uri(target["destination"])
                    self.assertNotIn(target["destination"], destinations)
                    destinations.add(target["destination"])
        self.assertEqual(packages["profiles"]["coexist"]["notifications"]["mango_provider"], "dunst")

    def test_ownership_records_are_manager_specific(self):
        manifest = deploy.load_manifest()
        records = manifest["schema"]["ownership_records"]
        self.assertEqual(set(records), {"installer-index", "theme-index"})
        for name, record in records.items():
            with self.subTest(record=name):
                for uri in (record["ownership"], record["transactions"]):
                    self.assertEqual(deploy.validate_uri(uri)[0], "xdg_state")
        installer, theme = records["installer-index"], records["theme-index"]
        self.assertNotEqual(installer["ownership"], theme["ownership"])
        self.assertNotEqual(installer["transactions"], theme["transactions"])
        self.assertEqual(manifest["schema"]["ownership_record"], installer["ownership"])
        self.assertEqual(manifest["schema"]["backup_root"], installer["transactions"])
        for item in manifest["entries"] + manifest["operations"]:
            with self.subTest(item=item["id"]):
                self.assertIn(item["ownership"]["record"], records)
                expected = "theme-index" if item["ownership"]["manager"] == "mango-dotfiles-theme-renderer" else "installer-index"
                self.assertEqual(item["ownership"]["record"], expected)

    def test_plan_is_read_only(self):
        with tempfile.TemporaryDirectory(prefix="mango-plan-") as tmp:
            root = Path(tmp) / "sandbox"
            plan = deploy.make_plan("coexist", root)
            self.assertEqual(len(plan), 11)
            self.assertEqual(
                {entry["id"] for entry, _, _, _ in plan},
                {
                    "mango-main-config", "mango-settings", "mango-layout",
                    "mango-keybinds", "mango-profile-launch-include",
                    "waybar-entrypoint", "waybar-entrypoint-floating",
                    "waybar-module-definitions", "waybar-style",
                    "rofi-entrypoint", "kitty-entrypoint",
                },
            )
            self.assertFalse(root.exists())

    def test_both_profiles_deploy_all_maintained_waybar_files(self):
        expected = {
            "coexist": {
                "config.jsonc": "xdg_config://waybar/mango/config.jsonc",
                "config.floating.jsonc": "xdg_config://waybar/mango/config.floating.jsonc",
                "modules.jsonc": "xdg_config://waybar/mango/modules.jsonc",
                "style.css": "xdg_config://waybar/mango/style.css",
            },
            "standalone": {
                "config.jsonc": "xdg_config://waybar/config.jsonc",
                "config.floating.jsonc": "xdg_config://waybar/config.floating.jsonc",
                "modules.jsonc": "xdg_config://waybar/modules.jsonc",
                "style.css": "xdg_config://waybar/style.css",
            },
        }
        for profile, files in expected.items():
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(
                prefix=f"mango-waybar-files-{profile}-"
            ) as tmp:
                root = Path(tmp) / "sandbox"
                deploy.apply_plan(profile, root)
                ownership = json.loads(
                    (root / "state/mango-dotfiles/installer/ownership.json").read_text()
                )
                self.assertEqual(len(ownership["files"]), 11)
                base = root / "config/waybar" / ("mango" if profile == "coexist" else "")
                for relative, uri in files.items():
                    path = base / relative
                    self.assertTrue(path.is_file(), path)
                    self.assertIn(uri, ownership["files"])
                self.assertNotIn(
                    "xdg_config://waybar/mango/generated/colors.css" if profile == "coexist"
                    else "xdg_config://waybar/generated/colors.css",
                    ownership["files"],
                )

    def test_coexist_preserves_existing_waybar_configuration(self):
        with tempfile.TemporaryDirectory(prefix="mango-waybar-coexist-user-") as tmp:
            root = Path(tmp) / "sandbox"
            user_files = {
                "config.jsonc": '{ "name": "user" }\n',
                "config.floating.jsonc": '{ "name": "user-floating" }\n',
                "modules.jsonc": '{ "custom": true }\n',
                "style.css": "window#waybar { color: red; }\n",
                "generated/colors.css": "/* user colors */\n",
            }
            for relative, text in user_files.items():
                target = root / "config/waybar" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
            deploy.apply_plan("coexist", root)
            for relative, text in user_files.items():
                self.assertEqual((root / "config/waybar" / relative).read_text(), text)
            for relative in ("config.jsonc", "config.floating.jsonc", "modules.jsonc", "style.css"):
                self.assertTrue((root / "config/waybar/mango" / relative).is_file())
            ownership = json.loads(
                (root / "state/mango-dotfiles/installer/ownership.json").read_text()
            )
            self.assertNotIn("xdg_config://waybar/config.jsonc", ownership["files"])
            self.assertNotIn("xdg_config://waybar/generated/colors.css", ownership["files"])

    def test_standalone_uses_conventional_waybar_xdg_paths(self):
        with tempfile.TemporaryDirectory(prefix="mango-waybar-standalone-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("standalone", root)
            for relative in ("config.jsonc", "config.floating.jsonc", "modules.jsonc", "style.css"):
                self.assertTrue((root / "config/waybar" / relative).is_file())
            self.assertFalse((root / "config/waybar/mango").exists())

    def test_json_string_rendering_escapes_quotes_backslashes_and_controls(self):
        value = 'path with "quote" and \\ slash\nnewline\ttab'
        encoded = deploy.json_string_content(value)
        self.assertEqual(encoded, json.dumps(value, ensure_ascii=False)[1:-1])
        self.assertEqual(json.loads(f'"{encoded}"'), value)
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(
                prefix=f"mango-json-string-{profile}-"
            ) as tmp:
                root = Path(tmp) / "sandbox"
                deploy.apply_plan(profile, root)
                config = (
                    root / "config/waybar/mango/config.jsonc"
                    if profile == "coexist"
                    else root / "config/waybar/config.jsonc"
                )
                match = re.search(r'"include": \["(.*)"\]', config.read_text())
                self.assertIsNotNone(match)
                modules = (
                    root / "config/waybar/mango/modules.jsonc"
                    if profile == "coexist"
                    else root / "config/waybar/modules.jsonc"
                )
                self.assertEqual(json.loads(f'"{match.group(1)}"'), str(modules))

    def test_missing_unsupported_or_unplanned_waybar_placeholders_fail_before_writes(self):
        def mutate_manifest(mutator):
            manifest = self.manifest_copy()
            entry = next(
                item for item in manifest["entries"] if item["id"] == "waybar-entrypoint"
            )
            mutator(entry["render_placeholders"]["@WAYBAR_MODULES_CONFIG@"])
            return manifest

        cases = (
            (
                "missing standalone mapping",
                lambda spec: spec.pop("standalone"),
                "standalone",
                "no @WAYBAR_MODULES_CONFIG@ value for profile standalone",
            ),
            (
                "unsupported encoding",
                lambda spec: spec["coexist"].update(encoding="bogus"),
                "coexist",
                "unsupported render placeholder encoding",
            ),
            (
                "unplanned destination",
                lambda spec: spec["coexist"].update(
                    destination="xdg_config://waybar/unplanned/modules.jsonc"
                ),
                "coexist",
                "undeclared or unready destination",
            ),
        )
        for label, mutator, profile, pattern in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory(
                prefix="mango-waybar-placeholder-"
            ) as tmp:
                self.assert_apply_fails_without_writes(
                    mutate_manifest(mutator), Path(tmp) / "sandbox", pattern, profile=profile
                )

    def test_waybar_conflict_leaves_no_partial_files_or_ownership(self):
        with tempfile.TemporaryDirectory(prefix="mango-waybar-conflict-") as tmp:
            root = Path(tmp) / "sandbox"
            sentinel = root / "config/waybar/mango/style.css"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("user style\n")
            with self.assertRaisesRegex(deploy.DeployError, "unowned destination conflict"):
                deploy.apply_plan("coexist", root)
            self.assertEqual(sentinel.read_text(), "user style\n")
            self.assertFalse((root / "config/waybar/mango/config.jsonc").exists())
            self.assertFalse((root / "state/mango-dotfiles/installer/ownership.json").exists())

    def test_mango_startup_selects_minimal_waybar_for_both_profiles(self):
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(
                prefix=f"mango-waybar-start-{profile}-"
            ) as tmp:
                root = Path(tmp) / "sandbox"
                deploy.apply_plan(profile, root)
                launch = (root / "config/mango/launch.conf").read_text()
                self.assertEqual(launch.count("exec_once="), 1)
                self.assertNotIn("config.floating", launch)
                floating = (
                    root / "config/waybar/mango/config.floating.jsonc"
                    if profile == "coexist"
                    else root / "config/waybar/config.floating.jsonc"
                )
                self.assertTrue(floating.is_file())
                if profile == "coexist":
                    match = re.search(r"exec_once=waybar --config (\S+) --style (\S+)", launch)
                    self.assertIsNotNone(match)
                    config = Path(match.group(1))
                    style = Path(match.group(2))
                    self.assertEqual(config, root / "config/waybar/mango/config.jsonc")
                    self.assertEqual(style, root / "config/waybar/mango/style.css")
                else:
                    self.assertIn("exec_once=waybar\n", launch)
                    config = root / "config/waybar/config.jsonc"
                self.assertIn('"name": "minimal"', config.read_text())
                modules = (
                    root / "config/waybar/mango/modules.jsonc"
                    if profile == "coexist"
                    else root / "config/waybar/modules.jsonc"
                )
                self.assertIn(str(modules), config.read_text())

    def test_profiles_render_launch_commands_differently(self):
        with tempfile.TemporaryDirectory(prefix="mango-render-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("coexist", root)
            coexist = (root / "config/mango/launch.conf").read_text()
            self.assertIn("exec_once=waybar --config", coexist)
            self.assertIn(str(root / "config/waybar/mango/config.jsonc"), coexist)
            self.assertIn("rofi -config", coexist)
            self.assertIn(str(root / "config/rofi/mango.rasi"), coexist)
            self.assertIn("kitty --config", coexist)
            self.assertIn(str(root / "config/kitty/mango.conf"), coexist)

        with tempfile.TemporaryDirectory(prefix="mango-render-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("standalone", root)
            standalone = (root / "config/mango/launch.conf").read_text()
            self.assertIn("exec_once=waybar", standalone)
            self.assertIn("spawn,rofi -show drun", standalone)
            self.assertIn("spawn,kitty", standalone)
            self.assertNotIn("--config", standalone)
            self.assertNotIn("-config", standalone)

    def test_app_entrypoints_render_profile_paths_and_preserve_user_configs(self):
        with tempfile.TemporaryDirectory(prefix="mango-apps-coexist-") as tmp:
            root = Path(tmp) / "sandbox"
            (root / "config/rofi").mkdir(parents=True)
            (root / "config/rofi/config.rasi").write_text("/* user rofi */\n")
            (root / "config/kitty").mkdir(parents=True)
            (root / "config/kitty/kitty.conf").write_text("# user kitty\nfont_size 11\n")
            deploy.apply_plan("coexist", root)
            rofi = (root / "config/rofi/mango.rasi").read_text()
            kitty = (root / "config/kitty/mango.conf").read_text()
            launch = (root / "config/mango/launch.conf").read_text()
            waybar_config = (root / "config/waybar/mango/config.jsonc").read_text()
            waybar_style = (root / "config/waybar/mango/style.css").read_text()
            self.assertIn(f'@import "{root}/config/rofi/mango-generated/colors.rasi"', rofi)
            self.assertIn(f"include {root}/config/kitty/kitty.conf", kitty)
            self.assertIn(f"include {root}/config/kitty/mango-generated/colors.conf", kitty)
            for rendered in (rofi, kitty, launch, waybar_config, waybar_style):
                self.assertNotRegex(rendered, r"@[A-Z][A-Z0-9_]*@")
                self.assertNotIn("{{", rendered)
                self.assertNotIn("xdg_config://", rendered)
            self.assertEqual((root / "config/rofi/config.rasi").read_text(), "/* user rofi */\n")
            self.assertEqual((root / "config/kitty/kitty.conf").read_text(), "# user kitty\nfont_size 11\n")
            rofi_target = Path(re.search(r"rofi -config (\S+)", launch).group(1))
            kitty_target = Path(re.search(r"kitty --config (\S+)", launch).group(1))
            waybar_target = Path(re.search(r"exec_once=waybar --config (\S+)", launch).group(1))
            waybar_style_target = Path(re.search(r"--style (\S+)", launch).group(1))
            self.assertEqual(rofi_target, root / "config/rofi/mango.rasi")
            self.assertEqual(kitty_target, root / "config/kitty/mango.conf")
            self.assertEqual(waybar_target, root / "config/waybar/mango/config.jsonc")
            self.assertEqual(waybar_style_target, root / "config/waybar/mango/style.css")
            self.assertTrue(rofi_target.is_file())
            self.assertTrue(kitty_target.is_file())
            self.assertTrue(waybar_target.is_file())
            self.assertTrue(waybar_style_target.is_file())
            ownership = json.loads((root / "state/mango-dotfiles/installer/ownership.json").read_text())
            self.assertNotIn("xdg_config://rofi/config.rasi", ownership["files"])
            self.assertNotIn("xdg_config://kitty/kitty.conf", ownership["files"])

        with tempfile.TemporaryDirectory(prefix="mango-apps-standalone-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("standalone", root)
            rofi = (root / "config/rofi/config.rasi").read_text()
            kitty = (root / "config/kitty/kitty.conf").read_text()
            launch = (root / "config/mango/launch.conf").read_text()
            self.assertIn(f'@import "{root}/config/rofi/generated/colors.rasi"', rofi)
            self.assertIn("# Fresh standalone config; color overrides follow.", kitty)
            self.assertIn(f"include {root}/config/kitty/generated/colors.conf", kitty)
            self.assertIn("spawn,rofi -show drun", launch)
            self.assertIn("spawn,kitty", launch)
            self.assertNotIn("-config", launch)
            self.assertNotIn("--config", launch)
            for rendered in (rofi, kitty, launch):
                self.assertNotRegex(rendered, r"@[A-Z][A-Z0-9_]*@")
                self.assertNotIn("{{", rendered)
                self.assertNotIn("xdg_config://", rendered)

    def test_coexist_kitty_include_is_omitted_then_added_on_redeploy(self):
        with tempfile.TemporaryDirectory(prefix="mango-kitty-absent-") as tmp:
            root = Path(tmp) / "sandbox"
            entrypoint = root / "config/kitty/mango.conf"
            deploy.apply_plan("coexist", root)
            includes = re.findall(r"^include (.+)$", entrypoint.read_text(), re.MULTILINE)
            self.assertEqual(includes, [str(root / "config/kitty/mango-generated/colors.conf")])
            self.assertFalse((root / "config/kitty/kitty.conf").exists())

            user_config = root / "config/kitty/kitty.conf"
            user_config.write_text("# user kitty\nfont_size 11\n")
            deploy.apply_plan("coexist", root)
            includes = re.findall(r"^include (.+)$", entrypoint.read_text(), re.MULTILINE)
            self.assertEqual(
                includes,
                [str(user_config), str(root / "config/kitty/mango-generated/colors.conf")],
            )
            self.assertEqual(user_config.read_text(), "# user kitty\nfont_size 11\n")

    def test_coexist_kitty_include_accepts_regular_file_and_symlink(self):
        for kind in ("regular", "symlink"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory(
                prefix=f"mango-kitty-{kind}-"
            ) as tmp:
                root = Path(tmp) / "sandbox"
                user_config = root / "config/kitty/kitty.conf"
                user_config.parent.mkdir(parents=True)
                content = "# user kitty\nfont_size 11\n"
                if kind == "symlink":
                    target = Path(tmp) / "dotfiles-kitty.conf"
                    target.write_text(content)
                    user_config.symlink_to(target)
                else:
                    user_config.write_text(content)

                deploy.apply_plan("coexist", root)
                includes = re.findall(
                    r"^include (.+)$", (root / "config/kitty/mango.conf").read_text(), re.MULTILINE
                )
                self.assertEqual(
                    includes,
                    [str(user_config), str(root / "config/kitty/mango-generated/colors.conf")],
                )
                if kind == "symlink":
                    self.assertTrue(user_config.is_symlink())
                    self.assertEqual(user_config.read_text(), content)
                else:
                    self.assertFalse(user_config.is_symlink())
                    self.assertEqual(user_config.read_text(), content)

    def test_coexist_kitty_include_rejects_dangling_symlink_and_directory_before_writes(self):
        for kind, pattern in (
            ("dangling", "dangling symlink"),
            ("directory", "not a regular file"),
        ):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory(
                prefix=f"mango-kitty-{kind}-"
            ) as tmp:
                root = Path(tmp) / "sandbox"
                user_config = root / "config/kitty/kitty.conf"
                user_config.parent.mkdir(parents=True)
                if kind == "dangling":
                    user_config.symlink_to(Path(tmp) / "missing-kitty.conf")
                else:
                    user_config.mkdir()

                sentinel = root / "config/mango/config.conf"
                sentinel.parent.mkdir(parents=True)
                sentinel.write_text("preexisting user file\n")
                with self.assertRaisesRegex(deploy.DeployError, pattern):
                    deploy.apply_plan("coexist", root)
                self.assertEqual(sentinel.read_text(), "preexisting user file\n")
                self.assertFalse((root / "state").exists())
                self.assertFalse((root / "config/rofi").exists())
                self.assertFalse((root / "config/kitty/mango.conf").exists())
                if kind == "dangling":
                    self.assertTrue(user_config.is_symlink())
                    self.assertFalse(user_config.exists())
                else:
                    self.assertTrue(user_config.is_dir())

    def test_coexist_kitty_include_rejects_symlinked_ancestor_before_writes(self):
        with tempfile.TemporaryDirectory(prefix="mango-kitty-ancestor-") as tmp:
            root = Path(tmp) / "sandbox"
            actual = root / "config/actual-kitty"
            actual.mkdir(parents=True)
            (actual / "kitty.conf").write_text("# user kitty\nfont_size 11\n")
            (root / "config/kitty").symlink_to(actual, target_is_directory=True)

            mapping = {
                "destination": "xdg_config://kitty/kitty.conf",
                "encoding": "kitty-include-line",
                "when_missing": "omit",
            }
            with self.assertRaisesRegex(deploy.DeployError, "symlink destination path"):
                deploy.render_placeholder(
                    "kitty-entrypoint",
                    "@KITTY_BASE_INCLUDE@",
                    mapping,
                    deploy.root_map(root),
                    deploy.load_manifest(),
                )

            self.assertFalse((root / "state").exists())
            self.assertFalse((root / "config/rofi").exists())
            self.assertFalse((actual / "mango.conf").exists())
            self.assertEqual((actual / "kitty.conf").read_text(), "# user kitty\nfont_size 11\n")

    def test_shared_theme_renderer_resolves_app_colour_imports(self):
        palette = theme.load_palette(REPO / "themes/palettes/monochrome.toml")
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(prefix=f"mango-colors-{profile}-") as tmp:
                root = Path(tmp) / "sandbox"
                if profile == "coexist":
                    (root / "config/kitty").mkdir(parents=True)
                    (root / "config/kitty/kitty.conf").write_text("# user kitty\nfont_size 11\n")
                deploy.apply_plan(profile, root)
                env = {
                    "HOME": str(root / "home"),
                    "XDG_CONFIG_HOME": str(root / "config"),
                    "XDG_DATA_HOME": str(root / "data"),
                    "XDG_STATE_HOME": str(root / "state"),
                    "XDG_CACHE_HOME": str(root / "cache"),
                }
                outputs, ownership, transactions, uris = theme.generated_outputs(palette, profile, env)
                theme.apply_outputs(outputs, ownership, transactions, uris=uris, theme=palette["theme"], profile=profile)
                rofi_relative = "mango-generated/colors.rasi" if profile == "coexist" else "generated/colors.rasi"
                kitty_relative = "mango-generated/colors.conf" if profile == "coexist" else "generated/colors.conf"
                waybar_relative = "mango/generated/colors.css" if profile == "coexist" else "generated/colors.css"
                rofi_colors = root / "config/rofi" / rofi_relative
                kitty_colors = root / "config/kitty" / kitty_relative
                waybar_colors = root / "config/waybar" / waybar_relative
                for generated in (rofi_colors, kitty_colors, waybar_colors):
                    text = generated.read_text()
                    self.assertIn(palette["colors"]["surface"], text)
                    self.assertNotIn("{{", text)
                    self.assertNotIn("}}", text)
                rofi_entry = (root / "config/rofi" / ("mango.rasi" if profile == "coexist" else "config.rasi")).read_text()
                kitty_entry = (root / "config/kitty" / ("mango.conf" if profile == "coexist" else "kitty.conf")).read_text()
                style = root / "config/waybar" / ("mango/style.css" if profile == "coexist" else "style.css")
                imports = re.findall(r'@import "([^"]+)"', rofi_entry)
                self.assertEqual(imports, [str(rofi_colors)])
                includes = re.findall(r"^include (.+)$", kitty_entry, re.MULTILINE)
                expected = [str(kitty_colors)]
                if profile == "coexist":
                    expected.insert(0, str(root / "config/kitty/kitty.conf"))
                self.assertEqual(includes, expected)
                style_imports = re.findall(r'@import "([^"]+)"', style.read_text())
                self.assertEqual(style_imports, ["generated/colors.css"])
                self.assertEqual(style.parent / style_imports[0], waybar_colors)
                for imported in imports + includes + [str(style.parent / style_imports[0])]:
                    self.assertTrue(Path(imported).is_file(), imported)
                installer = json.loads((root / "state/mango-dotfiles/installer/ownership.json").read_text())
                theme_record = json.loads((root / "state/mango-dotfiles/theme/ownership.json").read_text())
                installer_uris = {
                    f"xdg_config://rofi/{'mango.rasi' if profile == 'coexist' else 'config.rasi'}",
                    f"xdg_config://kitty/{'mango.conf' if profile == 'coexist' else 'kitty.conf'}",
                    f"xdg_config://waybar/{'mango/style.css' if profile == 'coexist' else 'style.css'}",
                }
                theme_paths = {str(rofi_colors), str(kitty_colors), str(waybar_colors)}
                self.assertTrue(installer_uris.issubset(installer["files"]))
                self.assertTrue(theme_paths.issubset(theme_record["files"]))
                self.assertTrue(installer_uris.isdisjoint(theme_record["files"]))
                self.assertTrue(theme_paths.isdisjoint(installer["files"]))

    def test_mango_deployment_rejects_unbacked_targets_and_theme_owned_entries(self):
        with tempfile.TemporaryDirectory(prefix="mango-launch-targets-") as tmp:
            roots = deploy.root_map(Path(tmp) / "sandbox")
            manifest = json.loads(json.dumps(deploy.load_manifest()))
            rofi = next(entry for entry in manifest["entries"] if entry["id"] == "rofi-entrypoint")
            rofi.pop("deployment_group")
            with self.assertRaisesRegex(deploy.DeployError, "does not create"):
                deploy.render_plan(manifest, "coexist", roots)

            manifest = json.loads(json.dumps(deploy.load_manifest()))
            launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
            launch["profile_values"]["coexist"]["rofi_dispatch"] = "spawn_shell,exec rofi -config xdg_config://rofi/missing.rasi -show drun"
            with self.assertRaisesRegex(deploy.DeployError, "does not create"):
                deploy.render_plan(manifest, "coexist", roots)

            manifest = json.loads(json.dumps(deploy.load_manifest()))
            rofi = next(entry for entry in manifest["entries"] if entry["id"] == "rofi-entrypoint")
            rofi["ownership"]["record"] = "theme-index"
            with self.assertRaisesRegex(deploy.DeployError, "installer index"):
                deploy.render_plan(manifest, "coexist", roots)

            manifest = json.loads(json.dumps(deploy.load_manifest()))
            colors = next(entry for entry in manifest["entries"] if entry["id"] == "rofi-generated-colors")
            colors["profiles"]["coexist"]["status"] = "source-pending"
            with self.assertRaisesRegex(deploy.DeployError, "undeclared or unready"):
                deploy.render_plan(manifest, "coexist", roots)

    def test_rendered_paths_reject_roots_with_spaces_or_quotes_before_writes(self):
        for name in ("space root", "single'quote", 'double"quote'):
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="mango-unsafe-root-") as tmp:
                root = Path(tmp) / name
                self.assert_apply_fails_without_writes(
                    self.manifest_copy(), root, "path cannot be inserted safely"
                )

    def test_undeclared_placeholder_is_rejected_before_writes(self):
        manifest = self.manifest_copy()
        kitty = next(entry for entry in manifest["entries"] if entry["id"] == "kitty-entrypoint")
        del kitty["render_placeholders"]["@KITTY_BASE_INCLUDE@"]
        with tempfile.TemporaryDirectory(prefix="mango-undeclared-placeholder-") as tmp:
            self.assert_apply_fails_without_writes(
                manifest, Path(tmp) / "sandbox", "unresolved rendered template tokens"
            )

    def test_declared_placeholder_missing_from_source_is_rejected_before_writes(self):
        manifest = self.manifest_copy()
        kitty = next(entry for entry in manifest["entries"] if entry["id"] == "kitty-entrypoint")
        kitty["render_placeholders"]["@NOPE@"] = {
            "coexist": {"literal": "unused"},
            "standalone": {"literal": "unused"},
        }
        with tempfile.TemporaryDirectory(prefix="mango-missing-placeholder-") as tmp:
            self.assert_apply_fails_without_writes(
                manifest, Path(tmp) / "sandbox", "does not occur in its source"
            )

    def test_unresolved_token_and_brace_templates_are_rejected_before_writes(self):
        with tempfile.TemporaryDirectory(prefix="mango-token-") as tmp:
            manifest = self.manifest_copy()
            manifest["entries"].append({
                "id": "test-unresolved-token",
                "source": "tests/fixtures/unresolved-token.in",
                "file_type": "rendered",
                "deployment_group": deploy.GROUP,
                "ownership": {"manager": "mango-dotfiles", "record": "installer-index"},
                "expected_permissions": "0644",
                "user_mutable": False,
                "profiles": {
                    "coexist": {"destination": "xdg_config://test/unresolved.conf", "status": "ready"},
                    "standalone": {"destination": "xdg_config://test/unresolved.conf", "status": "ready"},
                },
            })
            self.assert_apply_fails_without_writes(
                manifest, Path(tmp) / "sandbox", "unresolved rendered template tokens"
            )

        with tempfile.TemporaryDirectory(prefix="mango-brace-") as tmp:
            manifest = self.manifest_copy()
            manifest["entries"].append({
                "id": "test-brace-template",
                "source": "themes/templates/apps/kitty/colors.conf.in",
                "file_type": "rendered",
                "deployment_group": deploy.GROUP,
                "ownership": {"manager": "mango-dotfiles", "record": "installer-index"},
                "expected_permissions": "0644",
                "user_mutable": False,
                "profiles": {
                    "coexist": {"destination": "xdg_config://test/brace.conf", "status": "ready"},
                    "standalone": {"destination": "xdg_config://test/brace.conf", "status": "ready"},
                },
            })
            self.assert_apply_fails_without_writes(
                manifest, Path(tmp) / "sandbox", "colour placeholders"
            )

    def test_rendered_placeholders_reject_traversal_and_protected_paths(self):
        for destination, pattern in (
            ("xdg_config://../escaped", "unsafe relative destination"),
            ("xdg_config://i3/config", "protected configuration namespace"),
        ):
            with self.subTest(destination=destination), tempfile.TemporaryDirectory(prefix="mango-placeholder-path-") as tmp:
                manifest = self.manifest_copy()
                kitty = next(entry for entry in manifest["entries"] if entry["id"] == "kitty-entrypoint")
                kitty["render_placeholders"]["@KITTY_BASE_INCLUDE@"]["coexist"] = {
                    "destination": destination,
                    "encoding": "kitty-include-line",
                    "when_missing": "omit",
                }
                self.assert_apply_fails_without_writes(manifest, Path(tmp) / "sandbox", pattern)

    def test_launch_values_reject_traversal_and_protected_paths(self):
        for reference, pattern in (
            ("xdg_config://../escaped", "unsafe relative destination"),
            ("xdg_config://i3/config", "protected configuration namespace"),
        ):
            with self.subTest(reference=reference), tempfile.TemporaryDirectory(prefix="mango-launch-path-") as tmp:
                manifest = self.manifest_copy()
                launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
                launch["profile_values"]["coexist"]["rofi_dispatch"] = (
                    f"spawn_shell,exec rofi -config {reference} -show drun"
                )
                self.assert_apply_fails_without_writes(manifest, Path(tmp) / "sandbox", pattern)

    def test_symlinked_destination_ancestor_is_rejected_before_writes(self):
        with tempfile.TemporaryDirectory(prefix="mango-symlink-ancestor-") as tmp:
            root = Path(tmp) / "sandbox"
            (root / "config").mkdir(parents=True)
            actual = root / "config/actual-mango"
            actual.mkdir()
            (root / "config/mango").symlink_to(actual, target_is_directory=True)
            with self.assertRaisesRegex(deploy.DeployError, "symlink destination path"):
                deploy.apply_plan("coexist", root)
            self.assertFalse((root / "state").exists())
            self.assertFalse((root / "config/rofi").exists())
            self.assertFalse((root / "config/kitty").exists())
            self.assertEqual(list(actual.iterdir()), [])

    def test_symlinked_destination_file_is_rejected_before_writes(self):
        with tempfile.TemporaryDirectory(prefix="mango-symlink-file-") as tmp:
            root = Path(tmp) / "sandbox"
            target = root / "config/mango/config.conf"
            target.parent.mkdir(parents=True)
            actual = root / "config/actual-config.conf"
            actual.write_text("keep\n")
            target.symlink_to(actual)
            with self.assertRaisesRegex(deploy.DeployError, "symlink destination path"):
                deploy.apply_plan("coexist", root)
            self.assertEqual(actual.read_text(), "keep\n")
            self.assertFalse((root / "state").exists())
            self.assertFalse((root / "config/rofi").exists())
            self.assertFalse((root / "config/kitty").exists())

    def test_unsupported_or_invalid_template_encodings_are_rejected_before_writes(self):
        def run_case(label, mutate, pattern):
            with self.subTest(case=label), tempfile.TemporaryDirectory(prefix="mango-encoding-") as tmp:
                manifest = self.manifest_copy()
                kitty = next(entry for entry in manifest["entries"] if entry["id"] == "kitty-entrypoint")
                mutate(kitty["render_placeholders"])
                self.assert_apply_fails_without_writes(manifest, Path(tmp) / "sandbox", pattern)

        run_case(
            "unsupported encoding",
            lambda placeholders: placeholders["@KITTY_THEME_COLORS@"]["coexist"].update(encoding="bogus"),
            "unsupported render placeholder encoding",
        )
        run_case(
            "missing when_missing",
            lambda placeholders: placeholders["@KITTY_BASE_INCLUDE@"]["coexist"].pop("when_missing"),
            "requires when_missing: omit",
        )
        run_case(
            "when_missing on path encoding",
            lambda placeholders: placeholders["@KITTY_THEME_COLORS@"]["coexist"].update(when_missing="omit"),
            "when_missing is only valid",
        )

    def test_quoted_launch_references_share_one_regex_and_preserve_quotes(self):
        with tempfile.TemporaryDirectory(prefix="mango-quoted-launch-") as tmp:
            root = Path(tmp) / "sandbox"
            manifest = self.manifest_copy()
            launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
            launch["profile_values"]["coexist"]["rofi_dispatch"] = (
                'spawn_shell,exec rofi -config "xdg_config://rofi/mango.rasi" -show drun'
            )
            launch["profile_values"]["coexist"]["kitty_dispatch"] = (
                "spawn_shell,exec kitty --config 'xdg_config://kitty/mango.conf'"
            )
            self.apply_manifest(manifest, "coexist", root)
            rendered = (root / "config/mango/launch.conf").read_text()
            self.assertIn(f'-config "{root}/config/rofi/mango.rasi"', rendered)
            self.assertIn(f"--config '{root}/config/kitty/mango.conf'", rendered)
            self.assertNotIn("xdg_config://", rendered)

        self.assertEqual(
            deploy.XDG_REFERENCE_RE.findall('"xdg_config://rofi/mango.rasi"'),
            ["xdg_config://rofi/mango.rasi"],
        )
        self.assertEqual(
            deploy.XDG_REFERENCE_RE.findall("'xdg_config://kitty/mango.conf'"),
            ["xdg_config://kitty/mango.conf"],
        )

    def test_empty_xdg_reference_is_rejected_before_writes(self):
        manifest = self.manifest_copy()
        launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
        launch["profile_values"]["coexist"]["rofi_dispatch"] = (
            "spawn_shell,exec rofi -config xdg_config:// -show drun"
        )
        with tempfile.TemporaryDirectory(prefix="mango-empty-reference-") as tmp:
            self.assert_apply_fails_without_writes(
                manifest, Path(tmp) / "sandbox", "invalid XDG destination URI"
            )

    def test_profile_value_missing_from_source_is_rejected_before_writes(self):
        manifest = self.manifest_copy()
        launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
        launch["profile_values"]["coexist"]["not_in_template"] = "spawn,true"
        with tempfile.TemporaryDirectory(prefix="mango-missing-value-") as tmp:
            self.assert_apply_fails_without_writes(
                manifest, Path(tmp) / "sandbox", "does not occur in its source"
            )

    def test_unresolved_xdg_reference_diagnostics_are_complete_before_writes(self):
        cases = (
            ("tests/fixtures/unresolved-xdg-reference.in", "xdg_config://mango/leaked.conf"),
            (
                "tests/fixtures/unresolved-xdg-reference-whitespace.in",
                "xdg_config://mango/my file.conf",
            ),
            (
                "tests/fixtures/unresolved-xdg-reference-quoted.in",
                "xdg_config://mango/my file.conf",
            ),
            (
                "tests/fixtures/unresolved-xdg-reference-embedded-quote.in",
                'xdg_config://mango/a"b.conf',
            ),
        )
        for source, reference in cases:
            with self.subTest(source=source), tempfile.TemporaryDirectory(
                prefix="mango-unresolved-xdg-"
            ) as tmp:
                manifest = self.manifest_copy()
                manifest["entries"].append({
                    "id": "test-unresolved-xdg-reference",
                    "source": source,
                    "file_type": "rendered",
                    "deployment_group": deploy.GROUP,
                    "ownership": {"manager": "mango-dotfiles", "record": "installer-index"},
                    "expected_permissions": "0644",
                    "user_mutable": False,
                    "profiles": {
                        "coexist": {"destination": "xdg_config://test/unresolved-xdg.conf", "status": "ready"},
                        "standalone": {"destination": "xdg_config://test/unresolved-xdg.conf", "status": "ready"},
                    },
                })
                expected = (
                    "test-unresolved-xdg-reference: unresolved XDG destination reference "
                    f"in rendered output: {reference}"
                )
                self.assert_apply_fails_without_writes(
                    manifest, Path(tmp) / "sandbox", "^" + re.escape(expected) + "$"
                )

    def test_unsafe_launch_references_report_complete_offending_token_before_writes(self):
        for reference in (
            "xdg_config://rofi/my dir.rasi",
            'xdg_config://rofi/a"b.rasi',
            "xdg_config://rofi/mango.rasi;",
        ):
            with self.subTest(reference=reference), tempfile.TemporaryDirectory(
                prefix="mango-reference-token-"
            ) as tmp:
                manifest = self.manifest_copy()
                launch = next(
                    entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include"
                )
                launch["profile_values"]["coexist"]["rofi_dispatch"] = (
                    f"spawn_shell,exec rofi -config {reference} -show drun"
                )
                self.assert_apply_fails_without_writes(
                    manifest, Path(tmp) / "sandbox", re.escape(reference)
                )

    def test_apply_copies_only_declared_outputs_and_tracks_hashes(self):
        with tempfile.TemporaryDirectory(prefix="mango-apply-") as tmp:
            root = Path(tmp) / "sandbox"
            txid = deploy.apply_plan("standalone", root)
            self.assertTrue((root / "config/mango/config.conf").is_file())
            self.assertEqual(sum(p.is_file() for p in (root / "config/mango").rglob("*")), 5)
            for path in (
                root / "config/waybar/config.jsonc",
                root / "config/waybar/config.floating.jsonc",
                root / "config/waybar/modules.jsonc",
                root / "config/waybar/style.css",
            ):
                self.assertTrue(path.is_file(), path)
            self.assertTrue((root / "config/rofi/config.rasi").is_file())
            self.assertTrue((root / "config/kitty/kitty.conf").is_file())
            ownership = json.loads((root / "state/mango-dotfiles/installer/ownership.json").read_text())
            self.assertEqual(len(ownership["files"]), 11)
            self.assertNotIn("xdg_config://rofi/generated/colors.rasi", ownership["files"])
            self.assertNotIn("xdg_config://kitty/generated/colors.conf", ownership["files"])
            self.assertNotIn("xdg_config://waybar/generated/colors.css", ownership["files"])
            self.assertTrue(all(item["transaction"] == txid for item in ownership["files"].values()))
            self.assertFalse(any(p.is_symlink() for p in (root / "config").rglob("*")))

    def test_waybar_installer_and_theme_rollbacks_are_independent(self):
        palette = theme.load_palette(REPO / "themes/palettes/monochrome.toml")
        for order in ("installer-first", "theme-first"):
            with self.subTest(order=order), tempfile.TemporaryDirectory(
                prefix=f"mango-waybar-rollback-{order}-"
            ) as tmp:
                root = Path(tmp) / "sandbox"
                deploy.apply_plan("coexist", root)
                env = {
                    "HOME": str(root / "home"),
                    "XDG_CONFIG_HOME": str(root / "config"),
                    "XDG_DATA_HOME": str(root / "data"),
                    "XDG_STATE_HOME": str(root / "state"),
                    "XDG_CACHE_HOME": str(root / "cache"),
                }
                outputs, theme_index, theme_transactions, uris = theme.generated_outputs(
                    palette, "coexist", env
                )
                theme.apply_outputs(
                    outputs,
                    theme_index,
                    theme_transactions,
                    uris=uris,
                    theme=palette["theme"],
                    profile="coexist",
                )
                installer_index = root / "state/mango-dotfiles/installer/ownership.json"
                installer = json.loads(installer_index.read_text())
                installer_txid = next(iter(installer["files"].values()))["transaction"]
                installer_txdir = (
                    root / "state/mango-dotfiles/installer/transactions" / installer_txid
                )
                theme_record = json.loads(theme_index.read_text())
                waybar_colors = root / "config/waybar/mango/generated/colors.css"
                waybar_config = root / "config/waybar/mango/config.jsonc"
                theme_txid = theme_record["files"][str(waybar_colors)]["transaction"]
                self.assertTrue(waybar_config.is_file())
                self.assertTrue(waybar_colors.is_file())

                if order == "installer-first":
                    deploy.restore_transaction(installer_txdir, deploy.root_map(root))
                    self.assertFalse(waybar_config.exists())
                    self.assertTrue(waybar_colors.is_file())
                    self.assertTrue(theme_index.is_file())
                    self.assertFalse(installer_index.exists())
                    theme.rollback_transaction(theme_txid, env=env)
                else:
                    theme.rollback_transaction(theme_txid, env=env)
                    self.assertFalse(waybar_colors.exists())
                    self.assertTrue(waybar_config.is_file())
                    self.assertTrue(installer_index.is_file())
                    self.assertFalse(theme_index.exists())
                    deploy.restore_transaction(installer_txdir, deploy.root_map(root))

                self.assertFalse(waybar_colors.exists())
                self.assertFalse(waybar_config.exists())
                self.assertFalse(theme_index.exists())
                self.assertFalse(installer_index.exists())

    def test_conflict_is_backed_up_then_exact_rollback_restores_it(self):
        with tempfile.TemporaryDirectory(prefix="mango-rollback-") as tmp:
            root = Path(tmp) / "sandbox"
            target = root / "config/mango/config.conf"
            target.parent.mkdir(parents=True)
            target.write_text("preexisting user file\n")
            with self.assertRaises(deploy.DeployError):
                deploy.apply_plan("coexist", root)

            txid = deploy.apply_plan("coexist", root, replace_conflicts=True)
            txdir = root / "state/mango-dotfiles/installer/transactions" / txid
            metadata = json.loads((txdir / "transaction.json").read_text())
            first = next(f for f in metadata["files"] if f["destination"] == "xdg_config://mango/config.conf")
            self.assertEqual((txdir / "files" / first["backup"]).read_text(), "preexisting user file\n")

            deploy.restore_transaction(txdir, deploy.root_map(root))
            self.assertEqual(target.read_text(), "preexisting user file\n")
            self.assertFalse((root / "config/mango/launch.conf").exists())
            self.assertFalse((root / "config/rofi/mango.rasi").exists())
            self.assertFalse((root / "config/kitty/mango.conf").exists())
            self.assertFalse(any((root / "config/waybar/mango").glob("*")))
            self.assertFalse((root / "state/mango-dotfiles/installer/ownership.json").exists())

    def test_user_modification_is_detected_and_not_overwritten(self):
        with tempfile.TemporaryDirectory(prefix="mango-modified-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("coexist", root)
            target = root / "config/mango/config.d/settings.conf"
            target.write_text("user edit\n")
            with self.assertRaisesRegex(deploy.DeployError, "user-modified managed file"):
                deploy.apply_plan("coexist", root)
            self.assertEqual(target.read_text(), "user edit\n")

    def test_rollback_refuses_post_deploy_user_edits(self):
        with tempfile.TemporaryDirectory(prefix="mango-rollback-edit-") as tmp:
            root = Path(tmp) / "sandbox"
            txid = deploy.apply_plan("coexist", root)
            target = root / "config/mango/config.d/layout.conf"
            target.write_text("later user edit\n")
            txdir = root / "state/mango-dotfiles/installer/transactions" / txid
            with self.assertRaisesRegex(deploy.DeployError, "changed after transaction"):
                deploy.restore_transaction(txdir, deploy.root_map(root))

    def test_protected_destinations_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix="mango-protected-") as tmp:
            roots = deploy.root_map(Path(tmp) / "sandbox")
            with self.assertRaisesRegex(deploy.DeployError, "protected configuration"):
                deploy.checked_destination("xdg_config://i3/config", roots)

    def test_mango_parser_accepts_both_rendered_import_chains(self):
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(prefix="mango-parser-") as tmp:
                root = Path(tmp) / "sandbox"
                deploy.apply_plan(profile, root)
                config = root / "config/mango/config.conf"
                result = subprocess.run(["mango", "-c", str(config), "-p"], text=True, capture_output=True)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 0, output)
                self.assertNotIn("[ERROR]", output, output)
                self.assertNotIn("Failed to open config file", output, output)

    def test_installed_mango_supports_required_workspace_overview(self):
        version = subprocess.run(["mango", "-v"], text=True, capture_output=True, check=True).stdout
        match = re.search(r"mango\s+(\d+(?:\.\d+)+)", version)
        self.assertIsNotNone(match, version)
        installed = tuple(int(part) for part in match.group(1).split("."))
        self.assertGreaterEqual(installed, (0, 19, 5), version)
        bindings = (REPO / "config/mango/config.d/keybinds.conf").read_text().splitlines()
        self.assertEqual(bindings.count("bind=SUPER,Tab,toggleworkspaceoverview,all"), 1)
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(prefix="mango-capability-") as tmp:
                root = Path(tmp) / "sandbox"
                deploy.apply_plan(profile, root)
                result = subprocess.run(
                    ["mango", "-c", str(root / "config/mango/config.conf"), "-p"],
                    text=True, capture_output=True,
                )
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 0, output)
                self.assertNotIn("[ERROR]", output, output)
                self.assertNotIn("Unknown dispatch", output)

    def test_config_declares_exactly_five_persistent_dwindle_tags(self):
        layout = (REPO / "config/mango/config.d/layout.conf").read_text()
        self.assertRegex(layout, r"(?m)^tag_num=5$")
        rules = [line for line in layout.splitlines() if line.startswith("tag_rule=")]
        self.assertEqual(len(rules), 5)
        self.assertTrue(all("no_hide:1" in line and "layout_name:dwindle" in line for line in rules))

    def test_monitor_rules_use_exact_connectors_and_external_xwayland_primary(self):
        settings = (REPO / "config/mango/config.d/settings.conf").read_text().splitlines()
        self.assertIn(
            "monitor_rule=name:^HDMI-A-2$,width:1920,height:1080,refresh:60,x:0,y:0,scale:1,primary:1",
            settings,
        )
        self.assertIn("monitor_rule=name:^eDP-1$,disable:1", settings)
        self.assertFalse(any("HDMI-2" in line for line in settings))

    def test_core_controls_and_monochrome_visual_settings_are_present(self):
        keybinds = (REPO / "config/mango/config.d/keybinds.conf").read_text().splitlines()
        for binding in (
            "bind=SUPER,q,killclient",
            "bind=SUPER,f,togglefullscreen",
            "bind=SUPER,v,togglefloating",
            "bind=SUPER+SHIFT,r,reload_config",
            "mousebind=SUPER,btn_left,moveresize,curmove",
            "mousebind=SUPER,btn_right,moveresize,curresize",
            "bind=SUPER,Tab,toggleworkspaceoverview,all",
        ):
            self.assertIn(binding, keybinds)
        for number in range(1, 6):
            self.assertIn(f"bind=SUPER,{number},view,{number},0", keybinds)
            self.assertIn(f"bind=SUPER+SHIFT,{number},tag,{number},0", keybinds)
        for key, direction in (("Left", "left"), ("Down", "down"), ("Up", "up"), ("Right", "right")):
            self.assertIn(f"bind=SUPER,{key},focusdir,{direction}", keybinds)
            self.assertIn(f"bind=SUPER+SHIFT,{key},move_client,{direction}", keybinds)
        launch_template = (REPO / "config/mango/launch.conf.in").read_text().splitlines()
        self.assertIn("bind=SUPER,space,@ROFI_DISPATCH@", launch_template)
        self.assertIn("bind=SUPER,Return,@KITTY_DISPATCH@", launch_template)
        settings = (REPO / "config/mango/config.d/settings.conf").read_text()
        self.assertIn("root_color=0x0B0B0BFF", settings)
        self.assertIn("border_color=0x292929FF", settings)
        self.assertIn("focus_color=0xBDBDBDFF", settings)
        self.assertIn("animation_duration_open=160", settings)


if __name__ == "__main__":
    unittest.main()
