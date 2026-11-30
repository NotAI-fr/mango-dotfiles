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

from .deploy_state import DeployError, atomic_write, checked_state_path, is_under, load_manifest, load_ownership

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
        prior, prior_index_bytes, prior_ownership_mode = load_ownership(ownership_path)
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
        "prior_ownership_mode": _mode_text(prior_ownership_mode) if prior_ownership_mode is not None else None,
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


TRANSACTION_ID_RE = re.compile(r"[0-9a-f]{32}")
SHA256_RE = re.compile(r"[0-9a-f]{64}")
PERMISSION_RE = re.compile(r"0[0-7]{3}")
BACKUP_RE = re.compile(r"[0-9]{3}\.backup")
ROLLED_BACK_STATUS = "rolled_back"


def _invalid_transaction(transaction_id: str, detail: str) -> ThemeError:
    return ThemeError(f"invalid theme transaction {transaction_id}: {detail}")


def _digest(value, transaction_id: str, field: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise _invalid_transaction(transaction_id, f"{field} must be a lowercase SHA-256 digest")
    return value


def _permissions(value, transaction_id: str, field: str) -> int:
    if not isinstance(value, str) or not PERMISSION_RE.fullmatch(value):
        raise _invalid_transaction(transaction_id, f"{field} must be a four-digit octal permission")
    return int(value, 8)


def _ownership_document(raw: bytes, transaction_id: str, label: str) -> dict:
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise _invalid_transaction(transaction_id, f"{label} is not valid JSON: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("files"), dict):
        raise _invalid_transaction(transaction_id, f"{label} has an invalid ownership structure")
    return value


def _load_transaction(transactions_root: Path, transaction_id: str) -> tuple[Path, dict]:
    if not isinstance(transaction_id, str) or not TRANSACTION_ID_RE.fullmatch(transaction_id):
        raise ThemeError(f"invalid theme transaction id: {transaction_id!r}")
    if transactions_root.is_symlink() or not transactions_root.is_dir():
        raise ThemeError(f"theme transaction root is missing: {transactions_root}")
    tx_root = transactions_root / transaction_id
    if tx_root.is_symlink() or not tx_root.is_dir():
        raise ThemeError(f"theme transaction does not exist: {transaction_id}")
    record = tx_root / "transaction.json"
    if record.is_symlink() or not record.is_file():
        raise ThemeError(f"theme transaction metadata is missing: {transaction_id}")
    try:
        transaction = json.loads(record.read_bytes())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise _invalid_transaction(transaction_id, f"metadata is not valid JSON: {exc}") from exc
    if not isinstance(transaction, dict):
        raise _invalid_transaction(transaction_id, "metadata must be a JSON object")
    return tx_root, transaction


def _validate_transaction(transaction: dict, tx_root: Path, transaction_id: str, ownership_path: Path) -> dict:
    version = transaction.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version != TRANSACTION_VERSION:
        raise _invalid_transaction(transaction_id, f"unsupported transaction version: {version!r}")
    if transaction.get("id") != transaction_id:
        raise _invalid_transaction(transaction_id, "metadata id does not match its directory")
    status = transaction.get("status")
    if status == ROLLED_BACK_STATUS:
        raise ThemeError(f"theme transaction {transaction_id} has already been rolled back")
    if status != "committed":
        raise ThemeError(f"theme transaction {transaction_id} is not committed (status {status!r})")
    if transaction.get("theme") not in THEMES:
        raise _invalid_transaction(transaction_id, "theme is not supported")
    if transaction.get("profile") not in ("coexist", "standalone"):
        raise _invalid_transaction(transaction_id, "profile is not supported")
    if transaction.get("ownership_index") != str(ownership_path):
        raise _invalid_transaction(transaction_id, "ownership index does not match the manifest-declared theme record")
    committed = _digest(transaction.get("committed_ownership_sha256"), transaction_id, "committed_ownership_sha256")
    prior_mode = transaction.get("prior_ownership_mode")
    if prior_mode is not None:
        _permissions(prior_mode, transaction_id, "prior_ownership_mode")
    snapshot_value = transaction.get("prior_ownership_snapshot")
    prior_hash = transaction.get("prior_ownership_sha256")
    snapshot_bytes = None
    prior = None
    if snapshot_value is None:
        if prior_hash is not None:
            raise _invalid_transaction(transaction_id, "prior ownership digest is set without a snapshot")
    else:
        if not isinstance(snapshot_value, str) or prior_hash is None:
            raise _invalid_transaction(transaction_id, "prior ownership snapshot and digest must be recorded together")
        snapshot_path = Path(snapshot_value)
        if snapshot_path != tx_root / "ownership-before.json":
            raise _invalid_transaction(transaction_id, "prior ownership snapshot is outside the transaction directory")
        if snapshot_path.is_symlink() or not snapshot_path.is_file():
            raise _invalid_transaction(transaction_id, "prior ownership snapshot is missing")
        expected = _digest(prior_hash, transaction_id, "prior_ownership_sha256")
        snapshot_bytes = snapshot_path.read_bytes()
        if _sha256(snapshot_bytes) != expected:
            raise _invalid_transaction(transaction_id, "prior ownership snapshot is corrupted")
        prior = _ownership_document(snapshot_bytes, transaction_id, "prior ownership snapshot")
    destinations = transaction.get("destinations")
    if not isinstance(destinations, list) or not destinations:
        raise _invalid_transaction(transaction_id, "destinations must be a non-empty list")
    return {"committed": committed, "prior_mode": prior_mode, "snapshot_bytes": snapshot_bytes,
            "prior": prior, "destinations": destinations}


def _validate_destination(entry, transaction_id: str, roots: dict[str, Path], ownership_path: Path, transactions_root: Path) -> dict:
    if not isinstance(entry, dict):
        raise _invalid_transaction(transaction_id, "destination entries must be JSON objects")
    required = {"uri", "path", "existed", "backup", "previous_sha256", "previous_mode", "deployed_sha256", "deployed_mode"}
    missing = sorted(required - set(entry))
    if missing:
        raise _invalid_transaction(transaction_id, f"destination entry is missing {', '.join(missing)}")
    uri = entry["uri"]
    if not isinstance(uri, str):
        raise _invalid_transaction(transaction_id, "destination URI must be a string")
    try:
        resolved = resolve_destination(uri, roots)
    except ThemeError as exc:
        raise _invalid_transaction(transaction_id, str(exc)) from exc
    raw_path = entry["path"]
    if not isinstance(raw_path, str) or not raw_path:
        raise _invalid_transaction(transaction_id, "destination path must be a non-empty string")
    path = Path(raw_path)
    if not path.is_absolute() or path != resolved:
        raise _invalid_transaction(transaction_id, f"destination path does not match its URI: {raw_path}")
    if path == ownership_path or path == transactions_root or is_under(path, transactions_root):
        raise _invalid_transaction(transaction_id, "destination targets theme transaction state")
    existed = entry["existed"]
    if not isinstance(existed, bool):
        raise _invalid_transaction(transaction_id, "destination existed flag must be boolean")
    deployed = _digest(entry["deployed_sha256"], transaction_id, "deployed_sha256")
    _permissions(entry["deployed_mode"], transaction_id, "deployed_mode")
    if existed:
        backup_name = entry["backup"]
        if not isinstance(backup_name, str) or not BACKUP_RE.fullmatch(backup_name):
            raise _invalid_transaction(transaction_id, "backup name is invalid")
        previous = _digest(entry["previous_sha256"], transaction_id, "previous_sha256")
        previous_mode = _permissions(entry["previous_mode"], transaction_id, "previous_mode")
        backup_path = transactions_root / transaction_id / backup_name
        if backup_path.is_symlink() or not backup_path.is_file():
            raise _invalid_transaction(transaction_id, f"backup is missing: {backup_path}")
        backup_bytes = backup_path.read_bytes()
        if _sha256(backup_bytes) != previous:
            raise _invalid_transaction(transaction_id, f"backup is corrupted: {backup_path}")
    else:
        if entry["backup"] is not None or entry["previous_sha256"] is not None or entry["previous_mode"] is not None:
            raise _invalid_transaction(transaction_id, "created destinations cannot record backups or previous state")
        previous = previous_mode = backup_bytes = None
    return {"uri": uri, "path": path, "existed": existed, "deployed_sha256": deployed,
            "previous_sha256": previous, "previous_mode": previous_mode, "backup_bytes": backup_bytes}


def _transaction_with_commit_hash(transactions_root: Path, digest: str, transaction_id: str) -> str | None:
    """Find another committed transaction whose ownership record hash matches `digest`."""
    try:
        entries = list(transactions_root.iterdir())
    except OSError:
        return None
    for entry in entries:
        if entry.name == transaction_id or entry.is_symlink() or not entry.is_dir():
            continue
        record = entry / "transaction.json"
        if record.is_symlink() or not record.is_file():
            continue
        try:
            value = json.loads(record.read_bytes())
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(value, dict) and value.get("status") == "committed" and value.get("committed_ownership_sha256") == digest:
            return entry.name
    return None


def _record_transaction(record) -> str | None:
    return record.get("transaction") if isinstance(record, dict) else None


def _check_prior_ownership(prior: dict | None, destinations: list[dict], transaction_id: str) -> None:
    for entry in destinations:
        if not entry["existed"]:
            continue
        if prior is None:
            raise _invalid_transaction(transaction_id, "replaced destinations require a prior ownership snapshot")
        record = prior["files"].get(str(entry["path"]))
        if not isinstance(record, dict) or record.get("sha256") != entry["previous_sha256"]:
            raise _invalid_transaction(transaction_id, "prior ownership snapshot does not match a replaced destination")


def _check_current_ownership(ownership_path: Path, committed: str, destinations: list[dict], transaction_id: str, transactions_root: Path) -> None:
    if ownership_path.is_symlink():
        raise ThemeError(f"refusing symlink ownership record: {ownership_path}")
    try:
        current, raw, _ = load_ownership(ownership_path)
    except DeployError as exc:
        raise ThemeError(f"cannot read theme ownership record: {exc}") from exc
    if raw is None:
        raise ThemeError(f"theme ownership record is missing: {ownership_path}")
    digest = _sha256(raw)
    if digest != committed:
        newer = _transaction_with_commit_hash(transactions_root, digest, transaction_id)
        if newer is not None:
            raise ThemeError(f"theme transaction {transaction_id} is not the latest theme transaction; it was superseded by {newer}")
        if any(_record_transaction(current["files"].get(str(entry["path"]))) != transaction_id for entry in destinations):
            raise ThemeError(f"theme transaction {transaction_id} is not the latest theme transaction for its destinations")
        raise ThemeError(f"theme ownership record has changed since transaction {transaction_id} was committed")
    for entry in destinations:
        record = current["files"].get(str(entry["path"]))
        if _record_transaction(record) != transaction_id or record.get("sha256") != entry["deployed_sha256"]:
            raise ThemeError(f"theme ownership record does not match transaction {transaction_id}")


def _check_destination_state(entry: dict) -> None:
    path = entry["path"]
    if path.is_symlink():
        raise ThemeError(f"refusing to roll back symlinked destination: {path}")
    if not entry["existed"]:
        if not path.is_file():
            raise ThemeError(f"refusing to roll back missing deployed output: {path}")
        if _sha256(path.read_bytes()) != entry["deployed_sha256"]:
            raise ThemeError(f"refusing to roll back modified deployed output: {path}")
        return
    if not path.is_file():
        raise ThemeError(f"refusing to roll back missing deployed output: {path}")
    if _sha256(path.read_bytes()) != entry["deployed_sha256"]:
        raise ThemeError(f"refusing to roll back modified deployed output: {path}")


def rollback_transaction(transaction_id: str, *, env=None, manifest: dict | None = None) -> dict:
    """Restore the exact pre-transaction state of a committed theme transaction.

    Every destination, backup, ownership snapshot and URI is validated before any
    file is touched. A transaction is only rolled back while its committed
    ownership hash is still the current theme ownership record, so later theme
    applications or unrelated ownership edits are never overwritten.
    """
    manifest = load_manifest() if manifest is None else manifest
    roots = xdg_roots(env)
    ownership_path, transactions_root = theme_record_paths(roots, manifest)
    tx_root, transaction = _load_transaction(transactions_root, transaction_id)
    bundle = _validate_transaction(transaction, tx_root, transaction_id, ownership_path)
    destinations, seen_paths, seen_uris = [], set(), set()
    for entry in bundle["destinations"]:
        normalized = _validate_destination(entry, transaction_id, roots, ownership_path, transactions_root)
        if normalized["path"] in seen_paths or normalized["uri"] in seen_uris:
            raise _invalid_transaction(transaction_id, f"duplicate destination: {normalized['uri']}")
        seen_paths.add(normalized["path"])
        seen_uris.add(normalized["uri"])
        destinations.append(normalized)
    _check_prior_ownership(bundle["prior"], destinations, transaction_id)
    _check_current_ownership(ownership_path, bundle["committed"], destinations, transaction_id, transactions_root)
    for entry in destinations:
        _check_destination_state(entry)
    for entry in destinations:
        if entry["existed"]:
            atomic_write(entry["path"], entry["backup_bytes"], entry["previous_mode"])
        elif entry["path"].exists():
            entry["path"].unlink()
    if bundle["snapshot_bytes"] is None:
        ownership_path.unlink(missing_ok=True)
    else:
        mode = _permissions(bundle["prior_mode"], transaction_id, "prior_ownership_mode") if bundle["prior_mode"] is not None else 0o600
        atomic_write(ownership_path, bundle["snapshot_bytes"], mode)
    transaction["status"] = ROLLED_BACK_STATUS
    atomic_write(tx_root / "transaction.json", _transaction_bytes(transaction), 0o600)
    return transaction
