from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lib.deploy_state as deploy_state  # noqa: E402
import lib.theme as theme  # noqa: E402
from lib.theme import (  # noqa: E402
    COLOR_ROLES, OPACITY_ROLES, ThemeError, apply_outputs, generated_outputs,
    load_palette, matugen_palette, render_template, serialize_palette,
    validate_palette, run_matugen, resolve_destination, rollback_transaction,
)

ROOT = Path(__file__).resolve().parents[1]
STATE_PALETTE_URI = "xdg_state://mango-dotfiles/theme/current-palette.toml"
STATE_SELECTION_URI = "xdg_state://mango-dotfiles/theme/selection.json"


def sample_matugen_fixture() -> str:
    palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
    standard = set(COLOR_ROLES) - {"success", "on_success", "warning", "on_warning", "info", "on_info", "muted", "hover", "on_hover"}
    colors = {role: value for role, value in palette["colors"].items() if role in standard}
    colors["surface_variant"] = palette["colors"]["surface_container_high"]
    return json.dumps({"colors": {"dark": {key: value.lower() for key, value in colors.items()}}})


def fixture_uris(outputs):
    """Canonical XDG URIs for raw test outputs that are not manifest-derived."""
    return {path: f"xdg_config://fixture/{path.name}" for path in outputs}


def apply_fixture(outputs, index, *, dry_run=False, theme="monochrome", profile="coexist"):
    """Apply raw outputs with fixture URIs and the required transaction metadata."""
    return apply_outputs(outputs, index, index.parent / "transactions", uris=fixture_uris(outputs),
                         theme=theme, profile=profile, dry_run=dry_run)


def apply_rendered(palette, profile, env, manifest=None):
    """Render a palette through the manifest, apply it, and return (outputs, ownership, transactions, uris)."""
    outputs, ownership, transactions, uris = generated_outputs(palette, profile, env, manifest=manifest)
    apply_outputs(outputs, ownership, transactions, uris=uris, theme=palette["theme"], profile=profile)
    return outputs, ownership, transactions, uris


def committed_record(ownership, transactions):
    """Return the transaction record referenced by the ownership index."""
    tx_ids = {item["transaction"] for item in json.loads(ownership.read_text())["files"].values()}
    assert len(tx_ids) == 1, tx_ids
    return json.loads((transactions / tx_ids.pop() / "transaction.json").read_text())


def actual_mode(path):
    return f"{Path(path).stat().st_mode & 0o777:04o}"


class CanonicalPaletteTests(unittest.TestCase):
    def test_each_static_palette_validates_and_round_trips(self):
        for slug in ("monochrome", "catppuccin", "gruvbox"):
            with self.subTest(slug=slug):
                path = ROOT / f"themes/palettes/{slug}.toml"
                palette = load_palette(path)
                self.assertEqual(palette["theme"], slug)
                self.assertEqual(load_toml_text(serialize_palette(palette)), palette)

    def test_rejects_missing_unknown_and_malformed_values(self):
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        bad = json.loads(json.dumps(palette))
        del bad["colors"]["primary"]
        with self.assertRaisesRegex(ThemeError, "missing"):
            validate_palette(bad)
        bad = json.loads(json.dumps(palette))
        bad["colors"]["made_up"] = "#ffffff"
        with self.assertRaisesRegex(ThemeError, "unknown"):
            validate_palette(bad)
        bad = json.loads(json.dumps(palette))
        bad["colors"]["primary"] = "#fff"
        with self.assertRaisesRegex(ThemeError, "#RRGGBB"):
            validate_palette(bad)
        bad = json.loads(json.dumps(palette))
        bad["opacity"]["panel"] = 1.1
        with self.assertRaisesRegex(ThemeError, "0..1"):
            validate_palette(bad)

    def test_fixture_matugen_matches_schema_and_uses_derived_utility_roles(self):
        palette = matugen_palette(sample_matugen_fixture())
        self.assertEqual(palette["theme"], "material_you")
        self.assertEqual(palette["colors"]["success"], palette["colors"]["tertiary"])
        self.assertEqual(palette["colors"]["warning"], palette["colors"]["secondary"])
        self.assertEqual(palette["colors"]["muted"], palette["colors"]["on_surface_variant"])
        with self.assertRaisesRegex(ThemeError, "colors.dark"):
            matugen_palette('{"colors":{}}')


def load_toml_text(text):
    import tomllib
    return tomllib.loads(text)


class SharedRendererTests(unittest.TestCase):
    def test_every_app_adapter_renders_static_and_dynamic_inputs(self):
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
                        rendered_toml = load_toml_text(output)
                        self.assertIn("primary", rendered_toml["colors"])
                        self.assertEqual(rendered_toml["dark"]["surface"], palette["colors"]["surface"])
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

    def test_manifest_outputs_both_profiles_to_temporary_xdg_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "cfg"), "XDG_DATA_HOME": str(root / "data"), "XDG_STATE_HOME": str(root / "state"), "XDG_CACHE_HOME": str(root / "cache")}
            for profile in ("coexist", "standalone"):
                outputs, _, _, _ = generated_outputs(load_palette(ROOT / "themes/palettes/monochrome.toml"), profile, env)
                waybar_colors = (
                    root / "cfg/waybar/mango/generated/colors.css"
                    if profile == "coexist"
                    else root / "cfg/waybar/generated/colors.css"
                )
                self.assertIn(waybar_colors, outputs)
                self.assertIn(root / "cfg/mango/generated/colors.conf", outputs)
                self.assertIn(root / "cfg/luciole/colors.toml", outputs)
                rofi = next(path for path in outputs if path.name == "colors.rasi")
                self.assertIn("mango-generated" if profile == "coexist" else "generated", str(rofi))

    def test_dry_run_and_atomic_owned_updates_preserve_modified_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "config/app/colors"
            index = root / "state/ownership.json"
            data = b"first\n"
            self.assertEqual(apply_fixture({target: data}, index, dry_run=True), [target])
            self.assertFalse(target.exists())
            apply_fixture({target: data}, index)
            record = json.loads(index.read_text())
            self.assertEqual(record["files"][str(target)]["sha256"], hashlib.sha256(data).hexdigest())
            apply_fixture({target: b"second\n"}, index)
            second_record = json.loads(index.read_text())["files"][str(target)]
            tx_root = index.parent / "transactions" / second_record["transaction"]
            transaction = json.loads((tx_root / "transaction.json").read_text())
            self.assertEqual((tx_root / "000.backup").read_bytes(), data)
            self.assertEqual(transaction["ownership_index"], str(index))
            self.assertIsNotNone(transaction["prior_ownership_snapshot"])
            self.assertTrue(Path(transaction["prior_ownership_snapshot"]).is_file())
            target.write_bytes(b"user change\n")
            with self.assertRaisesRegex(ThemeError, "user-modified"):
                apply_fixture({target: b"third\n"}, index)
            self.assertEqual(target.read_bytes(), b"user change\n")

    def test_transaction_metadata_records_replaced_and_created_destinations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index = root / "state/ownership.json"
            transactions = index.parent / "transactions"
            existing = root / "app/existing"
            created = root / "app/created"
            apply_fixture({existing: b"old\n"}, index)
            existing.chmod(0o640)
            prior_index_bytes = index.read_bytes()
            uris = {existing: "xdg_config://app/existing", created: "xdg_config://app/created"}
            apply_outputs({existing: b"new\n", created: b"created\n"}, index, transactions,
                          uris=uris, theme="monochrome", profile="coexist")
            tx_id = json.loads(index.read_text())["files"][str(existing)]["transaction"]
            tx_root = transactions / tx_id
            transaction = json.loads((tx_root / "transaction.json").read_text())
            self.assertEqual(transaction["version"], 1)
            self.assertEqual(transaction["id"], tx_id)
            self.assertEqual(transaction["status"], "committed")
            self.assertEqual((transaction["theme"], transaction["profile"]), ("monochrome", "coexist"))
            self.assertEqual(transaction["ownership_index"], str(index))
            destinations = {entry["path"]: entry for entry in transaction["destinations"]}
            self.assertEqual(list(destinations), [str(existing), str(created)])

            replaced = destinations[str(existing)]
            self.assertEqual(replaced["uri"], "xdg_config://app/existing")
            self.assertTrue(replaced["existed"])
            self.assertEqual(replaced["backup"], "000.backup")
            self.assertEqual((tx_root / replaced["backup"]).read_bytes(), b"old\n")
            self.assertEqual(replaced["previous_sha256"], hashlib.sha256(b"old\n").hexdigest())
            self.assertEqual(replaced["previous_mode"], "0640")
            self.assertEqual(replaced["deployed_sha256"], hashlib.sha256(b"new\n").hexdigest())
            self.assertEqual(replaced["deployed_mode"], "0644")
            self.assertEqual(existing.stat().st_mode & 0o777, 0o644)

            new = destinations[str(created)]
            self.assertEqual(new["uri"], "xdg_config://app/created")
            self.assertFalse(new["existed"])
            self.assertIsNone(new["backup"])
            self.assertIsNone(new["previous_sha256"])
            self.assertIsNone(new["previous_mode"])
            self.assertEqual(new["deployed_sha256"], hashlib.sha256(b"created\n").hexdigest())
            self.assertEqual(new["deployed_mode"], "0644")
            self.assertEqual(created.stat().st_mode & 0o777, 0o644)

            self.assertEqual(transaction["prior_ownership_snapshot"], str(tx_root / "ownership-before.json"))
            self.assertEqual((tx_root / "ownership-before.json").read_bytes(), prior_index_bytes)
            self.assertEqual(transaction["prior_ownership_sha256"], hashlib.sha256(prior_index_bytes).hexdigest())
            self.assertEqual(transaction["committed_ownership_sha256"], hashlib.sha256(index.read_bytes()).hexdigest())

    def test_transaction_requires_supported_theme_profile_and_canonical_uris(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index = root / "state/ownership.json"
            target = root / "app/colors"
            with self.assertRaisesRegex(ThemeError, "supported theme and profile"):
                apply_fixture({target: b"x\n"}, index, theme="made_up")
            with self.assertRaisesRegex(ThemeError, "supported theme and profile"):
                apply_fixture({target: b"x\n"}, index, profile="laptop")
            with self.assertRaisesRegex(ThemeError, "unsafe or unsupported destination URI"):
                apply_outputs({target: b"x\n"}, index, index.parent / "transactions",
                              uris={target: target.as_uri()}, theme="monochrome", profile="coexist")
            with self.assertRaisesRegex(ThemeError, "must match rendered outputs"):
                apply_outputs({target: b"x\n"}, index, index.parent / "transactions",
                              uris={}, theme="monochrome", profile="coexist")
            self.assertFalse(target.exists())
            self.assertFalse(index.exists())

    def test_transaction_record_is_prepared_before_destinations_change(self):
        events = []
        real_atomic_write = theme.atomic_write

        def spy(path, data, *args, **kwargs):
            name = Path(path).name
            status = json.loads(data)["status"] if name == "transaction.json" else None
            events.append((name, status))
            return real_atomic_write(path, data, *args, **kwargs)

        with tempfile.TemporaryDirectory() as temp, mock.patch.object(theme, "atomic_write", spy):
            root = Path(temp)
            index = root / "state/ownership.json"
            target = root / "app/colors"
            apply_fixture({target: b"owned\n"}, index, theme="monochrome", profile="standalone")
            prepared_at = events.index(("transaction.json", "prepared"))
            destination_at = events.index(("colors", None))
            committed_at = events.index(("transaction.json", "committed"))
            self.assertLess(prepared_at, destination_at)
            self.assertLess(destination_at, committed_at)

    def test_theme_ownership_uses_shared_helpers_and_record_envelope(self):
        for name in ("atomic_write", "load_ownership", "checked_state_path"):
            with self.subTest(name=name):
                self.assertIs(getattr(theme, name), getattr(deploy_state, name))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            roots = {"xdg_state": root / "state"}
            self.assertEqual(theme.theme_ownership_location(roots), root / "state/mango-dotfiles/theme/ownership.json")
            target = root / "config/app/colors"
            index = theme.theme_ownership_location(roots)
            apply_fixture({target: b"owned\n"}, index)
            record = json.loads(index.read_text())
            self.assertEqual(record["version"], 1)
            self.assertEqual(set(record["files"]), {str(target)})
            index.write_text(json.dumps({str(target): {"sha256": "0" * 64}}))
            with self.assertRaisesRegex(ThemeError, "cannot read theme ownership record"):
                apply_fixture({target: b"second\n"}, index)
            self.assertEqual(target.read_bytes(), b"owned\n")

    def test_theme_ownership_rejects_symlinked_state_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            state_root = Path(temp) / "state"
            (state_root / "real").mkdir(parents=True)
            (state_root / "mango-dotfiles").symlink_to(state_root / "real")
            with self.assertRaisesRegex(ThemeError, "symlink state path"):
                theme.theme_ownership_location({"xdg_state": state_root})

    def test_unowned_and_symlink_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index = root / "state/ownership.json"
            existing = root / "app/existing"
            existing.parent.mkdir()
            existing.write_text("keep")
            with self.assertRaisesRegex(ThemeError, "unowned"):
                apply_fixture({existing: b"replace"}, index)
            link = root / "app/link"
            link.symlink_to(existing)
            with self.assertRaisesRegex(ThemeError, "symlink"):
                apply_fixture({link: b"replace"}, index)
            dangling = root / "state/dangling.json"
            dangling.parent.mkdir(parents=True)
            dangling.symlink_to(root / "state/missing.json")
            with self.assertRaisesRegex(ThemeError, "refusing symlink ownership record"):
                apply_fixture({root / "app/new": b"new"}, dangling)

    def test_material_you_requires_image_and_matugen(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.png"
            with self.assertRaisesRegex(ThemeError, "wallpaper is missing"):
                run_matugen(missing, binary="no-such-matugen-binary")
            image = Path(temp) / "wallpaper.png"
            image.write_bytes(b"fixture image bytes")
            with self.assertRaisesRegex(ThemeError, "requires Matugen >= 4.2.0"):
                run_matugen(image, binary="no-such-matugen-binary")

    def test_selected_palette_and_theme_state_are_written_by_shared_renderer(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "cfg"), "XDG_STATE_HOME": str(root / "state")}
            apply_rendered(load_palette(ROOT / "themes/palettes/catppuccin.toml"), "coexist", env)
            selection = root / "state/mango-dotfiles/theme/selection.json"
            palette = root / "state/mango-dotfiles/theme/current-palette.toml"
            self.assertEqual(json.loads(selection.read_text())["theme"], "catppuccin")
            self.assertEqual(load_palette(palette)["theme"], "catppuccin")
            self.assertEqual(palette.stat().st_mode & 0o777, 0o600)

    def test_profile_config_templates_keep_profile_specific_theme_imports(self):
        manifest = yaml.safe_load((ROOT / "profiles/deployment-map.yaml").read_text())
        rofi = next(entry for entry in manifest["entries"] if entry["id"] == "rofi-entrypoint")
        kitty = next(entry for entry in manifest["entries"] if entry["id"] == "kitty-entrypoint")
        for profile in ("coexist", "standalone"):
            rofi_path = rofi["render_placeholders"]["@ROFI_THEME_COLORS@"][profile]["destination"]
            kitty_path = kitty["render_placeholders"]["@KITTY_THEME_COLORS@"][profile]["destination"]
            self.assertIn("mango-generated" if profile == "coexist" else "generated", rofi_path)
            self.assertIn("mango-generated" if profile == "coexist" else "generated", kitty_path)
        coexist_base = kitty["render_placeholders"]["@KITTY_BASE_INCLUDE@"]["coexist"]
        self.assertEqual(coexist_base["destination"], "xdg_config://kitty/kitty.conf")
        self.assertEqual(coexist_base["encoding"], "kitty-include-line")
        self.assertTrue(kitty["render_placeholders"]["@KITTY_BASE_INCLUDE@"]["standalone"]["literal"].startswith("#"))

    def test_manifest_renderer_sources_destinations_and_protected_namespaces(self):
        manifest = yaml.safe_load((ROOT / "profiles/deployment-map.yaml").read_text())
        entries = manifest["entries"]
        for entry in entries:
            if entry.get("ownership", {}).get("manager") == "mango-dotfiles-theme-renderer" and not entry.get("source_selection"):
                self.assertTrue((ROOT / entry["source"]).is_file(), entry["id"])
                self.assertEqual(entry["file_type"], "rendered")
                self.assertIn("render_inputs", entry)
        for profile in ("coexist", "standalone"):
            destinations = []
            for entry in entries:
                target = entry.get("profiles", {}).get(profile, {})
                destination = target.get("destination")
                if destination:
                    destinations.append(destination)
                    self.assertFalse(any(destination.startswith(f"xdg_config://{name}/") for name in ("i3", "polybar", "picom", "dunst")))
            self.assertEqual(len(destinations), len(set(destinations)), profile)

    def test_xdg_path_resolution_rejects_protected_and_parent_escape_paths(self):
        root = Path("/tmp/test-theme-xdg")
        roots = {"xdg_config": root, "xdg_data": root, "xdg_state": root, "xdg_cache": root}
        with self.assertRaisesRegex(ThemeError, "protected"):
            resolve_destination("xdg_config://dunst/dunstrc", roots)
        with self.assertRaisesRegex(ThemeError, "unsafe"):
            resolve_destination("xdg_config://../outside", roots)


class ThemeManifestOwnershipTests(unittest.TestCase):
    def env(self, root):
        return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "cfg"), "XDG_DATA_HOME": str(root / "data"),
                "XDG_STATE_HOME": str(root / "state"), "XDG_CACHE_HOME": str(root / "cache")}

    def manifest_with(self, mutate):
        manifest = copy.deepcopy(deploy_state.load_manifest())
        mutate(manifest)
        return manifest

    def test_theme_paths_resolve_from_theme_index_for_both_profiles(self):
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                outputs, ownership, transactions, _ = generated_outputs(palette, profile, self.env(root))
                self.assertEqual(ownership, root / "state/mango-dotfiles/theme/ownership.json")
                self.assertEqual(transactions, root / "state/mango-dotfiles/theme/transactions")
                self.assertNotIn(ownership, outputs)
                for target in outputs:
                    self.assertTrue(str(target).startswith((str(root / "cfg"), str(root / "state"))), target)

    def test_transaction_root_comes_from_same_declaration(self):
        palette = load_palette(ROOT / "themes/palettes/catppuccin.toml")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _, ownership, transactions, _ = apply_rendered(palette, "coexist", self.env(root))
            tx_ids = {item["transaction"] for item in json.loads(ownership.read_text())["files"].values()}
            self.assertEqual(len(tx_ids), 1)
            self.assertEqual(sorted(p.name for p in transactions.iterdir()), sorted(tx_ids))
            record = json.loads((transactions / tx_ids.pop() / "transaction.json").read_text())
            self.assertEqual(record["ownership_index"], str(ownership))

    def test_changed_theme_declaration_moves_runtime_destinations(self):
        palette = load_palette(ROOT / "themes/palettes/gruvbox.toml")
        manifest = self.manifest_with(lambda m: m["schema"]["ownership_records"].update({"theme-index": {
            "ownership": "xdg_state://alt-theme/index.json", "transactions": "xdg_state://alt-theme/tx"}}))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            outputs, ownership, transactions, _ = generated_outputs(palette, "standalone", self.env(root), manifest=manifest)
            self.assertEqual(ownership, root / "state/alt-theme/index.json")
            self.assertEqual(transactions, root / "state/alt-theme/tx")
            apply_rendered(palette, "standalone", self.env(root), manifest=manifest)
            self.assertTrue((root / "state/alt-theme/index.json").is_file())
            self.assertTrue((root / "state/alt-theme/tx").is_dir())
            self.assertFalse((root / "state/mango-dotfiles/theme/ownership.json").exists())

    def test_installer_records_untouched_by_theme_rendering(self):
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            installer = root / "state/mango-dotfiles/installer"
            (installer / "transactions/tx-1").mkdir(parents=True)
            (installer / "ownership.json").write_bytes(b'{"files": {}, "version": 1}\n')
            (installer / "transactions/tx-1/transaction.json").write_text("{}")
            snapshot = lambda: {p.relative_to(installer).as_posix(): p.read_bytes() for p in installer.rglob("*") if p.is_file()}
            before = snapshot()
            apply_rendered(palette, "coexist", self.env(root))
            self.assertEqual(snapshot(), before)

    def test_recorded_transaction_matches_manifest_uris_theme_profile_and_modes(self):
        palette = load_palette(ROOT / "themes/palettes/catppuccin.toml")
        manifest = deploy_state.load_manifest()
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                env = self.env(root)
                _, ownership, transactions, _ = apply_rendered(palette, profile, env)
                record = committed_record(ownership, transactions)
                self.assertEqual((record["status"], record["theme"], record["profile"]), ("committed", "catppuccin", profile))

                roots = theme.xdg_roots(env)
                declared = {}
                for entry in manifest["entries"]:
                    if entry.get("ownership", {}).get("manager") != theme.THEME_MANAGER or entry.get("source_selection"):
                        continue
                    uri = entry.get("profiles", {}).get(profile, {}).get("destination")
                    if uri:
                        declared[uri] = str(resolve_destination(uri, roots))
                declared[STATE_PALETTE_URI] = str(resolve_destination(STATE_PALETTE_URI, roots))
                declared[STATE_SELECTION_URI] = str(resolve_destination(STATE_SELECTION_URI, roots))
                self.assertEqual({entry["uri"]: entry["path"] for entry in record["destinations"]}, declared)

                for entry in record["destinations"]:
                    self.assertEqual(entry["deployed_mode"], actual_mode(entry["path"]), entry["uri"])
                    if entry["uri"] in (STATE_PALETTE_URI, STATE_SELECTION_URI):
                        self.assertEqual(entry["deployed_mode"], "0600")

    def test_rerender_backs_up_previous_generated_outputs(self):
        first_palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        second_palette = load_palette(ROOT / "themes/palettes/gruvbox.toml")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = self.env(root)
            _, ownership, transactions, _ = apply_rendered(first_palette, "standalone", env)
            first = committed_record(ownership, transactions)
            self.assertTrue(all(not e["existed"] and e["backup"] is None and e["previous_sha256"] is None
                                and e["previous_mode"] is None for e in first["destinations"]))

            apply_rendered(second_palette, "standalone", env)
            second = committed_record(ownership, transactions)
            self.assertNotEqual(second["id"], first["id"])
            self.assertEqual(second["theme"], "gruvbox")
            prior_by_uri = {entry["uri"]: entry for entry in first["destinations"]}
            self.assertEqual(set(prior_by_uri), {entry["uri"] for entry in second["destinations"]})
            for index, entry in enumerate(second["destinations"]):
                prior = prior_by_uri[entry["uri"]]
                with self.subTest(uri=entry["uri"]):
                    self.assertTrue(entry["existed"])
                    self.assertEqual(entry["backup"], f"{index:03d}.backup")
                    self.assertEqual(entry["previous_sha256"], prior["deployed_sha256"])
                    self.assertEqual(entry["previous_mode"], prior["deployed_mode"])
                    backup = transactions / second["id"] / entry["backup"]
                    self.assertEqual(hashlib.sha256(backup.read_bytes()).hexdigest(), prior["deployed_sha256"])
                    self.assertEqual(entry["deployed_mode"], actual_mode(entry["path"]))

    def test_missing_or_malformed_theme_record_fails_safely(self):
        def drop_record(m): m["schema"]["ownership_records"].pop("theme-index")
        def drop_transactions(m): m["schema"]["ownership_records"]["theme-index"].pop("transactions")
        def non_string(m): m["schema"]["ownership_records"]["theme-index"]["ownership"] = None
        def config_root(m): m["schema"]["ownership_records"]["theme-index"]["ownership"] = "xdg_config://mango/ownership.json"
        def traversal(m): m["schema"]["ownership_records"]["theme-index"]["transactions"] = "xdg_state://mango-dotfiles/../escape"
        def installer_overlap(m):
            m["schema"]["ownership_records"]["theme-index"]["ownership"] = m["schema"]["ownership_records"]["installer-index"]["ownership"]
        def no_records(m): m["schema"].pop("ownership_records")
        def entry_drift(m):
            next(e for e in m["entries"] if e["ownership"]["manager"] == "mango-dotfiles-theme-renderer")["ownership"]["record"] = "installer-index"
        cases = {
            "missing record": (drop_record, "theme-index"),
            "missing transactions": (drop_transactions, "theme-index"),
            "non-string ownership": (non_string, "URI strings"),
            "non-state root": (config_root, "expected an XDG state URI"),
            "path traversal": (traversal, "unsafe"),
            "installer overlap": (installer_overlap, "independent"),
            "no ownership_records": (no_records, "theme-index"),
            "theme entry on installer record": (entry_drift, "must reference record theme-index"),
        }
        palette = load_palette(ROOT / "themes/palettes/monochrome.toml")
        for name, (mutate, pattern) in cases.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                with self.assertRaisesRegex(ThemeError, pattern):
                    generated_outputs(palette, "coexist", self.env(root), manifest=self.manifest_with(mutate))
                self.assertFalse((root / "state").exists())


class ThemeRollbackTests(unittest.TestCase):
    def env(self, root):
        return {
            "HOME": str(root / "home"),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
        }

    def locations(self, env):
        roots = theme.xdg_roots(env)
        return {
            "existing": resolve_destination("xdg_config://app/existing", roots),
            "created": resolve_destination("xdg_config://app/created", roots),
            "selection": resolve_destination(STATE_SELECTION_URI, roots),
        }

    def transaction_id(self, ownership, path):
        return json.loads(ownership.read_text())["files"][str(path)]["transaction"]

    def two_rounds(self, root):
        env = self.env(root)
        paths = self.locations(env)
        ownership, transactions = theme.theme_record_paths(theme.xdg_roots(env))
        first_selection = json.dumps({"theme": "monochrome"}).encode() + b"\n"
        second_selection = json.dumps({"theme": "gruvbox"}).encode() + b"\n"
        apply_outputs(
            {paths["existing"]: b"theme-a\n", paths["selection"]: first_selection},
            ownership,
            transactions,
            uris={paths["existing"]: "xdg_config://app/existing", paths["selection"]: STATE_SELECTION_URI},
            theme="monochrome",
            profile="coexist",
        )
        first_id = self.transaction_id(ownership, paths["existing"])
        prior_ownership = ownership.read_bytes()
        paths["existing"].chmod(0o640)
        ownership.chmod(0o640)
        apply_outputs(
            {
                paths["existing"]: b"theme-b\n",
                paths["created"]: b"created\n",
                paths["selection"]: second_selection,
            },
            ownership,
            transactions,
            uris={
                paths["existing"]: "xdg_config://app/existing",
                paths["created"]: "xdg_config://app/created",
                paths["selection"]: STATE_SELECTION_URI,
            },
            theme="gruvbox",
            profile="coexist",
        )
        second_id = self.transaction_id(ownership, paths["existing"])
        return {
            "env": env,
            "paths": paths,
            "ownership": ownership,
            "transactions": transactions,
            "first": first_id,
            "second": second_id,
            "prior_ownership": prior_ownership,
            "first_selection": first_selection,
        }

    def test_restores_replaced_files_permissions_and_ownership(self):
        with tempfile.TemporaryDirectory() as temp:
            state = self.two_rounds(Path(temp))
            paths = state["paths"]
            self.assertNotEqual(state["first"], state["second"])
            self.assertEqual(paths["existing"].read_bytes(), b"theme-b\n")
            result = rollback_transaction(state["second"], env=state["env"])
            self.assertEqual(result["status"], "rolled_back")
            self.assertEqual(paths["existing"].read_bytes(), b"theme-a\n")
            self.assertEqual(actual_mode(paths["existing"]), "0640")
            self.assertEqual(paths["selection"].read_bytes(), state["first_selection"])
            self.assertEqual(state["ownership"].read_bytes(), state["prior_ownership"])
            self.assertEqual(actual_mode(state["ownership"]), "0640")
            second = json.loads((state["transactions"] / state["second"] / "transaction.json").read_text())
            first = json.loads((state["transactions"] / state["first"] / "transaction.json").read_text())
            self.assertEqual(second["status"], "rolled_back")
            self.assertEqual(first["status"], "committed")

    def test_removes_created_files_and_refuses_repeated_rollback(self):
        with tempfile.TemporaryDirectory() as temp:
            state = self.two_rounds(Path(temp))
            self.assertTrue(state["paths"]["created"].is_file())
            rollback_transaction(state["second"], env=state["env"])
            self.assertFalse(state["paths"]["created"].exists())
            ownership_after = state["ownership"].read_bytes()
            with self.assertRaisesRegex(ThemeError, "already been rolled back"):
                rollback_transaction(state["second"], env=state["env"])
            self.assertEqual(state["ownership"].read_bytes(), ownership_after)

    def test_first_theme_rollback_removes_created_record_and_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            env = self.env(Path(temp))
            roots = theme.xdg_roots(env)
            target = resolve_destination("xdg_config://app/new", roots)
            ownership, transactions = theme.theme_record_paths(roots)
            apply_outputs({target: b"new\n"}, ownership, transactions,
                          uris={target: "xdg_config://app/new"}, theme="monochrome", profile="standalone")
            tx_id = self.transaction_id(ownership, target)
            record = json.loads((transactions / tx_id / "transaction.json").read_text())
            self.assertIsNone(record["prior_ownership_snapshot"])
            self.assertIsNone(record["prior_ownership_sha256"])
            rollback_transaction(tx_id, env=env)
            self.assertFalse(target.exists())
            self.assertFalse(ownership.exists())

    def test_refuses_after_user_modifies_or_deletes_an_output(self):
        for name in ("created", "existing"):
            with self.subTest(output=name, change="modified"), tempfile.TemporaryDirectory() as temp:
                state = self.two_rounds(Path(temp))
                target = state["paths"][name]
                target.write_bytes(b"user change\n")
                with self.assertRaisesRegex(ThemeError, "modified"):
                    rollback_transaction(state["second"], env=state["env"])
                self.assertEqual(target.read_bytes(), b"user change\n")
                record = json.loads((state["transactions"] / state["second"] / "transaction.json").read_text())
                self.assertEqual(record["status"], "committed")
            with self.subTest(output=name, change="deleted"), tempfile.TemporaryDirectory() as temp:
                state = self.two_rounds(Path(temp))
                target = state["paths"][name]
                target.unlink()
                with self.assertRaisesRegex(ThemeError, "missing deployed output"):
                    rollback_transaction(state["second"], env=state["env"])
                self.assertFalse(target.exists())

    def test_refuses_older_transaction_after_newer_application(self):
        with tempfile.TemporaryDirectory() as temp:
            state = self.two_rounds(Path(temp))
            with self.assertRaisesRegex(ThemeError, "latest"):
                rollback_transaction(state["first"], env=state["env"])
            self.assertEqual(state["paths"]["existing"].read_bytes(), b"theme-b\n")
            self.assertTrue(state["paths"]["created"].is_file())
            record = json.loads((state["transactions"] / state["first"] / "transaction.json").read_text())
            self.assertEqual(record["status"], "committed")

    def test_invalid_ids_and_malformed_metadata_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = self.two_rounds(root)
            env = state["env"]
            with self.assertRaisesRegex(ThemeError, "invalid theme transaction id"):
                rollback_transaction("../escape", env=env)
            with self.assertRaisesRegex(ThemeError, "does not exist"):
                rollback_transaction("f" * 32, env=env)
            record_path = state["transactions"] / state["second"] / "transaction.json"
            original = record_path.read_bytes()

            def mutated(change):
                value = json.loads(original)
                change(value)
                return json.dumps(value).encode()

            cases = {
                "malformed JSON": (b"{", "not valid JSON"),
                "missing metadata": (None, "metadata is missing"),
                "wrong id": (mutated(lambda value: value.__setitem__("id", "0" * 32)), "id does not match"),
                "uncommitted": (mutated(lambda value: value.__setitem__("status", "prepared")), "not committed"),
                "missing version": (mutated(lambda value: value.pop("version")), "unsupported transaction version"),
                "missing destinations": (mutated(lambda value: value.pop("destinations")), "destinations must be"),
                "unsafe URI": (mutated(lambda value: value["destinations"][0].__setitem__("uri", "xdg_config://../escape")), "unsafe"),
                "path drift": (mutated(lambda value: value["destinations"][0].__setitem__("path", str(root / "config" / "other"))), "does not match"),
                "backup traversal": (mutated(lambda value: value["destinations"][0].__setitem__("backup", "../../escape")), "backup name"),
                "bad digest": (mutated(lambda value: value["destinations"][0].__setitem__("deployed_sha256", "not-a-digest")), "SHA-256"),
            }
            for name, (payload, pattern) in cases.items():
                with self.subTest(case=name):
                    if payload is None:
                        record_path.unlink()
                    else:
                        record_path.write_bytes(payload)
                    with self.assertRaisesRegex(ThemeError, pattern):
                        rollback_transaction(state["second"], env=env)
                    record_path.write_bytes(original)
                    self.assertEqual(state["paths"]["existing"].read_bytes(), b"theme-b\n")

    def test_missing_or_corrupted_backups_and_ownership_fail_safely(self):
        with tempfile.TemporaryDirectory() as temp:
            state = self.two_rounds(Path(temp))
            env, paths = state["env"], state["paths"]
            tx_dir = state["transactions"] / state["second"]
            record = json.loads((tx_dir / "transaction.json").read_text())
            replaced = next(entry for entry in record["destinations"] if entry["path"] == str(paths["existing"]))
            backup = tx_dir / replaced["backup"]
            backup.unlink()
            with self.assertRaisesRegex(ThemeError, "backup is missing"):
                rollback_transaction(state["second"], env=env)
            backup.write_bytes(b"corrupt\n")
            with self.assertRaisesRegex(ThemeError, "backup is corrupted"):
                rollback_transaction(state["second"], env=env)
            backup.write_bytes(b"theme-a\n")
            snapshot = tx_dir / "ownership-before.json"
            snapshot_bytes = snapshot.read_bytes()
            snapshot.write_bytes(b"{")
            with self.assertRaisesRegex(ThemeError, "snapshot is corrupted"):
                rollback_transaction(state["second"], env=env)
            snapshot.write_bytes(snapshot_bytes)
            ownership_bytes = state["ownership"].read_bytes()
            state["ownership"].write_bytes(b"{")
            with self.assertRaisesRegex(ThemeError, "cannot read theme ownership record"):
                rollback_transaction(state["second"], env=env)
            state["ownership"].write_bytes(ownership_bytes)
            state["ownership"].unlink()
            with self.assertRaisesRegex(ThemeError, "ownership record is missing"):
                rollback_transaction(state["second"], env=env)
            self.assertEqual(paths["existing"].read_bytes(), b"theme-b\n")
            self.assertTrue(paths["created"].is_file())
            record = json.loads((tx_dir / "transaction.json").read_text())
            self.assertEqual(record["status"], "committed")


class ThemeRollbackCliTests(unittest.TestCase):
    def env(self, root):
        return {
            "HOME": str(root / "home"),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
        }

    def run_cli(self, env, *arguments):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "mango-theme.py"), *arguments],
            text=True,
            capture_output=True,
            env={**os.environ, **env},
            cwd=ROOT,
        )

    def prepare(self, root):
        env = self.env(root)
        roots = theme.xdg_roots(env)
        existing = resolve_destination("xdg_config://app/existing", roots)
        created = resolve_destination("xdg_config://app/created", roots)
        selection = resolve_destination(STATE_SELECTION_URI, roots)
        ownership, transactions = theme.theme_record_paths(roots)
        monochrome = json.dumps({"theme": "monochrome"}).encode() + b"\n"
        gruvbox = json.dumps({"theme": "gruvbox"}).encode() + b"\n"
        apply_outputs(
            {existing: b"theme-a\n", selection: monochrome},
            ownership,
            transactions,
            uris={existing: "xdg_config://app/existing", selection: STATE_SELECTION_URI},
            theme="monochrome",
            profile="coexist",
        )
        apply_outputs(
            {existing: b"theme-b\n", created: b"created\n", selection: gruvbox},
            ownership,
            transactions,
            uris={
                existing: "xdg_config://app/existing",
                created: "xdg_config://app/created",
                selection: STATE_SELECTION_URI,
            },
            theme="gruvbox",
            profile="coexist",
        )
        tx_id = json.loads(ownership.read_text())["files"][str(existing)]["transaction"]
        return env, existing, created, selection, ownership, transactions, tx_id

    def test_rollback_restores_state_and_reports_transaction_and_theme(self):
        with tempfile.TemporaryDirectory() as temp:
            env, existing, created, selection, ownership, transactions, tx_id = self.prepare(Path(temp))
            result = self.run_cli(env, "rollback", tx_id)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(tx_id, result.stdout)
            self.assertIn("gruvbox", result.stdout)
            self.assertIn("monochrome", result.stdout)
            self.assertEqual(result.stderr, "")
            self.assertEqual(existing.read_bytes(), b"theme-a\n")
            self.assertFalse(created.exists())
            self.assertEqual(json.loads(selection.read_text())["theme"], "monochrome")
            record = json.loads((transactions / tx_id / "transaction.json").read_text())
            self.assertEqual(record["status"], "rolled_back")

    def test_rollback_rejects_invalid_transaction_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            env, existing, created, selection, ownership, transactions, tx_id = self.prepare(Path(temp))
            for bad in ("not-a-transaction", "../escape", "A" * 32):
                with self.subTest(identifier=bad):
                    result = self.run_cli(env, "rollback", bad)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("invalid theme transaction id", result.stderr)
            self.assertEqual(existing.read_bytes(), b"theme-b\n")
            self.assertTrue(created.is_file())

    def test_rollback_reports_nonexistent_transaction(self):
        with tempfile.TemporaryDirectory() as temp:
            env, existing, created, selection, ownership, transactions, tx_id = self.prepare(Path(temp))
            result = self.run_cli(env, "rollback", "f" * 32)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("does not exist", result.stderr)
            self.assertEqual(existing.read_bytes(), b"theme-b\n")
            record = json.loads((transactions / tx_id / "transaction.json").read_text())
            self.assertEqual(record["status"], "committed")

    def test_rollback_refuses_modified_output(self):
        with tempfile.TemporaryDirectory() as temp:
            env, existing, created, selection, ownership, transactions, tx_id = self.prepare(Path(temp))
            existing.write_bytes(b"user change\n")
            result = self.run_cli(env, "rollback", tx_id)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("modified", result.stderr)
            self.assertEqual(existing.read_bytes(), b"user change\n")
            self.assertTrue(created.is_file())
            record = json.loads((transactions / tx_id / "transaction.json").read_text())
            self.assertEqual(record["status"], "committed")


if __name__ == "__main__":
    unittest.main()
