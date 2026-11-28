# Builds a Basic Weapons material pack from recoloured sprites and the iron item, model, recipe and attribute files.
import json
import re
import sys
import zipfile
from pathlib import Path

TYPES = ["club", "dagger", "glaive", "pike", "quarterstaff"]
PACK_META = {"pack": {"description": "MMS material weapons", "pack_format": 8}}


def main(jar, sprites, pack, material, ingot, stick, requires, stats):
    pack = Path(pack)
    sprites = Path(sprites)
    title = material.replace("_", " ").title()
    (pack / "custom_materials").mkdir(parents=True, exist_ok=True)
    (pack / "custom_materials" / f"{material}.json").write_text(json.dumps({"material_name": material, **stats}, indent=2) + "\n")
    (pack / "loading_requirements.json").write_text(json.dumps({"requires_mod": requires}, indent=2) + "\n")
    for side in ("assets", "data"):
        (pack / side).mkdir(exist_ok=True)
        (pack / side / "pack.mcmeta").write_text(json.dumps(PACK_META, indent=2) + "\n")
    textures = pack / "assets/basicweapons/textures/item"
    textures.mkdir(parents=True, exist_ok=True)
    lang = {}
    with zipfile.ZipFile(jar) as bw:
        names = set(bw.namelist())
        for kind in TYPES:
            for suffix in ("", "_held"):
                src = sprites / f"{material}_{kind}{suffix}.png"
                if src.exists():
                    (textures / src.name).write_bytes(src.read_bytes())
            lang[f"item.basicweapons.{material}_{kind}"] = f"{title} {kind.title()}"
            for name in sorted(names):
                stem = name.rsplit("/", 1)[-1]
                if not re.fullmatch(rf"iron_{kind}(_held|_variant|_farmersdelight)?\.json", stem):
                    continue
                if not re.match(r"(assets/basicweapons/(items|models/item)|data/basicweapons/(recipe|recipe/compat|weapon_attributes))/", name):
                    continue
                text = bw.read(name).decode()
                text = text.replace("minecraft:iron_ingot", ingot).replace("minecraft:stick", stick).replace("iron_", f"{material}_")
                out = pack / name.replace("iron_", f"{material}_")
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(text)
    lang_file = pack / "assets/basicweapons/lang/en_us.json"
    lang_file.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(lang_file.read_text()) if lang_file.exists() else {}
    lang_file.write_text(json.dumps({**existing, **lang}, indent=2) + "\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(*args[:7], json.loads(args[7]))
