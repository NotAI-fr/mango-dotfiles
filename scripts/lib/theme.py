"""Canonical theme validation, normalization, and shared application rendering."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
THEMES = {"monochrome": "Monochrome", "catppuccin": "Catppuccin", "gruvbox": "Gruvbox", "material_you": "Material You"}
COLOR_ROLES = tuple("primary on_primary primary_container on_primary_container secondary on_secondary secondary_container on_secondary_container tertiary on_tertiary tertiary_container on_tertiary_container error on_error error_container on_error_container surface on_surface on_surface_variant surface_container_low surface_container surface_container_high surface_container_highest outline outline_variant shadow scrim hover on_hover success on_success warning on_warning info on_info muted".split())
OPACITY_ROLES = ("panel", "floating_surface", "overlay", "shadow", "disabled_content")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-z_]+)\.([a-z_]+)\s*\}\}")
MIN_MATUGEN = (4, 2, 0)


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


def serialize_selection(theme: str, wallpaper_ref: Path | None = None) -> str:
    if theme not in THEMES:
        raise ThemeError(f"unsupported theme selection: {theme}")
    selection = {"theme": theme, "schema_version": 1}
    if theme == "material_you":
        selection["wallpaper"] = str(wallpaper_ref.expanduser().resolve()) if wallpaper_ref else None
    return json.dumps(selection, sort_keys=True, indent=2) + "\n"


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


def resolve_destination(uri: str, roots: dict[str, Path]) -> Path:
    match = re.fullmatch(r"(xdg_config|xdg_data|xdg_state|xdg_cache)://([^/].*)", uri)
    if not match or ".." in Path(match.group(2)).parts:
        raise ThemeError(f"unsafe or unsupported destination URI: {uri}")
    root = roots[match.group(1)].expanduser().resolve()
    relative = Path(match.group(2))
    if match.group(1) == "xdg_config" and relative.parts[0] in {"i3", "polybar", "picom", "dunst"}:
        raise ThemeError(f"destination is inside protected configuration namespace: {uri}")
    path = root / relative
    if path.exists() and path.is_symlink():
        raise ThemeError(f"refusing symlink destination: {path}")
    if path.parent.resolve() != root and root not in path.parent.resolve().parents:
        raise ThemeError(f"destination escapes XDG root: {uri}")
    return path


def atomic_write(path: Path, data: bytes, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ThemeError(f"refusing to replace symlink: {path}")
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, mode)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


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


def generated_outputs(palette: dict, profile: str, env=None, wallpaper_ref: Path | None = None) -> tuple[dict[Path, bytes], Path]:
    if profile not in ("coexist", "standalone"):
        raise ThemeError("profile must be coexist or standalone")
    validate_palette(palette)
    manifest = yaml.safe_load((ROOT / "profiles/deployment-map.yaml").read_text())
    roots = xdg_roots(env)
    outputs = {}
    for entry in manifest["entries"]:
        if entry.get("ownership", {}).get("manager") != "mango-dotfiles-theme-renderer" or entry.get("source_selection"):
            continue
        profile_data = entry.get("profiles", {}).get(profile, {})
        uri = profile_data.get("destination")
        if not uri:
            continue
        source = ROOT / entry["source"]
        if not source.is_file():
            raise ThemeError(f"manifest renderer source is missing: {source}")
        target = resolve_destination(uri, roots)
        if target in outputs:
            raise ThemeError(f"duplicate renderer destination: {target}")
        outputs[target] = render_template(source.read_text(encoding="utf-8"), palette).encode()
    palette_target = resolve_destination("xdg_state://mango-dotfiles/theme/current-palette.toml", roots)
    outputs[palette_target] = serialize_palette(palette).encode()
    state_target = resolve_destination("xdg_state://mango-dotfiles/theme/selection.json", roots)
    outputs[state_target] = serialize_selection(palette["theme"], wallpaper_ref).encode()
    return outputs, resolve_destination("xdg_state://mango-dotfiles/theme/ownership.json", roots)


def apply_outputs(outputs: dict[Path, bytes], ownership_path: Path, dry_run=False) -> list[Path]:
    prior = {}
    prior_index_bytes = None
    if ownership_path.is_symlink():
        raise ThemeError(f"refusing symlink ownership record: {ownership_path}")
    if ownership_path.exists():
        try:
            prior_index_bytes = ownership_path.read_bytes()
            prior = json.loads(prior_index_bytes)
        except (OSError, json.JSONDecodeError) as exc:
            raise ThemeError(f"cannot read theme ownership record: {exc}") from exc
    for path, content in outputs.items():
        if path.is_symlink():
            raise ThemeError(f"refusing symlink destination: {path}")
        old = prior.get(str(path))
        if path.exists():
            if old is None:
                raise ThemeError(f"refusing to overwrite unowned file: {path}")
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != old["sha256"]:
                raise ThemeError(f"refusing to overwrite user-modified file: {path}")
    if dry_run:
        return list(outputs)
    roots = {p.parent for p in outputs}
    state = ownership_path.parent
    tx_root = state / "transactions" / uuid.uuid4().hex
    tx_root.mkdir(parents=True, exist_ok=False)
    index_snapshot = tx_root / "ownership-before.json" if prior_index_bytes is not None else None
    if index_snapshot is not None:
        atomic_write(index_snapshot, prior_index_bytes, 0o600)
    transaction = {
        "id": tx_root.name,
        "ownership_index": str(ownership_path),
        "prior_ownership_snapshot": str(index_snapshot) if index_snapshot else None,
        "backups": [],
        "written": [],
    }
    new_index = dict(prior)
    try:
        for index, (path, content) in enumerate(outputs.items()):
            if path.exists():
                backup = tx_root / f"{index:03d}.backup"
                shutil.copy2(path, backup)
                transaction["backups"].append({"path": str(path), "backup": str(backup)})
            private_state = path.name in {"current-palette.toml", "selection.json", "ownership.json"}
            atomic_write(path, content, 0o600 if private_state else 0o644)
            transaction["written"].append(str(path))
            new_index[str(path)] = {"sha256": hashlib.sha256(content).hexdigest(), "transaction": tx_root.name}
        atomic_write(tx_root / "transaction.json", json.dumps(transaction, indent=2).encode(), 0o600)
        atomic_write(ownership_path, json.dumps(new_index, sort_keys=True, indent=2).encode(), 0o600)
    except Exception:
        for path in reversed(transaction["written"]):
            Path(path).unlink(missing_ok=True)
        for item in transaction["backups"]:
            shutil.copy2(item["backup"], item["path"])
        if prior_index_bytes is None:
            ownership_path.unlink(missing_ok=True)
        else:
            atomic_write(ownership_path, prior_index_bytes, 0o600)
        shutil.rmtree(tx_root, ignore_errors=True)
        raise
    return list(outputs)
