from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import lib.config as config  # noqa: E402
import lib.theme as theme  # noqa: E402

SPEC = importlib.util.spec_from_file_location("mango_install", REPO / "scripts/install.py")
install = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = install
SPEC.loader.exec_module(install)

COEXIST_TREE = {
    "mango/config.conf",
    "mango/config.d/settings.conf",
    "mango/config.d/layout.conf",
    "mango/config.d/keybinds.conf",
    "mango/launch.conf",
    "mango/theme.toml",
    "mango/generated/colors.conf",
    "waybar/mango/config.jsonc",
    "waybar/mango/config.floating.jsonc",
    "waybar/mango/modules.jsonc",
    "waybar/mango/style.css",
    "waybar/mango/generated/colors.css",
    "rofi/mango.rasi",
    "rofi/mango-generated/colors.rasi",
    "rofi/mango-wallpaper.rasi",
    "kitty/mango.conf",
    "kitty/mango-base.conf",
    "kitty/mango-generated/colors.conf",
    "swaync/config.json",
    "swaync/style.css",
    "swaync/generated/colors.css",
    "luciole/config.toml",
    "luciole/colors.toml",
    "xdg-desktop-portal/mango-portals.conf",
    "mango/cli/night-light",
    "mango/cli/mango",
    "mango/cli/backup",
    "mango/cli/foldersync",
    "mango/cli/lib/__init__.py",
    "mango/cli/lib/config.py",
    "mango/cli/lib/theme.py",
    "mango/cli/lib/theme_switcher.py",
    "mango/cli/lib/wallpaper.py",
    "mango/cli/lib/wallpaper_menu.py",
    "mango/cli/profiles/deployment-map.yaml",
    "mango/cli/themes/palettes/monochrome.toml",
    "mango/cli/themes/palettes/catppuccin.toml",
    "mango/cli/themes/palettes/gruvbox.toml",
    "mango/cli/themes/templates/apps/mango/colors.conf.in",
    "mango/cli/themes/templates/apps/waybar/colors.css.in",
    "mango/cli/themes/templates/apps/rofi/colors.rasi.in",
    "mango/cli/themes/templates/apps/kitty/colors.conf.in",
    "mango/cli/themes/templates/apps/swaync/colors.css.in",
    "mango/cli/themes/templates/apps/luciole/colors.toml.in",
    "mango/scripts/weather-tui.sh",
    "fish/config.fish",
    "fish/conf.d/mango-shortcuts.fish",
    "fish/functions/backup.fish",
    "fish/functions/p.fish",
}
STANDALONE_TREE = {
    "mango/config.conf",
    "mango/config.d/settings.conf",
    "mango/config.d/layout.conf",
    "mango/config.d/keybinds.conf",
    "mango/launch.conf",
    "mango/theme.toml",
    "mango/generated/colors.conf",
    "waybar/config.jsonc",
    "waybar/config.floating.jsonc",
    "waybar/modules.jsonc",
    "waybar/style.css",
    "waybar/generated/colors.css",
    "rofi/config.rasi",
    "rofi/generated/colors.rasi",
    "rofi/mango-wallpaper.rasi",
    "kitty/kitty.conf",
    "kitty/mango-base.conf",
    "kitty/generated/colors.conf",
    "swaync/config.json",
    "swaync/style.css",
    "swaync/generated/colors.css",
    "luciole/config.toml",
    "luciole/colors.toml",
    "xdg-desktop-portal/mango-portals.conf",
    "mango/cli/night-light",
    "mango/cli/mango",
    "mango/cli/backup",
    "mango/cli/foldersync",
    "mango/cli/lib/__init__.py",
    "mango/cli/lib/config.py",
    "mango/cli/lib/theme.py",
    "mango/cli/lib/theme_switcher.py",
    "mango/cli/lib/wallpaper.py",
    "mango/cli/lib/wallpaper_menu.py",
    "mango/cli/profiles/deployment-map.yaml",
    "mango/cli/themes/palettes/monochrome.toml",
    "mango/cli/themes/palettes/catppuccin.toml",
    "mango/cli/themes/palettes/gruvbox.toml",
    "mango/cli/themes/templates/apps/mango/colors.conf.in",
    "mango/cli/themes/templates/apps/waybar/colors.css.in",
    "mango/cli/themes/templates/apps/rofi/colors.rasi.in",
    "mango/cli/themes/templates/apps/kitty/colors.conf.in",
    "mango/cli/themes/templates/apps/swaync/colors.css.in",
    "mango/cli/themes/templates/apps/luciole/colors.toml.in",
    "mango/scripts/weather-tui.sh",
    "fish/config.fish",
    "fish/conf.d/mango-shortcuts.fish",
    "fish/functions/backup.fish",
    "fish/functions/p.fish",
}


def tree(root: Path) -> set[str]:
    base = root / "config"
    return {
        str(path.relative_to(base))
        for path in base.rglob("*")
        if path.is_file() or path.is_symlink()
    }


def no_symlinks(root: Path) -> bool:
    return not any(path.is_symlink() for path in root.rglob("*"))


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = config.load_manifest()

    def test_manifest_is_a_simple_explicit_file_map(self):
        self.assertEqual(self.manifest["version"], 3)
        self.assertEqual(self.manifest["theme_selection"], "xdg_config://mango/theme.toml")
        self.assertEqual(self.manifest["wallpaper_state"], "xdg_config://mango/wallpaper.toml")
        for obsolete in ("ownership_records", "backup_root", "operations"):
            self.assertNotIn(obsolete, self.manifest)
        entries = self.manifest["entries"]
        self.assertEqual(len(entries), 48)
        expected_ids = {
            "mango-main-config", "mango-settings", "mango-layout", "mango-keybinds",
            "mango-profile-launch-include", "mango-generated-colors",
            "waybar-entrypoint", "waybar-entrypoint-floating",
            "waybar-module-definitions", "waybar-style", "waybar-generated-colors",
            "rofi-entrypoint", "rofi-generated-colors",
            "kitty-entrypoint", "kitty-generated-colors", "kitty-standalone-base",
            "weather-tui",
            "swaync-config", "swaync-style", "swaync-generated-colors",
            "mango-night-light-helper",
            "mango-cli", "mango-cli-lib-init", "mango-cli-config", "mango-cli-theme",
            "mango-cli-theme-switcher", "mango-cli-manifest",
            "mango-cli-backup", "mango-cli-foldersync",
            "mango-cli-wallpaper", "mango-cli-wallpaper-menu",
            "rofi-wallpaper-picker",
            "mango-cli-palette-monochrome", "mango-cli-palette-catppuccin",
            "mango-cli-palette-gruvbox",
            "mango-cli-template-mango", "mango-cli-template-waybar",
            "mango-cli-template-rofi", "mango-cli-template-kitty",
            "mango-cli-template-swaync",
            "luciole-config", "luciole-generated-colors", "xdg-portal-mango",
            "mango-cli-template-luciole",
            "fish-config", "fish-shortcuts", "fish-backup-function",
            "fish-package-cache-function",
        }
        self.assertEqual({entry["id"] for entry in entries}, expected_ids)
        for entry in entries:
            for key in ("id", "source", "file_type", "expected_permissions", "profiles"):
                self.assertIn(key, entry)
            for obsolete in ("ownership", "deployment_group", "status",
                             "render_inputs", "backup", "user_mutable"):
                self.assertNotIn(obsolete, entry)
            self.assertEqual(set(entry["profiles"]), {"coexist", "standalone"})
            for target in entry["profiles"].values():
                self.assertIsInstance(target, str)
                self.assertTrue(target.startswith("xdg_config://"))
                self.assertNotIn("xdg_state", target)
                self.assertNotIn("xdg_data", target)
            source = REPO / entry["source"]
            self.assertTrue(source.is_file(), source)
            self.assertIn(entry["file_type"], {"maintained", "rendered"})
            self.assertRegex(entry["expected_permissions"], r"^0[0-7]{3}$")

    def test_theme_outputs_are_only_the_six_integrated_apps(self):
        entries = [entry for entry in self.manifest["entries"] if entry.get("theme_output")]
        self.assertEqual(
            {entry["id"] for entry in entries},
            {"mango-generated-colors", "waybar-generated-colors",
             "rofi-generated-colors", "kitty-generated-colors", "swaync-generated-colors",
             "luciole-generated-colors"},
        )
        for entry in entries:
            self.assertEqual(entry["file_type"], "rendered")
            self.assertNotIn("ownership", entry)
            self.assertNotIn("deployment_group", entry)
            self.assertNotIn("render_placeholders", entry)

    def test_profile_destinations_are_unique_and_do_not_include_deferred_apps(self):
        for profile in ("coexist", "standalone"):
            destinations = [
                entry["profiles"][profile] for entry in self.manifest["entries"]
            ]
            self.assertEqual(len(destinations), len(set(destinations)))
            for destination in destinations:
                for app in ("wlogout", "rmpc"):
                    self.assertNotIn(f"xdg_config://{app}", destination)
            for required in (
                "xdg_config://luciole/config.toml",
                "xdg_config://luciole/colors.toml",
                "xdg_config://xdg-desktop-portal/mango-portals.conf",
            ):
                self.assertIn(required, destinations)
            self.assertNotIn(
                "xdg_config://xdg-desktop-portal/portals.conf", destinations
            )

    def test_manifest_has_no_legacy_state_or_transaction_machinery(self):
        text = (REPO / "profiles/deployment-map.yaml").read_text()
        for obsolete in (
            "ownership_records", "installer-index", "backup_root", "deployment_group",
            "transaction_id", "rollback", "xdg_state", "xdg_data",
        ):
            self.assertNotIn(obsolete, text)


class ProfileTreeTests(unittest.TestCase):
    def test_coexist_tree_is_exact_and_preserves_foreign_configs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            foreign = {
                "i3/config": "i3 config\n",
                "polybar/config.ini": "polybar config\n",
                "kitty/kitty.conf": "font_size 12\n",
                "rofi/config.rasi": "rofi user config\n",
                "waybar/config.jsonc": "{\"name\": \"user\"}\n",
                "xdg-desktop-portal/portals.conf": "[preferred]\ndefault=gtk\n",
                "luciole/settings.toml": "schema_version = 1\n",
            }
            for relative, content in foreign.items():
                path = root / "config" / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            install.install("coexist", root=root, theme_name="monochrome")
            self.assertEqual(tree(root), COEXIST_TREE | set(foreign))
            for relative, content in foreign.items():
                self.assertEqual((root / "config" / relative).read_text(), content)
            self.assertTrue(no_symlinks(root))
            self.assertFalse((root / "config/wlogout").exists())
            self.assertTrue((root / "config/luciole/config.toml").is_file())
            self.assertTrue((root / "config/luciole/colors.toml").is_file())
            self.assertEqual(
                (root / "config/luciole/settings.toml").read_text(),
                "schema_version = 1\n",
            )
            self.assertTrue(
                (root / "config/xdg-desktop-portal/mango-portals.conf").is_file()
            )
            self.assertFalse((root / "config/rmpc").exists())
            launch = (root / "config/mango/launch.conf").read_text()
            self.assertIn(
                "exec_once=sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE; systemctl --user start mango-session.target; systemctl --user stop dunst.service 2>/dev/null || true; systemctl --user restart swaync.service'\n", launch
            )
            self.assertLess(
                launch.index("exec_once=sh -c "),
                launch.index("exec_once=waybar"),
            )
            self.assertIn(
                "bind=SUPER,n,spawn,swaync-client --toggle-panel", launch
            )
            self.assertIn(str(root / "config/waybar/mango/config.jsonc"), launch)
            self.assertIn(str(root / "config/rofi/mango.rasi"), launch)
            self.assertIn(str(root / "config/kitty/mango.conf"), launch)
            self.assertIn(str(root / "config/kitty/kitty.conf"), (root / "config/kitty/mango.conf").read_text())

    def test_standalone_tree_is_exact_and_conventional(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            self.assertEqual(tree(root), STANDALONE_TREE)
            self.assertTrue(no_symlinks(root))
            launch = (root / "config/mango/launch.conf").read_text()
            self.assertIn("exec_once=waybar\n", launch)
            self.assertIn(
                "exec_once=sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE; systemctl --user start mango-session.target; systemctl --user stop dunst.service 2>/dev/null || true; systemctl --user restart swaync.service'\n", launch
            )
            self.assertLess(
                launch.index("exec_once=sh -c "),
                launch.index("exec_once=waybar"),
            )
            self.assertIn("spawn,rofi -show drun", launch)
            self.assertIn("spawn,kitty", launch)
            self.assertEqual(launch.count(str(root)), 2)
            self.assertIn(str(root / "config/mango/cli/mango"), launch)
            self.assertIn("include", (root / "config/kitty/kitty.conf").read_text())

    def test_profiles_use_separate_waybar_rofi_and_kitty_namespaces(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("coexist", root=root)
            self.assertTrue((root / "config/waybar/mango/config.jsonc").is_file())
            self.assertTrue((root / "config/rofi/mango.rasi").is_file())
            self.assertTrue((root / "config/kitty/mango.conf").is_file())
            self.assertFalse((root / "config/waybar/config.jsonc").exists())
            self.assertFalse((root / "config/rofi/config.rasi").exists())
            self.assertFalse((root / "config/kitty/kitty.conf").exists())


class KeybindingTests(unittest.TestCase):
    @staticmethod
    def _bindings(root: Path) -> list[str]:
        keybinds = (root / "config/mango/config.d/keybinds.conf").read_text().splitlines()
        launch = (root / "config/mango/launch.conf").read_text().splitlines()
        return [
            line
            for line in keybinds + launch
            if line.startswith("bind=")
        ]

    def test_final_keybindings_are_profile_exact_and_conflict_free(self):
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                install.install(profile, root=root, theme_name="monochrome")
                bindings = self._bindings(root)
                launch = (root / "config/mango/launch.conf").read_text()
                cli = root / "config/mango/cli/mango"

                self.assertEqual(bindings.count("bind=SUPER,c,killclient"), 1)
                self.assertTrue(any(line.startswith("bind=SUPER,q,") for line in bindings))
                self.assertEqual(sum(line.startswith("bind=SUPER,w,") for line in bindings), 1)
                self.assertEqual(sum(line.startswith("bind=SUPER,t,") for line in bindings), 1)
                self.assertIn(f"bind=SUPER,w,spawn_shell,exec {cli} wallpaper pick", bindings)
                self.assertIn(f"bind=SUPER,t,spawn_shell,exec {cli} theme pick", bindings)
                self.assertNotIn("scripts/", launch)
                self.assertEqual(sum(line.startswith("bind=SUPER,space,") for line in bindings), 1)

                self.assertFalse(any(line.startswith("bind=SUPER,Return,") for line in bindings))
                self.assertFalse(any(line.startswith("bind=SUPER+SHIFT,n,") for line in bindings))
                self.assertFalse(any(line.startswith("bind=SUPER,q,killclient") for line in bindings))
                self.assertNotIn("switch_layout", launch)
                self.assertNotIn("switch_layout", "\n".join(bindings))
                self.assertNotIn("/etc/mango", (root / "config/mango/config.conf").read_text())

                if profile == "coexist":
                    self.assertIn(
                        f"bind=SUPER,q,spawn_shell,exec kitty --config {root}/config/kitty/mango.conf",
                        bindings,
                    )
                else:
                    self.assertIn("bind=SUPER,q,spawn,kitty", bindings)

                self.assertEqual(
                    bindings.count("bind=SUPER,n,spawn,swaync-client --toggle-panel"),
                    1,
                )
                self.assertEqual(
                    launch.count("exec_once=sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE; systemctl --user start mango-session.target; systemctl --user stop dunst.service 2>/dev/null || true; systemctl --user restart swaync.service'"),
                    1,
                )
                self.assertNotIn("exec_once=swaync", launch)

                seen = set()
                for line in bindings:
                    fields = line.removeprefix("bind=").split(",", 2)
                    chord = (fields[0].lower(), fields[1].lower())
                    self.assertNotIn(chord, seen, f"duplicate binding in {profile}: {line}")
                    seen.add(chord)


class ConflictPolicyTests(unittest.TestCase):
    def test_identical_installer_files_are_skipped_on_reinstall(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            installer_files = [
                root / "config/mango/config.conf",
                root / "config/waybar/config.jsonc",
                root / "config/kitty/kitty.conf",
            ]
            old = 1_600_000_000_000_000_000
            for path in installer_files:
                os.utime(path, ns=(old, old))
            install.install("standalone", root=root)
            for path in installer_files:
                self.assertEqual(path.stat().st_mtime_ns, old)

    def test_different_destination_blocks_every_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / "config/mango/config.conf"
            destination.parent.mkdir(parents=True)
            destination.write_text("mine\n")
            with self.assertRaisesRegex(install.InstallError, "destination conflicts"):
                install.install("standalone", root=root)
            self.assertEqual(destination.read_text(), "mine\n")
            self.assertFalse((root / "config/mango/generated").exists())
            self.assertFalse((root / "config/mango/theme.toml").exists())
            self.assertFalse((root / "config/waybar/config.jsonc").exists())

    def test_force_overwrites_declared_conflicts_but_not_unrelated_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / "config/mango/config.conf"
            unrelated = root / "config/kitty/kitty.conf"
            destination.parent.mkdir(parents=True)
            unrelated.parent.mkdir(parents=True)
            destination.write_text("old mango\n")
            unrelated.write_text("my kitty\n")
            install.install("coexist", root=root, theme_name="monochrome", force=True)
            self.assertEqual(
                destination.read_text(),
                (REPO / "config/mango/config.conf").read_text(),
            )
            self.assertEqual(unrelated.read_text(), "my kitty\n")
            self.assertIn(str(unrelated), (root / "config/kitty/mango.conf").read_text())

    def test_dry_run_reports_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(install.InstallError, "destination conflicts"):
                destination = root / "config/mango/config.conf"
                destination.parent.mkdir(parents=True)
                destination.write_text("mine\n")
                install.install("standalone", root=root, dry_run=True)
            self.assertFalse((root / "config/waybar").exists())
            self.assertFalse((root / "config/mango/theme.toml").exists())


class RootAndSafetyTests(unittest.TestCase):
    def test_alternate_root_uses_only_config_and_creates_no_state_or_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sandbox"
            install.install("standalone", root=root)
            self.assertTrue((root / "config/mango/config.conf").is_file())
            self.assertFalse((root / "state").exists())
            self.assertFalse((root / "data").exists())
            self.assertFalse((root / "home/.local").exists())
            self.assertFalse(any(path.name.startswith(".") and path.suffix == ".tmp" for path in root.rglob("*")))

    def test_symlinked_destination_is_rejected_without_touching_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside"
            outside.parent.mkdir(parents=True, exist_ok=True)
            outside.write_text("keep\n")
            destination = root / "config/mango/config.conf"
            destination.parent.mkdir(parents=True)
            destination.symlink_to(outside)
            with self.assertRaisesRegex(install.InstallError, "symlink"):
                install.install("standalone", root=root)
            self.assertEqual(outside.read_text(), "keep\n")

    def test_symlinked_ancestor_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside"
            outside.mkdir()
            (root / "config").mkdir()
            (root / "config/waybar").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(install.InstallError, "symlink"):
                install.install("standalone", root=root)
            self.assertEqual(list(outside.iterdir()), [])

    def test_protected_namespace_is_rejected(self):
        manifest = copy.deepcopy(config.load_manifest())
        entry = next(item for item in manifest["entries"] if item["id"] == "mango-main-config")
        entry["profiles"]["standalone"] = "xdg_config://i3/config"
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(install.InstallError, "protected configuration namespace"):
                install.install("standalone", root=Path(temporary), manifest=manifest)

    def test_missing_source_is_rejected_before_any_write(self):
        manifest = copy.deepcopy(config.load_manifest())
        entry = next(item for item in manifest["entries"] if item["id"] == "mango-settings")
        entry["source"] = "config/mango/missing.conf"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(install.InstallError, "missing or unsafe source"):
                install.install("standalone", root=root, manifest=manifest)
            self.assertFalse((root / "config").exists())


class KittyIncludeTests(unittest.TestCase):
    def test_missing_kitty_config_omits_include(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("coexist", root=root)
            self.assertNotIn(
                f"include {root / 'config/kitty/kitty.conf'}",
                (root / "config/kitty/mango.conf").read_text(),
            )

    def test_regular_kitty_config_is_included_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            kitty = root / "config/kitty/kitty.conf"
            kitty.parent.mkdir(parents=True)
            kitty.write_text("font_size 12\n")
            install.install("coexist", root=root)
            rendered = (root / "config/kitty/mango.conf").read_text()
            self.assertIn(f"include {kitty}", rendered)
            self.assertEqual(kitty.read_text(), "font_size 12\n")

    def test_kitty_symlink_to_regular_file_is_followed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "real-kitty.conf"
            target.write_text("font_size 11\n")
            link = root / "config/kitty/kitty.conf"
            link.parent.mkdir(parents=True)
            link.symlink_to(target)
            install.install("coexist", root=root)
            self.assertIn(f"include {link}", (root / "config/kitty/mango.conf").read_text())

    def test_dangling_kitty_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            link = root / "config/kitty/kitty.conf"
            link.parent.mkdir(parents=True)
            link.symlink_to(root / "missing")
            with self.assertRaisesRegex(install.InstallError, "dangling"):
                install.install("coexist", root=root)
            self.assertFalse((root / "config/kitty/mango.conf").exists())

    def test_kitty_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "config/kitty/kitty.conf"
            path.mkdir(parents=True)
            with self.assertRaisesRegex(install.InstallError, "not a regular file"):
                install.install("coexist", root=root)


class ThemeIntegrationTests(unittest.TestCase):
    def test_theme_outputs_and_selection_are_ordinary_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root)
            selected = (root / "config/mango/theme.toml").read_text()
            self.assertIn('theme = "monochrome"', selected)
            for path in (
                root / "config/mango/generated/colors.conf",
                root / "config/waybar/generated/colors.css",
                root / "config/rofi/generated/colors.rasi",
                root / "config/kitty/generated/colors.conf",
            ):
                self.assertTrue(path.is_file(), path)
            self.assertFalse((root / "data/mango-theme").exists())
            self.assertFalse((root / "state/mango-dotfiles").exists())

    def test_existing_theme_selection_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            selected = root / "config/mango/theme.toml"
            selected.parent.mkdir(parents=True)
            selected.write_text('profile = "standalone"\ntheme = "gruvbox"\n')
            install.install("standalone", root=root)
            self.assertIn('theme = "gruvbox"', selected.read_text())
            self.assertIn("0x", (root / "config/mango/generated/colors.conf").read_text())

    def test_theme_flag_changes_generated_colors_and_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            before = (root / "config/waybar/generated/colors.css").read_text()
            install.install("standalone", root=root, theme_name="gruvbox")
            self.assertIn('theme = "gruvbox"', (root / "config/mango/theme.toml").read_text())
            after = (root / "config/waybar/generated/colors.css").read_text()
            self.assertNotEqual(before, after)

    def test_invalid_existing_selection_stops_before_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            selected = root / "config/mango/theme.toml"
            selected.parent.mkdir(parents=True)
            selected.write_text('profile = "standalone"\ntheme = "nope"\n')
            with self.assertRaisesRegex(theme.ThemeError, "theme selection"):
                install.install("standalone", root=root)
            self.assertFalse((root / "config/waybar").exists())

    def test_material_you_without_wallpaper_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(theme.ThemeError, "requires a wallpaper"):
                install.install("standalone", root=root, theme_name="material_you")
            self.assertFalse((root / "config").exists())


class CliTests(unittest.TestCase):
    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(REPO / "scripts/install.py"), *arguments],
            text=True, capture_output=True,
        )

    def test_cli_installs_and_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "dry"
            result = self.run_cli("--profile", "standalone", "--root", str(root), "--dry-run")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("dry-run: no files written", result.stdout)
            self.assertFalse((root / "config").exists())
            result = self.run_cli("--profile", "standalone", "--root", str(root))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / "config/mango/theme.toml").is_file())
            self.assertNotIn("transaction", result.stdout.lower())
            self.assertNotIn("rollback", result.stdout.lower())

    def test_cli_requires_profile_and_has_no_plan_or_apply_subcommands(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli("plan").returncode, 2)
        self.assertEqual(self.run_cli("apply").returncode, 2)

    def test_cli_conflict_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / "config/mango/config.conf"
            destination.parent.mkdir(parents=True)
            destination.write_text("mine\n")
            result = self.run_cli("--profile", "standalone", "--root", str(root))
            self.assertEqual(result.returncode, 2)
            self.assertIn("destination conflicts", result.stderr)


class RemovedFrameworkTests(unittest.TestCase):
    def test_old_deployment_module_and_tests_are_gone(self):
        for path in (
            "scripts/mango-deploy.py",
            "scripts/lib/deploy_state.py",
            "tests/test_mango_deploy.py",
            "tests/test_deploy_state.py",
        ):
            self.assertFalse((REPO / path).exists(), path)

    def test_installer_and_theme_runtime_contain_no_ownership_or_transaction_code(self):
        for path in ("scripts/install.py", "scripts/lib/config.py", "scripts/lib/theme.py"):
            source = (REPO / path).read_text()
            for obsolete in ("deploy_state", "ownership_location", "transactions_location", "rollback"):
                self.assertNotIn(obsolete, source, f"{path} contains {obsolete}")


if __name__ == "__main__":
    unittest.main()
