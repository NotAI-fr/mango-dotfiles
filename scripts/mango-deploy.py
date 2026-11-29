#!/usr/bin/env python3
"""Temporary-root Mango file deployment prototype; never writes live XDG paths."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import stat
import sys
import tempfile
import uuid
from pathlib import Path, PurePosixPath

import yaml


REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "profiles" / "deployment-map.yaml"
GROUP = "mango_configuration"
URI_RE = re.compile(r"^(xdg_config|xdg_data|xdg_state|xdg_cache)://(.+)$")
TOKEN_RE = re.compile(r"@([A-Z][A-Z0-9_]*)@")


class DeployError(RuntimeError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_manifest(path: Path = MANIFEST) -> dict:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("entries"), list):
        raise DeployError("deployment manifest must contain an entries list")
    return value


def validate_uri(uri: str) -> tuple[str, PurePosixPath]:
    match = URI_RE.fullmatch(uri)
    if not match:
        raise DeployError(f"invalid XDG destination URI: {uri}")
    root_id, relative = match.groups()
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise DeployError(f"unsafe relative destination: {uri}")
    return root_id, path


def root_map(root: Path | None = None) -> dict[str, Path]:
    if root is not None:
        root = root.expanduser().resolve()
        return {
            "xdg_config": root / "config",
            "xdg_data": root / "data",
            "xdg_state": root / "state",
            "xdg_cache": root / "cache",
        }
    home = Path.home()
    return {
        "xdg_config": Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")).expanduser(),
        "xdg_data": Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")).expanduser(),
        "xdg_state": Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")).expanduser(),
        "xdg_cache": Path(os.environ.get("XDG_CACHE_HOME", home / ".cache")).expanduser(),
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


def checked_destination(uri: str, roots: dict[str, Path], manifest: dict | None = None) -> Path:
    manifest = manifest or load_manifest()
    root_id, relative = validate_uri(uri)
    if root_id != "xdg_config":
        raise DeployError(f"Mango config prototype only deploys XDG config files: {uri}")
    for protected in manifest.get("protected_destination_namespaces", []):
        _, protected_relative = validate_uri(protected)
        if relative == protected_relative or protected_relative in relative.parents:
            raise DeployError(f"protected configuration namespace: {uri}")
    root = roots[root_id].resolve()
    path = roots[root_id] / Path(*relative.parts)
    resolved = path.resolve(strict=False)
    if not is_under(resolved, root) or resolved == root:
        raise DeployError(f"destination escapes its XDG root: {uri}")
    cursor = path
    while cursor != roots[root_id] and cursor != cursor.parent:
        if cursor.is_symlink():
            raise DeployError(f"symlink destination path is not managed: {cursor}")
        cursor = cursor.parent
    return path


def mango_entries(manifest: dict, profile: str) -> list[dict]:
    entries = [e for e in manifest["entries"] if e.get("deployment_group") == GROUP]
    if not entries:
        raise DeployError(f"manifest has no {GROUP} entries")
    ids, sources, destinations = set(), set(), set()
    for entry in entries:
        required = {"id", "source", "file_type", "ownership", "expected_permissions", "user_mutable", "profiles"}
        missing = required - entry.keys()
        if missing:
            raise DeployError(f"{entry.get('id', '<unknown>')}: missing fields {sorted(missing)}")
        if entry["id"] in ids:
            raise DeployError(f"duplicate Mango entry id {entry['id']}")
        ids.add(entry["id"])
        if entry["source"] in sources:
            raise DeployError(f"duplicate Mango source {entry['source']}")
        sources.add(entry["source"])
        spec = entry["profiles"].get(profile)
        if not spec or spec.get("status") != "ready":
            raise DeployError(f"{entry['id']} is not ready for profile {profile}")
        uri = spec.get("destination")
        if uri in destinations:
            raise DeployError(f"duplicate Mango destination in {profile}: {uri}")
        destinations.add(uri)
        validate_uri(uri)
    return entries


def render_entry(entry: dict, profile: str, roots: dict[str, Path]) -> bytes:
    source = (REPO / entry["source"]).resolve()
    if not is_under(source, REPO.resolve()) or not source.is_file():
        raise DeployError(f"missing or unsafe source file: {entry['source']}")
    data = source.read_bytes()
    if entry["file_type"] == "maintained":
        return data
    if entry["id"] != "mango-profile-launch-include":
        raise DeployError(f"unsupported rendered Mango entry: {entry['id']}")
    text = data.decode("utf-8")
    values = entry.get("profile_values", {}).get(profile)
    if not isinstance(values, dict):
        raise DeployError(f"no launch values declared for profile {profile}")
    for key, value in values.items():
        if not isinstance(value, str):
            raise DeployError(f"invalid rendered value {key}")

        def replace_uri(match: re.Match[str]) -> str:
            resolved = resolve_uri(match.group(0), roots)
            return shlex.quote(str(resolved))

        value = re.sub(r"xdg_(?:config|data|state|cache)://[^\s]+", replace_uri, value)
        text = text.replace(f"@{key.upper()}@", value)
    unresolved = TOKEN_RE.findall(text)
    if unresolved:
        raise DeployError(f"unresolved launch template tokens: {unresolved}")
    return text.encode("utf-8")


def render_plan(manifest: dict, profile: str, roots: dict[str, Path]) -> list[tuple[dict, str, Path, bytes]]:
    plan = []
    for entry in mango_entries(manifest, profile):
        spec = entry["profiles"][profile]
        dest_uri = spec["destination"]
        dest = checked_destination(dest_uri, roots, manifest)
        content = render_entry(entry, profile, roots)
        plan.append((entry, dest_uri, dest, content))
    return plan


def ownership_location(roots: dict[str, Path], manifest: dict | None = None) -> Path:
    manifest = manifest or load_manifest()
    return resolve_uri(manifest["schema"]["ownership_record"], roots)


def transactions_location(roots: dict[str, Path], manifest: dict | None = None) -> Path:
    manifest = manifest or load_manifest()
    return resolve_uri(manifest["schema"]["backup_root"], roots)


def checked_state_path(uri: str, roots: dict[str, Path]) -> Path:
    root_id, _ = validate_uri(uri)
    if root_id != "xdg_state":
        raise DeployError(f"expected an XDG state URI: {uri}")
    root = roots[root_id].resolve()
    path = resolve_uri(uri, roots)
    resolved = path.resolve(strict=False)
    if not is_under(resolved, root) or resolved == root:
        raise DeployError(f"state path escapes XDG state root: {uri}")
    cursor = path
    while cursor != roots[root_id] and cursor != cursor.parent:
        if cursor.is_symlink():
            raise DeployError(f"symlink state path is not managed: {cursor}")
        cursor = cursor.parent
    return path


def load_ownership(path: Path) -> tuple[dict, bytes | None, int | None]:
    if not path.exists():
        return {"version": 1, "files": {}}, None, None
    if path.is_symlink() or not path.is_file():
        raise DeployError(f"unsafe ownership index: {path}")
    raw = path.read_bytes()
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DeployError(f"invalid ownership index: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("files"), dict):
        raise DeployError("ownership index has invalid structure")
    return value, raw, stat.S_IMODE(path.stat().st_mode)


def atomic_write(path: Path, data: bytes, mode: int) -> None:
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
