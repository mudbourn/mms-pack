"""Fit Aerial Hell armor item icons into the heavy armor silhouette.
Keeps Aerial Hell's pixels where both shapes overlap, recolors heavy
iron's own shading onto Aerial Hell's palette for heavy-only parts (horns), and redraws the
outline in Aerial Hell's outline colour."""
import sys, numpy as np
from collections import Counter
from PIL import Image
R = "aerialhell_armor_raw"
N8 = [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
def load(p): return np.array(Image.open(p).convert("RGBA"))
def edge(m):
    h,w = m.shape; e = np.zeros_like(m)
    for y in range(h):
        for x in range(w):
            if m[y,x] and any(not(0<=y+dy<h and 0<=x+dx<w) or not m[y+dy,x+dx] for dy,dx in N8[1::2] if True):
                e[y,x] = True
    return e
def fit(ah, base):
    am, bm = ah[...,3]>0, base[...,3]>0
    ae, be = edge(am), edge(bm)
    outline = Counter(tuple(ah[y,x]) for y,x in zip(*np.nonzero(ae))).most_common(1)[0][0]
    inner = am & ~ae
    pts = np.argwhere(inner if inner.any() else am)
    lum = lambda c: 0.299*c[0]+0.587*c[1]+0.114*c[2]
    pal = sorted({tuple(ah[y,x]) for y,x in zip(*np.nonzero(am))}, key=lum)
    extra = bm & ~am
    bsh = sorted({tuple(base[y,x]) for y,x in zip(*np.nonzero(extra))}, key=lum)
    rank = {c: pal[round(i*(len(pal)-1)/max(len(bsh)-1,1))] for i,c in enumerate(bsh)}
    out = np.zeros_like(ah)
    for y,x in zip(*np.nonzero(bm)):
        if extra[y,x]: out[y,x] = rank[tuple(base[y,x])]
        elif be[y,x]: out[y,x] = outline
        elif inner[y,x]: out[y,x] = ah[y,x]
        else:
            d = ((pts-[y,x])**2).sum(1); py,px = pts[d.argmin()]; out[y,x] = ah[py,px]
    return out
# Worn textures are UV maps with no outline: keep Aerial Hell's pixels where the panels
# overlap and recolor heavy iron's own shading onto Aerial Hell's palette everywhere else.
def fit_worn(ah, base, outline, legs=False):
    am, bm = ah[...,3]>0, base[...,3]>0
    lum = lambda c: 0.299*c[0]+0.587*c[1]+0.114*c[2]
    pal = sorted({tuple(ah[y,x]) for y,x in zip(*np.nonzero(am))}, key=lum)
    # The horns are heavy-only boxes whose UVs sit in the hat-layer area (x >= 32, y < 16). Aerial Hell's own hat-layer
    # pixels there belong to a different shape, so the horns are always recoloured from heavy iron, never mixed.
    h,w = bm.shape; k = w//64
    horn = np.zeros_like(bm); horn[:16*k, 32*k:] = True; horn &= bm
    # Heavy iron's leggings legs (x < 16, y >= 20) carry knee pads with seams that Aerial Hell's leg design lacks, so on
    # the leggings layer the leg is recoloured from heavy iron too, keeping the pads continuous with the rest of the kit.
    legmask = np.zeros_like(bm); legmask[20*k:, :16*k] = True
    if legs: horn[20*k:, :16*k] |= bm[20*k:, :16*k]
    extra = bm & (~am | horn)
    bsh = sorted({tuple(base[y,x]) for y,x in zip(*np.nonzero(extra))}, key=lum)
    rank = {c: pal[round(i*(len(pal)-1)/max(len(bsh)-1,1))] for i,c in enumerate(bsh)}
    out = np.zeros_like(ah)
    out[bm & am & ~horn] = ah[bm & am & ~horn]
    for y,x in zip(*np.nonzero(extra)): out[y,x] = rank[tuple(base[y,x])]
    # Ranked over the whole palette, the horns can land on the helmet's own brightness and vanish (arsonist). They
    # take whichever half of the palette, bright or dark, stands further from the helmet's average brightness.
    hornonly = horn & ~legmask
    if hornonly.any():
        hsh = sorted({tuple(base[y,x]) for y,x in zip(*np.nonzero(hornonly))}, key=lum)
        helm = np.zeros_like(bm); helm[:16*k, :32*k] = True; helm &= bm
        helm_lum = np.mean([lum(out[y,x]) for y,x in zip(*np.nonzero(helm))])
        halves = (pal[len(pal)//2:], pal[:max(len(pal)//2, 1)])
        top = max(halves, key=lambda half: abs(np.mean([lum(c) for c in half]) - helm_lum))
        hrank = {c: top[round(i*(len(top)-1)/max(len(hsh)-1,1))] for i,c in enumerate(hsh)}
        for y,x in zip(*np.nonzero(hornonly)): out[y,x] = hrank[tuple(base[y,x])]
    # Heavy iron has no dark border, so give heavy-only parts the material's own panel border colour on their edges.
    border = Counter(tuple(ah[y,x]) for y,x in zip(*np.nonzero(edge(am)))).most_common(1)[0][0]
    # Outline every panel edge next to an inside pixel, like heavy diamond; strips one or two pixels wide keep their shading.
    be = edge(bm); inside = bm & ~be; h,w = bm.shape
    ok = lambda y,x: 0<=y<h and 0<=x<w
    lined = np.zeros_like(bm)
    for y,x in zip(*np.nonzero(be)):
        if any(ok(y+dy,x+dx) and inside[y+dy,x+dx] for dy,dx in N8): lined[y,x] = True
    # Carry an outline on along its edge to the corner, so a run doesn't stop one pixel short.
    grew = True
    while grew:
        grew = False
        for y,x in zip(*np.nonzero(be & ~lined)):
            for dy,dx in ((0,-1),(0,1),(-1,0),(1,0)):
                ny,nx = y+dy,x+dx
                if not (ok(ny,nx) and lined[ny,nx]): continue
                # Both pixels must face open space on the same side.
                for oy,ox in ((dx,dy),(-dx,-dy)):
                    if (not ok(y+oy,x+ox) or not bm[y+oy,x+ox]) and (not ok(ny+oy,nx+ox) or not bm[ny+oy,nx+ox]):
                        lined[y,x] = grew = True
                        break
                if lined[y,x]: break
    # Use the outline colour of the material's item sprites, so the worn armor matches its icons.
    # Where Aerial Hell's own texture covers a pixel, only outline it if Aerial Hell drew a
    # border there too (a pixel as dark as its border colour); otherwise keep Aerial Hell's pixel.
    shade = 0.299*ah[...,0]+0.587*ah[...,1]+0.114*ah[...,2]
    lined &= ~am | (shade <= lum(border)+8)
    # Horns are one or two pixels wide and keep heavy iron's shading, with no outline.
    lined &= ~(horn & ~legmask) if legs else ~horn
    out[lined] = (*outline, 255)
    return out
# The most common edge colour across the material's four item sprites (the hand-edited ones where they exist).
def icon_outline(mat):
    c = Counter()
    for piece in ("helmet","chestplate","leggings","boots"):
        a = load(f"aerialhell_armor/{mat}/item/heavy_{mat}_{piece}.png"); e = edge(a[...,3]>0)
        c.update(tuple(int(v) for v in a[y,x,:3]) for y,x in zip(*np.nonzero(e)))
    return c.most_common(1)[0][0]
# Arsonist's own look, after fitting: the original helmet's lower face mask comes back where heavy iron's open face cut
# it away, and the heavy chestplate's arm (x 40-56, y 20-32) runs unbroken: shoulder pad and glove stay, the leg of the
# heavy leggings fills between them as an under layer.
# Heavy, not a reskin: every panel outside the hat layer takes heavy iron's plating and shading. Each heavy iron pixel
# takes the material's colour at the same brightness quantile, weighted by how much of the original each colour covers,
# so rare accent colours (lunar's knee-pad cyan) don't get stretched across whole plates.
def heavy_rebase(worn, ah, base, light=False):
    out = worn.copy(); k = out.shape[1]//64
    lum = lambda c: 0.299*float(c[0])+0.587*float(c[1])+0.114*float(c[2])
    am, bm = ah[...,3] > 0, base[...,3] > 0
    hat = np.zeros_like(bm); hat[:16*k, 32*k:] = True
    plate = bm & ~hat
    src = sorted((tuple(c) for a in SRC for c in a[(a[...,3] > 0) & ~hat]), key=lum)
    dst = sorted((tuple(base[y,x]) for y,x in zip(*np.nonzero(plate))), key=lum)
    # Heavy iron's 5th to 95th brightness percentile, so a few stray pixels don't set the scale.
    lo, hi = lum(dst[len(dst)//20]), lum(dst[len(dst)*19//20]); span = max(hi-lo, 1)
    L = np.zeros(bm.shape)
    for y,x in zip(*np.nonzero(bm)): L[y,x] = lum(base[y,x])
    h,w = bm.shape
    def around(y, x, r):
        return [L[y+dy,x+dx] for dy in range(-r, r+1) for dx in range(-r, r+1)
                if (dy or dx) and 0<=y+dy<h and 0<=x+dx<w and plate[y+dy,x+dx]]
    # Colours covering under 3% of the original kit are its accents (lunar's cyan trim); they are kept exactly as drawn.
    # The rest, darkest to brightest, are the steps heavy iron's plate shading moves along.
    count = Counter(src)
    common = sorted([c for c,n in count.items() if n >= 0.03*len(src)], key=lum)
    # Where heavy iron adds plating the original doesn't cover, its smoothed shading is banded onto six of the
    # material's colours at evenly spaced brightness percentiles (20th to 95th), each band next to the one before it.
    bands = [src[round(q*(len(src)-1))] for q in np.linspace(0.2, 0.95, 6)]
    pts = np.argwhere(am & ~hat)
    for y,x in zip(*np.nonzero(plate)):
        nb = around(y, x, 1)
        v = 0.5*L[y,x] + 0.5*(np.mean(nb) if nb else L[y,x])
        if am[y,x]:
            # The original design stays: each pixel keeps its colour, stepped up to two shades darker or lighter where
            # heavy iron has a plate edge or highlight there (it stands out from its 5x5 surroundings), which lays
            # heavy plating over the original pattern instead of replacing it.
            c = tuple(ah[y,x])
            if count[c] < 0.03*len(src) or not common: out[y,x] = c; continue
            i = min(range(len(common)), key=lambda j: abs(lum(common[j]) - lum(c)))
            d = (L[y,x] - np.mean(around(y, x, 2) or [L[y,x]])) / span
            # Light kits (ruby) take only heavy plating's strongest edges, one shade at most, so they stay themselves.
            step = int(np.clip(round(d / 0.2), -1, 1)) if light else int(np.clip(round(d / 0.1), -2, 2))
            out[y,x] = common[int(np.clip(i+step, 0, len(common)-1))] if step else c
        elif light:
            # Plating the original doesn't cover takes the nearest original pixel's colour, so it reads as more of the
            # same armor rather than the heavy set's own pattern.
            py,px = pts[((pts-[y,x])**2).sum(1).argmin()]
            out[y,x] = ah[py,px]
        else:
            tt = min(max((v-lo)/span, 0), 1)
            out[y,x] = bands[min(int(tt*len(bands)), len(bands)-1)]
    return out
# Netherite's knee pad (the leg's front face, x 4-8, rows 20-25 of the leggings layer) replaces that patch outright,
# its shading banded onto six of the kit's colours by where each pixel falls in the knee pad's own brightness range, so its detail spreads over all six.
def netherite_knee(out, base, k):
    lum = lambda c: 0.299*float(c[0])+0.587*float(c[1])+0.114*float(c[2])
    src = sorted((tuple(c) for a in SRC for c in a[a[...,3] > 0]), key=lum)
    bands = [src[round(q*(len(src)-1))] for q in np.linspace(0.2, 0.95, 6)]
    leg = [lum(base[y,x]) for y in range(20*k, 26*k) for x in range(4*k, 8*k) if base[y,x,3]]
    lo, hi = min(leg), max(leg)
    for y in range(20*k, 26*k):
        for x in range(4*k, 8*k):
            if base[y,x,3]:
                t = (lum(base[y,x]) - lo) / max(hi - lo, 1)
                out[y,x] = bands[min(int(t*len(bands)), len(bands)-1)]
    return out
def rebased(worn, ah, layer, base, light=False):
    out = heavy_rebase(worn, ah, base, light); k = out.shape[1]//64
    if layer != "humanoid": return out if light else netherite_knee(out, base, k)
    hat = np.zeros(out.shape[:2], bool); hat[:16*k, 32*k:] = True
    am, bm = ah[...,3] > 0, base[...,3] > 0
    out[hat] = 0; out[hat & am] = ah[hat & am]
    lum = lambda c: 0.299*float(c[0])+0.587*float(c[1])+0.114*float(c[2])
    crown = [tuple(ah[y,x]) for y,x in zip(*np.nonzero(hat & am))] or [tuple(ah[y,x]) for y,x in zip(*np.nonzero(am))]
    out[hat & bm & ~am] = max(crown, key=lum)
    return out
def sleeved(mat):
  def unique(worn, ah, layer, base):
      out = rebased(worn, ah, layer, base, mat in GEMS); k = out.shape[1]//64
      if layer != "humanoid": return out
      head = np.zeros(out.shape[:2], bool); head[:16*k, :32*k] = True
      restore = head & (ah[...,3] > 0) & (out[...,3] == 0)
      out[restore] = ah[restore]
      # The neck: heavy plating cuts a deep V into the chest front; the original's opening is only its top row, so the
      # original's own pixels fill the rest back in.
      front = np.zeros(out.shape[:2], bool); front[20*k:32*k, 20*k:28*k] = True
      refill = front & (ah[...,3] > 0) & (out[...,3] == 0)
      out[refill] = ah[refill]
      return out
  return unique
# Arsonist and ruby get the full treatment (face mask, continuous sleeve, narrow neck, closed glove ends); lunar only
# needs the netherite rebase.
GEMS = {"ruby"}
UNIQUE = {"arsonist": sleeved("arsonist"), "ruby": sleeved("ruby"), "lunatic": rebased}
# Sets whose worn textures were lopsided: the left half of each head and body face (top, bottom, front, back) is mirrored
# onto its right half. The 64x32 layout has one arm and one leg, which the model mirrors itself; the horns aren't touched.
MIRRORED = {"arsonist", "lunatic", "shadow"}
FACES = [(8,0,8,8),(16,0,8,8),(8,8,8,8),(24,8,8,8),(20,16,8,4),(28,16,8,4),(20,20,8,12),(32,20,8,12)]
def mirror_faces(a):
    b = a.copy(); k = a.shape[1]//64
    for x,y,w,h in FACES:
        x,y,w,h = x*k,y*k,w*k,h*k; half = w//2
        b[y:y+h, x+w-half:x+w] = a[y:y+h, x:x+half][:, ::-1]
    return b
MATS = [a for a in sys.argv[1:] if not a.startswith('--')]
# Leggings first: arsonist's chest layer borrows from its finished leggings.
WORN = {"humanoid_leggings": "humanoid_leggings", "humanoid": "humanoid"}
for mat in MATS:
    SRC = [load(f"{R}/{mat}/aerialhell_reference/entity__equipment__{l}__{mat}.png") for l in WORN]
    for layer in WORN:
        ah = load(f"{R}/{mat}/aerialhell_reference/entity__equipment__{layer}__{mat}.png")
        # Kits that get their own heavy look are built on the heavy set that matches their material: gems (ruby) on heavy
        # diamond's faceted plating, matte metals (arsonist, lunar) on heavy netherite. The rest stay on heavy iron.
        metal = "diamond" if mat in GEMS else "netherite" if mat in UNIQUE else "iron"
        base = load(f"{R}/heavy_{metal}_base/entity__equipment__{layer}__heavy_{metal}.png")
        worn = fit_worn(ah, base, icon_outline(mat), legs=layer == "humanoid_leggings")
        if mat in UNIQUE: worn = UNIQUE[mat](worn, ah, layer, base)
        if mat in MIRRORED: worn = mirror_faces(worn)
        img = Image.fromarray(worn)
        for d in (R, "aerialhell_armor"): img.save(f"{d}/{mat}/entity/equipment/{layer}/heavy_{mat}.png")
# Icons were hand-edited afterwards, so they're only regenerated when asked: --icons.
for mat in (MATS if '--icons' in sys.argv else []):
    for piece in ("helmet","chestplate","leggings","boots"):
        ah = load(f"{R}/{mat}/aerialhell_reference/item__{mat}_{piece}.png")
        base = load(f"{R}/heavy_iron_base/item__heavy_iron_{piece}.png")
        Image.fromarray(fit(ah, base)).save(f"{R}/{mat}/item/heavy_{mat}_{piece}.png")
