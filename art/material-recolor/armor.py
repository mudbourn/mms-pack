# Recolours heavy iron armor onto a material by matching each piece's shading to that material's own armor piece.
import colorsys
import sys
from pathlib import Path

from PIL import Image

PIECES = ["helmet", "chestplate", "leggings", "boots"]
LAYERS = ["humanoid", "humanoid_leggings"]
BAND_ROWS = {"helmet": range(10, 13), "chestplate": range(10, 14), "leggings": range(9, 13), "boots": range(0)}


def hsv(c):
    return colorsys.rgb_to_hsv(*(x / 255 for x in c[:3]))


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


# Grey iron pixels, outline included.
def is_iron(c):
    return c[3] > 0 and hsv(c)[1] < 0.15


# Accent pixels: anything whose hue sits apart from the material's main metal.
def is_accent(c, hue):
    h, s, v = hsv(c)
    return c[3] > 0 and s > 0.1 and min(abs(h - hue), 1 - abs(h - hue)) > 0.12


def main_hue(img):
    hues = sorted(hsv(c)[0] for c in img.get_flattened_data() if c[3] and hsv(c)[1] > 0.1)
    return hues[len(hues) // 2] if hues else 0.0


# Colours of a reference region, one entry per pixel, darkest first.
def reference(img, keep):
    px = img.load()
    return sorted((px[x, y][:3] for x in range(img.width) for y in range(img.height) if keep(px[x, y])), key=lum)


# Maps each source colour to the reference colour at the same brightness percentile, weighted by pixel count.
def match(source, ref):
    counts = {}
    for c in source:
        counts[c] = counts.get(c, 0) + 1
    table, seen, total = {}, 0, len(source)
    for c in sorted(counts, key=lum):
        mid = (seen + counts[c] / 2) / total
        table[c] = ref[min(len(ref) - 1, int(mid * len(ref)))]
        seen += counts[c]
    return table


def recolor(src, ref, in_band, hue):
    out = src.copy()
    px = out.load()
    rpx = ref.convert("RGBA")
    body_ref = reference(rpx, lambda c: c[3] > 0 and not is_accent(c, hue))
    band_ref = reference(rpx, lambda c: is_accent(c, hue)) or body_ref
    regions = {True: [], False: []}
    for x in range(out.width):
        for y in range(out.height):
            if is_iron(px[x, y]):
                regions[in_band(x, y)].append(px[x, y][:3])
    tables = {band: match(cols, band_ref if band else body_ref) for band, cols in regions.items() if cols}
    for x in range(out.width):
        for y in range(out.height):
            p = px[x, y]
            if is_iron(p):
                px[x, y] = tables[in_band(x, y)][p[:3]] + (p[3],)
    return out


# The reference's accent pixels, spread into heavy-only pieces that touch them.
def worn_band(src, ref, hue):
    spx, rpx = src.load(), ref.load()
    band = {(x, y) for x in range(src.width) for y in range(src.height) if spx[x, y][3] and is_accent(rpx[x, y], hue)}
    queue = list(band)
    while queue:
        x, y = queue.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < src.width and 0 <= ny < src.height and (nx, ny) not in band and spx[nx, ny][3] and not rpx[nx, ny][3]:
                band.add((nx, ny))
                queue.append((nx, ny))
    return band


def run(heavy, material, refs, out):
    chest = Image.open(refs / f"item/{material}_chestplate.png").convert("RGBA")
    hue = main_hue(chest)
    banded = any(is_accent(c, hue) for c in chest.get_flattened_data())
    for piece in PIECES:
        src = Image.open(heavy / f"item/heavy_iron_{piece}.png").convert("RGBA")
        ref = Image.open(refs / f"item/{material}_{piece}.png").convert("RGBA")
        rows = BAND_ROWS[piece] if any(is_accent(c, hue) for c in ref.get_flattened_data()) else range(0)
        dst = out / f"item/heavy_{material}_{piece}.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        recolor(src, ref, lambda x, y, rows=rows: y in rows, hue).save(dst)
    for layer in LAYERS:
        src = Image.open(heavy / f"entity/equipment/{layer}/heavy_iron.png").convert("RGBA")
        ref = Image.open(refs / f"entity/equipment/{layer}/{material}.png").convert("RGBA").resize(src.size, Image.NEAREST)
        band = worn_band(src, ref, hue) if banded else set()
        dst = out / f"entity/equipment/{layer}/heavy_{material}.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        recolor(src, ref, lambda x, y: (x, y) in band, hue).save(dst)


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
