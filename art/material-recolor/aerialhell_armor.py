# Recolors the heavy iron armor onto the Aerial Hell materials, shading each piece from that material's own armor, and builds a contact sheet.
import io
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import armor

HERE = Path(__file__).parent
OUT = HERE / "aerialhell_armor"
SCRATCH = Path("/private/tmp/claude-501/-Users-eli3--claude-spares-spare-HE7WSY/a3596f67-dd43-433a-bfe2-b95ca2541183/scratchpad/ref")
EW_JAR = Path("/Volumes/道具/GitHub/mms-weapons/libs/expanded_weaponry-1.0.3-26.2.jar")
AH_JAR = Path("/Users/eli3/Library/Application Support/PrismLauncher/instances/MMS 26.3 Test/minecraft/mods/aerialhell-0.7.9_fabric26.3.jar")
MOD = Path("/Volumes/道具/GitHub/mms-weapons/src/main/resources/assets/mms_weapons/textures")
MATERIALS = ["azurite", "arsonist", "lunatic", "magmatic_gel", "obsidian", "volucite"]
# Materials mapped shade by shade onto the reference's colours; the value lifts the plate body that many steps above Aerial Hell's body colour.
RAMPED = {"azurite": 0, "arsonist": 5, "lunatic": 3}
ASSETS = {"ew": (EW_JAR, "assets/expanded_weaponry/textures/"), "ah": (AH_JAR, "assets/aerialhell/textures/")}


def load(key, name):
    jar, prefix = ASSETS[key]
    with zipfile.ZipFile(jar) as z:
        return Image.open(io.BytesIO(z.read(prefix + name))).convert("RGBA")


def lum(c):
    return armor.lum(c)


# Pale tint of a shade, used for the source's pure-white glints so they don't glare on dark materials.
def pale(c):
    return tuple(round(x + (255 - x) * 0.45) for x in c[:3])


# Colours the recolour mapped the source's brightest pixels onto, taken from the finished image itself.
def fix_glints(src, out):
    s, o = src.load(), out.load()
    cols = sorted({o[x, y][:3] for x in range(out.width) for y in range(out.height) if o[x, y][3]}, key=lum)
    tint = pale(cols[-1])
    for x in range(out.width):
        for y in range(out.height):
            if s[x, y][3] and min(s[x, y][:3]) >= 240 and armor.is_iron(s[x, y]) and lum(o[x, y]) > lum(tint) + 8:
                o[x, y] = tint + (s[x, y][3],)


# Outline pixels (the source's near-black ones) take the material's own darkest shade, never a black.
def fix_outline(src, out, ref):
    dark = min((p[:3] for p in ref.get_flattened_data() if p[3]), key=lum)
    s, o = src.load(), out.load()
    for x in range(out.width):
        for y in range(out.height):
            if s[x, y][3] and lum(s[x, y]) < 45 and armor.is_iron(s[x, y]):
                o[x, y] = dark + (s[x, y][3],)


# Gives each distinct iron shade of the source its own reference colour, by rank, so every shading line keeps its contrast.
# Reference colours are deduplicated and sampled evenly by brightness; the source's leather straps take the second darkest.
def ramp_recolor(src, ref, gamma):
    # gamma here is how many reference steps above Aerial Hell's body colour the plate body sits.
    cols = sorted({p[:3] for p in ref.get_flattened_data() if p[3]}, key=lum)
    ramp = [cols[0]]
    for c in cols[1:]:
        if lum(c) - lum(ramp[-1]) >= 6:
            ramp.append(c)
    s = src.load()
    shades = sorted({s[x, y][:3] for x in range(src.width) for y in range(src.height) if s[x, y][3] and armor.is_iron(s[x, y])}, key=lum)
    # The source's most common shade (the plate body) takes the reference's most common colour, so the body reads like Aerial Hell's;
    # darker source shades spread over the darker reference colours and brighter ones over the brighter, keeping every step distinct.
    from collections import Counter
    body_src = Counter(s[x, y][:3] for x in range(src.width) for y in range(src.height) if s[x, y][3] and armor.is_iron(s[x, y])).most_common(1)[0][0]
    ref_body = Counter(p[:3] for p in ref.get_flattened_data() if p[3]).most_common(1)[0][0]
    anchor = min(len(ramp) - 2, gamma + min(range(len(ramp)), key=lambda i: abs(lum(ramp[i]) - lum(ref_body))))
    b = shades.index(body_src)
    table = {}
    for i, c in enumerate(shades):
        if i <= b:
            j = round(i / b * anchor) if b else anchor
        else:
            j = anchor + round((i - b) / (len(shades) - 1 - b) * (len(ramp) - 1 - anchor))
        table[c] = ramp[j]
    out = src.copy()
    o = out.load()
    for x in range(src.width):
        for y in range(src.height):
            p = s[x, y]
            if not p[3]:
                continue
            o[x, y] = (table[p[:3]] if armor.is_iron(p) else ramp[min(1, len(ramp) - 1)]) + (p[3],)
    return out


def make(material):
    chest = load("ah", f"item/{material}_chestplate.png")
    hue = armor.main_hue(chest)
    jobs = []
    for piece in armor.PIECES:
        jobs.append((f"item/heavy_iron_{piece}.png", f"item/{material}_{piece}.png", f"item/heavy_{material}_{piece}.png", False))
    for layer in armor.LAYERS:
        jobs.append((f"entity/equipment/{layer}/heavy_iron.png", f"entity/equipment/{layer}/{material}.png", f"entity/equipment/{layer}/heavy_{material}.png", True))
    for src_name, ref_name, dst_name, worn in jobs:
        src = load("ew", src_name)
        ref = load("ah", ref_name)
        if worn:
            ref = ref.resize(src.size, Image.NEAREST)
        if material in RAMPED:
            # Item icons all shade from the chestplate, so the four pieces match as a set.
            out = ramp_recolor(src, ref if worn else chest, RAMPED[material])
        else:
            out = armor.recolor(src, ref, lambda x, y: False, hue)
            fix_glints(src, out)
        if not worn:
            fix_outline(src, out, ref)
        dst = OUT / material / dst_name
        dst.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst)


def font(size):
    return ImageFont.load_default(size=size)


def sheet():
    scale_item, scale_worn, pad, label_w, head_h = 8, 3, 10, 130, 44
    cols = [(f"item/heavy_{{m}}_{p}.png", p, scale_item) for p in armor.PIECES]
    cols.append(("ref", "AH chestplate", scale_item))
    cols += [(f"entity/equipment/{l}/heavy_{{m}}.png", l.replace("humanoid", "worn").replace("worn_leggings", "worn legs"), scale_worn) for l in armor.LAYERS]
    widths = [16 * s if s == scale_item else 64 * s for _, _, s in cols]
    rows = [("azurite (old)", "azurite", lambda n, m: Image.open(MOD / n.format(m="azurite")).convert("RGBA"))]
    rows += [(m, m, lambda n, m: Image.open(OUT / m / n.format(m=m)).convert("RGBA")) for m in MATERIALS]
    row_h = 64 * scale_worn // 2 + 2 * pad if False else 16 * scale_item + pad
    w = label_w + sum(widths) + pad * (len(cols) + 1)
    out = Image.new("RGBA", (w, head_h + len(rows) * row_h + pad), (70, 70, 74, 255))
    d = ImageDraw.Draw(out)
    for r, (label, m, get) in enumerate(rows):
        y = head_h + r * row_h
        d.text((8, y + 56), label, fill=(235, 235, 235, 255), font=font(14))
        x = label_w
        for (name, title, s), cw in zip(cols, widths):
            if r == 0:
                d.text((x, 12), title, fill=(235, 235, 235, 255), font=font(13))
            d.rectangle((x, y, x + cw - 1, y + row_h - pad - 1), fill=(96, 96, 100, 255))
            img = load("ah", f"item/{m}_chestplate.png") if name == "ref" else get(name, m)
            img = img.resize((img.width * s, img.height * s), Image.NEAREST)
            out.alpha_composite(img, (x, y))
            x += cw + pad
    out.save(OUT / "contact_sheet.png")


def main():
    for m in MATERIALS:
        make(m)
        print("made", m)
    sheet()


if __name__ == "__main__":
    main()
