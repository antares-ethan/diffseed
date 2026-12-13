#!/usr/bin/env python3
"""Copy the self-contained skill without changing settings or installing dependencies."""
import argparse
from pathlib import Path
import shutil
import sys

SOURCE = Path(__file__).resolve().parent / "skills" / "diffseed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=("codex", "claude", "both"))
    parser.add_argument("--project", action="store_true",
                        help="Install for the current working directory instead of your user.")
    args = parser.parse_args()
    base = Path.cwd() if args.project else Path.home()
    folders = {"codex": ".agents", "claude": ".claude"}
    targets = [base / directory / "skills" / "diffseed" for host, directory in folders.items()
               if args.host in ("both", host)]
    for target in targets:
        if target.exists() or target.is_symlink():
            parser.error(f"Refusing to overwrite {target}. Move your existing copy first.")
    for target in targets:
        shutil.copytree(SOURCE, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
        print(f"Installed {target}")


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        sys.exit(f"Installation failed: {error}")
