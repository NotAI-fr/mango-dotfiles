#!/usr/bin/env python3
"""One-time Mango dotfiles installer for the coexist and standalone profiles."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import theme  # noqa: E402
from lib.config import (  # noqa: E402
    ConfigError,
    atomic_write,
    checked_destination,
    is_under,
    load_manifest,
    root_map,
    validate_uri,
    xdg_roots,
)


REPO = Path(__file__).resolve().parents[1]
PROFILES = ("coexist", "standalone")
TOKEN_RE = re.compile(r"@([A-Z][A-Z0-9_]*)@")
XDG_REFERENCE_RE = re.compile(r"xdg_(?:config|data|state|cache)://[^\s'\"]*")
RENDERED_PATH_RE = re.compile(r"[A-Za-z0-9._/+-]+")
TEMPLATE_ENCODINGS = {"rofi-path", "kitty-path", "kitty-include-line", "json-string"}


class InstallError(ConfigError):
    pass


@dataclass(frozen=True)
class PlannedFile:
    entry_id: str
    uri: str
    destination: Path
    content: bytes
    mode: int


@dataclass
class InstallResult:
    profile: str
    theme: str
    selection: Path
    files: list[tuple[Path, str]]
    theme_files: list[Path]
    dry_run: bool


def _protected(manifest: dict) -> list[PurePosixPath]:
    protected = []
    values = manifest.get("protected_destination_namespaces", [])
    if not isinstance(values, list):
        raise InstallError("protected_destination_namespaces must be a list")
    for value in values:
        _, relative = validate_uri(value)
        protected.append(relative)
    return protected


def _destination(
    entry_id: str,
    uri: str,
    roots: dict[str, Path],
    manifest: dict,
    *,
    allow_final_symlink: bool = False,
) -> Path:
    try:
        return checked_destination(
            uri,
            roots,
            protected=_protected(manifest),
            allow_final_symlink=allow_final_symlink,
        )
    except ConfigError as exc:
        raise InstallError(f"{entry_id}: {exc}") from exc


def _mode(entry: dict) -> int:
    value = entry.get("expected_permissions")
    if not isinstance(value, str) or not re.fullmatch(r"0?[0-7]{3,4}", value):
        raise InstallError(f"{entry.get('id', '<unknown>')}: invalid expected_permissions")
    try:
        mode = int(value, 8)
    except ValueError as exc:
        raise InstallError(f"{entry['id']}: invalid expected_permissions") from exc
    if mode <= 0 or mode > 0o777:
        raise InstallError(f"{entry['id']}: expected_permissions is outside 0001..0777")
    return mode


def _source(entry: dict) -> Path:
    entry_id = entry.get("id", "<unknown>")
    source_value = entry.get("source")
    if not isinstance(source_value, str) or not source_value:
        raise InstallError(f"{entry_id}: source must be a repository-relative path")
    candidate = REPO / source_value
    if candidate.is_symlink():
        raise InstallError(f"{entry_id}: source file must not be a symlink: {source_value}")
    source = candidate.resolve()
    if not is_under(source, REPO.resolve()) or not source.is_file():
        raise InstallError(f"{entry_id}: missing or unsafe source file: {source_value}")
    return source


def _target(entry: dict, profile: str) -> str:
    entry_id = entry.get("id", "<unknown>")
    profiles = entry.get("profiles")
    if not isinstance(profiles, dict):
        raise InstallError(f"{entry_id}: profiles must be a mapping")
    target = profiles.get(profile)
    if not isinstance(target, str) or not target:
        raise InstallError(f"{entry_id}: no destination for profile {profile}")
    validate_uri(target)
    return target


def installer_entries(manifest: dict, profile: str) -> list[dict]:
    """Validate and return the non-theme entries for one profile."""
    if profile not in PROFILES:
        raise InstallError("profile must be coexist or standalone")
    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        raise InstallError("manifest has no entries")
    selected: list[dict] = []
    ids: set[str] = set()
    sources: set[str] = set()
    destinations: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise InstallError("manifest entries must be mappings")
        if entry.get("theme_output") is True:
            continue
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id:
            raise InstallError("manifest entry is missing a valid id")
        required = {"id", "source", "file_type", "expected_permissions", "profiles"}
        missing = required - entry.keys()
        if missing:
            raise InstallError(f"{entry_id}: missing fields {sorted(missing)}")
        if entry_id in ids:
            raise InstallError(f"duplicate entry id: {entry_id}")
        ids.add(entry_id)
        if entry["file_type"] not in {"maintained", "rendered"}:
            raise InstallError(f"{entry_id}: unsupported file type {entry['file_type']!r}")
        obsolete = {"ownership", "deployment_group", "render_inputs"} & entry.keys()
        if obsolete:
            raise InstallError(f"{entry_id}: obsolete deployment fields {sorted(obsolete)}")
        if not isinstance(entry.get("render_placeholders", {}), dict):
            raise InstallError(f"{entry_id}: render_placeholders must be a mapping")
        source = entry["source"]
        if not isinstance(source, str) or not source:
            raise InstallError(f"{entry_id}: source must be a repository-relative path")
        if source in sources:
            raise InstallError(f"duplicate source: {source}")
        sources.add(source)
        _source(entry)
        _mode(entry)
        uri = _target(entry, profile)
        if uri in destinations:
            raise InstallError(f"duplicate destination in {profile}: {uri}")
        destinations.add(uri)
        selected.append(entry)
    if not selected:
        raise InstallError(f"manifest has no installer entries for profile {profile}")
    return selected


def json_string_content(value: str) -> str:
    """Encode content for a token that sits inside a JSON string literal."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def rendered_path(path: Path) -> str:
    text = str(path)
    if not RENDERED_PATH_RE.fullmatch(text):
        raise InstallError(
            "path cannot be inserted safely into a Rofi, Kitty or Mango config "
            f"(allowed: letters, digits, '.', '_', '+', '-', '/'): {text!r}"
        )
    return text


def launch_reference_fragment(value: str, reference: str) -> str:
    start = value.find(reference)
    if start < 0:
        return reference
    tail = value[start:]
    next_option = re.search(r"\s+(?=-{1,2}\S)", tail)
    return (tail[: next_option.start()] if next_option else tail).strip()


def placeholder_mapping(entry_id: str, token: str, spec: dict, profile: str) -> dict:
    if not isinstance(spec, dict):
        raise InstallError(f"{entry_id}: invalid declaration for {token}")
    if any(key in spec for key in ("literal", "destination", "encoding", "when_missing")):
        return spec
    mapping = spec.get(profile)
    if not isinstance(mapping, dict):
        raise InstallError(f"{entry_id}: no {token} value for profile {profile}")
    return mapping


def render_placeholder(
    entry_id: str,
    token: str,
    mapping: dict,
    roots: dict[str, Path],
    manifest: dict,
) -> str:
    if not isinstance(mapping, dict):
        raise InstallError(f"{entry_id}: {token} must map to a profile value")
    if "literal" in mapping:
        if set(mapping) != {"literal"} or not isinstance(mapping["literal"], str):
            raise InstallError(f"{entry_id}: {token} literal must be a string and cannot declare an encoding")
        return mapping["literal"]
    allowed_keys = {"destination", "encoding", "when_missing"}
    if not {"destination", "encoding"} <= set(mapping) or set(mapping) - allowed_keys:
        raise InstallError(f"{entry_id}: {token} must declare destination and encoding, or literal")
    uri, encoding = mapping["destination"], mapping["encoding"]
    if not isinstance(uri, str) or not isinstance(encoding, str):
        raise InstallError(f"{entry_id}: {token} destination and encoding must be strings")
    if encoding not in TEMPLATE_ENCODINGS:
        raise InstallError(f"{entry_id}: unsupported render placeholder encoding {encoding}")
    when_missing = mapping.get("when_missing")
    if encoding == "kitty-include-line" and when_missing != "omit":
        raise InstallError(f"{entry_id}: {token} kitty-include-line requires when_missing: omit")
    if encoding != "kitty-include-line" and when_missing is not None:
        raise InstallError(f"{entry_id}: {token} when_missing is only valid for kitty-include-line")
    destination = _destination(
        entry_id,
        uri,
        roots,
        manifest,
        allow_final_symlink=encoding == "kitty-include-line",
    )
    if encoding == "kitty-include-line":
        if destination.is_symlink() and not destination.exists():
            raise InstallError(f"{entry_id}: {token} include target is a dangling symlink: {uri}")
        if not destination.exists():
            return ""
        if not destination.is_file():
            raise InstallError(f"{entry_id}: {token} include target is not a regular file: {uri}")
        return f"include {rendered_path(destination)}"
    if encoding == "json-string":
        return json_string_content(rendered_path(destination))
    return rendered_path(destination)


def render_entry(entry: dict, profile: str, roots: dict[str, Path], manifest: dict) -> bytes:
    source = _source(entry)
    data = source.read_bytes()
    if entry["file_type"] == "maintained":
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InstallError(f"{entry['id']}: rendered source is not UTF-8: {exc}") from exc

    values = entry.get("profile_values", {})
    if values:
        if not isinstance(values, dict):
            raise InstallError(f"{entry['id']}: profile_values must be a mapping")
        profile_values = values.get(profile)
        if not isinstance(profile_values, dict):
            raise InstallError(f"{entry['id']}: no profile_values for {profile}")
        for key, value in profile_values.items():
            if not isinstance(value, str):
                raise InstallError(f"{entry['id']}: invalid rendered value {key}")
            token = f"@{key.upper()}@"
            if token not in text:
                raise InstallError(f"{entry['id']}: profile value {key} does not occur in its source")

            def replace_uri(match: re.Match[str]) -> str:
                reference = match.group(0)
                try:
                    return rendered_path(
                        _destination(entry["id"], reference, roots, manifest)
                    )
                except InstallError as exc:
                    fragment = launch_reference_fragment(value, reference)
                    raise InstallError(
                        f"{entry['id']}: unsafe XDG reference {fragment!r} "
                        f"in launch value {value!r}: {exc}"
                    ) from exc

            value = XDG_REFERENCE_RE.sub(replace_uri, value)
            text = text.replace(token, value)

    placeholders = entry.get("render_placeholders", {})
    if not isinstance(placeholders, dict):
        raise InstallError(f"invalid placeholder declarations for {entry['id']}")
    for token, spec in placeholders.items():
        mapping = placeholder_mapping(entry["id"], token, spec, profile)
        if token not in text:
            raise InstallError(f"{entry['id']}: placeholder {token} does not occur in its source")
        text = text.replace(token, render_placeholder(entry["id"], token, mapping, roots, manifest))
    unresolved = TOKEN_RE.findall(text)
    if unresolved:
        raise InstallError(f"unresolved rendered template tokens: {unresolved}")
    unresolved_reference = XDG_REFERENCE_RE.search(text)
    if unresolved_reference:
        raise InstallError(
            f"{entry['id']}: unresolved XDG destination reference in rendered output: "
            f"{unresolved_reference.group(0)}"
        )
    if "{{" in text or "}}" in text:
        raise InstallError(f"{entry['id']}: colour placeholders must be rendered by the theme renderer")
    return text.encode("utf-8")


def _theme_ready(manifest: dict, profile: str) -> set[str]:
    ready = set()
    for entry in theme.theme_output_entries(manifest):
        target = entry["profiles"].get(profile)
        if not isinstance(target, str) or not target:
            raise InstallError(f"{entry['id']}: no destination for profile {profile}")
        ready.add(target)
    return ready


def build_install_plan(profile: str, roots: dict[str, Path], manifest: dict) -> list[PlannedFile]:
    """Validate and render every installer file before any filesystem write."""
    entries = installer_entries(manifest, profile)
    planned_uris = {_target(entry, profile) for entry in entries}
    reference_targets = planned_uris | _theme_ready(manifest, profile)

    for entry in entries:
        values = entry.get("profile_values", {})
        if values and not isinstance(values, dict):
            raise InstallError(f"{entry['id']}: profile_values must be a mapping")
        placeholders = entry.get("render_placeholders", {})
        if not isinstance(placeholders, dict):
            raise InstallError(f"{entry['id']}: render_placeholders must be a mapping")
        for token, spec in placeholders.items():
            mapping = placeholder_mapping(entry["id"], token, spec, profile)
            if "literal" in mapping:
                continue
            encoding = mapping.get("encoding")
            destination = mapping.get("destination")
            if not isinstance(encoding, str):
                raise InstallError(f"{entry['id']}: {token} encoding must be a string")
            if encoding not in TEMPLATE_ENCODINGS:
                raise InstallError(f"{entry['id']}: unsupported render placeholder encoding {encoding}")
            if encoding in {"rofi-path", "kitty-path", "json-string"}:
                if not isinstance(destination, str) or destination not in reference_targets:
                    raise InstallError(
                        f"{entry['id']} placeholder {token} references an undeclared "
                        f"destination: {destination}"
                    )

    planned: list[PlannedFile] = []
    for entry in entries:
        uri = _target(entry, profile)
        destination = _destination(entry["id"], uri, roots, manifest)
        planned.append(
            PlannedFile(
                entry_id=entry["id"],
                uri=uri,
                destination=destination,
                content=render_entry(entry, profile, roots, manifest),
                mode=_mode(entry),
            )
        )

    for entry in entries:
        values = entry.get("profile_values", {})
        if not isinstance(values, dict):
            continue
        profile_values = values.get(profile, {})
        if not isinstance(profile_values, dict):
            continue
        for value in profile_values.values():
            for reference in XDG_REFERENCE_RE.findall(value):
                if reference not in planned_uris:
                    fragment = launch_reference_fragment(value, reference)
                    raise InstallError(
                        f"{entry['id']} launch value references a destination this installation "
                        f"does not create: {fragment!r} (full value: {value!r})"
                    )
    return planned


def classify_conflicts(plan: list[PlannedFile], *, force: bool) -> list[tuple[PlannedFile, str]]:
    """Return install/skip/overwrite actions, rejecting every conflict first."""
    actions: list[tuple[PlannedFile, str]] = []
    conflicts: list[str] = []
    for item in plan:
        destination = item.destination
        if destination.is_symlink():
            raise InstallError(f"refusing symlink destination: {destination}")
        if destination.exists() and not destination.is_file():
            raise InstallError(f"destination is not a regular file: {destination}")
        if not destination.exists():
            actions.append((item, "install"))
            continue
        try:
            current = destination.read_bytes()
        except OSError as exc:
            raise InstallError(f"cannot read destination {destination}: {exc}") from exc
        if current == item.content:
            actions.append((item, "skip"))
        elif force:
            actions.append((item, "overwrite"))
        else:
            conflicts.append(item.uri)
    if conflicts:
        raise InstallError(
            "destination conflicts: " + ", ".join(conflicts)
            + "; review the files or rerun with --force to overwrite declared targets",
        )
    return actions


def _environment(
    root: Path | None, env: dict[str, str] | None
) -> tuple[dict[str, Path], dict[str, str]]:
    if root is not None:
        roots = root_map(root)
        child_env = {
            "HOME": str(roots["xdg_config"].parent / "home"),
            "XDG_CONFIG_HOME": str(roots["xdg_config"]),
            "XDG_DATA_HOME": str(roots["xdg_data"]),
            "XDG_STATE_HOME": str(roots["xdg_state"]),
            "XDG_CACHE_HOME": str(roots["xdg_cache"]),
        }
        return roots, child_env
    child_env = dict(os.environ if env is None else env)
    return xdg_roots(child_env), child_env


def _theme_choice(
    profile: str,
    theme_name: str | None,
    wallpaper: Path | None,
    env: dict[str, str],
    manifest: dict,
) -> tuple[str, Path | None]:
    selection = theme.load_selection(env, manifest)
    selected_theme = theme_name or selection.get("theme") or "monochrome"
    selected_wallpaper = wallpaper
    if selected_theme == "material_you" and selected_wallpaper is None:
        stored = selection.get("wallpaper")
        if isinstance(stored, str) and stored:
            selected_wallpaper = Path(stored)
    return selected_theme, selected_wallpaper


def install(
    profile: str,
    *,
    theme_name: str | None = None,
    wallpaper: Path | None = None,
    root: Path | None = None,
    dry_run: bool = False,
    force: bool = False,
    env: dict[str, str] | None = None,
    manifest: dict | None = None,
) -> InstallResult:
    """Validate, conflict-check, and install one profile without persistent state."""
    if profile not in PROFILES:
        raise InstallError("profile must be coexist or standalone")
    manifest = load_manifest() if manifest is None else manifest
    roots, theme_env = _environment(root, env)
    plan = build_install_plan(profile, roots, manifest)
    selected_theme, selected_wallpaper = _theme_choice(
        profile, theme_name, wallpaper, theme_env, manifest
    )
    theme_outputs, theme_uris, selection_file, selection_data = theme.plan_theme(
        selected_theme,
        profile,
        selected_wallpaper,
        env=theme_env,
        manifest=manifest,
    )
    overlap = {item.uri for item in plan} & set(theme_uris.values())
    if overlap:
        raise InstallError(f"installer and theme outputs collide: {sorted(overlap)}")

    actions = classify_conflicts(plan, force=force)
    theme_paths = theme.apply_outputs(
        theme_outputs, uris=theme_uris, env=theme_env, dry_run=True
    )

    result = InstallResult(
        profile=profile,
        theme=selected_theme,
        selection=selection_file,
        files=[(item.destination, status) for item, status in actions],
        theme_files=theme_paths,
        dry_run=dry_run,
    )
    if dry_run:
        return result

    for item, status in actions:
        if status == "skip":
            continue
        try:
            atomic_write(item.destination, item.content, item.mode)
        except OSError as exc:
            raise InstallError(f"cannot write {item.destination}: {exc}") from exc
    theme.apply_outputs(theme_outputs, uris=theme_uris, env=theme_env)
    try:
        atomic_write(selection_file, selection_data, 0o644)
    except OSError as exc:
        raise InstallError(f"cannot write theme selection {selection_file}: {exc}") from exc
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--theme", choices=tuple(theme.THEMES), help="apply this theme instead of the existing selection")
    parser.add_argument("--wallpaper", type=Path, help="wallpaper for Material You")
    parser.add_argument("--root", type=Path, help="install under an alternate XDG root, e.g. /tmp/mango-test")
    parser.add_argument("--dry-run", action="store_true", help="validate and report without writing")
    parser.add_argument("--force", action="store_true", help="overwrite conflicting declared destinations")
    args = parser.parse_args()
    try:
        result = install(
            args.profile,
            theme_name=args.theme,
            wallpaper=args.wallpaper,
            root=args.root,
            dry_run=args.dry_run,
            force=args.force,
        )
    except (ConfigError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for path, status in result.files:
        print(f"{status.upper():9} {path}")
    for path in result.theme_files:
        print(f"THEME     {path}")
    print(f"SELECT    {result.selection} ({result.theme})")
    if result.dry_run:
        print("dry-run: no files written")
    else:
        print(f"installed profile {result.profile}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
