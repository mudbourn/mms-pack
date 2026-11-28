# Recolours iron weapon and heavy armor templates onto a material's palette, matching shades by brightness.
import colorsys
import sys
from pathlib import Path

from PIL import Image

PALETTES = Path(__file__).parent.parent / "material-palettes"


def hexes(path):
    return [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in path.read_text().split() if h.startswith("#")]


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


# Tool-head shades plus any brighter material shades for highlights, darkest first; palette_highlight.txt overrides the highlights.
def ramp(folder):
    head = sorted(hexes(folder / "palette_tool_head.txt"), key=lum)
    override = folder / "palette_highlight.txt"
    if override.exists():
        return head + sorted(hexes(override), key=lum)
    if not (folder / "palette_material.txt").exists():
        return head
    top = lum(head[-1])
    extra = sorted({c for c in hexes(folder / "palette_material.txt") if lum(c) > top + 20}, key=lum)
    return head + extra[-2:]


# Metal pixels: grey, unsaturated, not outline-black.
def is_metal(c):
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c[:3]))
    return c[3] > 0 and s < 0.15 and v > 0.12


# Wood pixels: brown handles and planks, not the orange grip wraps.
def is_wood(c):
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c[:3]))
    return c[3] > 0 and s >= 0.15 and 0.07 <= h < 0.14


# Stick colours grouped into brightness bands, darkest first, keeping its mottling inside each band.
def stick_bands(path, count=4):
    img = Image.open(path).convert("RGBA")
    colours = sorted({c[:3] for c in img.get_flattened_data() if c[3]}, key=lum)
    size = -(-len(colours) // count)
    return [colours[i:i + size] for i in range(0, len(colours), size)]


def recolor(src, shades, dst, stick=None):
    img = Image.open(src).convert("RGBA")
    px = img.load()
    metal = sorted({px[x, y][:3] for x in range(img.width) for y in range(img.height) if is_metal(px[x, y])}, key=lum)
    if not metal:
        return
    lo, hi = lum(metal[0]), lum(metal[-1])
    table = {}
    for c in metal:
        t = 0 if hi == lo else (lum(c) - lo) / (hi - lo)
        table[c] = shades[round(t * (len(shades) - 1))]
    wood = sorted({px[x, y][:3] for x in range(img.width) for y in range(img.height) if is_wood(px[x, y])}, key=lum)
    wlo, whi = (lum(wood[0]), lum(wood[-1])) if wood else (0, 0)
    for x in range(img.width):
        for y in range(img.height):
            p = px[x, y]
            if is_metal(p):
                px[x, y] = table[p[:3]] + (p[3],)
            elif stick and is_wood(p):
                t = 0 if whi == wlo else (lum(p) - wlo) / (whi - wlo)
                band = stick[round(t * (len(stick) - 1))]
                px[x, y] = band[(x * 7 + y * 3) % len(band)] + (p[3],)
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst)


if __name__ == "__main__":
    material, templates, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    stick = stick_bands(Path(sys.argv[4])) if len(sys.argv) > 4 else None
    shades = ramp(next(PALETTES.glob(f"*/{material}")))
    name = material.split("/")[-1]
    for src in templates.rglob("*iron*.png"):
        rel = src.relative_to(templates)
        recolor(src, shades, out / rel.parent / src.name.replace("iron", name), stick)
