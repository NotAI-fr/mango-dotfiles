"""Rofi wallpaper picker: category menu and three-column thumbnail grid."""
from __future__ import annotations

import html
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import theme, wallpaper
from .config import xdg_roots

BACK_GLYPH = "\U000f006d"
PARENT_GLYPH = "\U000f0055"
FOLDER_GLYPH = "\U000f024b"
HEART_GLYPH = "\U000f02ea"
ACTIVE_GLYPH = "\U000f012c"
HOME_GLYPH = "\U000f02dc"
ALL_GLYPH = "\U000f0e09"
LEGEND = "Enter apply   Alt+f favourite   Alt+r random   Alt+o folder"
CATEGORY_THEME_STR = (
    "listview { columns: 1; lines: 10; spacing: 2px; margin: 10px; } "
    "element { orientation: horizontal; spacing: 10px; padding: 8px 12px; } "
    "element-icon { size: 24px; } "
    "element-text { horizontal-align: 0; }"
)


@dataclass(frozen=True)
class Category:
    kind: str
    path: Path


@dataclass(frozen=True)
class Entry:
    kind: str
    path: Path | None
    label: str
    icon: Path | None


def _quote() -> str:
    return chr(39)


def _markup(color: str, glyph: str, label: str) -> str:
    quote = _quote()
    return f"<span foreground={quote}{color}{quote}>{glyph}</span>  {html.escape(label, quote=False)}"


def _run(arguments: list[str], input_text: str, env: dict[str, str] | None):
    binary = shutil.which("rofi", path=None if env is None else env.get("PATH", ""))
    if binary is None:
        raise wallpaper.WallpaperError("Rofi is not installed; install the official Arch package")
    try:
        return subprocess.run(
            [binary, *arguments],
            env=env,
            input=input_text,
            text=True,
            capture_output=True,
        )
    except OSError as exc:
        raise wallpaper.WallpaperError(f"cannot run rofi: {exc}") from exc


def config_path(env: dict[str, str] | None = None) -> Path:
    try:
        selection = theme.load_selection(env)
    except theme.ThemeError as exc:
        raise wallpaper.WallpaperError(str(exc)) from exc
    profile = selection.get("profile")
    if profile not in ("coexist", "standalone"):
        raise wallpaper.WallpaperError(
            "theme profile is not set; run the installer for coexist or standalone"
        )
    path = xdg_roots(env)["xdg_config"] / "rofi" / "mango-wallpaper.rasi"
    if not path.is_file():
        raise wallpaper.WallpaperError(
            f"wallpaper picker theme is missing: {path}; run the installer"
        )
    return path


def accent_colors(env: dict[str, str] | None = None) -> dict[str, str]:
    fallback = {"accent": "#FFFFFF", "secondary": "#FFFFFF", "muted": "#AAAAAA"}
    try:
        selection = theme.load_selection(env)
    except theme.ThemeError:
        return fallback
    slug = selection.get("theme")
    if slug in ("monochrome", "catppuccin", "gruvbox"):
        try:
            palette = theme.load_palette(theme.ROOT / "themes" / "palettes" / f"{slug}.toml")
        except theme.ThemeError:
            return fallback
        colors = palette["colors"]
        return {
            "accent": colors["primary"],
            "secondary": colors["tertiary"],
            "muted": colors["on_surface_variant"],
        }
    profile = selection.get("profile")
    relative = (
        Path("rofi/mango-generated/colors.rasi")
        if profile == "coexist"
        else Path("rofi/generated/colors.rasi")
    )
    try:
        text = (xdg_roots(env)["xdg_config"] / relative).read_text(encoding="utf-8")
    except OSError:
        return fallback
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if ":" not in stripped or ";" not in stripped:
            continue
        name, rest = stripped.split(":", 1)
        value = rest.split(";", 1)[0].strip()
        if value.startswith("#") and len(value) in (7, 9):
            values[name.strip()] = value[:7]
    accent = values.get("accent") or values.get("foreground") or fallback["accent"]
    secondary = values.get("active") or accent
    muted = values.get("border-color") or accent
    return {"accent": accent, "secondary": secondary, "muted": muted}


def choose_category(env: dict[str, str] | None = None) -> Category | None:
    root = wallpaper.require_library(env)
    accents = accent_colors(env)
    rows: list[tuple[Category, str]] = [
        (Category("base", root), _markup(accents["accent"], HOME_GLYPH, "Base Folder")),
        (Category("favorites", root), _markup(accents["secondary"], HEART_GLYPH, "Favorites")),
        (Category("all", root), _markup(accents["accent"], ALL_GLYPH, "All Images")),
    ]
    for directory in wallpaper.subdirectories(root, env):
        rows.append(
            (
                Category("directory", directory),
                _markup(accents["muted"], FOLDER_GLYPH, wallpaper.pretty_name(directory.name)),
            )
        )
    arguments = [
        "-config", str(config_path(env)),
        "-dmenu", "-i", "-markup-rows", "-format", "i",
        "-p", "Wallpaper",
        "-theme-str", CATEGORY_THEME_STR,
    ]
    result = _run(arguments, "\n".join(label for _, label in rows) + "\n", env)
    if result.returncode != 0:
        return None
    try:
        index = int(result.stdout.strip())
    except ValueError:
        return None
    if not 0 <= index < len(rows):
        return None
    return rows[index][0]


def _clean(label: str) -> str:
    return "".join(character for character in label if character >= " " and character != chr(127))


def _image_label(entry_path: Path, state: wallpaper.WallpaperState, env: dict[str, str] | None = None, prefix_category: bool = False) -> str:
    markers = []
    if wallpaper.is_favorite(state, entry_path):
        markers.append(HEART_GLYPH)
    if state.current == entry_path:
        markers.append(ACTIVE_GLYPH)
    caption = entry_path.name
    if prefix_category:
        category = wallpaper.category_label(wallpaper.relative_category(entry_path, env))
        caption = f"[{category}] {caption}"
    if markers:
        return _clean(" ".join(markers) + " " + caption)
    return _clean(caption)


def _open_folder(directory: Path, env: dict[str, str] | None = None) -> None:
    opener = shutil.which("xdg-open", path=None if env is None else env.get("PATH", ""))
    if opener is None:
        return
    try:
        subprocess.Popen(
            [opener, str(directory)],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return


def theme_category(env: dict[str, str] | None = None) -> Category | None:
    try:
        selection = theme.load_selection(env)
    except theme.ThemeError:
        return None
    slug = selection.get("theme")
    if not slug:
        return None
    label = theme.THEMES.get(slug, slug)
    root = wallpaper.require_library(env)
    for directory in wallpaper.subdirectories(root, env):
        if directory.name.casefold() == slug.casefold():
            return Category("directory", directory)
        if wallpaper.pretty_name(directory.name).casefold() == label.casefold():
            return Category("directory", directory)
    return None


def browse(category: Category, env: dict[str, str] | None = None):
    root = wallpaper.require_library(env)
    current = category.path if category.kind in ("base", "directory") else root
    key: str | None = wallpaper.relative_directory(current, env) if category.kind in ("base", "directory") else None
    while True:
        state = wallpaper.load_state(env)
        if category.kind == "favorites":
            images = [
                path
                for path in state.favorites
                if path.is_file() and wallpaper.is_under(path.resolve(), root)
            ]
            directories: list[Path] = []
        elif category.kind == "all":
            images = wallpaper.discover_images(root)
            directories = []
        else:
            images = wallpaper.direct_images(current)
            directories = wallpaper.subdirectories(current, env)
        thumbs = wallpaper.ensure_thumbnails(images, env)
        images = [path for path in images if path in thumbs]
        entries: list[Entry] = [Entry("back", None, BACK_GLYPH + "  Back", None)]
        if current != root and category.kind in ("base", "directory"):
            entries.append(Entry("parent", current.parent, PARENT_GLYPH + "  Parent", None))
        for directory in directories:
            entries.append(Entry("directory", directory, FOLDER_GLYPH + "  " + _clean(directory.name), None))
        for image in images:
            entries.append(
                Entry(
                    "image",
                    image,
                    _image_label(image, state, env, prefix_category=category.kind == "favorites"),
                    thumbs[image],
                )
            )
        preferred = None
        if key is not None:
            preferred = state.last_selection.get(key) or state.current
        else:
            preferred = state.current
        selected_row = 0
        for index, entry in enumerate(entries):
            if entry.path is not None and entry.path == preferred:
                selected_row = index
                break
        lines = []
        for entry in entries:
            if entry.icon is not None:
                lines.append(f"{entry.label}{chr(0)}icon{chr(0x1f)}{entry.icon}")
            else:
                lines.append(entry.label)
        prompt_dir = "Base Folder" if current == root else wallpaper.pretty_name(current.name)
        if category.kind == "all":
            prompt_dir = "All Images"
        elif category.kind == "favorites":
            prompt_dir = "Favorites"
        arguments = [
            "-config", str(config_path(env)),
            "-dmenu", "-i", "-format", "i",
            "-p", ALL_GLYPH + "  " + prompt_dir,
            "-selected-row", str(selected_row),
            "-kb-custom-1", "Alt+f",
            "-kb-custom-2", "Alt+r",
            "-kb-custom-3", "Alt+o",
            "-mesg", LEGEND,
        ]
        result = _run(arguments, "\n".join(lines) + "\n", env)
        if result.returncode == 11:
            chosen = wallpaper.choose_random(images, env)
            wallpaper.apply_image(chosen, env=env)
            return chosen
        if result.returncode == 12:
            _open_folder(current, env)
            continue
        if result.returncode == 10:
            try:
                index = int(result.stdout.strip())
            except ValueError:
                continue
            if 0 <= index < len(entries) and entries[index].kind == "image":
                entry = entries[index]
                state = wallpaper.load_state(env)
                wallpaper.toggle_favorite(state, entry.path)
                wallpaper.save_state(state, env)
            continue
        if result.returncode != 0:
            return "categories"
        try:
            index = int(result.stdout.strip())
        except ValueError:
            continue
        if not 0 <= index < len(entries):
            continue
        entry = entries[index]
        if entry.kind == "back":
            return "categories"
        if entry.kind == "parent":
            current = entry.path
            key = wallpaper.relative_directory(current, env)
            continue
        if entry.kind == "directory":
            current = entry.path
            key = wallpaper.relative_directory(current, env)
            continue
        wallpaper.apply_image(entry.path, env=env)
        return entry.path


def pick_wallpaper(env: dict[str, str] | None = None) -> Path | None:
    wallpaper.require_library(env)
    config_path(env)
    wallpaper.prune_thumbnails(env)
    initial = theme_category(env)
    while True:
        category = initial if initial is not None else choose_category(env)
        initial = None
        if category is None:
            return None
        outcome = browse(category, env)
        if outcome is None:
            return None
        if outcome == "categories":
            continue
        return outcome
