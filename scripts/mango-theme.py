#!/usr/bin/env python3
"""Validate and apply canonical Mango Dotfiles themes."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.theme import (
    ROOT, THEMES, ThemeError, apply_outputs, generated_outputs, load_palette,
    resolve_destination, rollback_transaction, run_matugen, xdg_roots,
)

SELECTION_URI = "xdg_state://mango-dotfiles/theme/selection.json"


def restored_theme() -> str | None:
    """Return the selected theme after rollback without making success conditional on it."""
    try:
        value = json.loads(resolve_destination(SELECTION_URI, xdg_roots()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    theme = value.get("theme") if isinstance(value, dict) else None
    return theme if isinstance(theme, str) and theme in THEMES else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="list supported themes")
    check = sub.add_parser("validate", help="validate a canonical palette file")
    check.add_argument("palette", type=Path)
    apply = sub.add_parser("apply", help="render and apply one theme")
    apply.add_argument("theme", choices=THEMES, nargs="?", default="monochrome")
    apply.add_argument("--wallpaper", type=Path, help="required for material_you")
    apply.add_argument("--profile", choices=("coexist", "standalone"), default="standalone")
    apply.add_argument("--dry-run", action="store_true")
    rollback = sub.add_parser("rollback", help="restore a committed theme transaction")
    rollback.add_argument("transaction_id", metavar="transaction-id")
    args = parser.parse_args()
    try:
        if args.command == "list":
            for slug, name in THEMES.items():
                print(f"{slug}\t{name}")
            return 0
        if args.command == "validate":
            palette = load_palette(args.palette)
            print(f"Valid schema v1 palette: {palette['theme']}")
            return 0
        if args.command == "rollback":
            transaction = rollback_transaction(args.transaction_id)
            print(f"Rolled back theme transaction {transaction['id']} (theme {transaction['theme']}, profile {transaction['profile']})")
            selected = restored_theme()
            if selected:
                print(f"Restored theme: {selected}")
            return 0
        if args.theme == "material_you":
            if not args.wallpaper:
                raise ThemeError("material_you requires --wallpaper /path/to/image")
            palette = run_matugen(args.wallpaper)
        else:
            if args.wallpaper:
                parser.error("--wallpaper is only valid for material_you")
            palette = load_palette(ROOT / "themes/palettes" / f"{args.theme}.toml")
        outputs, ownership, transactions, uris = generated_outputs(
            palette, args.profile,
            wallpaper_ref=args.wallpaper if args.theme == "material_you" else None,
        )
        paths = apply_outputs(outputs, ownership, transactions, uris=uris, theme=args.theme, profile=args.profile, dry_run=args.dry_run)
        for path in paths:
            print(("would write " if args.dry_run else "wrote ") + str(path))
        print(f"Theme {args.theme} rendered for {args.profile}" + (" (dry run)" if args.dry_run else ""))
        return 0
    except ThemeError as exc:
        print(f"mango-theme: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
