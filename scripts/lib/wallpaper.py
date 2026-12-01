"""Wallpaper library discovery, persistent state, thumbnail cache, and swaybg control."""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import signal
import subprocess
import time
import tomllib
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import theme
from .config import (
    ConfigError,
    atomic_write,
    checked_destination,
    is_under,
    load_manifest,
    xdg_roots,
)

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".bmp"})
WALLPAPER_STATE_URI = "xdg_config://mango/wallpaper.toml"
THUMB_WIDTH = 320
THUMB_HEIGHT = 180
THUMB_MAX_AGE_SECONDS = 30 * 24 * 60 * 60
LOCK_STALE_SECONDS = 300
SWAYBG_MODE = "fill"
SWAYBG_START_GRACE = 0.3
SWAYBG_STOP_TIMEOUT = 3.0
STATE_KEYS = frozenset({"schema_version", "current", "previous", "favorites", "last_selection"})

_RUNNING: list[subprocess.Popen] = []


class WallpaperError(ConfigError):
    pass


@dataclass
class WallpaperState:
    current: Path | None = None
    previous: Path | None = None
    favorites: list[Path] = field(default_factory=list)
    last_selection: dict[str, Path] = field(default_factory=dict)


def _home(env: dict[str, str] | None = None) -> Path:
    source = os.environ if env is None else env
    return Path(source.get("HOME", str(Path.home()))).expanduser()


def _search_path(env: dict[str, str] | None) -> str | None:
    return None if env is None else env.get("PATH", "")


def library_root(env: dict[str, str] | None = None) -> Path:
    """The wallpaper library is always the exact lowercase Pictures/wallpapers."""
    return _home(env) / "Pictures" / "wallpapers"


def require_library(env: dict[str, str] | None = None) -> Path:
    root = library_root(env)
    if not root.is_dir():
        raise WallpaperError(
            f"wallpaper library is missing: {root}; create it and add images"
        )
    return root.resolve()


def _sorted(paths: list[Path]) -> list[Path]:
    return sorted(paths, key=lambda item: str(item))


def discover_images(root: Path, env: dict[str, str] | None = None) -> list[Path]:
    """Return supported image files below root, recursively and deterministically."""
    if not root.is_dir():
        return []
    found: list[Path] = []
    for current, directories, files in os.walk(root, followlinks=False):
        directories[:] = _sorted([name for name in directories if not name.startswith(".")])
        for name in files:
            if name.startswith("."):
                continue
            path = Path(current) / name
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            try:
                if path.is_file():
                    found.append(path)
            except OSError:
                continue
    return _sorted(found)


def direct_images(directory: Path) -> list[Path]:
    """Images directly inside one directory, without descending into children."""
    try:
        entries = list(Path(directory).iterdir())
    except OSError:
        return []
    found = []
    for entry in entries:
        if entry.name.startswith(".") or entry.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        try:
            if entry.is_file():
                found.append(entry)
        except OSError:
            continue
    return _sorted(found)


def subdirectories(directory: Path, env: dict[str, str] | None = None) -> list[Path]:
    root = library_root(env).resolve()
    try:
        entries = list(Path(directory).iterdir())
    except OSError:
        return []
    found = []
    for entry in entries:
        if entry.name.startswith("."):
            continue
        try:
            if not entry.is_dir():
                continue
            resolved = entry.resolve(strict=True)
        except OSError:
            continue
        if resolved != root and is_under(resolved, root):
            found.append(entry)
    return _sorted(found)


def pretty_name(value: str) -> str:
    words = value.replace("_", " ").replace("-", " ").split()
    return " ".join(word[:1].upper() + word[1:] for word in words)


def category_label(relative: str) -> str:
    if not relative:
        return "Base"
    return " / ".join(pretty_name(part) for part in relative.split("/"))


def relative_directory(directory: Path, env: dict[str, str] | None = None) -> str:
    root = library_root(env).resolve()
    try:
        relative = Path(directory).resolve().relative_to(root)
    except (OSError, ValueError):
        return ""
    value = relative.as_posix()
    return "" if value == "." else value


def relative_category(image: Path, env: dict[str, str] | None = None) -> str:
    return relative_directory(Path(image).parent, env)


def library_image(value, env: dict[str, str] | None = None) -> Path:
    """Resolve a user-supplied path inside the library, rejecting escapes."""
    root = require_library(env)
    text = str(value).strip()
    if not text:
        raise WallpaperError("wallpaper path must not be empty")
    raw = Path(text).expanduser()
    candidate = raw if raw.is_absolute() else root / raw
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise WallpaperError(f"wallpaper is missing: {candidate}") from exc
    if not is_under(resolved, root):
        raise WallpaperError(f"wallpaper is outside the library: {resolved}")
    if not resolved.is_file():
        raise WallpaperError(f"wallpaper is not a regular file: {resolved}")
    if resolved.suffix.lower() not in IMAGE_SUFFIXES:
        raise WallpaperError(f"unsupported wallpaper format: {resolved.suffix or resolved.name}")
    if not decodable_image(resolved, env):
        raise WallpaperError(f"wallpaper cannot be decoded as an image: {resolved}")
    return resolved


def library_directory(value, env: dict[str, str] | None = None) -> Path:
    root = require_library(env)
    text = str(value).strip()
    if not text:
        raise WallpaperError("wallpaper category must not be empty")
    raw = Path(text).expanduser()
    candidate = raw if raw.is_absolute() else root / raw
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise WallpaperError(f"wallpaper category is missing: {candidate}") from exc
    if not is_under(resolved, root):
        raise WallpaperError(f"wallpaper category is outside the library: {resolved}")
    if not resolved.is_dir():
        raise WallpaperError(f"wallpaper category is not a directory: {resolved}")
    return resolved


def imagemagick(env: dict[str, str] | None = None) -> list[str]:
    """ImageMagick 7 ships magick; keep the legacy 6 convert binary as fallback."""
    for name in ("magick", "convert"):
        found = shutil.which(name, path=_search_path(env))
        if found:
            return [found]
    raise WallpaperError(
        "ImageMagick is required for wallpaper thumbnails; install the official Arch package"
    )


def _identify(env: dict[str, str] | None = None) -> list[str]:
    magick = shutil.which("magick", path=_search_path(env))
    if magick:
        return [magick, "identify"]
    identify = shutil.which("identify", path=_search_path(env))
    if identify:
        return [identify]
    raise WallpaperError(
        "ImageMagick is required to validate wallpapers; install the official Arch package"
    )


def decodable_image(path: Path, env: dict[str, str] | None = None) -> bool:
    path = Path(path)
    try:
        if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
            return False
    except OSError:
        return False
    command = [*_identify(env), "-format", "%w %h", str(path)]
    try:
        result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def cache_root(env: dict[str, str] | None = None) -> Path:
    return xdg_roots(env)["xdg_cache"] / "mango" / "wallpapers"


def thumbnails_dir(env: dict[str, str] | None = None) -> Path:
    return cache_root(env) / "thumbnails"


def thumbnail_key(source: Path) -> str:
    stat = Path(source).stat()
    identity = f"{Path(source).resolve()}\x00{stat.st_mtime_ns}\x00{stat.st_size}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def thumbnail_path(source: Path, env: dict[str, str] | None = None) -> Path:
    return thumbnails_dir(env) / (thumbnail_key(source) + ".png")


def _acquire_lock(path: Path) -> bool:
    try:
        descriptor = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        try:
            if time.time() - path.stat().st_mtime > LOCK_STALE_SECONDS:
                path.unlink()
                return _acquire_lock(path)
        except OSError:
            pass
        return False
    except OSError:
        return False
    os.close(descriptor)
    return True


def create_thumbnail(source: Path, target: Path, env: dict[str, str] | None = None) -> Path | None:
    """Generate one thumbnail atomically; return None when the image is unusable."""
    if target.is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.with_name(target.name + ".lock")
    if not _acquire_lock(lock):
        for _ in range(20):
            if target.is_file():
                return target
            time.sleep(0.1)
        return None
    temporary = target.with_name(f".{target.stem}.{os.getpid()}.{uuid.uuid4().hex}.tmp.png")
    try:
        command = [
            *imagemagick(env),
            f"{Path(source)}[0]",
            "-auto-orient",
            "-thumbnail", f"{THUMB_WIDTH}x{THUMB_HEIGHT}^",
            "-gravity", "center",
            "-extent", f"{THUMB_WIDTH}x{THUMB_HEIGHT}",
            "-strip",
            f"png:{temporary}",
        ]
        try:
            result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode != 0 or not temporary.is_file() or temporary.stat().st_size == 0:
            return None
        os.chmod(temporary, 0o644)
        os.replace(temporary, target)
        return target
    finally:
        try:
            temporary.unlink()
        except OSError:
            pass
        try:
            lock.unlink()
        except OSError:
            pass


def ensure_thumbnails(sources, env: dict[str, str] | None = None, workers: int = 4) -> dict[Path, Path]:
    """Generate every missing or stale thumbnail before the grid is shown."""
    ordered = [Path(item) for item in sources]
    if not ordered:
        return {}

    def work(source: Path) -> tuple[Path, Path | None]:
        return source, create_thumbnail(source, thumbnail_path(source, env), env)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = dict(pool.map(work, ordered))
    return {source: thumb for source, thumb in results.items() if thumb is not None}


def prune_thumbnails(env: dict[str, str] | None = None, now: float | None = None) -> None:
    directory = thumbnails_dir(env)
    if not directory.is_dir():
        return
    moment = time.time() if now is None else now
    for entry in list(directory.iterdir()):
        try:
            age = moment - entry.stat().st_mtime
        except OSError:
            continue
        stale = False
        if entry.name.endswith(".lock"):
            stale = age > LOCK_STALE_SECONDS
        elif entry.name.startswith(".") and entry.name.endswith(".tmp.png"):
            stale = age > 3600
        elif entry.suffix == ".png":
            stale = age > THUMB_MAX_AGE_SECONDS
        if not stale:
            continue
        try:
            entry.unlink()
        except OSError:
            pass


def state_uri(manifest: dict | None = None) -> str:
    manifest = load_manifest() if manifest is None else manifest
    uri = manifest.get("wallpaper_state", WALLPAPER_STATE_URI)
    if not isinstance(uri, str) or not uri:
        raise WallpaperError("wallpaper state must be an application config file")
    return uri


def state_path(env: dict[str, str] | None = None, manifest: dict | None = None) -> Path:
    try:
        return checked_destination(state_uri(manifest), xdg_roots(env))
    except ConfigError as exc:
        raise WallpaperError(str(exc)) from exc


def _state_value(raw: dict, key: str) -> Path | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise WallpaperError(f"wallpaper state {key} must be a non-empty absolute path")
    path = Path(value)
    if not path.is_absolute():
        raise WallpaperError(f"wallpaper state {key} must be an absolute path")
    return path


def load_state(env: dict[str, str] | None = None, manifest: dict | None = None) -> WallpaperState:
    path = state_path(env, manifest)
    if not path.exists():
        return WallpaperState()
    if path.is_symlink() or not path.is_file():
        raise WallpaperError(f"wallpaper state is not a regular file: {path}")
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise WallpaperError(f"cannot read wallpaper state {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise WallpaperError("wallpaper state must be a TOML table")
    unknown = set(raw) - STATE_KEYS
    if unknown:
        raise WallpaperError(f"wallpaper state has unknown keys: {sorted(unknown)}")
    if raw.get("schema_version", 1) != 1:
        raise WallpaperError("unsupported wallpaper state schema version")
    favorites_value = raw.get("favorites", [])
    if not isinstance(favorites_value, list):
        raise WallpaperError("wallpaper state favorites must be a list")
    favorites: list[Path] = []
    for item in favorites_value:
        if not isinstance(item, str) or not item.strip():
            raise WallpaperError("wallpaper favorites must be non-empty absolute paths")
        favorite = Path(item)
        if not favorite.is_absolute():
            raise WallpaperError("wallpaper favorites must be absolute paths")
        if favorite not in favorites:
            favorites.append(favorite)
    last_value = raw.get("last_selection", {})
    if not isinstance(last_value, dict):
        raise WallpaperError("wallpaper state last_selection must be a table")
    last: dict[str, Path] = {}
    for key, item in last_value.items():
        if not isinstance(item, str) or not item.strip():
            raise WallpaperError("wallpaper last_selection values must be absolute paths")
        selected = Path(item)
        if not selected.is_absolute():
            raise WallpaperError("wallpaper last_selection values must be absolute paths")
        last[key] = selected
    return WallpaperState(
        current=_state_value(raw, "current"),
        previous=_state_value(raw, "previous"),
        favorites=favorites,
        last_selection=last,
    )


def serialize_state(state: WallpaperState) -> str:
    lines = ["schema_version = 1"]
    if state.current is not None:
        lines.append(f"current = {json.dumps(str(state.current))}")
    if state.previous is not None:
        lines.append(f"previous = {json.dumps(str(state.previous))}")
    lines.append("")
    lines.append("favorites = [")
    for favorite in sorted(state.favorites, key=str):
        lines.append(f"  {json.dumps(str(favorite))},")
    lines.append("]")
    lines.append("")
    lines.append("[last_selection]")
    for key in sorted(state.last_selection):
        lines.append(f"{json.dumps(key)} = {json.dumps(str(state.last_selection[key]))}")
    return "\n".join(lines) + "\n"


def save_state(state: WallpaperState, env: dict[str, str] | None = None, manifest: dict | None = None) -> Path:
    path = state_path(env, manifest)
    try:
        atomic_write(path, serialize_state(state).encode("utf-8"), 0o644)
    except OSError as exc:
        raise WallpaperError(f"cannot write wallpaper state {path}: {exc}") from exc
    return path


def is_favorite(state: WallpaperState, image: Path) -> bool:
    return Path(image) in state.favorites


def toggle_favorite(state: WallpaperState, image: Path) -> bool:
    """Toggle one favorite in memory; return True when it was added."""
    image = Path(image)
    if image in state.favorites:
        state.favorites.remove(image)
        return False
    state.favorites.append(image)
    state.favorites.sort(key=str)
    return True


def record_application(state: WallpaperState, image: Path, category: str) -> None:
    image = Path(image)
    if state.current != image:
        state.previous = state.current
        state.current = image
    state.last_selection[category] = image


def current_wallpaper(env: dict[str, str] | None = None) -> Path | None:
    state = load_state(env)
    if state.current is not None and state.current.is_file():
        return state.current
    return None


def _process_alive(pid: int) -> bool:
    if Path("/proc").is_dir():
        try:
            text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
            state = text.rsplit(")", 1)[1].split()[0]
        except (OSError, IndexError):
            return False
        return state != "Z"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _start_time(pid: int) -> str | None:
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    try:
        fields = text.rsplit(")", 1)[1].split()
    except IndexError:
        return None
    return fields[19] if len(fields) > 19 else None


def _cmdline(pid: int) -> list[str]:
    try:
        data = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return []
    return [part for part in data.decode("utf-8", "replace").split(chr(0)) if part]


def pid_file(env: dict[str, str] | None = None) -> Path:
    return cache_root(env) / "swaybg.pid"


def _recorded_pid(env: dict[str, str] | None) -> int | None:
    try:
        parts = pid_file(env).read_text(encoding="utf-8").split()
    except OSError:
        return None
    if len(parts) != 2 or not parts[0].isdigit():
        return None
    pid = int(parts[0])
    if not _process_alive(pid):
        return None
    recorded_start = parts[1]
    if recorded_start != "0" and _start_time(pid) != recorded_start:
        return None
    return pid


def _candidate_pids(env: dict[str, str] | None) -> list[int]:
    candidates: set[int] = set()
    recorded = _recorded_pid(env)
    if recorded is not None:
        candidates.add(recorded)
    proc = Path("/proc")
    if proc.is_dir():
        for entry in proc.iterdir():
            if not entry.name.isdigit():
                continue
            command = _cmdline(int(entry.name))
            if command and Path(command[0]).name == "swaybg":
                candidates.add(int(entry.name))
    return sorted(candidates)


def _signal(pid: int, number: int) -> None:
    try:
        os.kill(pid, number)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def _reap_children(pids: list[int]) -> None:
    remaining = []
    for process in _RUNNING:
        if process.pid in pids or process.poll() is not None:
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                remaining.append(process)
        else:
            remaining.append(process)
    _RUNNING[:] = remaining


def stop_swaybg(env: dict[str, str] | None = None) -> None:
    """Stop the recorded swaybg instance and any stray swaybg process."""
    pids = _candidate_pids(env)
    for pid in pids:
        _signal(pid, signal.SIGTERM)
    deadline = time.monotonic() + SWAYBG_STOP_TIMEOUT
    while time.monotonic() < deadline and any(_process_alive(pid) for pid in pids):
        time.sleep(0.05)
    for pid in pids:
        if _process_alive(pid):
            _signal(pid, signal.SIGKILL)
    _reap_children(pids)
    try:
        pid_file(env).unlink()
    except OSError:
        pass


def swaybg_binary(env: dict[str, str] | None = None) -> str:
    found = shutil.which("swaybg", path=_search_path(env))
    if found is None:
        raise WallpaperError(
            "swaybg is not installed; install the official Arch package to apply wallpapers"
        )
    return found


def _log_tail(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return text.strip()[-400:]


def start_swaybg(image: Path, env: dict[str, str] | None = None) -> int:
    """Replace the running swaybg instance and leave the new one applying image."""
    image = Path(image)
    binary = swaybg_binary(env)
    stop_swaybg(env)
    log_path = cache_root(env) / "swaybg.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log = log_path.open("ab")
    except OSError as exc:
        raise WallpaperError(f"cannot write the swaybg log {log_path}: {exc}") from exc
    try:
        process = subprocess.Popen(
            [binary, "-i", str(image), "-m", SWAYBG_MODE],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=log,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as exc:
        raise WallpaperError(f"cannot run swaybg: {exc}") from exc
    finally:
        log.close()
    time.sleep(SWAYBG_START_GRACE)
    if process.poll() is not None:
        detail = _log_tail(log_path)
        suffix = f": {detail}" if detail else ""
        raise WallpaperError(
            f"swaybg could not apply {image.name} (exit {process.returncode}){suffix}"
        )
    _RUNNING.append(process)
    pid = process.pid
    start = _start_time(pid) or "0"
    try:
        atomic_write(pid_file(env), f"{pid} {start}\n".encode("utf-8"), 0o644)
    except OSError:
        pass
    return pid


def apply_image(image: Path, *, env: dict[str, str] | None = None, refresh: bool = True) -> Path:
    """Apply one wallpaper, keeping Material You and the static themes consistent."""
    image = Path(image).expanduser().resolve()
    root = library_root(env).resolve()
    if not is_under(image, root):
        raise WallpaperError(f"wallpaper is outside the library: {image}")
    if not image.is_file():
        raise WallpaperError(f"wallpaper is missing: {image}")
    state = load_state(env)
    try:
        selection = theme.load_selection(env)
    except theme.ThemeError as exc:
        raise WallpaperError(str(exc)) from exc
    theme_name = selection.get("theme") or "monochrome"
    profile = selection.get("profile")
    plan = None
    if theme_name == "material_you":
        if profile not in ("coexist", "standalone"):
            raise WallpaperError(
                "theme profile is not set; run the installer for coexist or standalone"
            )
        # Matugen and every rendered output are prepared before any state write.
        try:
            plan = theme.plan_theme("material_you", profile, image, env=env)
        except theme.ThemeError as exc:
            raise WallpaperError(f"cannot apply the Material You theme: {exc}") from exc
    start_swaybg(image, env)
    if plan is not None:
        try:
            theme.commit_plan(plan, env=env)
        except theme.ThemeError as exc:
            previous = state.previous
            if previous is not None and previous.is_file():
                try:
                    start_swaybg(previous, env)
                except WallpaperError:
                    pass
            raise WallpaperError(f"cannot apply the Material You theme: {exc}") from exc
        if refresh:
            from . import theme_switcher

            theme_switcher.refresh_applications(profile, env=env)
    record_application(state, image, relative_category(image, env))
    save_state(state, env)
    return image


def choose_random(candidates, env: dict[str, str] | None = None) -> Path:
    images: list[Path] = []
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file() and path not in images:
            images.append(path)
    if not images:
        raise WallpaperError("there are no wallpapers to choose from")
    state = load_state(env)
    current = state.current
    pool = [path for path in images if path != current] or images
    random.shuffle(pool)
    for path in pool:
        if decodable_image(path, env):
            return path
    raise WallpaperError("no decodable wallpaper was found in that selection")


def set_wallpaper(value, env: dict[str, str] | None = None, refresh: bool = True) -> Path:
    return apply_image(library_image(value, env), env=env, refresh=refresh)


def set_random(category=None, env: dict[str, str] | None = None, refresh: bool = True) -> Path:
    directory = library_directory(category, env) if category else require_library(env)
    return apply_image(choose_random(discover_images(directory), env), env=env, refresh=refresh)


def restore_previous(env: dict[str, str] | None = None, refresh: bool = True) -> Path:
    state = load_state(env)
    if state.current is None:
        raise WallpaperError("no wallpaper has been recorded yet")
    previous = state.previous
    if previous is None:
        raise WallpaperError("no previous wallpaper is available to restore")
    if not previous.is_file():
        raise WallpaperError(f"the previous wallpaper is missing: {previous}")
    if not decodable_image(previous, env):
        raise WallpaperError(f"the previous wallpaper cannot be decoded: {previous}")
    return apply_image(previous, env=env, refresh=refresh)


def list_images(env: dict[str, str] | None = None) -> list[Path]:
    root = require_library(env)
    return _sorted([path.resolve() for path in discover_images(root)])
