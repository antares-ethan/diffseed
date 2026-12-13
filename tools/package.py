#!/usr/bin/env python3
"""Build a ZIP and standalone bilingual demos using only the bundled example."""
import argparse
import hashlib
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
NAME = "diffseed"
SOURCE = ROOT / "skills" / NAME
RUNTIME = (
    "SKILL.md",
    "agents/openai.yaml",
    "references/commands.md",
    "assets/report.html",
    "scripts/diffseed.py",
    "scripts/worker.mjs",
    "scripts/worker.py",
    "assets/inputs.json",
    "assets/old.mjs",
    "assets/new.mjs",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist", help="New output directory")
    args = parser.parse_args()
    cli = SOURCE / "scripts" / (NAME + ".py")
    version = run([sys.executable, str(cli), "--version"], check=True, stdout=-1,
                  text=True).stdout.strip()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        bundle = work / f"{NAME}-{version}.zip"
        with ZipFile(bundle, "x") as archive:
            for rel in RUNTIME + ("LICENSE",):
                path = ROOT / rel if rel == "LICENSE" else SOURCE / rel
                if path.is_symlink() or ROOT not in path.resolve().parents:
                    raise ValueError("Unexpected archive input")
                info = ZipInfo(NAME + "/" + rel, date_time=(2026, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                info.compress_type = ZIP_DEFLATED
                archive.writestr(info, path.read_bytes())
        with ZipFile(bundle) as archive:
            if archive.testzip() is not None:
                raise ValueError("ZIP integrity check failed")
            archive.extractall(work)
        packed = work / NAME / "scripts" / cli.name
        outputs = {bundle.name: bundle.read_bytes()}
        for lang in ("en", "zh"):
            demo = work / ("example-" + lang)
            run([sys.executable, str(packed), "demo", "--lang", lang, "--out", str(demo)], check=True)
            page = (demo / "index.html").read_bytes()
            if b"@@DATA@@" in page or str(work).encode() in page or str(ROOT).encode() in page:
                raise ValueError("Incomplete or path-dependent demo")
            outputs[f"{NAME}-demo-{lang}.html"] = page
        args.out.mkdir(parents=True)
        lines = []
        for name, data in outputs.items():
            (args.out / name).write_bytes(data)
            lines.append(hashlib.sha256(data).hexdigest() + "  " + name)
        checksums = "\n".join(lines) + "\n"
        (args.out / "SHA256SUMS").write_bytes(checksums.encode("ascii"))
        print(checksums, end="")


if __name__ == "__main__":
    main()
