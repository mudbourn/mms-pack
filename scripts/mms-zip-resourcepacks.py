#!/usr/bin/env python3
"""Zip each folder in pack/resourcepacks/ into <name>.zip and remove the folder.

With --material, zips Basic Weapons material packs in pack/basicweapons_materialpacks/
instead. Basic Weapons extracts zipped packs itself at startup (zip root = pack root).

Shipping packs as zips keeps packwiz's index small: one entry per pack instead
of one per texture, which is most of what the client updater spends its time on.

Zips are deterministic (sorted entries, fixed timestamps), so rezipping an
unchanged folder gives the same bytes and packwiz sees no change.

Usage: mms-zip-resourcepacks.py [--material] [PACK_NAME ...]   (default: every folder)
"""
import shutil
import sys
import zipfile
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent / "pack"
ROOT = PACK / "resourcepacks"
MARKER = "pack.mcmeta"
SKIP = {".DS_Store"}
STAMP = (1980, 1, 1, 0, 0, 0)


def zip_pack(folder: Path) -> Path:
    if not (folder / MARKER).is_file():
        sys.exit(f"!! {folder.name}: no {MARKER} at its top level")
    out = folder.with_name(folder.name + ".zip")
    tmp = out.with_suffix(".zip.tmp")
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.name not in SKIP)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            info = zipfile.ZipInfo(p.relative_to(folder).as_posix(), STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, p.read_bytes())
    tmp.replace(out)
    shutil.rmtree(folder)
    return out


def main(names):
    folders = [ROOT / n for n in names] if names else sorted(p for p in ROOT.iterdir() if p.is_dir())
    for f in folders:
        if not f.is_dir():
            sys.exit(f"!! no folder {f}")
        out = zip_pack(f)
        print(f"{out.name}  {out.stat().st_size // 1024} KiB  ({f.name}/ removed)")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--material"]:
        args = args[1:]
        ROOT = PACK / "basicweapons_materialpacks"
        MARKER = "loading_requirements.json"
    main(args)
