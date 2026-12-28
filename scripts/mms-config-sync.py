#!/usr/bin/env python3
import difflib
import fnmatch
import shutil
import sys
from pathlib import Path

ALLOWLIST = [
    "config/bettercombat/fallback_compatibility.json",
    "config/bettercombat/server.json5",
    "config/Stackable.json",
    "config/Stackable-late.json",
    "config/mms-restrict.json",
    "config/mms_compat/jobsplus_xp_cooldown.json",
    "config/mms_tweaks/log-silencer.txt",
]
GLOBS = [
    "basicweapons_materialpacks/*.zip",
]
DRIFT_SKIP = [
    "config/modpack_defaults/*",
    "config/spark/activity.json",
    "*.bak",
    "*.DS_Store",
]


def pack_files(pack):
    files = [Path(rel) for rel in ALLOWLIST]
    for pattern in GLOBS:
        files += sorted(p.relative_to(pack) for p in pack.glob(pattern))
    return files


def unsynced_drift(pack, server):
    synced = set(pack_files(pack))
    drift = []
    for src in sorted((pack / "config").rglob("*")):
        rel = src.relative_to(pack)
        if rel in synced or any(fnmatch.fnmatch(rel.as_posix(), p) for p in DRIFT_SKIP):
            continue
        dst = server / rel
        if src.is_file() and dst.is_file() and src.read_bytes() != dst.read_bytes():
            drift.append(rel)
    return drift


def show_diff(rel, src, dst):
    if dst.suffix == ".zip":
        print(f"  binary differs: {rel}")
        return
    old = dst.read_text(errors="replace").splitlines(keepends=True) if dst.exists() else []
    new = src.read_text(errors="replace").splitlines(keepends=True)
    sys.stdout.writelines(difflib.unified_diff(old, new, f"server/{rel}", f"pack/{rel}"))


def main():
    args = [a for a in sys.argv[1:] if a not in ("--dry-run", "-n")]
    dry = len(args) != len(sys.argv) - 1
    if len(args) not in (1, 2):
        print("usage: mms-config-sync.py <server_dir> [pack_dir] [--dry-run]", file=sys.stderr)
        return 2
    server = Path(args[0])
    pack = Path(args[1] if len(args) == 2 else Path(__file__).resolve().parent.parent) / "pack"
    if not server.is_dir():
        print(f"!! server folder not found: {server}", file=sys.stderr)
        return 1
    missing = 0
    changed = 0
    for rel in pack_files(pack):
        src = pack / rel
        dst = server / rel
        if not src.is_file():
            print(f"!! pack is missing {rel}", file=sys.stderr)
            missing += 1
            continue
        if dst.is_file() and dst.read_bytes() == src.read_bytes():
            continue
        changed += 1
        print(f"{'[dry-run] would update' if dry else 'update'} {rel}{'' if dst.exists() else ' (new)'}")
        show_diff(rel, src, dst)
        if dry:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            shutil.copy2(dst, dst.with_name(dst.name + ".bak"))
        shutil.copy2(src, dst)
    print(f"config sync: {changed} file(s) {'would change' if dry else 'updated'}, {missing} missing from pack")
    drift = unsynced_drift(pack, server)
    if drift:
        print(f"config drift: {len(drift)} other file(s) differ from the pack, left as they are:")
        for rel in drift:
            print(f"  {rel}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
