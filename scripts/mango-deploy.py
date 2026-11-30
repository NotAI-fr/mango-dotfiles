#!/usr/bin/env python3
"""Temporary-root Mango and Waybar file deployment prototype; never writes live XDG paths."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.deploy_state import (  # noqa: E402
    DeployError,
    atomic_write,
    checked_state_path,
    is_under,
    load_manifest,
    load_ownership,
    resolve_uri,
    root_map,
    validate_uri,
)


REPO = Path(__file__).resolve().parents[1]
GROUP = "mango_configuration"
WAYBAR_GROUP = "waybar_configuration"
DEPLOYMENT_GROUPS = (GROUP, WAYBAR_GROUP)
TOKEN_RE = re.compile(r"@([A-Z][A-Z0-9_]*)@")
# One XDG reference grammar for launch-value substitution and planned-target checks.
# Quotes and whitespace end a reference, so author-written quoting is preserved. The
# empty form is matched too, then rejected by checked_destination instead of surviving.
XDG_REFERENCE_RE = re.compile(r"xdg_(?:config|data|state|cache)://[^\s'\"]*")
# Rendered paths are inserted unquoted into Rofi, Kitty and Mango syntax; reject anything else.
RENDERED_PATH_RE = re.compile(r"[A-Za-z0-9._/+-]+")
TEMPLATE_ENCODINGS = {"rofi-path", "kitty-path", "kitty-include-line", "json-string"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_destination(
    uri: str,
    roots: dict[str, Path],
    manifest: dict | None = None,
    *,
    allow_final_symlink: bool = False,
) -> Path:
    manifest = manifest or load_manifest()
    root_id, relative = validate_uri(uri)
    if root_id != "xdg_config":
        raise DeployError(f"deployment prototype only deploys XDG config files: {uri}")
    for protected in manifest.get("protected_destination_namespaces", []):
        _, protected_relative = validate_uri(protected)
        if relative == protected_relative or protected_relative in relative.parents:
            raise DeployError(f"protected configuration namespace: {uri}")
    root = roots[root_id].resolve()
    path = roots[root_id] / Path(*relative.parts)
    if allow_final_symlink:
        # Read-only includes may follow a final file symlink, including one into a
        # dotfiles checkout outside the XDG root. Ancestor symlinks stay rejected.
        parent = path.parent.resolve(strict=False)
        if not is_under(parent, root):
            raise DeployError(f"destination parent escapes its XDG root: {uri}")
    else:
        resolved = path.resolve(strict=False)
        if not is_under(resolved, root) or resolved == root:
            raise DeployError(f"destination escapes its XDG root: {uri}")
    cursor = path
    while cursor != roots[root_id] and cursor != cursor.parent:
        if cursor.is_symlink() and not (allow_final_symlink and cursor == path):
            raise DeployError(f"symlink destination path is not managed: {cursor}")
        cursor = cursor.parent
    return path


def rendered_path(path: Path) -> str:
    text = str(path)
    if not RENDERED_PATH_RE.fullmatch(text):
        raise DeployError(
            "path cannot be inserted safely into a Rofi, Kitty or Mango config "
            f"(allowed: letters, digits, '.', '_', '+', '-', '/'): {text!r}"
        )
    return text


def launch_reference_fragment(value: str, reference: str) -> str:
    """Return enough surrounding launch text to show a complete bad reference."""
    start = value.find(reference)
    if start < 0:
        return reference
    tail = value[start:]
    next_option = re.search(r"\s+(?=-{1,2}\S)", tail)
    return (tail[: next_option.start()] if next_option else tail).strip()


def rendered_reference_fragment(
    text: str, reference: str, start: int | None = None
) -> str:
    """Return the complete malformed XDG reference from its rendered config line."""
    if start is None:
        start = text.find(reference)
    if start < 0:
        return reference
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end < 0:
        line_end = len(text)
    line = text[line_start:line_end]
    offset = start - line_start
    opening_quote = line[offset - 1] if offset and line[offset - 1] in "'\"" else ""
    if opening_quote:
        scan = offset + len(reference)
        while True:
            closing = line.find(opening_quote, scan)
            if closing < 0:
                break
            following = line[closing + 1:closing + 2]
            if following in {"", " ", "\t", ";", "#", ","}:
                return line[offset:closing]
            scan = closing + 1
    fragment = line[offset:].strip()
    fragment = re.split(r"\s+#", fragment, maxsplit=1)[0].rstrip()
    if fragment.endswith(";"):
        fragment = fragment[:-1].rstrip()
    return fragment


def deployment_entries(manifest: dict, profile: str) -> list[dict]:
    entries = [e for e in manifest["entries"] if e.get("deployment_group") in DEPLOYMENT_GROUPS]
    if not entries:
        raise DeployError(f"manifest has no {GROUP} or {WAYBAR_GROUP} entries")
    for group in DEPLOYMENT_GROUPS:
        if not any(e.get("deployment_group") == group for e in manifest["entries"]):
            raise DeployError(f"manifest has no {group} entries")
    ids, sources, destinations = set(), set(), set()
    for entry in entries:
        required = {"id", "source", "file_type", "ownership", "expected_permissions", "user_mutable", "profiles"}
        missing = required - entry.keys()
        if missing:
            raise DeployError(f"{entry.get('id', '<unknown>')}: missing fields {sorted(missing)}")
        if entry["id"] in ids:
            raise DeployError(f"duplicate deployment entry id {entry['id']}")
        ids.add(entry["id"])
        if entry["source"] in sources:
            raise DeployError(f"duplicate deployment source {entry['source']}")
        sources.add(entry["source"])
        if entry["ownership"].get("record") != "installer-index":
            raise DeployError(f"{entry['id']} is not owned by the installer index")
        spec = entry["profiles"].get(profile)
        if not spec or spec.get("status") != "ready":
            raise DeployError(f"{entry['id']} is not ready for profile {profile}")
        uri = spec.get("destination")
        if uri in destinations:
            raise DeployError(f"duplicate deployment destination in {profile}: {uri}")
        destinations.add(uri)
        validate_uri(uri)
    return entries


def mango_entries(manifest: dict, profile: str) -> list[dict]:
    """Backward-compatible alias for the selected deployment entries."""
    return deployment_entries(manifest, profile)


def placeholder_mapping(entry_id: str, token: str, spec: dict, profile: str) -> dict:
    """Return a flat declaration or the declaration for one profile."""
    if not isinstance(spec, dict):
        raise DeployError(f"{entry_id}: invalid declaration for {token}")
    if any(key in spec for key in ("literal", "destination", "encoding", "when_missing")):
        return spec
    mapping = spec.get(profile)
    if not isinstance(mapping, dict):
        raise DeployError(f"{entry_id}: no {token} value for profile {profile}")
    return mapping


def json_string_content(value: str) -> str:
    """Encode content for a token that sits inside a JSON string literal."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def render_placeholder(entry_id: str, token: str, mapping: dict, roots: dict[str, Path], manifest: dict) -> str:
    if not isinstance(mapping, dict):
        raise DeployError(f"{entry_id}: {token} must map to a profile value")
    if "literal" in mapping:
        if set(mapping) != {"literal"} or not isinstance(mapping["literal"], str):
            raise DeployError(f"{entry_id}: {token} literal must be a string and cannot declare an encoding")
        return mapping["literal"]
    allowed_keys = {"destination", "encoding", "when_missing"}
    if not {"destination", "encoding"} <= set(mapping) or set(mapping) - allowed_keys:
        raise DeployError(f"{entry_id}: {token} must declare destination and encoding, or literal")
    uri, encoding = mapping["destination"], mapping["encoding"]
    if not isinstance(uri, str) or not isinstance(encoding, str):
        raise DeployError(f"{entry_id}: {token} destination and encoding must be strings")
    if encoding not in TEMPLATE_ENCODINGS:
        raise DeployError(f"{entry_id}: unsupported render placeholder encoding {encoding}")
    when_missing = mapping.get("when_missing")
    if encoding == "kitty-include-line" and when_missing != "omit":
        raise DeployError(f"{entry_id}: {token} kitty-include-line requires when_missing: omit")
    if encoding != "kitty-include-line" and when_missing is not None:
        raise DeployError(f"{entry_id}: {token} when_missing is only valid for kitty-include-line")
    destination = checked_destination(
        uri, roots, manifest, allow_final_symlink=encoding == "kitty-include-line"
    )
    if encoding == "kitty-include-line":
        # The user's Kitty config is read, never written. A final symlink to a
        # regular file is accepted; missing files yield no include line.
        if destination.is_symlink() and not destination.exists():
            raise DeployError(f"{entry_id}: {token} include target is a dangling symlink: {uri}")
        if not destination.exists():
            return ""
        if not destination.is_file():
            raise DeployError(f"{entry_id}: {token} include target is not a regular file: {uri}")
        return f"include {rendered_path(destination)}"
    if encoding == "json-string":
        return json_string_content(rendered_path(destination))
    return rendered_path(destination)


def render_entry(entry: dict, profile: str, roots: dict[str, Path], manifest: dict) -> bytes:
    manifest = manifest or load_manifest()
    source = (REPO / entry["source"]).resolve()
    if not is_under(source, REPO.resolve()) or not source.is_file():
        raise DeployError(f"missing or unsafe source file: {entry['source']}")
    data = source.read_bytes()
    if entry["file_type"] == "maintained":
        return data
    if entry["file_type"] != "rendered":
        raise DeployError(f"unsupported deployment file type: {entry['file_type']}")
    text = data.decode("utf-8")
    values = entry.get("profile_values", {}).get(profile)
    if values is not None:
        if not isinstance(values, dict):
            raise DeployError(f"invalid profile values for {entry['id']}")
        for key, value in values.items():
            if not isinstance(value, str):
                raise DeployError(f"invalid rendered value {key}")
            token = f"@{key.upper()}@"
            if token not in text:
                raise DeployError(f"{entry['id']}: profile value {key} does not occur in its source")

            def replace_uri(match: re.Match[str]) -> str:
                try:
                    return rendered_path(checked_destination(match.group(0), roots, manifest))
                except DeployError as exc:
                    fragment = launch_reference_fragment(value, match.group(0))
                    raise DeployError(
                        f"{entry['id']}: unsafe XDG reference {fragment!r} "
                        f"in launch value {value!r}: {exc}"
                    ) from exc

            value = XDG_REFERENCE_RE.sub(replace_uri, value)
            text = text.replace(token, value)
    placeholders = entry.get("render_placeholders", {})
    if not isinstance(placeholders, dict):
        raise DeployError(f"invalid placeholder declarations for {entry['id']}")
    for token, spec in placeholders.items():
        mapping = placeholder_mapping(entry["id"], token, spec, profile)
        if token not in text:
            raise DeployError(f"{entry['id']}: placeholder {token} does not occur in its source")
        text = text.replace(token, render_placeholder(entry["id"], token, mapping, roots, manifest))
    unresolved = TOKEN_RE.findall(text)
    if unresolved:
        raise DeployError(f"unresolved rendered template tokens: {unresolved}")
    unresolved_reference = XDG_REFERENCE_RE.search(text)
    if unresolved_reference:
        reference = unresolved_reference.group(0)
        fragment = rendered_reference_fragment(text, reference, unresolved_reference.start())
        raise DeployError(
            f"{entry['id']}: unresolved XDG destination reference in rendered output: {fragment}"
        )
    if "{{" in text or "}}" in text:
        raise DeployError(f"{entry['id']}: colour placeholders must be rendered by the theme renderer")
    return text.encode("utf-8")


def render_plan(manifest: dict, profile: str, roots: dict[str, Path]) -> list[tuple[dict, str, Path, bytes]]:
    entries = deployment_entries(manifest, profile)
    planned_installer = {
        entry["profiles"][profile]["destination"] for entry in entries
    }
    # Placeholder paths may point at installer outputs or theme-owned generated
    # files, but each reference must still be a ready output from one manager.
    theme_ready = {
        entry["profiles"][profile]["destination"]
        for entry in manifest["entries"]
        if entry.get("ownership", {}).get("record") == "theme-index"
        and entry.get("profiles", {}).get(profile, {}).get("status") == "ready"
        and entry.get("profiles", {}).get(profile, {}).get("destination")
    }
    reference_targets = planned_installer | theme_ready
    for entry in entries:
        values = entry.get("profile_values", {}).get(profile, {})
        if not isinstance(values, dict):
            raise DeployError(f"invalid profile values for {entry['id']}")
        placeholders = entry.get("render_placeholders", {})
        if not isinstance(placeholders, dict):
            raise DeployError(f"invalid placeholder declarations for {entry['id']}")
        for token, spec in placeholders.items():
            mapping = placeholder_mapping(entry["id"], token, spec, profile)
            if "literal" in mapping:
                continue
            encoding = mapping.get("encoding")
            destination = mapping.get("destination")
            if not isinstance(encoding, str):
                raise DeployError(f"{entry['id']}: {token} encoding must be a string")
            if encoding not in TEMPLATE_ENCODINGS:
                raise DeployError(f"{entry['id']}: unsupported render placeholder encoding {encoding}")
            if encoding in {"rofi-path", "kitty-path", "json-string"}:
                if not isinstance(destination, str) or destination not in reference_targets:
                    raise DeployError(
                        f"{entry['id']} placeholder {token} references an undeclared or "
                        f"unready destination: {destination}"
                    )
    plan = []
    for entry in entries:
        spec = entry["profiles"][profile]
        dest_uri = spec["destination"]
        dest = checked_destination(dest_uri, roots, manifest)
        content = render_entry(entry, profile, roots, manifest)
        plan.append((entry, dest_uri, dest, content))
    planned = {uri for _, uri, _, _ in plan}
    for entry in entries:
        values = entry.get("profile_values", {}).get(profile, {})
        for value in values.values():
            for reference in XDG_REFERENCE_RE.findall(value):
                if reference not in planned:
                    fragment = launch_reference_fragment(value, reference)
                    raise DeployError(
                        f"{entry['id']} launch value references a destination this deployment "
                        f"does not create: {fragment!r} (full value: {value!r})"
                    )
    return plan


def ensure_sandbox(root: Path) -> Path:
    temp_root = Path(tempfile.gettempdir()).resolve()
    resolved = root.expanduser().resolve()
    if resolved == temp_root or not is_under(resolved, temp_root):
        raise DeployError("apply/rollback root must be a dedicated child of the system temporary directory")
    if resolved == Path.home().resolve() or is_under(resolved, Path.home().resolve()):
        raise DeployError("refusing any deployment root inside the user's home directory")
    return resolved


def apply_plan(profile: str, root: Path, replace_conflicts: bool = False) -> str:
    root = ensure_sandbox(root)
    manifest = load_manifest()
    roots = root_map(root)
    plan = render_plan(manifest, profile, roots)
    ownership_path = checked_state_path(manifest["schema"]["ownership_record"], roots)
    previous_ownership, ownership_bytes, ownership_mode = load_ownership(ownership_path)
    owned_files = previous_ownership["files"]

    # Complete all conflict and symlink checks before creating a transaction or writing.
    for entry, uri, dest, content in plan:
        current = owned_files.get(uri)
        if dest.is_symlink():
            raise DeployError(f"refusing symlink destination: {dest}")
        if dest.exists() and not dest.is_file():
            raise DeployError(f"destination is not a regular file: {dest}")
        if dest.exists():
            current_hash = sha256(dest.read_bytes())
            expected = current.get("sha256") if current else None
            if expected != current_hash and not replace_conflicts:
                kind = "user-modified managed file" if current else "unowned destination conflict"
                raise DeployError(f"{kind}: {uri}; review and rerun with --replace-conflicts to snapshot before replacement")

    txid = uuid.uuid4().hex
    txroot = checked_state_path(manifest["schema"]["backup_root"], roots)
    txroot.mkdir(parents=True, exist_ok=True, mode=0o700)
    txdir = txroot / txid
    txdir.mkdir(mode=0o700, exist_ok=False)
    (txdir / "files").mkdir(mode=0o700)
    if ownership_bytes is not None:
        atomic_write(txdir / "ownership.before", ownership_bytes, 0o600)
    tx_files = []
    for entry, uri, dest, content in plan:
        existed = dest.exists()
        backup_name = None
        old_mode = None
        old_hash = None
        if existed:
            backup_name = f"{entry['id']}.before"
            old_bytes = dest.read_bytes()
            atomic_write(txdir / "files" / backup_name, old_bytes, 0o600)
            old_mode = stat.S_IMODE(dest.stat().st_mode)
            old_hash = sha256(old_bytes)
        tx_files.append({
            "id": entry["id"], "destination": uri, "existed": existed,
            "backup": backup_name, "previous_mode": old_mode,
            "previous_sha256": old_hash, "deployed_sha256": sha256(content),
        })
    transaction = {
        "version": 1, "id": txid, "profile": profile, "status": "prepared",
        "files": tx_files, "previous_ownership_sha256": sha256(ownership_bytes) if ownership_bytes is not None else None,
        "previous_ownership_mode": ownership_mode,
    }
    atomic_write(txdir / "transaction.json", (json.dumps(transaction, indent=2) + "\n").encode(), 0o600)

    new_ownership = json.loads(json.dumps(previous_ownership))
    try:
        for entry, uri, dest, content in plan:
            mode = int(entry["expected_permissions"], 8)
            atomic_write(dest, content, mode)
            new_ownership["files"][uri] = {
                "entry_id": entry["id"], "source": entry["source"], "profile": profile,
                "sha256": sha256(content), "mode": f"{mode:04o}", "transaction": txid,
            }
        owner_bytes = (json.dumps(new_ownership, indent=2, sort_keys=True) + "\n").encode()
        transaction["committed_ownership_sha256"] = sha256(owner_bytes)
        atomic_write(txdir / "transaction.json", (json.dumps(transaction, indent=2) + "\n").encode(), 0o600)
        ownership_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        atomic_write(ownership_path, owner_bytes, 0o600)
        transaction["status"] = "committed"
        atomic_write(txdir / "transaction.json", (json.dumps(transaction, indent=2) + "\n").encode(), 0o600)
    except Exception:
        restore_transaction(txdir, roots, allow_prepared=True)
        raise
    return txid


def restore_transaction(txdir: Path, roots: dict[str, Path], allow_prepared: bool = False) -> None:
    manifest = load_manifest()
    meta_path = txdir / "transaction.json"
    transaction = json.loads(meta_path.read_text(encoding="utf-8"))
    if transaction["status"] != "committed" and not allow_prepared:
        raise DeployError("only a committed transaction can be rolled back")
    owner_path = checked_state_path(manifest["schema"]["ownership_record"], roots)
    _, current_owner_bytes, _ = load_ownership(owner_path)
    current_owner_hash = sha256(current_owner_bytes) if current_owner_bytes is not None else None
    allowed_owner_hashes = {transaction.get("committed_ownership_sha256"), transaction.get("previous_ownership_sha256")}
    if current_owner_hash not in allowed_owner_hashes:
        raise DeployError("ownership index changed since this transaction; refusing inexact rollback")

    # Check every current destination first to avoid partially rolling back user edits.
    resolved = []
    for item in transaction["files"]:
        dest = checked_destination(item["destination"], roots, manifest)
        if dest.is_symlink():
            raise DeployError(f"refusing rollback through symlink: {dest}")
        exists = dest.exists()
        current_hash = sha256(dest.read_bytes()) if exists and dest.is_file() else None
        if exists and not dest.is_file():
            raise DeployError(f"rollback destination is not a regular file: {dest}")
        if item["existed"]:
            if current_hash not in {item["deployed_sha256"], item["previous_sha256"]}:
                raise DeployError(f"destination changed after transaction: {item['destination']}")
        elif exists and current_hash != item["deployed_sha256"]:
            raise DeployError(f"new destination changed after transaction: {item['destination']}")
        resolved.append((item, dest, current_hash))

    for item, dest, current_hash in resolved:
        if item["existed"]:
            if current_hash == item["deployed_sha256"]:
                backup = txdir / "files" / item["backup"]
                atomic_write(dest, backup.read_bytes(), item["previous_mode"])
        elif current_hash == item["deployed_sha256"]:
            dest.unlink()

    backup_owner = txdir / "ownership.before"
    if backup_owner.exists():
        atomic_write(owner_path, backup_owner.read_bytes(), transaction.get("previous_ownership_mode") or 0o600)
    elif owner_path.exists():
        owner_path.unlink()
    transaction["status"] = "rolled-back"
    atomic_write(meta_path, (json.dumps(transaction, indent=2) + "\n").encode(), 0o600)


def make_plan(profile: str, root: Path | None) -> list[tuple[dict, str, Path, bytes]]:
    return render_plan(load_manifest(), profile, root_map(root))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "apply", "rollback"):
        cmd = sub.add_parser(action)
        cmd.add_argument("--profile", choices=("coexist", "standalone"), default="coexist")
        cmd.add_argument("--root", type=Path, help="dedicated temporary-root XDG sandbox")
        if action == "apply":
            cmd.add_argument("--dry-run", action="store_true", help="show operations without writing")
            cmd.add_argument("--replace-conflicts", action="store_true", help="snapshot then replace conflicts in this temporary sandbox")
        if action == "rollback":
            cmd.add_argument("--transaction", required=True)
    args = parser.parse_args()
    try:
        if args.action == "plan" or (args.action == "apply" and args.dry_run):
            roots = root_map(args.root)
            plan = make_plan(args.profile, args.root)
            for entry, uri, dest, content in plan:
                print(f"COPY {entry['source']} -> {uri} ({len(content)} bytes, {entry['expected_permissions']})")
                if args.root:
                    print(f"  resolved: {dest}")
            print("dry-run: no files written")
            return 0
        if args.root is None:
            raise DeployError("mutating operations require --root inside the system temporary directory; live deployment is disabled")
        root = ensure_sandbox(args.root)
        roots = root_map(root)
        if args.action == "apply":
            txid = apply_plan(args.profile, root, args.replace_conflicts)
            print(f"deployed Mango config into temporary root; transaction={txid}")
            return 0
        manifest = load_manifest()
        txroot = checked_state_path(manifest["schema"]["backup_root"], roots)
        if not re.fullmatch(r"[0-9a-f]{32}", args.transaction):
            raise DeployError("invalid transaction id")
        txdir = txroot / args.transaction
        if not txdir.is_dir() or txdir.parent != txroot:
            raise DeployError(f"transaction not found in sandbox: {args.transaction}")
        restore_transaction(txdir, roots)
        print(f"rolled back transaction {args.transaction}")
        return 0
    except (DeployError, OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
