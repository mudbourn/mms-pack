# Repaints netherite textures onto the shadoline palette, keeping netherite's rougher shading.
import colorsys, sys
from pathlib import Path
from PIL import Image

PAL = Path('/Volumes/道具/GitHub/mms-pack/art/material-palettes/enderscape/shadoline')
def hexes(p): return [tuple(int(h[i:i+2],16) for i in (1,3,5)) for h in p.read_text().split() if h.startswith('#')]
def lum(c): return 0.299*c[0]+0.587*c[1]+0.114*c[2]
RAMP = sorted(hexes(PAL/'palette_tool_head.txt'), key=lum) + sorted(hexes(PAL/'palette_highlight.txt'), key=lum)

def kind(c):
    if c[3] == 0: return None
    h,s,v = colorsys.rgb_to_hsv(*(x/255 for x in c[:3]))
    if v < 0.11: return None                       # outline
    if 0.05 <= h < 0.17 and s > 0.35: return None  # gold or wood accents stay
    return 'metal' if s < 0.2 else 'tint'          # grey plates, or netherite's maroon wraps

STICK = Path('/Volumes/道具/GitHub/mms-pack/art/material-palettes/vanilla_templates/stick.png')

# Stick colours in brightness bands, darkest first, keeping its mottling inside each band.
def stick_bands(count=4):
    img = Image.open(STICK).convert('RGBA')
    cols = sorted({c[:3] for c in img.get_flattened_data() if c[3]}, key=lum)
    size = -(-len(cols) // count)
    return [cols[i:i+size] for i in range(0, len(cols), size)]

def is_wood(c):
    h,s,v = colorsys.rgb_to_hsv(*(x/255 for x in c[:3]))
    return c[3] > 0 and s >= 0.15 and 0.05 <= h < 0.17

def rebase(src, dst, wood=True, orig=None):
    img = Image.open(src).convert('RGBA'); px = img.load()
    src_px = Image.open(src).convert('RGBA').load()
    groups = {'metal': set(), 'tint': set()}
    for x in range(img.width):
        for y in range(img.height):
            k = kind(px[x,y])
            if k: groups[k].add(px[x,y][:3])
    # Metal spans the whole ramp; wraps take its darker half so they read as handle, not blade.
    spans = {'metal': RAMP[3:], 'tint': RAMP[2:6]}
    table = {}
    for k, cols in groups.items():
        if not cols: continue
        # Near-white trim (the heavy helmet's horns) would stretch the range and flatten
        # everything else, so it is left out of the range and pinned to the top shade.
        body = [c for c in cols if lum(c) < 200] or list(cols)
        lo, hi = min(map(lum, body)), max(map(lum, body))
        ramp = spans[k]
        for c in cols:
            t = 0 if hi == lo else min(1.0, (lum(c)-lo)/(hi-lo))
            table[c] = ramp[round(t*(len(ramp)-1))]
    # Netherite's maroon wraps sit where the wooden handle is, so they become wood again.
    # Where the old iron-based texture had wood, the handle stays wood; colour alone cannot tell
    # netherite's maroon grip from the maroon shading on its blades.
    handle = set()
    if wood and orig is not None and orig.exists():
        o = Image.open(orig).convert('RGBA')
        if o.size == img.size:
            op = o.load()
            handle = {(x, y) for x in range(o.width) for y in range(o.height) if is_wood(op[x, y])}
    # Shadoline armour carries Enderscape's purple band; those pixels come straight from the old texture.
    accent = {}
    if not wood and orig is not None and orig.exists():
        o = Image.open(orig).convert('RGBA')
        if o.size == img.size:
            op = o.load()
            for x in range(o.width):
                for y in range(o.height):
                    c = op[x, y]
                    h, s_, v = colorsys.rgb_to_hsv(*(q/255 for q in c[:3]))
                    if c[3] and 0.62 <= h <= 0.9 and s_ > 0.15:
                        accent[(x, y)] = c
    bands = stick_bands() if handle else None
    tint = groups['tint'] | groups['metal']
    if tint:
        tlo, thi = min(map(lum, tint)), max(map(lum, tint))
    for x in range(img.width):
        for y in range(img.height):
            p = px[x,y]
            if not kind(p):
                continue
            if bands and (x, y) in handle:
                t = 0 if thi == tlo else (lum(p)-tlo)/(thi-tlo)
                band = bands[round(t*(len(bands)-1))]
                px[x,y] = band[(x*7 + y*3) % len(band)] + (p[3],)
            elif p[:3] in table:
                px[x,y] = table[p[:3]] + (p[3],)
    # The band keeps netherite's shading: each band pixel takes the netherite brightness under it,
    # mapped onto the old band's purple shades, so the rough texture runs through the band unbroken.
    if accent:
        purples = sorted(set(accent.values()), key=lambda c: lum(c))
        under = [lum(src_px[x, y]) for (x, y) in accent if src_px[x, y][3]]
        if under:
            blo, bhi = min(under), max(under)
            for (x, y), c in accent.items():
                p = src_px[x, y]
                if not p[3]:
                    continue
                t = 0 if bhi == blo else (lum(p) - blo) / (bhi - blo)
                px[x, y] = purples[round(t * (len(purples) - 1))][:3] + (p[3],)
    dst.parent.mkdir(parents=True, exist_ok=True); img.save(dst)

if __name__ == '__main__':
    rebase(Path(sys.argv[1]), Path(sys.argv[2]), wood='heavy_' not in Path(sys.argv[2]).name and 'equipment' not in sys.argv[2],
           orig=Path(sys.argv[3]) if len(sys.argv) > 3 else None)
