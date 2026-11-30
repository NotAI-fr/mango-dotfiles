"""Minimal manifest, XDG path, and atomic-write helpers for the installer and CLI."""
from __future__ import annotations

import os
import re
import uuid
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

import yaml


def _installation_root() -> Path:
    """Find the source root in Git or the installed ~/.config/mango/cli tree."""
    module = Path(__file__).resolve()
    for candidate in (module.parents[1], module.parents[2]):
        if (candidate / "profiles" / "deployment-map.yaml").is_file():
            return candidate
    return module.parents[2]


REPO = _installation_root()
MANIFEST = REPO / "profiles" / "deployment-map.yaml"
URI_RE = re.compile(r"^(xdg_config|xdg_data|xdg_state|xdg_cache)://(.+)$")


class ConfigError(ValueError):
    pass


def load_manifest(path: Path = MANIFEST) -> dict:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read deployment manifest: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("entries"), list):
        raise ConfigError("deployment manifest must contain an entries list")
    return value


def validate_uri(uri: str) -> tuple[str, PurePosixPath]:
    if not isinstance(uri, str):
        raise ConfigError(f"invalid XDG destination URI: {uri!r}")
    match = URI_RE.fullmatch(uri)
    if not match:
        raise ConfigError(f"invalid XDG destination URI: {uri}")
    root_id, relative = match.groups()
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ConfigError(f"unsafe relative destination: {uri}")
    return root_id, path


def xdg_roots(env: dict[str, str] | None = None) -> dict[str, Path]:
    env = os.environ if env is None else env
    home = Path(env.get("HOME", str(Path.home()))).expanduser().resolve()
    return {
        "xdg_config": Path(env.get("XDG_CONFIG_HOME", home / ".config")).expanduser(),
        "xdg_data": Path(env.get("XDG_DATA_HOME", home / ".local/share")).expanduser(),
        "xdg_state": Path(env.get("XDG_STATE_HOME", home / ".local/state")).expanduser(),
        "xdg_cache": Path(env.get("XDG_CACHE_HOME", home / ".cache")).expanduser(),
    }


def root_map(root: Path) -> dict[str, Path]:
    root = Path(root).expanduser().resolve()
    return {
        "xdg_config": root / "config",
        "xdg_data": root / "data",
        "xdg_state": root / "state",
        "xdg_cache": root / "cache",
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


def checked_destination(
    uri: str,
    roots: dict[str, Path],
    *,
    protected: Iterable[PurePosixPath] = (),
    allow_final_symlink: bool = False,
) -> Path:
    """Resolve one ordinary app config file and reject unsafe destinations."""
    root_id, relative = validate_uri(uri)
    if root_id != "xdg_config":
        raise ConfigError(f"installer and theme outputs must be application config files: {uri}")
    for namespace in protected:
        if relative == namespace or namespace in relative.parents:
            raise ConfigError(f"protected configuration namespace: {uri}")

    root = roots[root_id].expanduser().resolve()
    path = root / Path(*relative.parts)
    if path.is_symlink() and not allow_final_symlink:
        raise ConfigError(f"refusing symlink destination: {path}")
    cursor = path.parent
    while cursor != root and cursor != cursor.parent:
        if cursor.is_symlink():
            raise ConfigError(f"symlink destination path is not managed: {cursor}")
        if cursor.exists() and not cursor.is_dir():
            raise ConfigError(f"destination parent is not a directory: {cursor}")
        cursor = cursor.parent
    parent = path.parent.resolve(strict=False)
    if not is_under(parent, root):
        raise ConfigError(f"destination parent escapes its XDG root: {uri}")
    if path.exists() and not path.is_file():
        raise ConfigError(f"destination is not a regular file: {path}")
    return path


def atomic_write(path: Path, data: bytes, mode: int) -> None:
    """Write one file through an adjacent temporary file and atomic replacement."""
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
