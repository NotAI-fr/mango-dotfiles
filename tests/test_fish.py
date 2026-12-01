from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[1]
FISH = shutil.which("fish")
STARSHIP = shutil.which("starship")
ZOXIDE = shutil.which("zoxide")


def fish_env(home: Path, config: Path, *, data: Path | None = None, cache: Path | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(config),
            "XDG_DATA_HOME": str(data or home / ".local/share"),
            "XDG_CACHE_HOME": str(cache or home / ".cache"),
        }
    )
    return env


@unittest.skipUnless(FISH, "Fish tests require fish")
class FishSyntaxTests(unittest.TestCase):
    def test_all_fish_files_parse(self) -> None:
        files = sorted((REPO / "config/fish").rglob("*.fish"))
        self.assertTrue(files)
        for path in files:
            result = subprocess.run(
                [FISH, "-n", str(path)], text=True, capture_output=True
            )
            self.assertEqual(result.returncode, 0, f"{path}: {result.stderr}")


class FishStartupTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="mango-fish-test-")
        self.base = Path(self._tmp.name)
        self.home = self.base / "home"
        self.config = self.home / ".config"
        self.fish_config = self.config / "fish"
        self.fish_config.parent.mkdir(parents=True)
        shutil.copytree(REPO / "config/fish", self.fish_config)
        (self.config / "mango/cli").mkdir(parents=True)
        (self.home / ".local/bin").mkdir(parents=True)
        (self.home / ".local/share").mkdir(parents=True)
        (self.home / ".cache").mkdir(parents=True)
        self.env = fish_env(self.home, self.config)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_fish(self, script: str, *, input_text: str | None = None, env: dict[str, str] | None = None):
        return subprocess.run(
            [FISH, "-c", script],
            cwd=self.base,
            env=env or self.env,
            input=input_text,
            text=True,
            capture_output=True,
        )

    def test_startup_path_shortcuts_functions_and_native_completions(self) -> None:
        script = r'''
set -l mc 0
set -l lc 0
for entry in $PATH
    if test "$entry" = "$HOME/.config/mango/cli"
        set mc (math $mc + 1)
    end
    if test "$entry" = "$HOME/.local/bin"
        set lc (math $lc + 1)
    end
end
printf 'first=%s\n' "$PATH[1]"
printf 'mango=%s local=%s\n' $mc $lc
for name in s ss syu r f c
    functions -q $name; and printf 'function-%s=yes\n' $name; or printf 'function-%s=no\n' $name
    abbr --query $name; and printf 'abbr-%s=yes\n' $name; or printf 'abbr-%s=no\n' $name
end
functions -q backup; and echo backup=yes; or echo backup=no
functions -q p; and echo p=yes; or echo p=no
complete -C 'paru -' | count | string replace -r '^' 'paru-completions='
'''
        result = self.run_fish(script)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"first={self.config}/mango/cli", result.stdout)
        self.assertIn("mango=1 local=1", result.stdout)
        for name in ("s", "ss", "syu", "r", "f", "c"):
            self.assertIn(f"function-{name}=yes", result.stdout)
            self.assertIn(f"abbr-{name}=no", result.stdout)
        self.assertIn("backup=yes", result.stdout)
        self.assertIn("p=yes", result.stdout)
        completion_line = next(
            line for line in result.stdout.splitlines() if line.startswith("paru-completions=")
        )
        self.assertGreater(int(completion_line.split("=", 1)[1]), 0)

        if STARSHIP:
            self.assertIn("prompt=yes", self.run_fish("functions -q fish_prompt; and echo prompt=yes; or echo prompt=no").stdout)
        if ZOXIDE:
            self.assertIn("z=yes", self.run_fish("functions -q z; and echo z=yes; or echo z=no").stdout)

    def test_default_greeting_is_disabled(self) -> None:
        result = self.run_fish("printf 'greeting-count=%s\n' (count $fish_greeting)")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("greeting-count=0", result.stdout)

    def test_shortcut_functions_forward_arguments(self) -> None:
        bin_dir = self.base / "shortcut-bin"
        bin_dir.mkdir()
        log = self.base / "shortcut.log"
        for command in ("paru", "fastfetch", "clear"):
            executable = bin_dir / command
            executable.write_text(
                "#!/bin/sh\n"
                'printf \'cmd=%s\\n\' "${0##*/}" >> "$SHORTCUT_LOG"\n'
                'printf \'<%s>\\n\' "$@" >> "$SHORTCUT_LOG"\n'
            )
            executable.chmod(0o755)
        env = dict(self.env)
        env["PATH"] = f"{bin_dir}:{env['PATH']}"
        env["SHORTCUT_LOG"] = str(log)

        result = self.run_fish(
            "f --format json 'two words'\n"
            "s pkg-a 'two words'\n"
            "ss 'query words'\n"
            "syu upgrade-arg\n"
            "r pkg-b 'two words'\n"
            "c -x\n",
            env=env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            log.read_text().splitlines(),
            [
                "cmd=fastfetch", "<--format>", "<json>", "<two words>",
                "cmd=paru", "<-S>", "<pkg-a>", "<two words>",
                "cmd=paru", "<-Ss>", "<query words>",
                "cmd=paru", "<-Syu>", "<upgrade-arg>",
                "cmd=paru", "<-Rs>", "<pkg-b>", "<two words>",
                "cmd=clear", "<-x>",
            ],
        )

    def test_custom_xdg_config_home_is_respected(self) -> None:
        custom = self.base / "custom-config"
        shutil.copytree(REPO / "config/fish", custom / "fish")
        (custom / "mango/cli").mkdir(parents=True)
        env = dict(self.env)
        env["XDG_CONFIG_HOME"] = str(custom)

        result = self.run_fish(
            'printf "first=%s\n" "$PATH[1]"', env=env
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"first={custom}/mango/cli", result.stdout)

    def test_existing_cargo_conf_d_is_not_duplicated(self) -> None:
        (self.home / ".cargo/bin").mkdir(parents=True)
        (self.home / ".cargo/env.fish").write_text(
            'if not contains -- "$HOME/.cargo/bin" $PATH\n'
            '    set -gx PATH "$HOME/.cargo/bin" $PATH\n'
            'end\n'
        )
        (self.fish_config / "conf.d/termplay.env.fish").write_text(
            'source "$HOME/.cargo/env.fish"\n'
        )

        script = r'''
set -l cc 0
for entry in $PATH
    if test "$entry" = "$HOME/.cargo/bin"
        set cc (math $cc + 1)
    end
end
printf 'cargo=%s\n' $cc
'''
        result = self.run_fish(script)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("cargo=1", result.stdout)

    def test_backup_function_calls_installed_helper_with_publish(self) -> None:
        helper = self.config / "mango/cli/backup"
        args_file = self.base / "helper-args"
        helper.write_text(
            "#!/bin/sh\n"
            'printf "%s\\n" "$@" > "$ARGS_FILE"\n'
        )
        helper.chmod(0o755)
        env = dict(self.env)
        env["ARGS_FILE"] = str(args_file)

        result = self.run_fish(
            f"source {self.fish_config}/functions/backup.fish; backup --dry-run --repo /tmp/example",
            env=env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            args_file.read_text().splitlines(),
            ["--publish", "--dry-run", "--repo", "/tmp/example"],
        )

        helper.unlink()
        missing = self.run_fish(
            f"source {self.fish_config}/functions/backup.fish; backup"
        )
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("installed helper not found", missing.stderr)


class FishPackageCacheTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="mango-fish-p-")
        self.base = Path(self._tmp.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.log = self.base / "paccache.log"
        self.env = fish_env(self.home, self.home / ".config")
        self.env["PATH"] = str(self.bin)
        self.env["PACCACHE_LOG"] = str(self.log)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_stubs(self, *, dryrun_output: str = "Candidate packages:\n  old-a\n") -> None:
        pacman = self.bin / "pacman"
        pacman.write_text("#!/bin/sh\nprintf 'pkg-a\npkg-b\n'\n")
        pacman.chmod(0o755)
        paccache = self.bin / "paccache"
        paccache.write_text(
            "#!/bin/sh\n"
            'printf "%s\\n" "$*" >> "$PACCACHE_LOG"\n'
            'case " $* " in\n'
            '  *" -r "*) printf "removing selected files\\n" ;;\n'
            '  *) printf "' + dryrun_output + '" ;;\n'
            'esac\n'
        )
        paccache.chmod(0o755)

    def run_p(self, input_text: str, *, env: dict[str, str] | None = None):
        function = REPO / "config/fish/functions/p.fish"
        return subprocess.run(
            [FISH, "--no-config", "-c", f"source {function}; p"],
            cwd=self.base,
            env=env or self.env,
            input=input_text,
            text=True,
            capture_output=True,
        )

    def test_cancel_does_not_remove_and_preview_targets_installed_packages(self) -> None:
        self.write_stubs()
        result = self.run_p("n\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("cancelled", result.stdout)
        self.assertEqual(self.log.read_text().splitlines(), ["-d -k 3 -- pkg-a pkg-b"])

    def test_confirmation_runs_paccache_remove_for_installed_packages(self) -> None:
        self.write_stubs()
        result = self.run_p("y\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("cache cleanup completed", result.stdout)
        self.assertEqual(
            self.log.read_text().splitlines(),
            ["-d -k 3 -- pkg-a pkg-b", "-r -k 3 -- pkg-a pkg-b"],
        )
        self.assertNotIn("-Scc", self.log.read_text())

    def test_no_candidates_does_not_prompt_or_remove(self) -> None:
        self.write_stubs(dryrun_output="==> no candidate packages found for pruning\n")
        result = self.run_p("y\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no cached versions need cleaning", result.stdout)
        self.assertEqual(self.log.read_text().splitlines(), ["-d -k 3 -- pkg-a pkg-b"])

    def test_missing_paccache_is_reported_without_changes(self) -> None:
        (self.bin / "pacman").write_text("#!/bin/sh\nprintf 'pkg-a\n'\n")
        (self.bin / "pacman").chmod(0o755)
        result = self.run_p("y\n")
        self.assertEqual(result.returncode, 127)
        self.assertIn("paccache is not installed", result.stderr)
        self.assertFalse(self.log.exists())


class FishRepositoryTests(unittest.TestCase):
    def test_foldersync_source_is_executable_and_has_no_i3_assumption(self) -> None:
        source = REPO / "scripts/foldersync"
        self.assertTrue(source.is_file())
        self.assertTrue(os.access(source, os.X_OK))
        syntax = subprocess.run(["bash", "-n", str(source)], text=True, capture_output=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        text = source.read_text()
        self.assertNotIn(".config/i3", text)
        self.assertNotIn("/home/nobloat", text)
        self.assertIn("--dry-run", text)
        self.assertIn("verification_passed", text)

    def test_backup_runtime_defaults_to_home_repository(self) -> None:
        text = (REPO / "scripts/backup").read_text()
        self.assertIn('DEFAULT_REPO="${HOME:?HOME is not set}/mango-dotfiles"', text)
        self.assertNotIn("SCRIPT_DIR/..", text)
        self.assertIn("--publish", text)
        self.assertNotIn("git add -A", text)
        self.assertNotIn("push --force", text)

    def test_manifest_maps_fish_and_runtime_helpers(self) -> None:
        manifest = yaml.safe_load((REPO / "profiles/deployment-map.yaml").read_text())
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        expected = {
            "fish-config": ("config/fish/config.fish", "xdg_config://fish/config.fish", "0644"),
            "fish-shortcuts": (
                "config/fish/conf.d/mango-shortcuts.fish",
                "xdg_config://fish/conf.d/mango-shortcuts.fish",
                "0644",
            ),
            "fish-backup-function": (
                "config/fish/functions/backup.fish",
                "xdg_config://fish/functions/backup.fish",
                "0644",
            ),
            "fish-package-cache-function": (
                "config/fish/functions/p.fish",
                "xdg_config://fish/functions/p.fish",
                "0644",
            ),
            "mango-cli-backup": (
                "scripts/backup",
                "xdg_config://mango/cli/backup",
                "0755",
            ),
            "mango-cli-foldersync": (
                "scripts/foldersync",
                "xdg_config://mango/cli/foldersync",
                "0755",
            ),
        }
        for entry_id, (source, destination, mode) in expected.items():
            entry = entries[entry_id]
            self.assertEqual(entry["source"], source)
            self.assertEqual(entry["expected_permissions"], mode)
            for profile in ("coexist", "standalone"):
                self.assertEqual(entry["profiles"][profile], destination)
            self.assertTrue((REPO / source).is_file())


if __name__ == "__main__":
    unittest.main()
