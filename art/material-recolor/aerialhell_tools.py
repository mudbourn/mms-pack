# Recolors the weapon and tool shapes onto the Aerial Hell materials and builds a contact sheet.
import colorsys
import io
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import recolor

HERE = Path(__file__).parent
PALETTES = recolor.PALETTES / "aerialhell"
OUT = HERE / "aerialhell_tools"
LIBS = Path("/Volumes/道具/GitHub/mms-weapons/libs")
REFERENCE = Path("/Volumes/道具/GitHub/mms-weapons/src/main/resources/assets/mms_weapons/textures/item")
JARS = {
    "we": (LIBS / "weaponsexpanded_26.3_2.1.2.2_fabric.jar", "assets/weaponsexpanded/textures/item/"),
    "ew": (LIBS / "expanded_weaponry-1.0.3-26.2.jar", "assets/expanded_weaponry/textures/item/"),
    "pal": (Path("/Users/eli3/Downloads/Miscellaneous/paladins-fabric-3.1.4.1+26.3.jar"), "assets/paladins/textures/item/"),
}
EW_TEXTURES = "assets/expanded_weaponry/textures/"
MOD_TEXTURES = Path("/Volumes/道具/GitHub/mms-weapons/src/main/resources/assets/mms_weapons/textures")

# Extra textures per material: (output subfolder, iron source path in the ew jar, source name, file suffix, mms_weapons texture folder).
EXTRAS = [
    ("model", "item/model/iron_hammer", "_hammer", "item/model"),
    ("shield", "entity/shield/iron_shield_base", "_shield_base", "entity/shield"),
    ("shield", "entity/shield/iron_shield_base_nopattern", "_shield_base_nopattern", "entity/shield"),
]
MATERIALS = ["arsonist", "lunatic", "magmatic_gel", "obsidian", "volucite", "sky_wood", "stellar_stone", "shadow"]

# Shape name to (source jar, source sprite, recolor mode).
SHAPES = {
    "battleaxe": ("we", "iron_battleaxe", "metal"),
    "halberd": ("we", "iron_halberd", "metal"),
    "halberd_in_hand": ("we", "iron_halberd_in_hand", "metal"),
    "hammer": ("ew", "iron_hammer", "metal"),
    "holy_staff": ("pal", "diamond_holy_staff", "gem"),
    "holy_wand": ("pal", "diamond_holy_wand", "gem"),
    "katana": ("we", "iron_katana", "metal"),
    "kite_shield": ("pal", "iron_kite_shield", "metal"),
    "longsword": ("we", "iron_longsword", "metal"),
    "longsword_in_hand": ("we", "iron_longsword_in_hand", "metal"),
    "morningstar": ("we", "iron_morningstar", "metal"),
    "rapier": ("we", "iron_rapier", "metal"),
    "sickle": ("we", "iron_sickle", "metal"),
    "twin_blade_sword": ("ew", "iron_twin_blade_sword", "metal"),
    "twin_blade_sword_gui": ("ew", "iron_twin_blade_sword_gui", "metal"),
    "warhammer": ("we", "iron_warhammer", "metal"),
    "warhammer_sharp": ("we", "iron_warhammer_sharp", "metal"),
}

# Dark mottled handle shared by the azurite and ruby weapons.
HANDLE = sorted(
    (tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in
     "023c2c 172a1e 1d202a 222320 261c24 2e191a 32170f 352531 38413e 3c3c3c 453a4d".split()),
    key=recolor.lum,
)
HANDLE_BANDS = [HANDLE[i:i + 3] for i in range(0, len(HANDLE), 3)]


# Shapes rebased on the netherite sprite (same silhouette as iron); the kite shield differs, so it stays on iron.
NETHERITE = {s for s, (_, _, mode) in SHAPES.items() if mode == "metal" and s != "kite_shield"}


def scale(c, f):
    return tuple(round(x * f) for x in c)


# Eight tool-head shades, plus up to two material highlights; the darkest head shade is the outline, as in Aerial Hell's own sprites.
def ramp(folder):
    head = sorted(set(recolor.hexes(folder / "palette_tool_head.txt")), key=recolor.lum)
    dark = []
    pick = 8 - len(dark)
    head = [head[round(i * (len(head) - 1) / (pick - 1))] for i in range(pick)]
    shades = dark + head
    material = folder / "palette_material.txt"
    if material.exists():
        top = recolor.lum(head[-1])
        extra = sorted({c for c in recolor.hexes(material) if recolor.lum(c) > top + 20}, key=recolor.lum)
        shades += extra[-2:]
    return shades


def load(key, name):
    jar, prefix = JARS[key]
    with zipfile.ZipFile(jar) as z:
        return Image.open(io.BytesIO(z.read(f"{prefix}{name}.png"))).convert("RGBA")


def is_cyan(c):
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c[:3]))
    return c[3] > 0 and s >= 0.15 and 0.4 <= h <= 0.55


# Diamond holy wand and staff: recolor the cyan head only, leaving the grey shaft.
def recolor_gem(img, shades):
    px = img.load()
    cols = sorted({px[x, y][:3] for x in range(img.width) for y in range(img.height) if is_cyan(px[x, y])}, key=recolor.lum)
    lo, hi = recolor.lum(cols[0]), recolor.lum(cols[-1])
    table = {c: shades[round((recolor.lum(c) - lo) / (hi - lo) * (len(shades) - 1))] for c in cols}
    glint = tuple(round(c + (255 - c) * 0.5) for c in shades[-1][:3])
    cyan = {(x, y) for x in range(img.width) for y in range(img.height) if is_cyan(px[x, y])}
    for x in range(img.width):
        for y in range(img.height):
            p = px[x, y]
            if (x, y) in cyan:
                px[x, y] = table[p[:3]] + (p[3],)
            elif p[3] and min(p[:3]) > 200 and sum((x + dx, y + dy) in cyan for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) >= 2:
                # The white glint inside the gem becomes a pale tint of the material, so it doesn't glare on dark gems.
                px[x, y] = glint + (p[3],)
    return img


# Gives each distinct grey of the iron sprite its own shade by rank, so neighbouring greys along a blade edge stay apart.
def rank_metal(src, dst, shades):
    s = src.convert("RGBA").load()
    out = Image.open(dst).convert("RGBA")
    o = out.load()
    greys = sorted({s[x, y][:3] for x in range(out.width) for y in range(out.height) if recolor.is_metal(s[x, y])}, key=recolor.lum)
    n = len(greys)
    table = {c: shades[round(i * (len(shades) - 1) / (n - 1)) if n > 1 else -1] for i, c in enumerate(greys)}
    for x in range(out.width):
        for y in range(out.height):
            if recolor.is_metal(s[x, y]):
                o[x, y] = table[s[x, y][:3]] + (s[x, y][3],)
    out.save(dst)


# Head pixels: the iron sprite's metal, plus its black shading pixels that touch metal, diagonally too, so blade tips are covered. Black outline running along the shaft
# with no metal beside it is the handle's, and grip wraps aren't metal, so both keep netherite's handle colours.
def head_mask(iron):
    s = iron.load()
    w, h = iron.size
    metal = {(x, y) for x in range(w) for y in range(h) if recolor.is_metal(s[x, y])}
    edge = {(x, y) for x in range(w) for y in range(h)
            if s[x, y][3] and not recolor.is_metal(s[x, y]) and not recolor.is_wood(s[x, y]) and max(s[x, y][:3]) <= 0.12 * 255
            and any((x + dx, y + dy) in metal for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    return metal | edge


# Recolors the netherite sprite: its head colours, ranked dark to light, each take their own shade, and its dark handle is kept.
# The iron sprite of the same shape says which pixels are head, since netherite's head and handle share colours.
def from_netherite(iron, nether, shades):
    head = head_mask(iron)
    n = nether.load()
    cols = sorted({n[x, y][:3] for x, y in head}, key=recolor.lum)
    k = len(cols)
    table = {c: shades[round(i * (len(shades) - 1) / (k - 1)) if k > 1 else -1] for i, c in enumerate(cols)}
    out = nether.copy()
    o = out.load()
    for x, y in head:
        o[x, y] = table[n[x, y][:3]] + (n[x, y][3],)
    return out


def make(material, shape, shades):
    key, name, mode = SHAPES[shape]
    img = load(key, name)
    dst = OUT / material / f"{material}_{shape}.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if shape in NETHERITE:
        from_netherite(img, load(key, name.replace("iron", "netherite")), shades).save(dst)
    elif mode == "gem":
        recolor_gem(img, shades).save(dst)
    else:
        tmp = OUT / ".tmp.png"
        img.save(tmp)
        recolor.recolor(tmp, shades, dst, HANDLE_BANDS)
        tmp.unlink()
        rank_metal(img, dst, shades)
        edge_outline(img, dst, shades[0])
    if shape == "kite_shield":
        desaturate_kite(img, dst)
    return dst


# Paladins paints its kite shields more muted than the material ramps: its ruby kite shield sits at about
# three quarters of the saturation our ruby ramp gives, so the shield face (the iron sprite's metal) is scaled to match.
KITE_SATURATION = 0.76


def desaturate_kite(iron, dst):
    s = iron.convert("RGBA").load()
    out = Image.open(dst).convert("RGBA")
    o = out.load()
    for x in range(out.width):
        for y in range(out.height):
            if recolor.is_metal(s[x, y]) and o[x, y][3]:
                h, sat, v = colorsys.rgb_to_hsv(*(c / 255 for c in o[x, y][:3]))
                r, g, b = colorsys.hsv_to_rgb(h, sat * KITE_SATURATION, v)
                o[x, y] = (round(r * 255), round(g * 255), round(b * 255), o[x, y][3])
    out.save(dst)


# Hammer in-hand model texture and the two shield textures, recolored from the iron ones the same way as the items.
def make_extra(material, shades, extra):
    sub, source, suffix, target = extra
    with zipfile.ZipFile(JARS["ew"][0]) as z:
        img = Image.open(io.BytesIO(z.read(f"{EW_TEXTURES}{source}.png"))).convert("RGBA")
    dst = OUT / material / sub / f"{material}{suffix}.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT / ".tmp.png"
    img.save(tmp)
    recolor.recolor(tmp, shades, dst, HANDLE_BANDS)
    tmp.unlink()
    rank_metal(img, dst, shades)
    edge_outline(img, dst, shades[0])
    out = MOD_TEXTURES / target / dst.name
    out.write_bytes(dst.read_bytes())
    return dst


# Near-black pixels touching the head take a deep tint of the material's darkest shade, so they stay darker than the outline but never neutral black.
def edge_outline(src, dst, colour):
    s = src.convert("RGBA").load()
    out = Image.open(dst).convert("RGBA")
    d = out.load()
    w, h = out.size
    for x in range(w):
        for y in range(h):
            p = s[x, y]
            if p[3] == 0 or recolor.is_metal(p) or recolor.is_wood(p):
                continue
            if max(p[:3]) > 0.12 * 255:
                continue
            near = [s[x + dx, y + dy] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < w and 0 <= y + dy < h]
            if any(recolor.is_metal(n) for n in near):
                # The black shading under the head, where it meets the haft, becomes a deep tint of the material instead of a neutral black dot.
                d[x, y] = tuple(round(c * 0.55) for c in colour) + (p[3],)
    out.save(dst)


def font(size):
    return ImageFont.load_default(size=size)


def sheet(rows):
    cell, pad, label_w, head_h = 128, 8, 130, 56
    shapes = list(SHAPES)
    w = label_w + len(shapes) * (cell + pad)
    h = head_h + len(rows) * (cell + pad)
    out = Image.new("RGBA", (w, h), (70, 70, 74, 255))
    d = ImageDraw.Draw(out)
    for c, shape in enumerate(shapes):
        words = shape.split("_")
        mid = (len(words) + 1) // 2
        text = "_".join(words[:mid]) + ("\n" + "_".join(words[mid:]) if words[mid:] else "")
        d.multiline_text((label_w + c * (cell + pad) + 2, 6), text, fill=(235, 235, 235, 255), font=font(12))
    for r, (material, path_for) in enumerate(rows):
        y = head_h + r * (cell + pad)
        d.text((8, y + cell // 2 - 8), material, fill=(235, 235, 235, 255), font=font(14))
        for c, shape in enumerate(shapes):
            x = label_w + c * (cell + pad)
            d.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(96, 96, 100, 255))
            img = Image.open(path_for(shape)).convert("RGBA")
            f = max(1, cell // max(img.size))
            img = img.resize((img.width * f, img.height * f), Image.NEAREST)
            out.alpha_composite(img, (x + (cell - img.width) // 2, y + (cell - img.height) // 2))
    out.save(OUT / "contact_sheet.png")


def extras_sheet(rows):
    cell, pad, label_w = 256, 8, 130
    out = Image.new("RGBA", (label_w + len(EXTRAS) * (cell + pad), len(rows) * (cell + pad)), (70, 70, 74, 255))
    d = ImageDraw.Draw(out)
    for r, (material, path_for) in enumerate(rows):
        y = r * (cell + pad)
        d.text((8, y + cell // 2 - 8), material, fill=(235, 235, 235, 255), font=font(14))
        for c, extra in enumerate(EXTRAS):
            x = label_w + c * (cell + pad)
            d.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(96, 96, 100, 255))
            img = Image.open(path_for(extra)).convert("RGBA")
            f = max(1, cell // max(img.size))
            img = img.resize((img.width * f, img.height * f), Image.NEAREST)
            out.alpha_composite(img, (x + (cell - img.width) // 2, y + (cell - img.height) // 2))
    out.save(OUT / "extras_sheet.png")


def main():
    rows = [("azurite (ref)", lambda s: REFERENCE / f"azurite_{s}.png")]
    extra_rows = [("azurite (ref)", lambda e: MOD_TEXTURES / e[3] / f"azurite{e[2]}.png")]
    for material in MATERIALS:
        shades = ramp(PALETTES / material)
        print(material, " ".join("%02x%02x%02x" % c for c in shades))
        for shape in SHAPES:
            make(material, shape, shades)
        rows.append((material, lambda s, m=material: OUT / m / f"{m}_{s}.png"))
        for extra in EXTRAS:
            make_extra(material, shades, extra)
        extra_rows.append((material, lambda e, m=material: OUT / m / e[0] / f"{m}{e[2]}.png"))
    sheet(rows)
    extras_sheet(extra_rows)


if __name__ == "__main__":
    main()
