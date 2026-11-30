#!/usr/bin/env python3
"""Validate and apply canonical Mango Dotfiles themes."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.theme import (
    ROOT, THEMES, ThemeError, apply_theme, load_palette, load_selection,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="list supported themes")
    check = sub.add_parser("validate", help="validate a canonical palette file")
    check.add_argument("palette", type=Path)
    apply = sub.add_parser("apply", help="render and apply one theme")
    apply.add_argument("theme", choices=THEMES, nargs="?")
    apply.add_argument("--wallpaper", type=Path, help="required for material_you")
    apply.add_argument("--profile", choices=("coexist", "standalone"))
    apply.add_argument("--dry-run", action="store_true")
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

        selection = load_selection()
        selected_theme = args.theme or selection.get("theme") or "monochrome"
        profile = args.profile or selection.get("profile")
        if not profile:
            raise ThemeError("--profile is required until a theme selection exists")

        wallpaper = args.wallpaper
        if selected_theme == "material_you":
            if wallpaper is None and selection.get("wallpaper"):
                wallpaper = Path(selection["wallpaper"])
            if wallpaper is None:
                raise ThemeError("material_you requires --wallpaper /path/to/image")
        elif wallpaper is not None:
            raise ThemeError("--wallpaper is only valid for material_you")

        paths, selected_file = apply_theme(
            selected_theme, profile, wallpaper, dry_run=args.dry_run,
        )
        for path in paths:
            print(("would write " if args.dry_run else "wrote ") + str(path))
        print(f"Theme {selected_theme} rendered for {profile}" + (" (dry run)" if args.dry_run else ""))
        if not args.dry_run:
            print(f"Selected theme written to {selected_file}")
        return 0
    except ThemeError as exc:
        print(f"mango-theme: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
