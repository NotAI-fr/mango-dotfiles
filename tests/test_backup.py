from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/backup"
GIT = shutil.which("git")
RSYNC = shutil.which("rsync")


@unittest.skipUnless(GIT and RSYNC, "backup tests require git and rsync")
class BackupCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="mango-backup-test-")
        self.base = Path(self._tmp.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.config = self.home / ".config"
        self.env = os.environ.copy()
        self.env.update({"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.config)})
        self.repo = self.init_repo(self.base / "repo")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def git(self, *args: str, cwd: Path | None = None, check: bool = True):
        return subprocess.run(
            [GIT, *args],
            cwd=cwd or self.repo,
            env=self.env,
            text=True,
            capture_output=True,
            check=check,
        )

    def init_repo(self, path: Path) -> Path:
        path.mkdir(parents=True)
        self.git("init", "-q", "-b", "main", cwd=path)
        self.git("config", "user.email", "backup@test.invalid", cwd=path)
        self.git("config", "user.name", "Backup Test", cwd=path)
        (path / "README").write_text("test repository\n")
        self.git("add", "README", cwd=path)
        self.git("commit", "-qm", "initial", cwd=path)
        return path

    def make_remote_clone(self) -> tuple[Path, Path, Path]:
        remote = self.base / "remote.git"
        self.git("init", "--bare", "-q", str(remote), cwd=self.base)
        seed = self.init_repo(self.base / "seed")
        self.git("remote", "add", "origin", str(remote), cwd=seed)
        self.git("push", "-q", "-u", "origin", "main", cwd=seed)
        clone = self.base / "clone"
        self.git("clone", "-q", "-b", "main", str(remote), str(clone), cwd=self.base)
        self.git("config", "user.email", "backup@test.invalid", cwd=clone)
        self.git("config", "user.name", "Backup Test", cwd=clone)
        return remote, seed, clone

    def run_backup(self, *args: str, repo: Path | None = None, config_home: Path | None = None):
        return subprocess.run(
            [
                str(SCRIPT),
                "--repo",
                str(repo or self.repo),
                "--config-home",
                str(config_home or self.config),
                *args,
            ],
            cwd=self.base,
            env=self.env,
            text=True,
            capture_output=True,
        )

    def write_config(self, relative: str, text: str = "value\n") -> Path:
        path = self.config / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def snapshot(self, relative: str) -> Path:
        return self.repo / "backups/live-config/.config" / relative

    def test_normal_backup_copies_allowlist_and_leaves_sources_alone(self) -> None:
        source_sentinel = self.repo / "config/mango/source.conf"
        template_sentinel = self.repo / "themes/templates/apps/kitty/colors.conf"
        source_sentinel.parent.mkdir(parents=True)
        template_sentinel.parent.mkdir(parents=True)
        source_sentinel.write_text("maintained source\n")
        template_sentinel.write_text("maintained template\n")
        self.git("add", "config", "themes")
        self.git("commit", "-qm", "sentinels")
        source_before = source_sentinel.read_bytes()
        template_before = template_sentinel.read_bytes()

        expected = {
            "mango/config.conf": "mango\n",
            "mango/theme.toml": 'theme = "monochrome"\n',
            "mango/generated/colors.conf": "0xFF000000\n",
            "waybar/style.css": "#fff\n",
            "kitty/kitty.conf": "font_size 10\n",
            "rofi/config.rasi": "* {}\n",
            "mpd/mpd.conf": "music_directory ~/Music\n",
            "rmpc/config.ron": "#![enable(implicit_some)]\n",
            "swaync/config.json": "{}\n",
            "dunst/dunstrc": "[global]\n",
            "picom/picom.conf": "backend = \"xrender\";\n",
            "wlogout/layout": "{}",
            "fastfetch/config.jsonc": "{}\n",
            "mpv/mpv.conf": "vo=gpu\n",
            "colorschemes/mono.json": "{}\n",
            "fish/config.fish": "set -gx EDITOR nvim\n",
            "fish/conf.d/termplay.env.fish": "source \"$HOME/.cargo/env.fish\"\n",
        }
        for relative, text in expected.items():
            self.write_config(relative, text)

        head_before = self.git("rev-parse", "HEAD").stdout.strip()
        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for relative, text in expected.items():
            destination = self.snapshot(relative)
            self.assertTrue(destination.is_file(), relative)
            self.assertEqual(destination.read_text(), text)
        self.assertEqual((self.snapshot("mango/theme.toml")).read_text(), 'theme = "monochrome"\n')
        self.assertEqual(source_sentinel.read_bytes(), source_before)
        self.assertEqual(template_sentinel.read_bytes(), template_before)
        self.assertFalse((self.repo / "config/mango/config.conf").exists())
        self.assertFalse((self.repo / "themes/templates/apps/kitty/kitty.conf").exists())
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), head_before)
        self.assertIn("?? backups/", self.git("status", "--short").stdout)
        self.assertFalse((self.repo / "backups/live-config/state").exists())
        self.assertFalse((self.repo / "backups/live-config/logs").exists())

    def test_update_new_file_and_removed_file_are_mirrored(self) -> None:
        self.write_config("mango/keep.conf", "one\n")
        self.write_config("mango/remove.conf", "remove me\n")
        first = self.run_backup()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertEqual(self.snapshot("mango/keep.conf").read_text(), "one\n")

        self.write_config("mango/keep.conf", "two\n")
        self.write_config("mango/new.conf", "new\n")
        (self.config / "mango/remove.conf").unlink()
        second = self.run_backup()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(self.snapshot("mango/keep.conf").read_text(), "two\n")
        self.assertEqual(self.snapshot("mango/new.conf").read_text(), "new\n")
        self.assertFalse((self.snapshot("mango/remove.conf")).exists())

    def test_missing_source_does_not_delete_existing_snapshot(self) -> None:
        self.write_config("kitty/kitty.conf", "font_size 12\n")
        first = self.run_backup()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertEqual(self.snapshot("kitty/kitty.conf").read_text(), "font_size 12\n")

        shutil.rmtree(self.config / "kitty")
        second = self.run_backup()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertIn("Skipping missing source", second.stdout)
        self.assertEqual(self.snapshot("kitty/kitty.conf").read_text(), "font_size 12\n")

    def test_paths_with_spaces(self) -> None:
        spaced_repo = self.init_repo(self.base / "repo with spaces")
        spaced_config = self.base / "config with spaces"
        path = spaced_config / "kitty/kitty.conf"
        path.parent.mkdir(parents=True)
        path.write_text("font_size 13\n")

        result = self.run_backup(repo=spaced_repo, config_home=spaced_config)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        destination = spaced_repo / "backups/live-config/.config/kitty/kitty.conf"
        self.assertEqual(destination.read_text(), "font_size 13\n")

    def test_symlinked_source_and_unsafe_nested_link_are_not_followed(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "mango.conf").write_text("outside mango\n")
        (outside / "secret").write_text("do not copy\n")
        self.config.mkdir(parents=True)
        (self.config / "mango").symlink_to(outside, target_is_directory=True)
        kitty = self.config / "kitty"
        kitty.mkdir()
        (kitty / "real.conf").write_text("real\n")
        (kitty / "external.conf").symlink_to(outside / "secret")

        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("skipping symlinked source", result.stderr)
        self.assertFalse((self.snapshot("mango")).exists())
        self.assertEqual(self.snapshot("kitty/real.conf").read_text(), "real\n")
        self.assertFalse(os.path.lexists(self.snapshot("kitty/external.conf")))
        self.assertNotIn("do not copy", "".join(p.read_text(errors="ignore") for p in (self.repo / "backups").rglob("*") if p.is_file()))

    def test_fish_live_config_is_included(self) -> None:
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")
        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.snapshot("fish/config.fish").read_text(), "set -gx EDITOR nvim\n")

    def test_publish_commits_only_snapshot_and_pushes(self) -> None:
        remote, _seed, clone = self.make_remote_clone()
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")
        before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()

        result = self.run_backup("--publish", repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        local_head = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        remote_head = self.git(
            "--git-dir", str(remote), "rev-parse", "refs/heads/main", cwd=self.base
        ).stdout.strip()
        self.assertNotEqual(local_head, before)
        self.assertEqual(remote_head, local_head)
        self.assertTrue((clone / "backups/live-config/.config/fish/config.fish").is_file())
        changed = self.git(
            "show", "--pretty=", "--name-only", local_head, cwd=clone
        ).stdout.splitlines()
        self.assertTrue(changed)
        for path in changed:
            self.assertTrue(path.startswith("backups/live-config/"), path)
        self.assertEqual(self.git("status", "--porcelain", cwd=clone).stdout, "")

    def test_publish_with_no_sources_reports_no_snapshot_changes(self) -> None:
        _remote, _seed, clone = self.make_remote_clone()
        empty = self.base / "empty-config"
        empty.mkdir()
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()

        result = self.run_backup("--publish", "--config-home", str(empty), repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("No snapshot changes to commit", result.stdout)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertEqual(self.git("status", "--porcelain", cwd=clone).stdout, "")

    def test_publish_dry_run_does_not_fetch_commit_or_push(self) -> None:
        remote, _seed, clone = self.make_remote_clone()
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        remote_before = self.git(
            "--git-dir", str(remote), "rev-parse", "refs/heads/main", cwd=self.base
        ).stdout.strip()

        result = self.run_backup("--publish", "--dry-run", repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Dry run: skipping fetch/pull, commit, and push", result.stdout)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertEqual(
            self.git("--git-dir", str(remote), "rev-parse", "refs/heads/main", cwd=self.base).stdout.strip(),
            remote_before,
        )
        self.assertFalse((clone / "backups").exists())

    def test_publish_stops_on_unrelated_dirty_or_staged_changes(self) -> None:
        _remote, _seed, clone = self.make_remote_clone()
        (clone / "README").write_text("local edit\n")
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        dirty = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(dirty.returncode, 0)
        self.assertIn("outside backups/live-config", dirty.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertFalse((clone / "backups").exists())

        (clone / "untracked.txt").write_text("untracked\n")
        untracked = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(untracked.returncode, 0)
        self.assertIn("untracked.txt", untracked.stderr)
        self.assertFalse((clone / "backups").exists())

        self.git("add", "README", cwd=clone)
        staged = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(staged.returncode, 0)
        self.assertIn("staged changes", staged.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertFalse((clone / "backups").exists())

    def test_publish_stops_on_divergence(self) -> None:
        _remote, seed, clone = self.make_remote_clone()
        (seed / "remote-only.txt").write_text("remote\n")
        self.git("add", "remote-only.txt", cwd=seed)
        self.git("commit", "-qm", "remote advance", cwd=seed)
        self.git("push", "-q", "origin", "main", cwd=seed)
        (clone / "local-only.txt").write_text("local\n")
        self.git("add", "local-only.txt", cwd=clone)
        self.git("commit", "-qm", "local advance", cwd=clone)
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()

        result = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("diverged", result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertFalse((clone / "backups").exists())

    def test_publish_stops_without_upstream_or_on_detached_head(self) -> None:
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")
        no_upstream = self.run_backup("--publish")
        self.assertNotEqual(no_upstream.returncode, 0)
        self.assertIn("no configured upstream", no_upstream.stderr)
        self.assertFalse((self.repo / "backups").exists())

        _remote, _seed, clone = self.make_remote_clone()
        self.git("checkout", "--detach", "-q", cwd=clone)
        detached = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(detached.returncode, 0)
        self.assertIn("checked-out branch", detached.stderr)
        self.assertFalse((clone / "backups").exists())

    def test_publish_preserves_local_commit_when_push_fails(self) -> None:
        _remote, _seed, clone = self.make_remote_clone()
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")
        self.git("remote", "set-url", "origin", str(self.base / "missing.git"), cwd=clone)

        result = self.run_backup("--publish", "--no-pull", repo=clone)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git push failed", result.stderr)
        head = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        self.assertTrue((clone / "backups/live-config/.config/fish/config.fish").is_file())
        changed = self.git("show", "--pretty=", "--name-only", head, cwd=clone).stdout.splitlines()
        self.assertEqual(changed, ["backups/live-config/.config/fish/config.fish"])
        self.assertEqual(self.git("status", "--porcelain", cwd=clone).stdout, "")

        self.git("remote", "set-url", "origin", str(_remote), cwd=clone)
        retry = self.run_backup("--publish", repo=clone)
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)
        self.assertEqual(
            self.git("--git-dir", str(_remote), "rev-parse", "refs/heads/main", cwd=self.base).stdout.strip(),
            head,
        )
        self.assertIn("Backup published successfully", retry.stdout)

    def test_publish_refuses_reverted_non_backup_commit_history(self) -> None:
        _remote, _seed, clone = self.make_remote_clone()
        (clone / "notes.txt").write_text("temporary local work\n")
        self.git("add", "notes.txt", cwd=clone)
        self.git("commit", "-qm", "local work", cwd=clone)
        self.git("rm", "-q", "notes.txt", cwd=clone)
        self.git("commit", "-qm", "revert local work", cwd=clone)
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")

        result = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-backup paths", result.stderr)
        self.assertFalse((clone / "backups/live-config/.config/fish/config.fish").exists())

    def test_publish_pushes_only_the_current_branch(self) -> None:
        remote, _seed, clone = self.make_remote_clone()
        self.git("checkout", "-qb", "other", cwd=clone)
        (clone / "other-only.txt").write_text("other\n")
        self.git("add", "other-only.txt", cwd=clone)
        self.git("commit", "-qm", "other branch work", cwd=clone)
        self.git("checkout", "-q", "main", cwd=clone)
        self.git("config", "push.default", "matching", cwd=clone)
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")

        result = self.run_backup("--publish", repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotEqual(
            self.git(
                "--git-dir", str(remote), "show-ref", "--verify", "--quiet",
                "refs/heads/other", cwd=self.base, check=False
            ).returncode,
            0,
        )
        self.assertTrue((clone / "backups/live-config/.config/fish/config.fish").is_file())

    def test_publish_fast_forwards_before_snapshot(self) -> None:
        _remote, seed, clone = self.make_remote_clone()
        (seed / "remote-only.txt").write_text("remote\n")
        self.git("add", "remote-only.txt", cwd=seed)
        self.git("commit", "-qm", "remote advance", cwd=seed)
        self.git("push", "-q", "origin", "main", cwd=seed)
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")

        result = self.run_backup("--publish", repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((clone / "remote-only.txt").is_file())
        self.assertTrue((clone / "backups/live-config/.config/fish/config.fish").is_file())
        self.assertEqual(self.git("status", "--porcelain", cwd=clone).stdout, "")

    def test_publish_refuses_unpushed_non_backup_commit(self) -> None:
        _remote, _seed, clone = self.make_remote_clone()
        (clone / "local-only.txt").write_text("local\n")
        self.git("add", "local-only.txt", cwd=clone)
        self.git("commit", "-qm", "local work", cwd=clone)
        self.write_config("fish/config.fish", "set -gx EDITOR nvim\n")
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()

        result = self.run_backup("--publish", repo=clone)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-backup paths", result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertFalse((clone / "backups").exists())

    def test_dry_run_writes_nothing(self) -> None:
        self.write_config("kitty/kitty.conf", "v1\n")
        dry = self.run_backup("--dry-run")
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertIn("Dry run", dry.stdout)
        self.assertFalse((self.repo / "backups").exists())

        real = self.run_backup()
        self.assertEqual(real.returncode, 0, real.stdout + real.stderr)
        self.assertEqual(self.snapshot("kitty/kitty.conf").read_text(), "v1\n")
        self.write_config("kitty/kitty.conf", "v2\n")
        dry_again = self.run_backup("--dry-run")
        self.assertEqual(dry_again.returncode, 0, dry_again.stdout + dry_again.stderr)
        self.assertEqual(self.snapshot("kitty/kitty.conf").read_text(), "v1\n")

    def test_dry_run_never_pulls(self) -> None:
        remote, seed, clone = self.make_remote_clone()
        (seed / "remote-only.txt").write_text("remote change\n")
        self.git("add", "remote-only.txt", cwd=seed)
        self.git("commit", "-qm", "remote change", cwd=seed)
        self.git("push", "-q", "origin", "main", cwd=seed)
        self.write_config("kitty/kitty.conf", "font_size 10\n")
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        remote_ref_before = self.git(
            "rev-parse", "refs/remotes/origin/main", cwd=clone
        ).stdout.strip()

        result = self.run_backup("--dry-run", repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Dry run: skipping git pull", result.stdout)
        self.assertFalse((clone / "remote-only.txt").exists())
        self.assertEqual(
            self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before
        )
        self.assertEqual(
            self.git("rev-parse", "refs/remotes/origin/main", cwd=clone).stdout.strip(),
            remote_ref_before,
        )
        self.assertFalse((clone / "backups").exists())

    def test_delete_excluded_removes_stale_file_only_in_app_snapshot(self) -> None:
        self.write_config("mango/config.conf", "mango\n")
        self.write_config("kitty/kitty.conf", "kitty\n")
        first = self.run_backup()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)

        # Simulate a snapshot created before *.log became an exclusion.
        stale = self.snapshot("mango/debug.log")
        stale.write_text("stale excluded file\n")
        sibling = self.repo / "backups/live-config/keep.txt"
        sibling.write_text("outside app snapshot\n")
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "keep.txt").write_text("outside repository\n")

        second = self.run_backup()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertFalse(stale.exists())
        self.assertIn("debug.log", second.stdout)
        self.assertEqual(self.snapshot("kitty/kitty.conf").read_text(), "kitty\n")
        self.assertTrue(sibling.is_file())
        self.assertEqual((outside / "keep.txt").read_text(), "outside repository\n")

    def test_symlinked_destination_ancestor_is_rejected(self) -> None:
        self.write_config("kitty/kitty.conf", "font_size 10\n")
        outside = self.base / "outside destination"
        outside.mkdir()
        backup_root = self.repo / "backups/live-config"
        backup_root.mkdir(parents=True)
        (backup_root / ".config").symlink_to(outside, target_is_directory=True)

        result = self.run_backup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr.lower())
        self.assertEqual(list(outside.iterdir()), [])

        shutil.rmtree(self.repo / "backups")
        outside_root = self.base / "outside backup root"
        outside_root.mkdir()
        (self.repo / "backups").symlink_to(outside_root, target_is_directory=True)
        second = self.run_backup()
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("outside the repository", second.stderr)
        self.assertEqual(list(outside_root.iterdir()), [])

    def test_dirty_repository_skips_pull(self) -> None:
        remote, seed, clone = self.make_remote_clone()
        (seed / "remote-only.txt").write_text("remote change\n")
        self.git("add", "remote-only.txt", cwd=seed)
        self.git("commit", "-qm", "remote change", cwd=seed)
        self.git("push", "-q", "origin", "main", cwd=seed)
        (clone / "README").write_text("dirty local change\n")
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        remote_before = self.git("ls-remote", str(remote), "refs/heads/main", cwd=self.base).stdout.strip()

        result = self.run_backup(repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("working tree is not clean", result.stderr)
        self.assertIn("skipping git pull", result.stderr)
        self.assertFalse((clone / "remote-only.txt").exists())
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertEqual(self.git("ls-remote", str(remote), "refs/heads/main", cwd=self.base).stdout.strip(), remote_before)

    def test_no_automatic_commit_or_push(self) -> None:
        remote, _seed, clone = self.make_remote_clone()
        self.write_config("kitty/kitty.conf", "font_size 10\n")
        head_before = self.git("rev-parse", "HEAD", cwd=clone).stdout.strip()
        remote_before = self.git("ls-remote", str(remote), "refs/heads/main", cwd=self.base).stdout.strip()

        result = self.run_backup(repo=clone)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone).stdout.strip(), head_before)
        self.assertEqual(self.git("ls-remote", str(remote), "refs/heads/main", cwd=self.base).stdout.strip(), remote_before)
        self.assertIn("?? backups/", self.git("status", "--short", cwd=clone).stdout)

    def test_mpd_transient_files_are_excluded(self) -> None:
        self.write_config("mpd/mpd.conf", "music_directory ~/Music\n")
        self.write_config("mpd/playlists/favourites.m3u", "song.flac\n")
        self.write_config("mpd/database", "binary\n")
        self.write_config("mpd/log", "log\n")
        self.write_config("mpd/pid", "123\n")
        self.write_config("mpd/state", "state\n")
        self.write_config("mpd/sticker.sql", "sqlite\n")
        self.write_config("mango/cache/junk", "junk\n")
        self.write_config("mango/debug.log", "log\n")

        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.snapshot("mpd/mpd.conf").is_file())
        self.assertTrue(self.snapshot("mpd/playlists/favourites.m3u").is_file())
        for relative in ("mpd/database", "mpd/log", "mpd/pid", "mpd/state", "mpd/sticker.sql", "mango/cache/junk", "mango/debug.log"):
            self.assertFalse((self.snapshot(relative)).exists(), relative)


if __name__ == "__main__":
    unittest.main()
