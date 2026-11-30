"""Canonical theme validation, normalization, and shared application rendering."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

from .deploy_state import atomic_write, load_manifest

ROOT = Path(__file__).resolve().parents[2]
THEMES = {"monochrome": "Monochrome", "catppuccin": "Catppuccin", "gruvbox": "Gruvbox", "material_you": "Material You"}
COLOR_ROLES = tuple("primary on_primary primary_container on_primary_container secondary on_secondary secondary_container on_secondary_container tertiary on_tertiary tertiary_container on_tertiary_container error on_error error_container on_error_container surface on_surface on_surface_variant surface_container_low surface_container surface_container_high surface_container_highest outline outline_variant shadow scrim hover on_hover success on_success warning on_warning info on_info muted".split())
OPACITY_ROLES = ("panel", "floating_surface", "overlay", "shadow", "disabled_content")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-z_]+)\.([a-z_]+)\s*\}\}")
MIN_MATUGEN = (4, 2, 0)
THEME_MANAGER = "mango-dotfiles-theme-renderer"
THEME_SELECTION_URI = "xdg_config://mango/theme.toml"


class ThemeError(ValueError):
    pass


def validate_palette(value: dict) -> dict:
    if set(value) != {"schema_version", "theme", "colors", "opacity"}:
        raise ThemeError("palette must contain exactly schema_version, theme, colors, and opacity")
    if value["schema_version"] != 1 or value["theme"] not in THEMES:
        raise ThemeError("unsupported palette schema version or theme")
    colors, opacity = value["colors"], value["opacity"]
    if not isinstance(colors, dict) or set(colors) != set(COLOR_ROLES):
        missing = sorted(set(COLOR_ROLES) - set(colors if isinstance(colors, dict) else {}))
        extra = sorted(set(colors if isinstance(colors, dict) else {}) - set(COLOR_ROLES))
        raise ThemeError(f"colors role mismatch; missing={missing}, unknown={extra}")
    for key, color in colors.items():
        if not isinstance(color, str) or not COLOR_RE.fullmatch(color):
            raise ThemeError(f"colors.{key} must be an opaque #RRGGBB color")
    if not isinstance(opacity, dict) or set(opacity) != set(OPACITY_ROLES):
        raise ThemeError("opacity must contain exactly " + ", ".join(OPACITY_ROLES))
    for key, amount in opacity.items():
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not 0 <= amount <= 1:
            raise ThemeError(f"opacity.{key} must be numeric in range 0..1")
    return value


def load_palette(path: Path) -> dict:
    try:
        return validate_palette(tomllib.loads(path.read_text(encoding="utf-8")))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ThemeError(f"cannot read palette {path}: {exc}") from exc


def serialize_palette(palette: dict) -> str:
    validate_palette(palette)
    lines = [f"schema_version = {palette['schema_version']}", f"theme = {json.dumps(palette['theme'])}", "", "[colors]"]
    lines += [f"{key} = {json.dumps(palette['colors'][key])}" for key in COLOR_ROLES]
    lines += ["", "[opacity]"]
    lines += [f"{key} = {palette['opacity'][key]:.2f}" for key in OPACITY_ROLES]
    return "\n".join(lines) + "\n"


def color_hex(color: str) -> str:
    return color[1:].upper()


def alpha_hex(opacity: float) -> str:
    return f"{round(opacity * 255):02X}"


def css_rgba(color: str, alpha: float) -> str:
    red, green, blue = (int(color[index:index + 2], 16) for index in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha:.2f})"


def render_template(source: str, palette: dict) -> str:
    validate_palette(palette)
    context = {"palette": palette["colors"], "opacity": palette["opacity"]}
    context["mango"] = {key: "0x" + color_hex(val) + "FF" for key, val in palette["colors"].items()}
    context["mango"]["drop_color"] = "0x" + color_hex(palette["colors"]["shadow"]) + alpha_hex(palette["opacity"]["shadow"])
    context["css"] = {
        "floating_surface": css_rgba(palette["colors"]["surface"], palette["opacity"]["floating_surface"]),
        "active_indicator": css_rgba(palette["colors"]["outline_variant"], palette["opacity"]["panel"]),
        "disabled_content": css_rgba(palette["colors"]["on_surface_variant"], palette["opacity"]["disabled_content"]),
        "overlay": css_rgba(palette["colors"]["hover"], palette["opacity"]["overlay"]),
    }

    def substitute(match: re.Match) -> str:
        group, name = match.groups()
        if group not in context or name not in context[group]:
            raise ThemeError(f"unknown template placeholder {group}.{name}")
        return str(context[group][name])

    rendered = PLACEHOLDER_RE.sub(substitute, source)
    if "{{" in rendered or "}}" in rendered:
        raise ThemeError("unresolved or malformed template placeholder")
    return rendered


def matugen_palette(raw: str | bytes) -> dict:
    """Normalize Matugen v4's explicitly selected legacy hex JSON to schema v1.

    `--old-json-output` selects the documented `colors.dark` structure. Custom
    status roles absent from Matugen are derived deterministically from its
    dark roles, rather than introducing a second palette contract.
    """
    try:
        document = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ThemeError(f"Matugen did not return valid JSON: {exc}") from exc
    try:
        base = document["colors"]["dark"]
    except (TypeError, KeyError) as exc:
        raise ThemeError("Matugen JSON must contain colors.dark from --old-json-output") from exc
    flat: dict[str, str] = {}

    def walk(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(value, str) and COLOR_RE.fullmatch(value):
                    flat[key.lower().replace("_", "")] = value.upper()
                    continue
                if isinstance(value, dict):
                    candidate = value.get("default", value)
                    if isinstance(candidate, dict):
                        hex_value = candidate.get("hex")
                        if isinstance(hex_value, str) and COLOR_RE.fullmatch(hex_value):
                            flat[key.lower().replace("_", "")] = hex_value.upper()
                    walk(value)
    walk(base)
    aliases = {"primarycontainer": "primarycontainer", "onsurfacevariant": "onsurfacevariant", "outlinevariant": "outlinevariant", "onprimary": "onprimary", "onsecondary": "onsecondary", "ontertiary": "ontertiary", "onerror": "onerror", "onprimarycontainer": "onprimarycontainer", "onsecondarycontainer": "onsecondarycontainer", "ontertiarycontainer": "ontertiarycontainer", "onerrorcontainer": "onerrorcontainer"}
    def pick(role, *names):
        for name in names or (role,):
            if name.lower().replace("_", "") in flat:
                return flat[name.lower().replace("_", "")]
        raise ThemeError(f"Matugen dark palette is missing role {role}")
    colors = {}
    for role in COLOR_ROLES:
        if role in {"success", "on_success", "warning", "on_warning", "info", "on_info", "muted"}:
            continue
        aliases_for_role = aliases.get(role, role)
        try:
            colors[role] = pick(role, aliases_for_role)
        except ThemeError:
            fallbacks = {
                "surface_container_low": ("surface",),
                "surface_container": ("surfacevariant", "surface_container_low"),
                "surface_container_high": ("surfacevariant", "surface_container"),
                "surface_container_highest": ("surfacevariant", "surface_container_high"),
                "hover": ("surface_container_high", "surfacevariant"),
                "on_hover": ("onsurface",),
                "outline": ("outlinevariant", "onsurfacevariant"),
            }
            if role not in fallbacks:
                raise
            colors[role] = pick(role, *fallbacks[role])
    # Stable derived utility roles: colors inherit from Matugen's standard
    # tertiary/secondary families because Matugen has no success/warning/info.
    colors.update({"success": colors["tertiary"], "on_success": colors["on_tertiary"], "warning": colors["secondary"], "on_warning": colors["on_secondary"], "info": colors["primary"], "on_info": colors["on_primary"], "muted": colors["on_surface_variant"]})
    return validate_palette({"schema_version": 1, "theme": "material_you", "colors": colors,
                            "opacity": {"panel": .22, "floating_surface": .96, "overlay": .72, "shadow": .28, "disabled_content": .50}})


def xdg_roots(env=None) -> dict[str, Path]:
    env = os.environ if env is None else env
    home = Path(env.get("HOME", str(Path.home()))).expanduser().resolve()
    return {"xdg_config": Path(env.get("XDG_CONFIG_HOME", home / ".config")).expanduser(),
            "xdg_data": Path(env.get("XDG_DATA_HOME", home / ".local/share")).expanduser(),
            "xdg_state": Path(env.get("XDG_STATE_HOME", home / ".local/state")).expanduser(),
            "xdg_cache": Path(env.get("XDG_CACHE_HOME", home / ".cache")).expanduser()}


def parse_destination_uri(uri: str) -> tuple[str, Path]:
    """Validate a canonical XDG destination URI; return its (root name, relative path)."""
    match = re.fullmatch(r"(xdg_config|xdg_data|xdg_state|xdg_cache)://([^/].*)", uri)
    if not match or ".." in Path(match.group(2)).parts:
        raise ThemeError(f"unsafe or unsupported destination URI: {uri}")
    relative = Path(match.group(2))
    if match.group(1) == "xdg_config" and relative.parts[0] in {"i3", "polybar", "picom", "dunst"}:
        raise ThemeError(f"destination is inside protected configuration namespace: {uri}")
    return match.group(1), relative


def resolve_destination(uri: str, roots: dict[str, Path]) -> Path:
    root_name, relative = parse_destination_uri(uri)
    root = roots[root_name].expanduser().resolve()
    path = root / relative
    if path.is_symlink():
        raise ThemeError(f"refusing symlink destination: {path}")
    cursor = path
    while cursor != root and cursor != cursor.parent:
        if cursor.is_symlink():
            raise ThemeError(f"symlink destination path is not managed: {cursor}")
        cursor = cursor.parent
    if path.exists() and not path.is_file():
        raise ThemeError(f"destination is not a regular file: {path}")
    if path.parent.resolve() != root and root not in path.parent.resolve().parents:
        raise ThemeError(f"destination escapes XDG root: {uri}")
    return path


def _manifest(manifest: dict | None) -> dict:
    if manifest is not None:
        return manifest
    try:
        return load_manifest()
    except Exception as exc:
        raise ThemeError(f"cannot load deployment manifest: {exc}") from exc


def theme_output_entries(manifest: dict | None = None) -> list[dict]:
    """Return the explicit theme-output declarations from the manifest."""
    manifest = _manifest(manifest)
    entries = [entry for entry in manifest.get("entries", []) if entry.get("theme_output") is True]
    if not entries:
        raise ThemeError("manifest has no explicit theme_output entries")
    ids: set[str] = set()
    for entry in entries:
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id:
            raise ThemeError("theme output entry is missing a valid id")
        if entry_id in ids:
            raise ThemeError(f"duplicate theme output entry id: {entry_id}")
        ids.add(entry_id)
        if entry.get("file_type") != "rendered":
            raise ThemeError(f"{entry_id}: theme outputs must be rendered files")
        if entry.get("deployment_group") is not None:
            raise ThemeError(f"{entry_id}: theme outputs cannot join installer deployment groups")
        ownership = entry.get("ownership")
        if not isinstance(ownership, dict) or ownership.get("manager") != THEME_MANAGER:
            raise ThemeError(f"{entry_id}: theme output must declare the theme renderer manager")
        if ownership.get("record") is not None:
            raise ThemeError(f"{entry_id}: theme outputs must not use an ownership record")
        source = entry.get("source")
        if not isinstance(source, str) or not source:
            raise ThemeError(f"{entry_id}: theme output source must be a repository-relative path")
    return entries


def theme_selection_uri(manifest: dict | None = None) -> str:
    manifest = _manifest(manifest)
    uri = manifest.get("theme_selection", THEME_SELECTION_URI)
    root_name, _ = parse_destination_uri(uri)
    if root_name != "xdg_config":
        raise ThemeError("theme selection must be an application config file")
    return uri


def selection_path(env=None, manifest: dict | None = None) -> Path:
    return resolve_destination(theme_selection_uri(manifest), xdg_roots(env))


def load_selection(env=None, manifest: dict | None = None) -> dict:
    path = selection_path(env, manifest)
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file():
        raise ThemeError(f"theme selection is not a regular file: {path}")
    try:
        value = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ThemeError(f"cannot read theme selection {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ThemeError("theme selection must be a TOML table")
    unknown = set(value) - {"profile", "theme", "wallpaper"}
    if unknown:
        raise ThemeError(f"theme selection has unknown keys: {sorted(unknown)}")
    profile = value.get("profile")
    if profile is not None and profile not in ("coexist", "standalone"):
        raise ThemeError("theme selection profile must be coexist or standalone")
    selected = value.get("theme")
    if selected is not None and selected not in THEMES:
        raise ThemeError(f"theme selection must be one of: {', '.join(THEMES)}")
    wallpaper = value.get("wallpaper")
    if wallpaper is not None and (not isinstance(wallpaper, str) or not wallpaper.strip()):
        raise ThemeError("theme selection wallpaper must be a non-empty path")
    return value


def selection_text(theme: str, profile: str, wallpaper: Path | None = None) -> str:
    if theme not in THEMES:
        raise ThemeError(f"unsupported theme selection: {theme}")
    if profile not in ("coexist", "standalone"):
        raise ThemeError("profile must be coexist or standalone")
    lines = [f"profile = {json.dumps(profile)}", f"theme = {json.dumps(theme)}"]
    if theme == "material_you":
        if wallpaper is None:
            raise ThemeError("material_you requires a wallpaper path")
        lines.append(f"wallpaper = {json.dumps(str(wallpaper.expanduser().resolve()))}")
    elif wallpaper is not None:
        raise ThemeError("wallpaper is only valid for material_you")
    return "\n".join(lines) + "\n"


def matugen_version(binary="matugen") -> tuple[int, int, int]:
    try:
        result = subprocess.run([binary, "--version"], text=True, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ThemeError("Material You requires Matugen >= 4.2.0; install the official Arch Extra package") from exc
    match = re.search(r"(?:matugen\s+)?v?(\d+)\.(\d+)\.(\d+)", result.stdout + result.stderr, re.I)
    if not match:
        raise ThemeError("could not determine Matugen version")
    version = tuple(map(int, match.groups()))
    if version < MIN_MATUGEN:
        raise ThemeError("Material You requires Matugen >= 4.2.0 for the selected v4 JSON interface")
    return version


def run_matugen(wallpaper: Path, binary="matugen") -> dict:
    wallpaper = wallpaper.expanduser().resolve()
    if not wallpaper.is_file():
        raise ThemeError(f"Material You wallpaper is missing or not a file: {wallpaper}")
    matugen_version(binary)
    cmd = [binary, "image", str(wallpaper), "--mode", "dark", "--json", "hex", "--old-json-output", "--source-color-index", "0", "-c", str(ROOT / "themes/matugen.toml")]
    try:
        result = subprocess.run(cmd, text=True, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ThemeError(f"Matugen palette generation failed: {exc}") from exc
    return matugen_palette(result.stdout)


def generated_outputs(palette: dict, profile: str, env=None, manifest: dict | None = None) -> tuple[dict[Path, bytes], dict[Path, str]]:
    """Render every declared theme output in memory without touching the filesystem."""
    if profile not in ("coexist", "standalone"):
        raise ThemeError("profile must be coexist or standalone")
    validate_palette(palette)
    manifest = _manifest(manifest)
    roots = xdg_roots(env)
    outputs: dict[Path, bytes] = {}
    uris: dict[Path, str] = {}
    for entry in theme_output_entries(manifest):
        profile_data = entry.get("profiles", {}).get(profile, {})
        if profile_data.get("status") != "ready":
            continue
        uri = profile_data.get("destination")
        if not uri:
            continue
        source = (ROOT / entry["source"]).resolve()
        try:
            source.relative_to(ROOT)
        except ValueError as exc:
            raise ThemeError(f"theme source escapes the repository: {entry['source']}") from exc
        if not source.is_file():
            raise ThemeError(f"manifest renderer source is missing: {source}")
        target = resolve_destination(uri, roots)
        if target in outputs:
            raise ThemeError(f"duplicate renderer destination: {target}")
        outputs[target] = render_template(source.read_text(encoding="utf-8"), palette).encode()
        uris[target] = uri
    if not outputs:
        raise ThemeError(f"manifest has no ready theme outputs for profile {profile}")
    return outputs, uris


def apply_outputs(outputs: dict[Path, bytes], *, uris: dict[Path, str], env=None, dry_run=False) -> list[Path]:
    """Validate all destinations, then atomically write ordinary app config files."""
    if not isinstance(outputs, dict) or set(uris) != set(outputs):
        raise ThemeError("destination URIs must match rendered outputs exactly")
    roots = xdg_roots(env)
    for path, uri in uris.items():
        if not isinstance(path, Path):
            raise ThemeError("theme destinations must be Path objects")
        root_name, _ = parse_destination_uri(uri)
        if root_name != "xdg_config":
            raise ThemeError(f"theme outputs must be application config files: {uri}")
        if resolve_destination(uri, roots) != path:
            raise ThemeError(f"destination does not match its declared URI: {uri}")
    if dry_run:
        return list(outputs)
    written: list[Path] = []
    for path, content in outputs.items():
        if not isinstance(content, (bytes, bytearray)):
            raise ThemeError(f"rendered output is not bytes: {path}")
        try:
            atomic_write(path, bytes(content), 0o644)
        except OSError as exc:
            raise ThemeError(f"cannot write theme output {path}: {exc}") from exc
        written.append(path)
    return written


def apply_theme(theme: str, profile: str, wallpaper: Path | None = None, *, env=None, manifest: dict | None = None, dry_run=False) -> tuple[list[Path], Path]:
    """Render, write, then update the ordinary theme preference file last."""
    if theme not in THEMES:
        raise ThemeError(f"unsupported theme: {theme}")
    if profile not in ("coexist", "standalone"):
        raise ThemeError("profile must be coexist or standalone")
    manifest = _manifest(manifest)
    selected_file = selection_path(env, manifest)
    if theme == "material_you":
        if wallpaper is None:
            raise ThemeError("material_you requires a wallpaper path")
        palette = run_matugen(Path(wallpaper))
    else:
        if wallpaper is not None:
            raise ThemeError("wallpaper is only valid for material_you")
        palette = load_palette(ROOT / "themes/palettes" / f"{theme}.toml")
    if palette["theme"] != theme:
        raise ThemeError(f"palette theme {palette['theme']} does not match {theme}")
    outputs, uris = generated_outputs(palette, profile, env, manifest)
    paths = apply_outputs(outputs, uris=uris, env=env, dry_run=dry_run)
    if not dry_run:
        try:
            atomic_write(selected_file, selection_text(theme, profile, wallpaper).encode(), 0o644)
        except OSError as exc:
            raise ThemeError(f"cannot write theme selection {selected_file}: {exc}") from exc
    return paths, selected_file
