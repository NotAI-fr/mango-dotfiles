from __future__ import annotations

import ctypes
import ctypes.util
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[1]
sys_path = str(REPO / "scripts")

if sys_path not in sys.path:
    sys.path.insert(0, sys_path)
from lib import config, theme  # noqa: E402


def swaync_argv(command: str) -> list[str]:
    """Reproduce SwayNC's /bin/sh -c wrapper and GLib command-line parsing."""
    library = ctypes.util.find_library("glib-2.0")
    if library is None:
        raise unittest.SkipTest("GLib is unavailable")
    glib = ctypes.CDLL(library)
    glib.g_shell_parse_argv.argtypes = [
        ctypes.c_char_p,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    glib.g_shell_parse_argv.restype = ctypes.c_int
    glib.g_strfreev.argtypes = [ctypes.POINTER(ctypes.c_char_p)]
    argument_count = ctypes.c_int()
    arguments = ctypes.POINTER(ctypes.c_char_p)()
    wrapped = '/bin/sh -c "%s"' % command
    if not glib.g_shell_parse_argv(
        wrapped.encode(), ctypes.byref(argument_count), ctypes.byref(arguments), None
    ):
        raise AssertionError(f"SwayNC could not parse command: {command}")
    try:
        return [arguments[index].decode() for index in range(argument_count.value)]
    finally:
        glib.g_strfreev(arguments)


class SwayncConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((REPO / "config/swaync/config.json").read_text())

    def test_config_uses_documented_widgets_and_options(self):
        supported_top_level = {
            "$schema", "ignore-gtk-theme", "positionX", "positionY", "layer",
            "layer-shell", "control-center-positionX", "control-center-positionY",
            "control-center-margin-top", "control-center-margin-right",
            "control-center-width", "control-center-height", "fit-to-screen",
            "notification-window-width", "notification-window-height",
            "notification-grouping", "relative-timestamps", "timeout", "timeout-low",
            "timeout-critical", "transition-time", "hide-on-clear", "hide-on-action",
            "text-empty", "widgets", "widget-config",
        }
        self.assertLessEqual(set(self.config), supported_top_level)
        self.assertEqual(self.config["widgets"], [
            "label", "buttons-grid", "slider", "volume", "dnd",
            "title", "notifications",
        ])
        widgets = self.config["widget-config"]
        self.assertEqual(widgets["title"]["clear-all-button"], True)
        self.assertEqual(widgets["dnd"]["text"], "Do Not Disturb")
        self.assertEqual(widgets["volume"]["show-per-app"], False)
        self.assertNotIn("backlight", widgets)
        self.assertEqual(widgets["buttons-grid"]["actions"][0]["type"], "toggle")
        self.assertIn("update-command", widgets["buttons-grid"]["actions"][0])
        self.assertIn("$SWAYNC_TOGGLE_STATE", widgets["buttons-grid"]["actions"][0]["command"])
        slider = widgets["slider"]
        self.assertEqual((slider["min"], slider["max"]), (2500, 6500))
        self.assertEqual(slider["value_scale"], 0)
        self.assertIn("set $value", slider["cmd_setter"])
        self.assertIn(" get", slider["cmd_getter"])

    def test_both_profiles_start_swaync_through_its_packaged_service(self):
        manifest = config.load_manifest()
        launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile):
                self.assertEqual(
                    launch["profile_values"][profile]["swaync_autostart"],
                    "exec_once=sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE; systemctl --user start mango-session.target; systemctl --user stop dunst.service 2>/dev/null || true; systemctl --user restart swaync.service'",
                )
                self.assertEqual(
                    launch["profile_values"][profile]["swaync_toggle_binding"],
                    "bind=SUPER,n,spawn,swaync-client --toggle-panel",
                )

    def test_start_command_imports_the_environment_and_manages_the_session_service(self):
        manifest = config.load_manifest()
        launch = next(
            entry
            for entry in manifest["entries"]
            if entry["id"] == "mango-profile-launch-include"
        )
        command = launch["profile_values"]["coexist"]["swaync_autostart"].removeprefix(
            "exec_once="
        )
        with tempfile.TemporaryDirectory() as temporary:
            bin_dir = Path(temporary) / "bin"
            bin_dir.mkdir()
            log = Path(temporary) / "systemctl.log"
            systemctl = bin_dir / "systemctl"
            systemctl.write_text(
                "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$SYSTEMCTL_LOG\"\n"
            )
            systemctl.chmod(0o755)
            subprocess.run(
                ["/bin/sh", "-c", command],
                check=True,
                env={
                    "PATH": f"{bin_dir}:/usr/bin:/bin",
                    "SYSTEMCTL_LOG": str(log),
                    "WAYLAND_DISPLAY": "wayland-test",
                    "XDG_CURRENT_DESKTOP": "mango",
                    "XDG_SESSION_TYPE": "wayland",
                },
            )
            self.assertEqual(
                log.read_text().splitlines(),
                [
                    "--user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE",
                    "--user start mango-session.target",
                    "--user stop dunst.service",
                    "--user restart swaync.service",
                ],
            )

    def test_launch_bindings_do_not_collide(self):
        manifest = config.load_manifest()
        launch = next(entry for entry in manifest["entries"] if entry["id"] == "mango-profile-launch-include")
        keybinds = [
            line for line in (REPO / "config/mango/config.d/keybinds.conf").read_text().splitlines()
            if line.startswith("bind=")
        ]
        for profile in ("coexist", "standalone"):
            binding = launch["profile_values"][profile]["swaync_toggle_binding"]
            bindings = keybinds + ([binding] if binding else [])
            seen = set()
            for line in bindings:
                fields = line.split(",", 2)
                if len(fields) < 2:
                    continue
                chord = (fields[0].removeprefix("bind=").lower(), fields[1].lower())
                self.assertNotIn(chord, seen, f"duplicate binding in {profile}: {line}")
                seen.add(chord)
            self.assertNotIn("switch_layout", "\n".join(bindings))
            self.assertFalse(any(line.startswith("bind=SUPER+SHIFT,n,") for line in bindings))
            self.assertEqual(
                sum(line.startswith("bind=SUPER,n,") for line in bindings), 1
            )


class SwayncStyleTests(unittest.TestCase):
    def _palettes(self):
        palettes = [theme.load_palette(path) for path in sorted((REPO / "themes/palettes").glob("*.toml"))]
        self.assertEqual(len(palettes), 3)
        monochrome = palettes[0]
        matugen_roles = set(theme.COLOR_ROLES) - {
            "success", "on_success", "warning", "on_warning", "info", "on_info",
            "muted", "hover", "on_hover",
        }
        dark = {role: value for role, value in monochrome["colors"].items() if role in matugen_roles}
        dark["surface_variant"] = monochrome["colors"]["surface_container_high"]
        palettes.append(theme.matugen_palette(json.dumps({"colors": {"dark": dark}})))
        return palettes

    def test_style_only_references_defined_colors(self):
        template = (REPO / "themes/templates/apps/swaync/colors.css.in").read_text()
        style = (REPO / "config/swaync/style.css").read_text()
        used = set(re.findall(r"@([a-zA-Z_][a-zA-Z0-9_]*)", style)) - {"import"}
        for palette in self._palettes():
            with self.subTest(palette=palette["theme"]):
                generated = theme.render_template(template, palette)
                defined = set(re.findall(r"@define-color\s+([a-zA-Z_][a-zA-Z0-9_]*)", generated))
                self.assertLessEqual(used, defined, f"undefined colors: {sorted(used - defined)}")
                self.assertIn(palette["colors"]["surface"], generated)

    def test_theme_adapter_parses_for_each_canonical_palette(self):
        try:
            import gi
            gi.require_version("Gtk", "4.0")
            from gi.repository import Gtk
        except (ImportError, ValueError):
            self.skipTest("GTK 4 CSS parser bindings are unavailable")
        template = (REPO / "themes/templates/apps/swaync/colors.css.in").read_text()
        style = (REPO / "config/swaync/style.css").read_text()
        for palette in self._palettes():
            with self.subTest(palette=palette["theme"]), tempfile.TemporaryDirectory() as temporary:
                generated = theme.render_template(template, palette)
                root = Path(temporary) / "config" / "swaync"
                (root / "generated").mkdir(parents=True)
                (root / "style.css").write_text(style)
                (root / "generated/colors.css").write_text(generated)
                errors = []
                provider = Gtk.CssProvider()
                provider.connect("parsing-error", lambda _provider, _section, error: errors.append(error.message))
                provider.load_from_path(str(root / "style.css"))
                self.assertEqual(errors, [])


class SwayncCommandExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.xdg = self.root / "config home"
        self.cli = self.xdg / "mango" / "cli"
        self.cli.mkdir(parents=True)
        self.cli.chmod(0o755)
        self.helper = self.cli / "night-light"
        self.helper.write_bytes((REPO / "scripts/night-light").read_bytes())
        self.helper.chmod(0o755)
        self.calls = self.root / "gammastep.log"
        self.bindir = self.root / "bin"
        self.bindir.mkdir()
        mock = self.bindir / "gammastep"
        mock.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> ' + shlex.quote(str(self.calls)) + "\n"
        )
        mock.chmod(0o755)
        self.env = os.environ | {
            "PATH": f"{self.bindir}:/usr/bin:/bin",
            "XDG_CONFIG_HOME": str(self.xdg),
        }
        self.env.pop("SWAYNC_TOGGLE_STATE", None)
        self.config = json.loads((REPO / "config/swaync/config.json").read_text())
        self.action = self.config["widget-config"]["buttons-grid"]["actions"][0]
        self.slider = self.config["widget-config"]["slider"]

    def run_command(self, command: str, **environment: str):
        env = self.env | environment
        return subprocess.run(swaync_argv(command), env=env, text=True, capture_output=True)

    def state(self) -> str:
        return (self.cli / "night-light.state").read_text()

    def test_toggle_status_slider_and_reset_through_swaync_execution(self):
        result = self.run_command(self.action["command"], SWAYNC_TOGGLE_STATE="true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.state(), "true 3500\n")

        result = self.run_command(self.action["update-command"], SWAYNC_TOGGLE_STATE="true")
        self.assertEqual(result.stdout.strip(), "true")
        result = self.run_command(self.slider["cmd_getter"])
        self.assertEqual(result.stdout.strip(), "3500")

        setter = self.slider["cmd_setter"].replace("$value", "4200")
        result = self.run_command(setter)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.state(), "true 4200\n")
        self.assertEqual(self.run_command(self.slider["cmd_getter"]).stdout.strip(), "4200")

        result = self.run_command(self.action["command"], SWAYNC_TOGGLE_STATE="false")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.state(), "false 4200\n")
        self.assertEqual(self.run_command(self.action["update-command"]).stdout.strip(), "false")
        self.assertEqual(self.calls.read_text().splitlines(), [
            "-m wayland -P -O 3500", "-m wayland -P -O 4200", "-m wayland -x",
        ])

    def test_state_mode_is_private_and_existing_directory_mode_is_preserved(self):
        before = stat.S_IMODE(self.cli.stat().st_mode)
        result = self.run_command(self.action["command"], SWAYNC_TOGGLE_STATE="true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stat.S_IMODE(self.cli.stat().st_mode), before)
        self.assertEqual(before, 0o755)
        self.assertEqual(stat.S_IMODE((self.cli / "night-light.state").stat().st_mode), 0o600)

    def test_invalid_state_is_reported_instead_of_being_silently_ignored(self):
        (self.cli / "night-light.state").write_text("true 9000\n")
        result = self.run_command(self.action["update-command"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("saved temperature", result.stderr)

    def test_missing_gammastep_is_reported_without_mutating_state(self):
        result = self.run_command(self.action["command"], SWAYNC_TOGGLE_STATE="true")
        self.assertEqual(result.returncode, 0, result.stderr)
        before = self.state()
        empty_bin = self.root / "empty-bin"
        empty_bin.mkdir()
        (empty_bin / "bash").symlink_to(shutil.which("bash") or "/bin/bash")
        result = self.run_command(
            self.action["command"], SWAYNC_TOGGLE_STATE="true", PATH=str(empty_bin)
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("gammastep is required", result.stderr)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.run_command(self.action["update-command"]).stdout.strip(), "true")


class NightLightHelperTests(unittest.TestCase):
    def test_mocked_gammastep_toggle_temperature_and_validation(self):
        helper = REPO / "scripts/night-light"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            calls = root / "calls.log"
            mock = bin_dir / "gammastep"
            mock.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$GAMMA_CALLS"\n')
            mock.chmod(0o755)
            env = os.environ | {
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
                "XDG_CONFIG_HOME": str(root / "config"),
                "GAMMA_CALLS": str(calls),
            }

            def run(*args, success=True):
                result = subprocess.run(["bash", str(helper), *args], env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode == 0, success, result.stderr)
                return result

            self.assertEqual(run("get").stdout.strip(), "3500")
            self.assertEqual(run("status").stdout.strip(), "false")
            run("toggle", "true")
            self.assertEqual(run("status").stdout.strip(), "true")
            run("set", "4200")
            self.assertEqual(run("get").stdout.strip(), "4200")
            run("toggle", "false")
            self.assertEqual(run("status").stdout.strip(), "false")
            self.assertEqual(calls.read_text().splitlines(), [
                "-m wayland -P -O 3500", "-m wayland -P -O 4200", "-m wayland -x",
            ])
            run("set", "9000", success=False)
            self.assertEqual(len(calls.read_text().splitlines()), 3)

    def test_missing_gammastep_is_reported_without_mutating_state(self):
        helper = REPO / "scripts/night-light"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            empty_bin = root / "empty-bin"
            empty_bin.mkdir()
            (empty_bin / "bash").symlink_to(shutil.which("bash") or "/bin/bash")
            env = os.environ | {"PATH": str(empty_bin), "XDG_CONFIG_HOME": temporary}
            result = subprocess.run(
                [str(empty_bin / "bash"), str(helper), "toggle", "true"],
                env=env, text=True, capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("gammastep is required", result.stderr)
            self.assertFalse((Path(temporary) / "mango/cli/night-light.state").exists())


class SwayncManifestTests(unittest.TestCase):
    def test_manifest_theme_and_package_integration(self):
        manifest = config.load_manifest()
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        self.assertEqual(entries["swaync-config"]["source"], "config/swaync/config.json")
        self.assertEqual(entries["swaync-style"]["source"], "config/swaync/style.css")
        self.assertTrue(entries["swaync-generated-colors"]["theme_output"])
        self.assertTrue(entries["mango-night-light-helper"]["source"].endswith("scripts/night-light"))
        for profile in ("coexist", "standalone"):
            self.assertEqual(entries["swaync-config"]["profiles"][profile], "xdg_config://swaync/config.json")
            destinations = [item["profiles"][profile] for item in manifest["entries"]]
            self.assertEqual(len(destinations), len(set(destinations)))
        packages = yaml.safe_load((REPO / "profiles/packages.yaml").read_text())
        self.assertEqual(packages["package_sources"]["official_arch"]["gammastep"]["repository"], "extra")
        for profile in ("coexist", "standalone"):
            with self.subTest(profile=profile):
                self.assertIn(
                    "swaync",
                    packages["profiles"][profile]["required_applications"]["official_arch"],
                )
                self.assertEqual(
                    packages["profiles"][profile]["notifications"]["mango_start"],
                    "packaged-swaync-user-service",
                )


class NotificationOwnershipTests(unittest.TestCase):
    DESCRIPTORS = {
        "dunst": Path("/usr/share/dbus-1/services/org.knopwob.dunst.service"),
        "swaync": Path("/usr/share/dbus-1/services/org.erikreider.swaync.service"),
    }
    UNITS = {
        "dunst": Path("/usr/lib/systemd/user/dunst.service"),
        "swaync": Path("/usr/lib/systemd/user/swaync.service"),
    }

    @staticmethod
    def _fields(path: Path) -> dict[str, str]:
        fields: dict[str, str] = {}
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            fields[key] = value
        return fields

    def test_installed_units_share_one_bus_name_and_follow_the_session(self):
        if not all(path.is_file() for path in (*self.DESCRIPTORS.values(), *self.UNITS.values())):
            self.skipTest("packaged Dunst/SwayNC activation files are unavailable")

        descriptors = {
            name: self._fields(path) for name, path in self.DESCRIPTORS.items()
        }
        for name, descriptor in descriptors.items():
            with self.subTest(descriptor=name):
                self.assertEqual(
                    descriptor["Name"], "org.freedesktop.Notifications"
                )
                self.assertEqual(
                    descriptor["SystemdService"], f"{name}.service"
                )

        units = {name: self._fields(path) for name, path in self.UNITS.items()}
        for name, unit in units.items():
            with self.subTest(unit=name):
                self.assertEqual(unit["Type"], "dbus")
                self.assertEqual(
                    unit["BusName"], "org.freedesktop.Notifications"
                )
                self.assertIn(
                    "graphical-session.target", unit["PartOf"].split()
                )
        self.assertEqual(
            units["swaync"]["ConditionEnvironment"], "WAYLAND_DISPLAY"
        )


if __name__ == "__main__":
    unittest.main()
