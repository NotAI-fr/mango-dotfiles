from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import lib.theme as theme  # noqa: E402

SPEC = importlib.util.spec_from_file_location("mango_install_switcher", REPO / "scripts/install.py")
install = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = install
SPEC.loader.exec_module(install)

LABELS = ("Monochrome", "Catppuccin", "Gruvbox", "Material You")


def make_env(root: Path, path: str = "") -> dict[str, str]:
    return {
        "HOME": str(root / "home"),
        "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_DATA_HOME": str(root / "data"),
        "XDG_STATE_HOME": str(root / "state"),
        "XDG_CACHE_HOME": str(root / "cache"),
        "PATH": path,
    }


def installed_cli(root: Path) -> Path:
    return root / "config/mango/cli/mango"


def run_installed(
    cli: Path,
    *args: str,
    env: dict[str, str],
    cwd: Path = REPO,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(cli), *args],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
    )


def write_selection(root: Path, profile: str, selected: str, wallpaper: Path | None = None) -> None:
    lines = [f'profile = "{profile}"', f'theme = "{selected}"']
    if wallpaper is not None:
        lines.append(f'wallpaper = "{wallpaper}"')
    (root / "config/mango/theme.toml").write_text("\n".join(lines) + "\n")


def output_paths(root: Path, profile: str) -> set[Path]:
    if profile == "coexist":
        return {
            root / "config/mango/generated/colors.conf",
            root / "config/waybar/mango/generated/colors.css",
            root / "config/rofi/mango-generated/colors.rasi",
            root / "config/kitty/mango-generated/colors.conf",
            root / "config/swaync/generated/colors.css",
        }
    return {
        root / "config/mango/generated/colors.conf",
        root / "config/waybar/generated/colors.css",
        root / "config/rofi/generated/colors.rasi",
        root / "config/kitty/generated/colors.conf",
        root / "config/swaync/generated/colors.css",
    }


def sample_matugen_fixture(primary: str = "#123456") -> str:
    palette = theme.load_palette(REPO / "themes/palettes/monochrome.toml")
    standard = set(theme.COLOR_ROLES) - {
        "success", "on_success", "warning", "on_warning", "info", "on_info",
        "muted", "hover", "on_hover",
    }
    colors = {role: value for role, value in palette["colors"].items() if role in standard}
    colors["surface_variant"] = palette["colors"]["surface_container_high"]
    colors["primary"] = primary
    return json.dumps({"colors": {"dark": {key: value.lower() for key, value in colors.items()}}})


def write_executable(path: Path, body: str) -> None:
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)


def fake_matugen(bin_dir: Path) -> None:
    body = '''if [ "$1" = "--version" ]; then
  echo "matugen 4.2.0"
  exit 0
fi
/bin/cat "$MATUGEN_JSON"'''
    write_executable(bin_dir / "matugen", body)


def fake_rofi(bin_dir: Path) -> None:
    body = '''for arg in "$@"; do
  echo "$arg"
done > "$ROFI_ARGS_FILE"
/bin/cat > "$ROFI_STDIN_FILE"
echo "${ROFI_SELECTION:-}"
exit "${ROFI_EXIT:-0}"'''
    write_executable(bin_dir / "rofi", body)


def fake_refresh_commands(bin_dir: Path) -> None:
    for name in ("mmsg", "pkill", "pgrep", "swaync-client"):
        body = f'''echo "{name} $*" >> "$REFRESH_LOG"
exit 0'''
        write_executable(bin_dir / name, body)


def set_selection(root: Path, profile: str, selected: str) -> dict:
    path = root / "config/mango/theme.toml"
    return tomllib.loads(path.read_text())


class InstalledRuntimeTests(unittest.TestCase):
    def test_installed_cli_is_ordinary_and_lists_themes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            cli = installed_cli(root)
            self.assertTrue(cli.is_file())
            self.assertFalse(cli.is_symlink())
            self.assertEqual(cli.stat().st_mode & 0o777, 0o755)
            runtime_files = [
                root / "config/mango/cli/lib/__init__.py",
                root / "config/mango/cli/lib/config.py",
                root / "config/mango/cli/lib/theme.py",
                root / "config/mango/cli/lib/theme_switcher.py",
                root / "config/mango/cli/profiles/deployment-map.yaml",
                root / "config/mango/cli/themes/palettes/monochrome.toml",
                root / "config/mango/cli/themes/templates/apps/waybar/colors.css.in",
            ]
            for path in runtime_files:
                self.assertTrue(path.is_file(), path)
                self.assertFalse(path.is_symlink(), path)
            confuser = root / "confuser" / "lib"
            confuser.mkdir(parents=True)
            (confuser / "__init__.py").write_text("raise RuntimeError(\"repository module used\")\n")
            (confuser / "theme.py").write_text("raise RuntimeError(\"repository module used\")\n")
            env = make_env(root)
            env["PYTHONPATH"] = str(root / "confuser")
            result = run_installed(cli, "theme", "list", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(tuple(result.stdout.splitlines()), LABELS)
            self.assertEqual(result.stderr, "")
            self.assertNotIn(str(REPO), cli.read_text())
            self.assertFalse((root / "config/mango/cli/lib/__pycache__").exists())

    def test_static_theme_selections_generate_all_apps_in_both_profiles(self):
        choices = (("Monochrome", "monochrome"), ("Catppuccin", "catppuccin"), ("Gruvbox", "gruvbox"))
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                install.install(profile, root=root, theme_name="monochrome")
                cli = installed_cli(root)
                env = make_env(root)
                for label, slug in choices:
                    with self.subTest(theme=label):
                        result = run_installed(cli, "theme", "set", label, env=env)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn(f"Theme set to {label} ({profile})", result.stdout)
                        self.assertEqual(set_selection(root, profile, slug), {
                            "profile": profile, "theme": slug,
                        })
                        paths = output_paths(root, profile)
                        self.assertEqual(len(paths), 5)
                        self.assertTrue(all(path.is_file() for path in paths))
                        palette = theme.load_palette(REPO / f"themes/palettes/{slug}.toml")
                        kitty = next(path for path in paths if path.name == "colors.conf" and "kitty" in path.parts)
                        self.assertIn("color5 " + palette["colors"]["primary"], kitty.read_text())
                self.assertFalse((root / "state").exists())
                self.assertFalse((root / "data").exists())

    def test_set_requires_a_profile_from_theme_toml(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            selection = root / "config/mango/theme.toml"
            selection.write_text('theme = "monochrome"\n')
            result = run_installed(installed_cli(root), "theme", "set", "Catppuccin", env=make_env(root))
            self.assertEqual(result.returncode, 2)
            self.assertIn("profile is not set", result.stderr)
            self.assertEqual(selection.read_text(), 'theme = "monochrome"\n')


class ThemeAliasTests(unittest.TestCase):
    def test_set_accepts_display_slugs_underscores_and_hyphens(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            cli = installed_cli(root)
            env = make_env(root)
            for value, slug in (("catppuccin", "catppuccin"), ("GRUVBOX", "gruvbox"), ("material_you", "material_you")):
                with self.subTest(value=value):
                    if slug == "material_you":
                        wallpaper = root / "wallpaper.png"
                        wallpaper.write_bytes(b"fixture")
                        write_selection(root, "standalone", "monochrome", wallpaper)
                        bin_dir = root / "bin"
                        bin_dir.mkdir(exist_ok=True)
                        fixture = root / "matugen.json"
                        fixture.write_text(sample_matugen_fixture())
                        fake_matugen(bin_dir)
                        env["PATH"] = str(bin_dir)
                        env["MATUGEN_JSON"] = str(fixture)
                    result = run_installed(cli, "theme", "set", value, env=env)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(set_selection(root, "standalone", slug)["theme"], slug)


class MaterialYouTests(unittest.TestCase):
    def prepare(self, root: Path, wallpaper: bool = True) -> tuple[Path, dict[str, str]]:
        install.install("standalone", root=root, theme_name="monochrome")
        image = root / "wallpaper.png"
        if wallpaper:
            image.write_bytes(b"fixture")
            write_selection(root, "standalone", "monochrome", image)
        else:
            write_selection(root, "standalone", "monochrome")
        return installed_cli(root), make_env(root)

    def test_material_you_uses_selected_wallpaper_and_fake_matugen(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env = self.prepare(root)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            fixture = root / "matugen.json"
            fixture.write_text(sample_matugen_fixture("#123456"))
            fake_matugen(bin_dir)
            env["PATH"] = str(bin_dir)
            env["MATUGEN_JSON"] = str(fixture)
            result = run_installed(cli, "theme", "set", "Material-You", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            selection = set_selection(root, "standalone", "material_you")
            self.assertEqual(selection["theme"], "material_you")
            self.assertEqual(selection["wallpaper"], str((root / "wallpaper.png").resolve()))
            self.assertTrue(all(path.is_file() for path in output_paths(root, "standalone")))
            kitty = root / "config/kitty/generated/colors.conf"
            self.assertIn("color5 #123456", kitty.read_text())

    def test_material_you_without_wallpaper_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env = self.prepare(root, wallpaper=False)
            before = (root / "config/mango/theme.toml").read_bytes()
            result = run_installed(cli, "theme", "set", "Material You", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires a selected wallpaper", result.stderr)
            self.assertEqual((root / "config/mango/theme.toml").read_bytes(), before)

    def test_missing_wallpaper_file_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env = self.prepare(root)
            missing = root / "missing.png"
            write_selection(root, "standalone", "monochrome", missing)
            before = (root / "config/mango/theme.toml").read_bytes()
            result = run_installed(cli, "theme", "set", "Material You", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("missing or not a file", result.stderr)
            self.assertEqual((root / "config/mango/theme.toml").read_bytes(), before)

    def test_matugen_unavailable_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env = self.prepare(root)
            before = (root / "config/mango/theme.toml").read_bytes()
            result = run_installed(cli, "theme", "set", "Material You", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Matugen >= 4.2.0", result.stderr)
            self.assertEqual((root / "config/mango/theme.toml").read_bytes(), before)

    def test_old_matugen_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env = self.prepare(root)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            body = '''if [ "$1" = "--version" ]; then
  echo "matugen 4.1.0"
  exit 0
fi
echo "{}"'''
            write_executable(bin_dir / "matugen", body)
            env["PATH"] = str(bin_dir)
            result = run_installed(cli, "theme", "set", "Material You", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Matugen >= 4.2.0", result.stderr)


class PickTests(unittest.TestCase):
    def prepare_pick(self, root: Path, profile: str, selection: str) -> tuple[Path, dict[str, str], Path, Path, Path]:
        install.install(profile, root=root, theme_name="monochrome")
        bin_dir = root / "bin"
        bin_dir.mkdir()
        fake_rofi(bin_dir)
        args_file = root / "rofi.args"
        stdin_file = root / "rofi.stdin"
        env = make_env(root, str(bin_dir))
        env.update({
            "ROFI_ARGS_FILE": str(args_file),
            "ROFI_STDIN_FILE": str(stdin_file),
            "ROFI_SELECTION": selection,
        })
        return installed_cli(root), env, args_file, stdin_file, root

    def test_pick_uses_profile_rofi_entrypoint(self):
        for profile, relative in (("coexist", "rofi/mango.rasi"), ("standalone", "rofi/config.rasi")):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                cli, env, args_file, stdin_file, root = self.prepare_pick(root, profile, "Gruvbox")
                result = run_installed(cli, "theme", "pick", env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(set_selection(root, profile, "gruvbox")["theme"], "gruvbox")
                args = args_file.read_text().splitlines()
                self.assertEqual(args[0], "-config")
                self.assertEqual(args[1], str(root / "config" / relative))
                for option in ("-dmenu", "-i", "-no-custom", "-p", "Theme", "-selected-row"):
                    self.assertIn(option, args)
                self.assertEqual(args[args.index("-selected-row") + 1], "0")
                self.assertEqual(tuple(stdin_file.read_text().splitlines()), LABELS)

    def test_pick_cancel_is_graceful(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env, _args_file, _stdin_file, root = self.prepare_pick(root, "standalone", "")
            env["ROFI_EXIT"] = "1"
            before = (root / "config/mango/theme.toml").read_bytes()
            result = run_installed(cli, "theme", "pick", env=env)
            self.assertEqual(result.returncode, 0)
            self.assertIn("cancelled", result.stdout)
            self.assertEqual((root / "config/mango/theme.toml").read_bytes(), before)

    def test_pick_material_you_without_wallpaper_reports_the_real_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env, _args_file, _stdin_file, root = self.prepare_pick(root, "standalone", "Material You")
            before = (root / "config/mango/theme.toml").read_bytes()
            result = run_installed(cli, "theme", "pick", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires a selected wallpaper", result.stderr)
            self.assertEqual((root / "config/mango/theme.toml").read_bytes(), before)

    def test_pick_errors_when_rofi_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            result = run_installed(installed_cli(root), "theme", "pick", env=make_env(root))
            self.assertEqual(result.returncode, 2)
            self.assertIn("Rofi is not installed", result.stderr)

    def test_pick_errors_when_the_mango_rofi_config_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install.install("standalone", root=root, theme_name="monochrome")
            bins = root / "bin"
            bins.mkdir()
            fake_rofi(bins)
            config = root / "config/rofi/config.rasi"
            config.unlink()
            result = run_installed(
                installed_cli(root),
                "theme", "pick",
                env=make_env(root, bins),
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("Rofi theme config is missing", result.stderr)

class RefreshTests(unittest.TestCase):
    def prepare(self, root: Path, profile: str) -> tuple[Path, dict[str, str], Path]:
        install.install(profile, root=root, theme_name="monochrome")
        bin_dir = root / "bin"
        bin_dir.mkdir()
        fake_refresh_commands(bin_dir)
        log = root / "refresh.log"
        env = make_env(root, str(bin_dir))
        env["REFRESH_LOG"] = str(log)
        return installed_cli(root), env, log

    def test_standalone_refreshes_waybar_and_running_swaync(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env, log = self.prepare(root, "standalone")
            result = run_installed(cli, "theme", "set", "Catppuccin", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = log.read_text().splitlines()
            self.assertIn("mmsg dispatch reload_config", lines)
            self.assertIn("pkill -SIGUSR2 -x waybar", lines)
            self.assertIn("pgrep -x swaync", lines)
            self.assertIn("swaync-client --reload-css", lines)

    def test_coexist_only_signals_the_mango_waybar_and_skips_swaync(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env, log = self.prepare(root, "coexist")
            result = run_installed(cli, "theme", "set", "Gruvbox", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = log.read_text().splitlines()
            self.assertIn("mmsg dispatch reload_config", lines)
            self.assertIn("pkill -SIGUSR2 -f waybar.*mango/config.jsonc", lines)
            self.assertFalse(any("swaync-client" in line for line in lines))
            self.assertFalse(any("pgrep" in line for line in lines))

    def test_refresh_failures_do_not_fail_the_theme_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, env, _log = self.prepare(root, "standalone")
            for name in ("mmsg", "pkill", "pgrep", "swaync-client"):
                write_executable(root / "bin" / name, "exit 1")
            result = run_installed(cli, "theme", "set", "Monochrome", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(set_selection(root, "standalone", "monochrome")["theme"], "monochrome")
