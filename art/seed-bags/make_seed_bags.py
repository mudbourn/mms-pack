# Builds seed bag sprites for modded and vanilla plantables, matching the Vanilla Seed Bags pack.
# Each source sprite is shrunk into the 6x6 label window of template.png. Sprites that come out
# thin are drawn smaller and stacked a few times so the bag reads as a pile of seeds.
#
# Usage: python make_seed_bags.py [--mods DIR] [--out DIR]
# Writes assets/<namespace>/textures/item/<item>.png under --out and a contact sheet preview.png.
import argparse
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
TEMPLATE = HERE / "template.png"
PRISM = Path.home() / "Library/Application Support/PrismLauncher"
MODS = PRISM / "instances/mms-live/minecraft/mods"
VANILLA = PRISM / "libraries/com/mojang/minecraft/26.3/minecraft-26.3-client.jar"

# Label window inside the template: top-left corner and size.
WIN_X, WIN_Y, WIN = 3, 7, 6

# Share of the window that must be filled before a sprite stops counting as thin.
THIN_FILL = 0.4

# Share of a source block that must be opaque for its label pixel to be drawn.
COVER = 0.45

# Sprites at least this close to square are stretched to fill the label.
SQUARE = 0.8

# jar glob in the mods folder (None for the vanilla client jar) -> namespace ->
# {planted item that becomes a bag: texture of the crop shown on the label}.
# The label shows the plant itself, like the base pack, not its seeds.
TARGETS = {
    "rusticdelight-*.jar": {"rusticdelight": {
        "bell_pepper_seeds": "item/bell_pepper_red",
        "dark_bell_pepper_seeds": "item/bell_pepper_purple",
        "pale_bell_pepper_seeds": "item/bell_pepper_white",
        "cotton_seeds": "item/cotton_boll",
        "coffee_beans": "item/coffee_beans",
    }},
    "aerialhell-*.jar": {"aerialhell": {
        "stellar_wheat_seeds": "item/stellar_wheat",
        "aerial_berry_seeds": "item/aerial_berry",
        "vibrant_aerial_berry_seeds": "item/vibrant_aerial_berry",
        "blue_meanie_spores": "item/blue_meanie_cap",
    }},
    "Oh-The-Biomes-Weve-Gone-*.jar": {"biomeswevegone": {
        "oddion_bulb": "item/oddion_bulb",
        "white_puffball_spores": "item/white_puffball_cap",
        "blueberries": "item/blueberries",
    }},
    "fish_of_thieves-*.jar": {"fishofthieves": {
        "pineapple_seeds": "item/pineapple",
        "pomegranate_seeds": "item/pomegranate",
    }},
    None: {"minecraft": {
        "torchflower_seeds": "block/torchflower",
        "pitcher_pod": "item/pitcher_plant",
        "sweet_berries": "item/sweet_berries",
        "glow_berries": "item/glow_berries",
        "cocoa_beans": "item/cocoa_beans",
    }},
}

# Bags made by recolouring a finished bag from the base pack instead of shrinking a sprite.
# planted item id -> (base pack texture, {old colour: new colour}).
BASE_PACK = Path.home() / "Downloads/Miscellaneous/Vanilla Seed Bags.zip"
RECOLOURS = {
    "biomeswevegone:pale_pumpkin_seeds": (
        "assets/minecraft/textures/item/pumpkin_seeds.png",
        {  # pumpkin oranges, dark to light -> pale pumpkin greys from pale_pumpkin_side
            "7e3d0e": "817a75", "a0560b": "a39c94", "c46f14": "aea79f",
            "e38a1d": "c8bfb6", "e3a64b": "e8ded3",
        },
    ),
}

# Hand-drawn 6x6 labels for sprites that do not survive shrinking. Colours come from the
# item's own sprite; "." is transparent.
DRAWN = {
    "aerialhell:glowing_stick_fruit": (
        [
            "BA....",
            "AHC...",
            "CFKC..",
            ".CVRC.",
            "..CSUC",
            "...CC.",
        ],
        {"A": "045e90", "B": "004b76", "C": "1f340f", "H": "8dcf55", "K": "76c237",
         "F": "619f2d", "R": "82cb46", "V": "70b934", "U": "81ca44", "S": "599329"},
    ),
}


def drawn_label(rows, colours) -> Image.Image:
    img = Image.new("RGBA", (WIN, WIN))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                img.putpixel((x, y), (*bytes.fromhex(colours[ch]), 255))
    return img


def recolour(base: zipfile.ZipFile, path: str, swaps: dict) -> Image.Image:
    with base.open(path) as f:
        img = Image.open(f).convert("RGBA")
    table = {bytes.fromhex(a): tuple(bytes.fromhex(b)) for a, b in swaps.items()}
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            new = table.get(bytes((r, g, b)))
            if new:
                px[x, y] = (*new, a)
    return img


def find_jar(mods: Path, pattern):
    if pattern is None:
        return VANILLA
    hits = sorted(mods.glob(pattern))
    if not hits:
        raise SystemExit(f"no jar matches {pattern} in {mods}")
    return hits[-1]


def trim(img: Image.Image) -> Image.Image:
    box = img.getchannel("A").getbbox()
    return img.crop(box) if box else img


def shrink(img: Image.Image, size: int) -> Image.Image:
    """Fit img into size x size with hard pixel edges. Near-square sprites fill the whole
    square, so their columns split evenly instead of leaning to one side."""
    w, h = img.size
    if min(w, h) / max(w, h) >= SQUARE and max(w, h) > size:
        nw = nh = size
    else:
        scale = min(size / w, size / h, 1.0)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    # Each output pixel takes the most common opaque colour of its source block, so the sprite
    # keeps its own palette instead of blending into muddy averages. Darker colours win ties,
    # which keeps outlines.
    src = img.load()
    small = Image.new("RGBA", (nw, nh))
    px = small.load()
    for y in range(nh):
        for x in range(nw):
            x0, x1 = x * w // nw, max(x * w // nw + 1, (x + 1) * w // nw)
            y0, y1 = y * h // nh, max(y * h // nh + 1, (y + 1) * h // nh)
            counts = {}
            for sy in range(y0, y1):
                for sx in range(x0, x1):
                    p = src[sx, sy]
                    if p[3] >= 128:
                        counts[p[:3]] = counts.get(p[:3], 0) + 1
            area = (x1 - x0) * (y1 - y0)
            if counts and sum(counts.values()) / area >= COVER:
                rgb = max(counts, key=lambda c: (counts[c], -sum(c)))
                px[x, y] = (*rgb, 255)
    return small


def fill(img: Image.Image) -> float:
    return sum(1 for a in img.getchannel("A").tobytes() if a) / (WIN * WIN)


def label(sprite: Image.Image) -> Image.Image:
    """Return the WIN x WIN picture that goes on the bag label."""
    sprite = trim(sprite)
    single = shrink(sprite, WIN)
    out = Image.new("RGBA", (WIN, WIN))
    if fill(single) >= THIN_FILL:
        out.alpha_composite(single, ((WIN - single.width) // 2, (WIN - single.height) // 2))
        return out
    # Thin: stack smaller copies from the back corner to the front corner.
    small = shrink(sprite, 4)
    sw, sh = small.size
    spots = [(WIN - sw, 0), (0, WIN - sh)]
    if fill(small) < THIN_FILL / 2:
        spots = [(WIN - sw, 0), ((WIN - sw) // 2, (WIN - sh) // 2), (0, WIN - sh)]
    for spot in spots:
        out.alpha_composite(small, spot)
    return out


def bag(template: Image.Image, sprite: Image.Image) -> Image.Image:
    out = template.copy()
    out.alpha_composite(label(sprite), (WIN_X, WIN_Y))
    return out


def contact_sheet(tiles, scale=8, cols=8):
    rows = (len(tiles) + cols - 1) // cols
    cell = 16 * scale + 4
    sheet = Image.new("RGBA", (cols * cell * 2, rows * cell), (60, 60, 60, 255))
    for i, (src, made) in enumerate(tiles):
        x, y = (i % cols) * cell * 2, (i // cols) * cell
        for j, im in enumerate((src, made)):
            big = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            sheet.alpha_composite(big, (x + j * cell + 2, y + 2))
    return sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mods", type=Path, default=MODS)
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--base", type=Path, default=BASE_PACK, help="Vanilla Seed Bags zip")
    args = ap.parse_args()

    template = Image.open(TEMPLATE).convert("RGBA")
    tiles = []
    for pattern, spaces in TARGETS.items():
        jar = find_jar(args.mods, pattern)
        with zipfile.ZipFile(jar) as z:
            for ns, items in spaces.items():
                for item, source in items.items():
                    path = f"assets/{ns}/textures/item/{item}.png"
                    try:
                        with z.open(f"assets/{ns}/textures/{source}.png") as f:
                            src = Image.open(f).convert("RGBA")
                    except KeyError:
                        print(f"missing {ns}:{source} in {jar.name}")
                        continue
                    src = src.crop((0, 0, src.width, src.width))  # first frame of animated sprites
                    made = bag(template, src)
                    dest = args.out / path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    made.save(dest)
                    tiles.append((src.resize((16, 16), Image.NEAREST) if src.size != (16, 16) else src, made))
                    print(f"{ns}:{item}")
    for key, (rows, colours) in DRAWN.items():
        ns, item = key.split(":")
        art = drawn_label(rows, colours)
        made = template.copy()
        made.alpha_composite(art, (WIN_X, WIN_Y))
        dest = args.out / f"assets/{ns}/textures/item/{item}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        made.save(dest)
        tiles.append((art.resize((16, 16), Image.NEAREST), made))
        print(key)
    with zipfile.ZipFile(args.base) as base:
        for key, (path, swaps) in RECOLOURS.items():
            ns, item = key.split(":")
            made = recolour(base, path, swaps)
            dest = args.out / f"assets/{ns}/textures/item/{item}.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            made.save(dest)
            with base.open(path) as f:
                tiles.append((Image.open(f).convert("RGBA"), made))
            print(key)
    contact_sheet(tiles).save(args.out / "preview.png")
    print(f"{len(tiles)} bags -> {args.out}")


if __name__ == "__main__":
    main()
