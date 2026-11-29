from __future__ import annotations

import importlib.util
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import lib.deploy_state as state  # noqa: E402

SPEC = importlib.util.spec_from_file_location("mango_deploy", REPO / "scripts/mango-deploy.py")
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)


class DeployStateTests(unittest.TestCase):
    def test_deployer_reuses_shared_helpers_without_copies(self):
        for name in ("DeployError", "load_manifest", "validate_uri", "root_map", "resolve_uri",
                     "is_under", "checked_state_path", "load_ownership", "atomic_write"):
            with self.subTest(name=name):
                self.assertIs(getattr(deploy, name), getattr(state, name))

    def test_validate_uri_rejects_unsafe_forms(self):
        self.assertEqual(state.validate_uri("xdg_state://mango-dotfiles/a.json")[0], "xdg_state")
        for uri in ("xdg_config:///abs", "xdg_config://a/../b", "xdg_config://", "xdg_bogus://x", "xdg_config:/x"):
            with self.subTest(uri=uri), self.assertRaisesRegex(state.DeployError, "URI|relative"):
                state.validate_uri(uri)

    def test_root_map_sandbox_and_environment(self):
        with tempfile.TemporaryDirectory(prefix="deploy-state-roots-") as tmp:
            roots = state.root_map(Path(tmp) / "box")
            self.assertEqual(roots["xdg_state"], (Path(tmp) / "box").resolve() / "state")
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/custom/state"}):
            self.assertEqual(state.root_map()["xdg_state"], Path("/custom/state"))

    def test_checked_state_path_rejects_symlinks_and_non_state_roots(self):
        with tempfile.TemporaryDirectory(prefix="deploy-state-links-") as tmp:
            base = Path(tmp)
            outside = base / "outside"
            outside.mkdir()
            state_root = base / "box/state"
            (state_root / "mango-dotfiles").mkdir(parents=True)
            (state_root / "linked").symlink_to(outside)
            (state_root / "inside").symlink_to(state_root / "mango-dotfiles")
            roots = {"xdg_state": state_root, "xdg_config": base / "box/config"}
            path = state.checked_state_path("xdg_state://mango-dotfiles/installer/ownership.json", roots)
            self.assertEqual(path, state_root / "mango-dotfiles/installer/ownership.json")
            with self.assertRaisesRegex(state.DeployError, "escapes XDG state root"):
                state.checked_state_path("xdg_state://linked/ownership.json", roots)
            with self.assertRaisesRegex(state.DeployError, "symlink state path"):
                state.checked_state_path("xdg_state://inside/ownership.json", roots)
            with self.assertRaisesRegex(state.DeployError, "expected an XDG state URI"):
                state.checked_state_path("xdg_config://mango/config.conf", roots)

    def test_ownership_and_transaction_locations_follow_manifest(self):
        manifest = state.load_manifest()
        with tempfile.TemporaryDirectory(prefix="deploy-state-locations-") as tmp:
            roots = state.root_map(Path(tmp) / "box")
            self.assertEqual(state.ownership_location(roots, manifest),
                             roots["xdg_state"] / "mango-dotfiles/installer/ownership.json")
            self.assertEqual(state.transactions_location(roots, manifest),
                             roots["xdg_state"] / "mango-dotfiles/installer/transactions")

    def test_load_ownership_missing_valid_and_invalid(self):
        with tempfile.TemporaryDirectory(prefix="deploy-state-owner-") as tmp:
            base = Path(tmp)
            self.assertEqual(state.load_ownership(base / "missing.json"), ({"version": 1, "files": {}}, None, None))
            good = base / "good.json"
            good.write_text('{"version": 1, "files": {}}')
            value, raw, mode = state.load_ownership(good)
            self.assertEqual((value, raw), ({"version": 1, "files": {}}, good.read_bytes()))
            self.assertEqual(mode, stat.S_IMODE(good.stat().st_mode))
            bad = base / "bad.json"
            bad.write_text("[]")
            with self.assertRaisesRegex(state.DeployError, "invalid structure"):
                state.load_ownership(bad)
            link = base / "link.json"
            link.symlink_to(good)
            with self.assertRaisesRegex(state.DeployError, "unsafe ownership index"):
                state.load_ownership(link)

    def test_atomic_write_sets_mode_and_leaves_no_temp_file(self):
        with tempfile.TemporaryDirectory(prefix="deploy-state-write-") as tmp:
            target = Path(tmp) / "sub/index.json"
            state.atomic_write(target, b"{}\n", 0o600)
            self.assertEqual(target.read_bytes(), b"{}\n")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            self.assertEqual([p.name for p in target.parent.iterdir()], ["index.json"])

    def test_load_manifest_requires_entries_list(self):
        with tempfile.TemporaryDirectory(prefix="deploy-state-manifest-") as tmp:
            manifest = Path(tmp) / "manifest.yaml"
            manifest.write_text("schema: {}\n")
            with self.assertRaisesRegex(state.DeployError, "entries list"):
                state.load_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
