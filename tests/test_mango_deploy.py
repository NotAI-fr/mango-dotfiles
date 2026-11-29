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
SPEC = importlib.util.spec_from_file_location("mango_deploy", REPO / "scripts/mango-deploy.py")
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)


class MangoDeployPrototypeTests(unittest.TestCase):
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
            self.assertEqual(len(plan), 5)
            self.assertFalse(root.exists())

    def test_profiles_render_launch_commands_differently(self):
        with tempfile.TemporaryDirectory(prefix="mango-render-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("coexist", root)
            coexist = (root / "config/mango/launch.conf").read_text()
            self.assertIn("rofi -config", coexist)
            self.assertIn(str(root / "config/rofi/mango.rasi"), coexist)
            self.assertIn("kitty --config", coexist)
            self.assertIn(str(root / "config/kitty/mango.conf"), coexist)

        with tempfile.TemporaryDirectory(prefix="mango-render-") as tmp:
            root = Path(tmp) / "sandbox"
            deploy.apply_plan("standalone", root)
            standalone = (root / "config/mango/launch.conf").read_text()
            self.assertIn("spawn,rofi -show drun", standalone)
            self.assertIn("spawn,kitty", standalone)
            self.assertNotIn("--config", standalone)
            self.assertNotIn("-config", standalone)

    def test_apply_copies_only_declared_mango_files_and_tracks_hashes(self):
        with tempfile.TemporaryDirectory(prefix="mango-apply-") as tmp:
            root = Path(tmp) / "sandbox"
            txid = deploy.apply_plan("standalone", root)
            self.assertTrue((root / "config/mango/config.conf").is_file())
            self.assertEqual(sum(p.is_file() for p in (root / "config/mango").rglob("*")), 5)
            ownership = json.loads((root / "state/mango-dotfiles/installer/ownership.json").read_text())
            self.assertEqual(len(ownership["files"]), 5)
            self.assertTrue(all(item["transaction"] == txid for item in ownership["files"].values()))
            self.assertFalse(any(p.is_symlink() for p in (root / "config").rglob("*")))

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
