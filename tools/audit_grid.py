"""Crazy Car Detailing: 'your Instagram today' and 'a possible future grid', built only from their own posts
(screenshots of their public grid, 2 Dec 2026) plus plain tiles in their own black and gold. Placeholders are marked
'to be photographed' so nothing is passed off as work that doesn't exist yet.
Used by tools/audits.py.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

SRC = Path.home() / "projects/davidslv-photography-studio/outreach/2026-12-02-prospects/img"
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
SANS = "/System/Library/Fonts/HelveticaNeue.ttc"
TW, TH, GAP = 300, 400, 4            # Instagram profile grid is 3:4
BLACK, GOLD, CREAM = (18, 17, 15), (201, 162, 74), (244, 238, 224)

# tiles in their screenshots (1512x805 frame): grid1 rows at y 42-413 and 415-786; grid2 row at y 343-713
G1 = [(197, 42, 475, 413), (476, 42, 755, 413), (756, 42, 1035, 413), (1036, 42, 1314, 413),
      (197, 415, 475, 786), (476, 415, 755, 786), (756, 415, 1035, 786), (1036, 415, 1314, 786)]
G2 = [(197, 343, 475, 713), (476, 343, 755, 713), (756, 343, 1035, 713), (1036, 343, 1314, 713)]


def f(path, size, idx=0):
    return ImageFont.truetype(path, size, index=idx)


CURSOR = (672, 408)   # the mouse pointer sits here in both screenshots; patch it out


def their(file, box, inner=None, centering=(0.5, 0.5)):
    src = Image.open(SRC / file).convert("RGB")
    cx, cy = CURSOR
    patch = src.crop((cx - 30, cy - 4, cx - 2, cy + 26)).resize((30, 32))
    src.paste(patch, (cx - 4, cy - 4))
    im = src.crop(box)
    if inner:
        im = im.crop(inner)
    return ImageOps.fit(im, (TW, TH), Image.LANCZOS, centering=centering)


def wrap(d, text, font, width):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            out.append(cur); cur = w
    return out + [cur]


def quote_tile(text, who):
    t = Image.new("RGB", (TW, TH), BLACK); d = ImageDraw.Draw(t)
    d.text((26, 34), "“", font=f(SERIF, 90), fill=GOLD)
    y = 120
    for ln in wrap(d, text, f(SERIF, 25), TW - 52):
        d.text((26, y), ln, font=f(SERIF, 25), fill=CREAM); y += 34
    d.text((26, TH - 50), who, font=f(SANS, 15), fill=GOLD)
    return t


def stat_tile():
    t = Image.new("RGB", (TW, TH), BLACK); d = ImageDraw.Draw(t)
    d.text((TW / 2, 150), "5.0", font=f(SERIF, 92), fill=GOLD, anchor="mm")
    import math
    for k in range(5):
        cx, cy, r = TW / 2 - 64 + 32 * k, 215, 13
        pts = [(cx + (r if j % 2 == 0 else r * 0.45) * math.sin(j * math.pi / 5),
                cy - (r if j % 2 == 0 else r * 0.45) * math.cos(j * math.pi / 5)) for j in range(10)]
        d.polygon(pts, fill=GOLD)
    d.text((TW / 2, 265), "from 51 Google reviews", font=f(SANS, 18), fill=CREAM, anchor="mm")
    d.text((TW / 2, 330), "Morden", font=f(SANS, 15), fill=(160, 150, 130), anchor="mm")
    return t


def placeholder(title, sub):
    t = Image.new("RGB", (TW, TH), (232, 228, 219)); d = ImageDraw.Draw(t)
    for x in range(10, TW - 10, 14):
        d.line((x, 10, x + 7, 10), fill=(150, 140, 125), width=2); d.line((x, TH - 10, x + 7, TH - 10), fill=(150, 140, 125), width=2)
    for y in range(10, TH - 10, 14):
        d.line((10, y, 10, y + 7), fill=(150, 140, 125), width=2); d.line((TW - 10, y, TW - 10, y + 7), fill=(150, 140, 125), width=2)
    y = 140
    for ln in wrap(d, title, f(SERIF, 30), TW - 60):
        d.text((TW / 2, y), ln, font=f(SERIF, 30), fill=(40, 37, 33), anchor="mm"); y += 38
    y += 10
    for ln in wrap(d, sub, f(SANS, 16), TW - 60):
        d.text((TW / 2, y), ln, font=f(SANS, 16), fill=(100, 94, 85), anchor="mm"); y += 22
    d.text((TW / 2, TH - 44), "to be photographed", font=f(SANS, 14, 1), fill=(156, 74, 38), anchor="mm")
    return t


def grid(tiles, cols=3):
    rows = (len(tiles) + cols - 1) // cols
    g = Image.new("RGB", (cols * TW + (cols - 1) * GAP, rows * TH + (rows - 1) * GAP), (255, 255, 255))
    for i, t in enumerate(tiles):
        g.paste(t, ((i % cols) * (TW + GAP), (i // cols) * (TH + GAP)))
    return g


def build(out_dir):
    out_dir = Path(out_dir)
    today = [their("crazy-ig-grid1.jpg", b) for b in G1[:6]] + [their("crazy-ig-grid2.jpg", b) for b in G2[:3]]
    grid(today).save(out_dir / "grid-today.jpg", quality=86)
    future = [
        their("crazy-ig-grid1.jpg", G1[0], inner=(0, 70, 278, 371), centering=(0.5, 0.6)),          # finished X5, tighter
        their("crazy-ig-grid2.jpg", G2[1]),                                                            # snow foam: process
        placeholder("Before / After", "One ceramic or correction job, same angle, same light"),
        quote_tile("It was that good a finish I took my other car in on the Sunday.", "Stuart May · Google"),
        placeholder("Milan at work", "The hands and the polisher, close up"),
        their("crazy-ig-grid1.jpg", G1[2]),                                                             # finished A-Class
        stat_tile(),
        placeholder("The reflection", "Sky in a freshly polished panel, low angle"),
        their("crazy-ig-grid2.jpg", G2[2]),                                                             # finished BMW
    ]
    grid(future).save(out_dir / "grid-future.jpg", quality=86)


if __name__ == "__main__":
    import sys
    build(sys.argv[1] if len(sys.argv) > 1 else ".")
