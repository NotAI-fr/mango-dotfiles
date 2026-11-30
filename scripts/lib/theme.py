"""Canonical theme validation, normalization, and shared application rendering."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tomllib
import uuid
from pathlib import Path

from .deploy_state import DeployError, atomic_write, checked_state_path, load_manifest, load_ownership

ROOT = Path(__file__).resolve().parents[2]
THEMES = {"monochrome": "Monochrome", "catppuccin": "Catppuccin", "gruvbox": "Gruvbox", "material_you": "Material You"}
COLOR_ROLES = tuple("primary on_primary primary_container on_primary_container secondary on_secondary secondary_container on_secondary_container tertiary on_tertiary tertiary_container on_tertiary_container error on_error error_container on_error_container surface on_surface on_surface_variant surface_container_low surface_container surface_container_high surface_container_highest outline outline_variant shadow scrim hover on_hover success on_success warning on_warning info on_info muted".split())
OPACITY_ROLES = ("panel", "floating_surface", "overlay", "shadow", "disabled_content")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-z_]+)\.([a-z_]+)\s*\}\}")
MIN_MATUGEN = (4, 2, 0)
THEME_MANAGER = "mango-dotfiles-theme-renderer"
THEME_RECORD = "theme-index"
INSTALLER_RECORD = "installer-index"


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
    if path.exists() and path.is_symlink():
        raise ThemeError(f"refusing symlink destination: {path}")
    if path.parent.resolve() != root and root not in path.parent.resolve().parents:
        raise ThemeError(f"destination escapes XDG root: {uri}")
    return path


def theme_record_uris(manifest: dict | None = None) -> tuple[str, str]:
    """Return the (ownership, transactions) URIs declared for theme-index."""
    manifest = load_manifest() if manifest is None else manifest
    try:
        records = manifest["schema"]["ownership_records"]
        ownership, transactions = records[THEME_RECORD]["ownership"], records[THEME_RECORD]["transactions"]
        installer = records[INSTALLER_RECORD]
        installer_uris = {installer["ownership"], installer["transactions"]}
    except (KeyError, TypeError) as exc:
        raise ThemeError(f"manifest must declare schema.ownership_records.{THEME_RECORD} and {INSTALLER_RECORD} with ownership and transactions") from exc
    if not (isinstance(ownership, str) and isinstance(transactions, str)):
        raise ThemeError(f"{THEME_RECORD} ownership and transactions must be URI strings")
    if ownership == transactions or {ownership, transactions} & installer_uris:
        raise ThemeError(f"{THEME_RECORD} must be independent of {INSTALLER_RECORD} ownership and transaction paths")
    return ownership, transactions


def theme_record_paths(roots: dict[str, Path], manifest: dict | None = None) -> tuple[Path, Path]:
    ownership_uri, transactions_uri = theme_record_uris(manifest)
    try:
        return checked_state_path(ownership_uri, roots), checked_state_path(transactions_uri, roots)
    except DeployError as exc:
        raise ThemeError(str(exc)) from exc


def theme_ownership_location(roots: dict[str, Path], manifest: dict | None = None) -> Path:
    return theme_record_paths(roots, manifest)[0]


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


def generated_outputs(palette: dict, profile: str, env=None, wallpaper_ref: Path | None = None, manifest: dict | None = None) -> tuple[dict[Path, bytes], Path, Path, dict[Path, str]]:
    if profile not in ("coexist", "standalone"):
        raise ThemeError("profile must be coexist or standalone")
    validate_palette(palette)
    manifest = load_manifest() if manifest is None else manifest
    roots = xdg_roots(env)
    ownership_path, transactions_root = theme_record_paths(roots, manifest)
    outputs = {}
    uris = {}
    for entry in manifest["entries"]:
        ownership_spec = entry.get("ownership", {})
        if ownership_spec.get("manager") != THEME_MANAGER:
            continue
        if ownership_spec.get("record") != THEME_RECORD:
            raise ThemeError(f"theme entry {entry.get('id')} must reference record {THEME_RECORD}")
        if entry.get("source_selection"):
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
        uris[target] = uri
    palette_uri = "xdg_state://mango-dotfiles/theme/current-palette.toml"
    palette_target = resolve_destination(palette_uri, roots)
    outputs[palette_target] = serialize_palette(palette).encode()
    uris[palette_target] = palette_uri
    state_uri = "xdg_state://mango-dotfiles/theme/selection.json"
    state_target = resolve_destination(state_uri, roots)
    outputs[state_target] = serialize_selection(palette["theme"], wallpaper_ref).encode()
    uris[state_target] = state_uri
    return outputs, ownership_path, transactions_root, uris


TRANSACTION_VERSION = 1


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _mode_text(mode: int) -> str:
    return f"{mode & 0o777:04o}"


def _transaction_bytes(transaction: dict) -> bytes:
    return json.dumps(transaction, indent=2).encode()


def apply_outputs(outputs: dict[Path, bytes], ownership_path: Path, transactions_root: Path, *, uris: dict[Path, str], theme: str, profile: str, dry_run=False) -> list[Path]:
    if theme not in THEMES or profile not in ("coexist", "standalone"):
        raise ThemeError("transaction requires a supported theme and profile")
    if set(uris) != set(outputs):
        raise ThemeError("destination URIs must match rendered outputs exactly")
    for uri in uris.values():
        parse_destination_uri(uri)
    if ownership_path.is_symlink():
        raise ThemeError(f"refusing symlink ownership record: {ownership_path}")
    try:
        prior, prior_index_bytes, _ = load_ownership(ownership_path)
    except DeployError as exc:
        raise ThemeError(f"cannot read theme ownership record: {exc}") from exc
    for path, content in outputs.items():
        if path.is_symlink():
            raise ThemeError(f"refusing symlink destination: {path}")
        old = prior["files"].get(str(path))
        if path.exists():
            if old is None:
                raise ThemeError(f"refusing to overwrite unowned file: {path}")
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != old["sha256"]:
                raise ThemeError(f"refusing to overwrite user-modified file: {path}")
    if dry_run:
        return list(outputs)
    tx_root = transactions_root / uuid.uuid4().hex
    tx_root.mkdir(parents=True, exist_ok=False)
    index_snapshot = tx_root / "ownership-before.json" if prior_index_bytes is not None else None
    if index_snapshot is not None:
        atomic_write(index_snapshot, prior_index_bytes, 0o600)
    destinations = []
    modes = {}
    for index, (path, content) in enumerate(outputs.items()):
        existed = path.exists()
        private_state = path.name in {"current-palette.toml", "selection.json", "ownership.json"}
        modes[path] = 0o600 if private_state else 0o644
        entry = {
            "uri": uris[path],
            "path": str(path),
            "existed": existed,
            "backup": f"{index:03d}.backup" if existed else None,
            "previous_sha256": None,
            "previous_mode": None,
            "deployed_sha256": _sha256(content),
            "deployed_mode": None,
        }
        if existed:
            entry["previous_sha256"] = _sha256(path.read_bytes())
            entry["previous_mode"] = _mode_text(path.stat().st_mode)
        destinations.append(entry)
    new_index = json.loads(json.dumps(prior))
    for entry in destinations:
        new_index["files"][entry["path"]] = {"sha256": entry["deployed_sha256"], "transaction": tx_root.name}
    new_index_bytes = json.dumps(new_index, sort_keys=True, indent=2).encode()
    transaction = {
        "version": TRANSACTION_VERSION,
        "id": tx_root.name,
        "status": "prepared",
        "theme": theme,
        "profile": profile,
        "ownership_index": str(ownership_path),
        "prior_ownership_snapshot": str(index_snapshot) if index_snapshot else None,
        "prior_ownership_sha256": _sha256(prior_index_bytes) if prior_index_bytes is not None else None,
        "committed_ownership_sha256": None,
        "destinations": destinations,
    }
    written = []
    backed_up = []
    try:
        for entry in destinations:
            if entry["existed"]:
                backup = tx_root / entry["backup"]
                shutil.copy2(entry["path"], backup)
                backed_up.append((backup, entry["path"]))
        atomic_write(tx_root / "transaction.json", _transaction_bytes(transaction), 0o600)
        for entry, (path, content) in zip(destinations, outputs.items()):
            atomic_write(path, content, modes[path])
            written.append(entry["path"])
            entry["deployed_mode"] = _mode_text(path.stat().st_mode)
        atomic_write(ownership_path, new_index_bytes, 0o600)
        transaction["status"] = "committed"
        transaction["committed_ownership_sha256"] = _sha256(new_index_bytes)
        atomic_write(tx_root / "transaction.json", _transaction_bytes(transaction), 0o600)
    except Exception:
        for path in reversed(written):
            Path(path).unlink(missing_ok=True)
        for backup, path in backed_up:
            shutil.copy2(backup, path)
        if prior_index_bytes is None:
            ownership_path.unlink(missing_ok=True)
        else:
            atomic_write(ownership_path, prior_index_bytes, 0o600)
        shutil.rmtree(tx_root, ignore_errors=True)
        raise
    return list(outputs)
