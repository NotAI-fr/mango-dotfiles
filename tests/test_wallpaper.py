from __future__ import annotations

import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import lib.theme as theme  # noqa: E402
import lib.wallpaper as wallpaper  # noqa: E402
import lib.wallpaper_menu as wallpaper_menu  # noqa: E402

SPEC = importlib.util.spec_from_file_location("mango_install_wallpaper", REPO / "scripts/install.py")
install = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = install
SPEC.loader.exec_module(install)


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


def run_installed(cli: Path, *args: str, env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(cli), *args],
        cwd=REPO,
        env=env,
        text=True,
        capture_output=True,
    )


def write_executable(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)


def fake_magick(bin_dir: Path) -> None:
    body = """if [ x$1 = xidentify ]; then\n  case $4 in\n    *corrupt*) exit 1 ;;\n  esac\n  echo 1920 1080\n  exit 0\nfi\necho $* >> $MAGICK_LOG\nlast=\nfor arg in $@; do last=$arg; done\ncase $* in\n  *corrupt*) exit 1 ;;\nesac\nout=${last#png:}\nprintf thumb > $out\nexit 0"""
    write_executable(bin_dir / "magick", body)


def fake_swaybg(bin_dir: Path) -> None:
    body = """echo $* >> $SWAYBG_LOG\nif [ x$SWAYBG_FAIL != x ]; then\n  echo swaybg failed to load image >&2\n  exit 1\nfi\nexec /bin/sleep 300"""
    write_executable(bin_dir / "swaybg", body)


def fake_rofi(bin_dir: Path) -> None:
    body = """count=0\nif [ -f $ROFI_COUNTER ]; then count=$(/bin/cat $ROFI_COUNTER); fi\ncount=$((count + 1))\necho $count > $ROFI_COUNTER\nfor arg in "$@"; do echo "$arg"; done > "$ROFI_LOG.$count.args"\n/bin/cat > "$ROFI_LOG.$count.stdin"\nline=$(/bin/sed -n ${count}p $ROFI_RESPONSES)\nif [ x$line = x ]; then\n  echo 0\n  exit 1\nfi\nindex=${line%%:*}\nstatus=${line##*:}\necho $index\nexit $status"""
    write_executable(bin_dir / "rofi", body)


def fake_matugen(bin_dir: Path) -> None:
    body = """if [ x$1 = x--version ]; then\n  echo matugen 4.2.0\n  exit 0\nfi\nif [ x$MATUGEN_FAIL != x ]; then\n  echo matugen failed >&2\n  exit 1\nfi\n/bin/cat $MATUGEN_JSON"""
    write_executable(bin_dir / "matugen", body)


def fake_refresh(bin_dir: Path) -> None:
    for name in ("mmsg", "pkill", "pgrep", "swaync-client"):
        write_executable(bin_dir / name, "echo $* >> $REFRESH_LOG\nexit 0")


def make_bin(root: Path) -> Path:
    bin_dir = root / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake_magick(bin_dir)
    fake_swaybg(bin_dir)
    fake_rofi(bin_dir)
    fake_matugen(bin_dir)
    fake_refresh(bin_dir)
    return bin_dir


def make_library(root: Path) -> Path:
    library = root / "home/Pictures/wallpapers"
    library.mkdir(parents=True, exist_ok=True)
    return library


def make_image(directory: Path, name: str = "wall.png") -> Path:
    path = directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not really an image, but the mock accepts it")
    return path


def write_selection(root: Path, profile: str, selected: str) -> Path:
    path = root / "config/mango/theme.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"profile = \"{profile}\"\ntheme = \"{selected}\"\n")
    return path


def state_file(root: Path) -> Path:
    return root / "config/mango/wallpaper.toml"


def rofi_args(root: Path, call: int) -> list[str]:
    return (root / f"rofi.log.{call}.args").read_text().splitlines()


def terminate_swaybg(pid: int, start: str) -> None:
    if wallpaper._start_time(pid) == start:
        wallpaper._signal(pid, signal.SIGTERM)


def rofi_stdin(root: Path, call: int) -> str:
    return (root / f"rofi.log.{call}.stdin").read_text()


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


class LibraryTests(unittest.TestCase):
    def test_discovery_is_sorted_and_skips_unsupported_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = make_library(root)
            make_image(library, "b.png")
            make_image(library, "a.JPG")
            make_image(library, "sub/c.webp")
            make_image(library, "sub/deep/d.bmp")
            (library / "notes.txt").write_text("not an image")
            make_image(library, ".hidden.png")
            env = make_env(root)
            found = wallpaper.list_images(env)
            self.assertEqual([path.name for path in found], ["a.JPG", "b.png", "c.webp", "d.bmp"])
            self.assertTrue(all(path.is_absolute() for path in found))
            self.assertEqual(found, wallpaper.list_images(env))

    def test_missing_library_reports_the_exact_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            expected = root / "home/Pictures/wallpapers"
            with self.assertRaises(wallpaper.WallpaperError) as caught:
                wallpaper.list_images(env)
            self.assertIn(str(expected), str(caught.exception))
            self.assertNotIn("Walls", str(caught.exception))
            self.assertFalse(expected.exists())

    def test_spaces_unicode_and_relative_names_resolve_inside_the_library(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            image = make_image(library, "dark waves ü.png")
            env = make_env(root, str(bin_dir))
            resolved = wallpaper.library_image("dark waves ü.png", env)
            self.assertEqual(resolved, image.resolve())
            self.assertEqual(wallpaper.library_image(image, env), image.resolve())
            dashes = make_image(library, "-leading-dash.png")
            self.assertEqual(wallpaper.library_image("-leading-dash.png", env), dashes.resolve())

    def test_traversal_and_symlink_escapes_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            env = make_env(root, str(bin_dir))
            outside = root / "outside.png"
            outside.write_bytes(b"outside")
            link = library / "escape.png"
            link.symlink_to(outside)
            with self.assertRaises(wallpaper.WallpaperError):
                wallpaper.library_image("../../../outside.png", env)
            with self.assertRaises(wallpaper.WallpaperError) as caught:
                wallpaper.library_image(link, env)
            self.assertIn("outside the library", str(caught.exception))
            with self.assertRaises(wallpaper.WallpaperError):
                wallpaper.library_image("missing.png", env)

    def test_undecodable_images_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            make_image(library, "corrupt.png")
            env = make_env(root, str(bin_dir))
            with self.assertRaises(wallpaper.WallpaperError) as caught:
                wallpaper.library_image("corrupt.png", env)
            self.assertIn("cannot be decoded", str(caught.exception))

    def test_categories_and_labels_are_derived_from_relative_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = make_library(root)
            nested = make_image(library, "monochrome/dark/one.png")
            top = make_image(library, "two.png")
            env = make_env(root)
            self.assertEqual(wallpaper.relative_category(nested, env), "monochrome/dark")
            self.assertEqual(wallpaper.relative_category(top, env), "")
            self.assertEqual(wallpaper.category_label("monochrome/dark"), "Monochrome / Dark")
            self.assertEqual(wallpaper.pretty_name("everforest_night"), "Everforest Night")
            self.assertEqual(wallpaper.category_label(""), "Base")


class ThumbnailTests(unittest.TestCase):
    def test_thumbnails_are_content_addressed_and_reused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            image = make_image(library, "one.png")
            env = make_env(root, str(bin_dir))
            env["MAGICK_LOG"] = str(root / "magick.log")
            first = wallpaper.ensure_thumbnails([image], env)
            thumb = first[image]
            self.assertTrue(thumb.is_file())
            self.assertIn(str(root / "cache/mango/wallpapers/thumbnails"), str(thumb))
            self.assertEqual(len(thumb.stem), 64)
            wallpaper.ensure_thumbnails([image], env)
            self.assertEqual(len((root / "magick.log").read_text().splitlines()), 1)
            image.write_bytes(b"changed content")
            os.utime(image, (time.time() + 5, time.time() + 5))
            second = wallpaper.ensure_thumbnails([image], env)
            self.assertNotEqual(first[image], second[image])
            self.assertEqual(len((root / "magick.log").read_text().splitlines()), 2)

    def test_corrupt_images_have_no_thumbnail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            image = make_image(library, "corrupt.png")
            env = make_env(root, str(bin_dir))
            env["MAGICK_LOG"] = str(root / "magick.log")
            self.assertEqual(wallpaper.ensure_thumbnails([image], env), {})
            self.assertFalse(wallpaper.thumbnails_dir(env).exists() and any(wallpaper.thumbnails_dir(env).glob("*.png")))

    def test_stale_locks_and_expired_files_are_pruned(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            directory = wallpaper.thumbnails_dir(env)
            directory.mkdir(parents=True)
            old = time.time() - 60 * 24 * 60 * 60
            expired = directory / ("a" * 64 + ".png")
            expired.write_bytes(b"old")
            os.utime(expired, (old, old))
            lock = directory / ("b" * 64 + ".png.lock")
            lock.write_text("lock")
            os.utime(lock, (time.time() - 3600, time.time() - 3600))
            fresh = directory / ("c" * 64 + ".png")
            fresh.write_bytes(b"fresh")
            wallpaper.prune_thumbnails(env)
            self.assertFalse(expired.exists())
            self.assertFalse(lock.exists())
            self.assertTrue(fresh.exists())

    def test_concurrent_generation_writes_one_valid_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            image = make_image(library, "shared.png")
            env = make_env(root, str(bin_dir))
            env["MAGICK_LOG"] = str(root / "magick.log")
            results: list[Path | None] = []
            threads = [
                threading.Thread(target=lambda: results.append(wallpaper.create_thumbnail(image, wallpaper.thumbnail_path(image, env), env)))
                for _ in range(3)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertTrue(any(result is not None for result in results))
            target = wallpaper.thumbnail_path(image, env)
            self.assertTrue(target.is_file())
            self.assertEqual(len(list(target.parent.glob("*.png"))), 1)


class StateTests(unittest.TestCase):
    def test_state_round_trips_with_atomic_file_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            image = root / "home/Pictures/wallpapers/a.png"
            previous = root / "home/Pictures/wallpapers/b.png"
            state = wallpaper.WallpaperState(
                current=image,
                previous=previous,
                favorites=[image],
                last_selection={"": image},
            )
            path = wallpaper.save_state(state, env)
            self.assertEqual(path, state_file(root))
            self.assertEqual(path.stat().st_mode & 0o777, 0o644)
            self.assertEqual(sorted(item.name for item in path.parent.iterdir()), ["wallpaper.toml"])
            loaded = wallpaper.load_state(env)
            self.assertEqual(loaded.current, image)
            self.assertEqual(loaded.previous, previous)
            self.assertEqual(loaded.favorites, [image])
            self.assertEqual(loaded.last_selection, {"": image})

    def test_unknown_or_relative_state_values_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            path = state_file(root)
            path.parent.mkdir(parents=True)
            path.write_text("schema_version = 1\ncurrent = \"relative.png\"\n")
            with self.assertRaises(wallpaper.WallpaperError):
                wallpaper.load_state(env)
            path.write_text("schema_version = 1\ncurrent = \"/abs.png\"\nsurprise = true\n")
            with self.assertRaises(wallpaper.WallpaperError):
                wallpaper.load_state(env)

    def test_favorites_toggle_and_track_application_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            first = root / "home/Pictures/wallpapers/a.png"
            second = root / "home/Pictures/wallpapers/b.png"
            state = wallpaper.WallpaperState()
            self.assertTrue(wallpaper.toggle_favorite(state, first))
            self.assertFalse(wallpaper.toggle_favorite(state, first))
            wallpaper.record_application(state, first, "")
            wallpaper.record_application(state, second, "sub")
            self.assertEqual(state.current, second)
            self.assertEqual(state.previous, first)
            self.assertEqual(state.last_selection["sub"], second)
            wallpaper.record_application(state, second, "sub")
            self.assertEqual(state.previous, first)

    def test_restore_without_history_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = make_env(root)
            with self.assertRaises(wallpaper.WallpaperError) as caught:
                wallpaper.restore_previous(env)
            self.assertIn("no wallpaper has been recorded", str(caught.exception))


class SwaybgTests(unittest.TestCase):
    def test_new_wallpaper_replaces_the_previous_swaybg_instance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            first = make_image(library, "a.png")
            second = make_image(library, "b.png")
            env = make_env(root, str(bin_dir))
            env["SWAYBG_LOG"] = str(root / "swaybg.log")
            env["MAGICK_LOG"] = str(root / "magick.log")
            pid_file = wallpaper.pid_file(env)
            try:
                first_pid = wallpaper.start_swaybg(first, env)
                self.assertTrue(pid_file.is_file())
                self.assertTrue(Path(f"/proc/{first_pid}").exists())
                second_pid = wallpaper.start_swaybg(second, env)
                self.assertNotEqual(first_pid, second_pid)
                self.assertFalse(Path(f"/proc/{first_pid}").exists())
                self.assertTrue(Path(f"/proc/{second_pid}").exists())
                invocations = (root / "swaybg.log").read_text().splitlines()
                self.assertEqual(len(invocations), 2)
                self.assertIn("-m fill", invocations[-1])
                self.assertIn(str(second), invocations[-1])
            finally:
                wallpaper.stop_swaybg(env)

    def test_missing_swaybg_is_reported_without_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = make_library(root)
            image = make_image(library, "a.png")
            empty = root / "empty-bin"
            empty.mkdir()
            env = make_env(root, str(empty))
            write_selection(root, "standalone", "monochrome")
            with self.assertRaises(wallpaper.WallpaperError) as caught:
                wallpaper.apply_image(image, env=env)
            self.assertIn("swaybg is not installed", str(caught.exception))
            self.assertFalse(state_file(root).exists())

    def test_immediate_swaybg_failure_is_reported_and_keeps_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = make_bin(root)
            library = make_library(root)
            image = make_image(library, "a.png")
            env = make_env(root, str(bin_dir))
            write_selection(root, "standalone", "monochrome")
            env["SWAYBG_LOG"] = str(root / "swaybg.log")
            env["SWAYBG_FAIL"] = "1"
            with self.assertRaises(wallpaper.WallpaperError) as caught:
                wallpaper.apply_image(image, env=env)
            self.assertIn("swaybg could not apply", str(caught.exception))
            self.assertFalse(state_file(root).exists())


class CliTests(unittest.TestCase):
    def _install(self, root: Path, profile: str = "standalone") -> tuple[Path, Path, dict[str, str]]:
        install.install(profile, root=root, theme_name="monochrome")
        bin_dir = make_bin(root)
        env = make_env(root, str(bin_dir))
        env.update({
            "SWAYBG_LOG": str(root / "swaybg.log"),
            "MAGICK_LOG": str(root / "magick.log"),
            "REFRESH_LOG": str(root / "refresh.log"),
        })
        return installed_cli(root), make_library(root), env

    def run_cli(self, root: Path, *args: str, env: dict[str, str]) -> subprocess.CompletedProcess:
        result = run_installed(installed_cli(root), *args, env=env)
        self._track_swaybg(env)
        return result

    def _track_swaybg(self, env: dict[str, str]) -> None:
        try:
            parts = wallpaper.pid_file(env).read_text().split()
        except OSError:
            return
        if len(parts) == 2 and parts[0].isdigit():
            self.addCleanup(terminate_swaybg, int(parts[0]), parts[1])

    def test_list_prints_sorted_absolute_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            make_image(library, "b.png")
            make_image(library, "a.png")
            make_image(library, "nested/c.png")
            first = self.run_cli(root, "wallpaper", "list", env=env)
            second = self.run_cli(root, "wallpaper", "list", env=env)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(first.stdout, second.stdout)
            self.assertEqual(first.stdout.splitlines(), [
                str(library / "a.png"),
                str(library / "b.png"),
                str(library / "nested/c.png"),
            ])

    def test_set_prints_the_path_and_records_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            first = make_image(library, "first.png")
            second = make_image(library, "second.png")
            result = self.run_cli(root, "wallpaper", "set", str(first), env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(first.resolve()))
            result = self.run_cli(root, "wallpaper", "set", str(second), env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            state = wallpaper.load_state(env)
            self.assertEqual(state.current, second.resolve())
            self.assertEqual(state.previous, first.resolve())
            self.assertIn("-m fill", (root / "swaybg.log").read_text())

    def test_set_rejects_files_outside_the_library(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            outside = root / "outside.png"
            outside.write_bytes(b"outside")
            result = self.run_cli(root, "wallpaper", "set", str(outside), env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("outside the library", result.stderr)
            self.assertFalse(state_file(root).exists())

    def test_pick_uses_the_dedicated_grid_and_applies_the_selected_image(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            first = make_image(library, "a.png")
            make_image(library, "b.png")
            result, env = self._run_pick(root, env, ["2:0", "1:0"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(first.resolve()))
            args = rofi_args(root, 2)
            self.assertIn("-config", args)
            self.assertTrue(args[args.index("-config") + 1].endswith("rofi/mango-wallpaper.rasi"))
            self.assertIn("-mesg", args)
            stdin = rofi_stdin(root, 2)
            self.assertIn("Back", stdin)
            self.assertIn("icon", stdin)
            self.assertIn(chr(0x1f), stdin)
            self.assertEqual(wallpaper.load_state(env).current, first.resolve())
            self.assertIn("Base Folder", rofi_stdin(root, 1))

    def test_pick_cancellation_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            make_image(library, "a.png")
            (root / "responses.txt").write_text("0:1\n")
            env.update({"ROFI_RESPONSES": str(root / "responses.txt"), "ROFI_LOG": str(root / "rofi.log"), "ROFI_COUNTER": str(root / "rofi.count")})
            result = self.run_cli(root, "wallpaper", "pick", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("cancelled", result.stdout.lower())
            self.assertFalse(state_file(root).exists())

    def test_pick_favourite_toggle_persists_and_marks_the_grid(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            first = make_image(library, "a.png")
            make_image(library, "b.png")
            result, env = self._run_pick(root, env, ["2:0", "1:10", "1:0"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(first.resolve()))
            state = wallpaper.load_state(env)
            self.assertEqual(state.favorites, [first.resolve()])
            self.assertIn(wallpaper_menu.HEART_GLYPH, rofi_stdin(root, 3))

    def _run_pick(self, root: Path, env: dict[str, str], responses: list[str]) -> tuple[subprocess.CompletedProcess, dict[str, str]]:
        (root / "responses.txt").write_text("\n".join(responses) + "\n")
        env = dict(env)
        env.update({
            "ROFI_RESPONSES": str(root / "responses.txt"),
            "ROFI_LOG": str(root / "rofi.log"),
            "ROFI_COUNTER": str(root / "rofi.count"),
        })
        result = self.run_cli(root, "wallpaper", "pick", env=env)
        return result, env

    def test_pick_random_applies_an_image_from_the_view(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            first = make_image(library, "a.png")
            make_image(library, "b.png")
            result, env = self._run_pick(root, env, ["2:0", "0:11"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(Path(result.stdout.strip()), {first.resolve(), (library / "b.png").resolve()})
            self.assertIsNotNone(wallpaper.load_state(env).current)

    def test_random_cli_avoids_the_current_wallpaper(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            first = make_image(library, "a.png")
            second = make_image(library, "b.png")
            self.run_cli(root, "wallpaper", "set", str(first), env=env)
            result = self.run_cli(root, "wallpaper", "random", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(second.resolve()))

    def test_random_rejects_a_category_outside_the_library(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            make_image(library, "a.png")
            outside = root / "outside-category"
            outside.mkdir()
            result = self.run_cli(root, "wallpaper", "random", str(outside), env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("outside the library", result.stderr)

    def test_restore_swaps_current_and_previous(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            first = make_image(library, "a.png")
            second = make_image(library, "b.png")
            self.run_cli(root, "wallpaper", "set", str(first), env=env)
            self.run_cli(root, "wallpaper", "set", str(second), env=env)
            result = self.run_cli(root, "wallpaper", "restore", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(first.resolve()))
            state = wallpaper.load_state(env)
            self.assertEqual(state.current, first.resolve())
            self.assertEqual(state.previous, second.resolve())

    def test_restore_without_previous_fails_clearly(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            result = self.run_cli(root, "wallpaper", "restore", env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("no wallpaper has been recorded", result.stderr)

    def test_active_theme_category_opens_directly(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            image = make_image(library, "monochrome/one.png")
            result, env = self._run_pick(root, env, ["2:0"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(image.resolve()))
            self.assertTrue((root / "rofi.log.1.args").is_file())
            self.assertFalse((root / "rofi.log.2.args").exists())
            self.assertIn("Parent", rofi_stdin(root, 1))

    def test_static_theme_keeps_palette_outputs_untouched(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            image = make_image(library, "a.png")
            selection = root / "config/mango/theme.toml"
            before_selection = selection.read_text()
            outputs = [
                root / "config/mango/generated/colors.conf",
                root / "config/waybar/generated/colors.css",
                root / "config/rofi/generated/colors.rasi",
                root / "config/kitty/generated/colors.conf",
                root / "config/swaync/generated/colors.css",
            ]
            before = {path: path.read_bytes() for path in outputs}
            result = self.run_cli(root, "wallpaper", "set", str(image), env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(selection.read_text(), before_selection)
            for path in outputs:
                self.assertEqual(path.read_bytes(), before[path])
            self.assertEqual(wallpaper.load_state(env).current, image.resolve())

    def test_material_you_applies_the_image_and_regenerates_all_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            image = make_image(library, "a.png")
            write_selection(root, "standalone", "material_you")
            fixture = root / "matugen.json"
            fixture.write_text(sample_matugen_fixture("#123456"))
            env["MATUGEN_JSON"] = str(fixture)
            result = self.run_cli(root, "wallpaper", "set", str(image), env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            selection = tomllib.loads((root / "config/mango/theme.toml").read_text())
            self.assertEqual(selection["theme"], "material_you")
            self.assertEqual(selection["wallpaper"], str(image.resolve()))
            outputs = [
                root / "config/mango/generated/colors.conf",
                root / "config/waybar/generated/colors.css",
                root / "config/rofi/generated/colors.rasi",
                root / "config/kitty/generated/colors.conf",
                root / "config/swaync/generated/colors.css",
            ]
            self.assertTrue(all(path.is_file() for path in outputs))
            self.assertIn("#123456", (root / "config/kitty/generated/colors.conf").read_text())
            self.assertEqual(wallpaper.load_state(env).current, image.resolve())
            self.assertIn(str(image), (root / "swaybg.log").read_text())

    def test_material_you_failure_leaves_theme_and_state_untouched(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            image = make_image(library, "a.png")
            write_selection(root, "standalone", "material_you")
            selection = root / "config/mango/theme.toml"
            before = selection.read_text()
            env["MATUGEN_JSON"] = str(root / "missing.json")
            env["MATUGEN_FAIL"] = "1"
            result = self.run_cli(root, "wallpaper", "set", str(image), env=env)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Material You", result.stderr)
            self.assertEqual(selection.read_text(), before)
            self.assertFalse(state_file(root).exists())
            self.assertFalse((root / "swaybg.log").exists())

    def test_static_to_material_you_uses_the_wallpaper_manager_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            image = make_image(library, "a.png")
            fixture = root / "matugen.json"
            fixture.write_text(sample_matugen_fixture("#654321"))
            env["MATUGEN_JSON"] = str(fixture)
            result = self.run_cli(root, "wallpaper", "set", str(image), env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = self.run_cli(root, "theme", "set", "Material You", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            selection = tomllib.loads((root / "config/mango/theme.toml").read_text())
            self.assertEqual(selection["theme"], "material_you")
            self.assertEqual(selection["wallpaper"], str(image.resolve()))
            self.assertIn("#654321", (root / "config/kitty/generated/colors.conf").read_text())

    def test_missing_library_is_reported_for_list_and_pick(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli, library, env = self._install(root)
            shutil.rmtree(library)
            for command in (("list",), ("pick",)):
                result = self.run_cli(root, "wallpaper", *command, env=env)
                self.assertEqual(result.returncode, 2)
                self.assertIn(str(library), result.stderr)
                self.assertIn("missing", result.stderr)
                self.assertNotIn("Walls", result.stderr)

    def test_installer_deploys_the_picker_in_both_profiles(self):
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                install.install(profile, root=root, theme_name="monochrome")
                rasi = root / "config/rofi/mango-wallpaper.rasi"
                self.assertTrue(rasi.is_file())
                self.assertFalse(rasi.is_symlink())
                self.assertEqual(rasi.stat().st_mode & 0o777, 0o644)
                text = rasi.read_text()
                expected = "mango-generated/colors.rasi" if profile == "coexist" else "generated/colors.rasi"
                self.assertIn(expected, text)
                self.assertIn("columns: 3", text)
                for name in ("wallpaper.py", "wallpaper_menu.py"):
                    module = root / "config/mango/cli/lib" / name
                    self.assertTrue(module.is_file())
                    self.assertEqual(module.stat().st_mode & 0o777, 0o644)
                self.assertFalse((root / "config/mango/cli/lib/__pycache__").exists())
