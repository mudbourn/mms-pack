# Draws a map of every seed bag: the original item sprite, the plant it stands for, and the bag.
# Covers the base Vanilla Seed Bags pack and the bags made by make_seed_bags.py.
#
# Usage: python seed_bag_map.py [--bags DIR] [--out map.png]
# --bags is the --out folder of make_seed_bags.py.
import argparse
import io
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

import make_seed_bags as m

# Bags shipped by the base pack: item id -> (jar key, plant texture).
# Its carrot, potato and onion bags are left out of the MMS pack: 9 of each craft a
# Farmer's Delight crate, which makes no sense for bags. See DROPPED_BASE.
BASE = {
    "minecraft:wheat_seeds": (None, "item/wheat"),
    "minecraft:beetroot_seeds": (None, "item/beetroot"),
    "minecraft:melon_seeds": (None, "item/melon_slice"),
    "minecraft:pumpkin_seeds": (None, "block/pumpkin_side"),
    "minecraft:nether_wart": (None, "item/nether_wart"),
    "farmersdelight:cabbage_seeds": ("FarmersDelight-*.jar", "item/cabbage"),
    "farmersdelight:tomato_seeds": ("FarmersDelight-*.jar", "item/tomato"),
    "farmersdelight:rice": ("FarmersDelight-*.jar", "item/rice_panicle"),
}

DROPPED_BASE = [
    "assets/minecraft/textures/item/carrot.png",
    "assets/minecraft/textures/item/potato.png",
    "assets/farmersdelight/textures/item/onion.png",
]

# New bags whose label is not a shrunk sprite: item id -> (jar key, plant texture).
SPECIAL_PLANTS = {
    "aerialhell:glowing_stick_fruit": ("aerialhell-*.jar", "item/glowing_stick_fruit"),
    "biomeswevegone:pale_pumpkin_seeds": ("Oh-The-Biomes-Weve-Gone-*.jar", "block/pale_pumpkin_side"),
}

SCALE = 4
TILE = 16 * SCALE
GAP = 6
TEXT_H = 14
COLS = 4
BG = (48, 48, 48, 255)
SLOT = (64, 64, 64, 255)


class Jars:
    def __init__(self, mods):
        self.mods, self.open = mods, {}

    def read(self, pattern, path):
        jar = m.find_jar(self.mods, pattern)
        if jar not in self.open:
            self.open[jar] = zipfile.ZipFile(jar)
        try:
            img = Image.open(io.BytesIO(self.open[jar].read(path))).convert("RGBA")
        except KeyError:
            return None
        return img.crop((0, 0, img.width, img.width))  # first frame of animated sprites


def entries(jars, base_zip, bags):
    """Yield (item id, original, plant, bag) for every bag."""
    def tex(pattern, ns, path):
        return jars.read(pattern, f"assets/{ns}/textures/{path}.png")

    for key, (pattern, plant) in BASE.items():
        ns, item = key.split(":")
        bag = Image.open(io.BytesIO(base_zip.read(f"assets/{ns}/textures/item/{item}.png"))).convert("RGBA")
        yield key, tex(pattern, ns, f"item/{item}"), tex(pattern, ns, plant), bag

    plants = {f"{ns}:{item}": (pattern, src)
              for pattern, spaces in m.TARGETS.items()
              for ns, items in spaces.items() for item, src in items.items()}
    plants.update(SPECIAL_PLANTS)
    for key, (pattern, plant) in plants.items():
        ns, item = key.split(":")
        bag_path = bags / f"assets/{ns}/textures/item/{item}.png"
        bag = Image.open(bag_path).convert("RGBA") if bag_path.exists() else None
        yield key, tex(pattern, ns, f"item/{item}"), tex(pattern, ns, plant), bag


def draw(rows, title_new_at):
    cell_w = 3 * TILE + 4 * GAP
    cell_h = TILE + TEXT_H + 2 * GAP
    n_rows = (len(rows) + COLS - 1) // COLS
    sheet = Image.new("RGBA", (COLS * cell_w, n_rows * cell_h + 20), BG)
    d = ImageDraw.Draw(sheet)
    d.text((GAP, 4), "original  |  plant  |  bag        (first "
           f"{title_new_at} are from the base pack)", fill=(220, 220, 220, 255))
    for i, (key, *imgs) in enumerate(rows):
        x0 = (i % COLS) * cell_w
        y0 = (i // COLS) * cell_h + 20
        for j, img in enumerate(imgs):
            x = x0 + GAP + j * (TILE + GAP)
            d.rectangle([x, y0 + GAP, x + TILE - 1, y0 + GAP + TILE - 1], fill=SLOT)
            if img is not None:
                big = img.resize((img.width * SCALE, img.height * SCALE), Image.NEAREST)
                if big.size != (TILE, TILE):
                    big = big.resize((TILE, TILE), Image.NEAREST)
                sheet.alpha_composite(big, (x, y0 + GAP))
            else:
                d.text((x + 4, y0 + GAP + TILE // 2 - 5), "none", fill=(200, 90, 90, 255))
        colour = (200, 200, 200, 255) if i < title_new_at else (150, 220, 150, 255)
        d.text((x0 + GAP, y0 + GAP + TILE + 2), key, fill=colour)
    return sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mods", type=Path, default=m.MODS)
    ap.add_argument("--base", type=Path, default=m.BASE_PACK)
    ap.add_argument("--bags", type=Path, default=m.HERE / "out")
    ap.add_argument("--out", type=Path, default=m.HERE / "map.png")
    args = ap.parse_args()

    jars = Jars(args.mods)
    with zipfile.ZipFile(args.base) as base_zip:
        rows = list(entries(jars, base_zip, args.bags))
    for key, orig, plant, bag in rows:
        if orig is None or plant is None or bag is None:
            print(f"incomplete: {key} original={orig is not None} plant={plant is not None} bag={bag is not None}")
    draw(rows, len(BASE)).save(args.out)
    print(f"{len(rows)} bags -> {args.out}")


if __name__ == "__main__":
    main()
