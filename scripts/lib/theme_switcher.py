"""User-facing theme selection, Rofi picking, and application refresh."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import theme
from . import wallpaper as wallpaper_state
from .config import xdg_roots


THEME_ORDER = ("monochrome", "catppuccin", "gruvbox", "material_you")
REFRESH_TIMEOUT = 2.0


@dataclass(frozen=True)
class AppliedTheme:
    theme: str
    label: str
    profile: str
    files: tuple[Path, ...]
    selection: Path


def theme_names() -> tuple[str, ...]:
    """Return display names in the documented menu order."""
    return tuple(theme.THEMES[slug] for slug in THEME_ORDER)


def normalize_theme(value: str) -> str:
    """Accept display names, slugs, and hyphen/underscore variants."""
    if not isinstance(value, str) or not value.strip():
        raise theme.ThemeError("theme name must not be empty")
    wanted = " ".join(value.strip().lower().replace("_", " ").replace("-", " ").split())
    for slug in THEME_ORDER:
        label = theme.THEMES[slug]
        if wanted == " ".join(label.lower().replace("-", " ").split()):
            return slug
    choices = ", ".join(theme_names())
    raise theme.ThemeError(f"unsupported theme {value!r}; choose one of: {choices}")


def _profile(selection: dict) -> str:
    profile = selection.get("profile")
    if profile not in ("coexist", "standalone"):
        raise theme.ThemeError(
            "theme profile is not set; run the installer for coexist or standalone"
        )
    return profile


def _which(command: str, env: dict[str, str] | None) -> str | None:
    search_path = env.get("PATH", "") if env is not None else None
    return shutil.which(command, path=search_path)


def _run(
    argv: list[str],
    *,
    env: dict[str, str] | None,
    input_text: str | None = None,
    timeout: float | None = REFRESH_TIMEOUT,
) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(
            argv,
            env=env,
            input=input_text,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def refresh_applications(profile: str, *, env: dict[str, str] | None = None) -> None:
    """Best-effort reloads for apps whose generated colors are already loaded."""
    if _which("mmsg", env):
        _run(["mmsg", "dispatch", "reload_config"], env=env)
    if _which("pkill", env):
        if profile == "coexist":
            # Only the Mango-named Waybar instance, never the ordinary user bar.
            _run(
                ["pkill", "-SIGUSR2", "-f", "waybar.*mango/config.jsonc"],
                env=env,
            )
        else:
            _run(["pkill", "-SIGUSR2", "-x", "waybar"], env=env)
    if profile == "standalone" and _which("swaync-client", env) and _which("pgrep", env):
        running = _run(["pgrep", "-x", "swaync"], env=env)
        if running is not None and running.returncode == 0:
            _run(["swaync-client", "--reload-css"], env=env)


def select_theme(
    name: str,
    *,
    env: dict[str, str] | None = None,
    refresh: bool = True,
) -> AppliedTheme:
    """Apply one theme using the existing backend and current selection."""
    slug = normalize_theme(name)
    selection = theme.load_selection(env)
    profile = _profile(selection)
    wallpaper = None
    if slug == "material_you":
        wallpaper_value = selection.get("wallpaper")
        if not wallpaper_value:
            # A static theme records no wallpaper in theme.toml; fall back to the
            # wallpaper manager's current selection rather than a second input.
            try:
                stored = wallpaper_state.current_wallpaper(env)
            except wallpaper_state.WallpaperError as exc:
                raise theme.ThemeError(f"cannot read wallpaper state: {exc}") from exc
            wallpaper_value = str(stored) if stored is not None else None
        if not wallpaper_value:
            raise theme.ThemeError(
                "Material You requires a selected wallpaper; none is recorded in theme.toml or wallpaper.toml"
            )
        wallpaper = Path(wallpaper_value)
    paths, selected_file = theme.apply_theme(slug, profile, wallpaper, env=env)
    if refresh:
        refresh_applications(profile, env=env)
    return AppliedTheme(slug, theme.THEMES[slug], profile, tuple(paths), selected_file)


def rofi_config_path(profile: str, *, env: dict[str, str] | None = None) -> Path:
    if profile not in ("coexist", "standalone"):
        raise theme.ThemeError("profile must be coexist or standalone")
    relative = (
        Path("rofi/mango.rasi") if profile == "coexist" else Path("rofi/config.rasi")
    )
    return xdg_roots(env)["xdg_config"] / relative


def pick_theme(
    *,
    env: dict[str, str] | None = None,
    refresh: bool = True,
) -> AppliedTheme | None:
    """Pick a theme with the installed Mango Rofi configuration for this profile."""
    selection = theme.load_selection(env)
    profile = _profile(selection)
    config = rofi_config_path(profile, env=env)
    if not config.is_file():
        raise theme.ThemeError(f"Rofi theme config is missing: {config}; run the installer")
    rofi = _which("rofi", env)
    if rofi is None:
        raise theme.ThemeError("Rofi is not installed")
    labels = theme_names()
    selected = selection.get("theme")
    selected_row = THEME_ORDER.index(selected) if selected in THEME_ORDER else 0
    result = _run(
        [
            rofi,
            "-config", str(config),
            "-dmenu",
            "-i",
            "-no-custom",
            "-p", "Theme",
            "-selected-row", str(selected_row),
        ],
        env=env,
        input_text="\n".join(labels) + "\n",
        timeout=None,
    )
    if result is None:
        raise theme.ThemeError("could not run Rofi")
    if result.returncode == 1:
        return None
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise theme.ThemeError(
            f"Rofi failed (exit {result.returncode}): {detail or 'no error details'}"
        )
    choice = result.stdout.strip()
    if not choice:
        return None
    return select_theme(choice, env=env, refresh=refresh)
