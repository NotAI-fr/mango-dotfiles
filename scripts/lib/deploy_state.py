"""Shared manifest, XDG URI, state-path, ownership-record and atomic-write helpers for deployers."""

from __future__ import annotations

import json
import os
import re
import stat
import uuid
from pathlib import Path, PurePosixPath

import yaml


REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "profiles" / "deployment-map.yaml"
URI_RE = re.compile(r"^(xdg_config|xdg_data|xdg_state|xdg_cache)://(.+)$")


class DeployError(RuntimeError):
    pass


def load_manifest(path: Path = MANIFEST) -> dict:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("entries"), list):
        raise DeployError("deployment manifest must contain an entries list")
    return value


def validate_uri(uri: str) -> tuple[str, PurePosixPath]:
    match = URI_RE.fullmatch(uri)
    if not match:
        raise DeployError(f"invalid XDG destination URI: {uri}")
    root_id, relative = match.groups()
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise DeployError(f"unsafe relative destination: {uri}")
    return root_id, path


def root_map(root: Path | None = None) -> dict[str, Path]:
    if root is not None:
        root = root.expanduser().resolve()
        return {
            "xdg_config": root / "config",
            "xdg_data": root / "data",
            "xdg_state": root / "state",
            "xdg_cache": root / "cache",
        }
    home = Path.home()
    return {
        "xdg_config": Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")).expanduser(),
        "xdg_data": Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")).expanduser(),
        "xdg_state": Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")).expanduser(),
        "xdg_cache": Path(os.environ.get("XDG_CACHE_HOME", home / ".cache")).expanduser(),
    }


def resolve_uri(uri: str, roots: dict[str, Path]) -> Path:
    root_id, relative = validate_uri(uri)
    return roots[root_id] / Path(*relative.parts)


def is_under(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def ownership_location(roots: dict[str, Path], manifest: dict | None = None) -> Path:
    manifest = manifest or load_manifest()
    return resolve_uri(manifest["schema"]["ownership_record"], roots)


def transactions_location(roots: dict[str, Path], manifest: dict | None = None) -> Path:
    manifest = manifest or load_manifest()
    return resolve_uri(manifest["schema"]["backup_root"], roots)


def checked_state_path(uri: str, roots: dict[str, Path]) -> Path:
    root_id, _ = validate_uri(uri)
    if root_id != "xdg_state":
        raise DeployError(f"expected an XDG state URI: {uri}")
    root = roots[root_id].resolve()
    path = resolve_uri(uri, roots)
    resolved = path.resolve(strict=False)
    if not is_under(resolved, root) or resolved == root:
        raise DeployError(f"state path escapes XDG state root: {uri}")
    cursor = path
    while cursor != roots[root_id] and cursor != cursor.parent:
        if cursor.is_symlink():
            raise DeployError(f"symlink state path is not managed: {cursor}")
        cursor = cursor.parent
    return path


def load_ownership(path: Path) -> tuple[dict, bytes | None, int | None]:
    if not path.exists():
        return {"version": 1, "files": {}}, None, None
    if path.is_symlink() or not path.is_file():
        raise DeployError(f"unsafe ownership index: {path}")
    raw = path.read_bytes()
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DeployError(f"invalid ownership index: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("files"), dict):
        raise DeployError("ownership index has invalid structure")
    return value, raw, stat.S_IMODE(path.stat().st_mode)


def atomic_write(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temp.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()
