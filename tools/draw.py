"""English versions of the pictures in gfx/list.tsv: work/gfx/orig/<name>.png -> work/gfx/en/<name>.png.

    python -X utf8 tools/gfx.py export     originals (needed first)
    python -X utf8 tools/draw.py [NAME..]  draw all, or the named ones
    python -X utf8 tools/draw.py check     every "redraw" row has a picture, the one this code draws, changed only inside
                                           gfx/bounds.tsv; indexed ones use only original colours

Indexed pictures are drawn in the original's own colours, so the importer can map them back to palette indices.
Movie captions are functions of one frame (movie_caption), run on every frame from first to last by the encoder.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

EN, FONTS = ROOT / "work/gfx/en", ROOT / "fonts"
SANS, NARROW, SERIF = "LiberationSans-Bold.ttf", "LiberationSansNarrow-Bold.ttf", "LiberationSerif-Bold.ttf"
ROUND, COMIC = "Fredoka.ttf", "Bangers-Regular.ttf"
WHITE, BLACK = (248, 248, 248), (0, 0, 0)


# ---- lettering ----
@lru_cache(None)
def font(name, size):
    f = ImageFont.truetype(str(FONTS / name), size)
    if name == ROUND:
        f.set_variation_by_axes([700, 100])
    return f


def mask(text, name, size, stroke=0, aa=True, gap=0, align="center"):
    """Tight L mask of the text with its stroke."""
    f = font(name, size)
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    kw = {"font": f, "spacing": gap, "align": align}
    # one anchor box for every stroke width, so stroke layers line up
    x0, y0, x1, y1 = d.multiline_textbbox((0, 0), text, **kw)
    pad = 6
    im = Image.new("L", (int(x1 - x0) + 2 * pad + 2, int(y1 - y0) + 2 * pad + 2), 0)
    # Pillow sets stroked lines further apart; take that back, or line 2's stroke slides off its letters
    kw["spacing"] -= d.textbbox((0, 0), "A", font=f, stroke_width=stroke)[3] + stroke - d.textbbox((0, 0), "A", font=f)[3]
    ImageDraw.Draw(im).multiline_text((pad - x0, pad - y0), text, fill=255, stroke_width=stroke, **kw)
    return im if aa else im.point(lambda v: 255 if v >= 110 else 0)


def lettering(text, name, size, fill, strokes=(), aa=True, gap=0, align="center"):
    """RGBA. fill: a colour, or (top, bottom) for a vertical gradient. strokes: (width, colour), inner first."""
    face = mask(text, name, size, 0, aa, gap, align)
    out = Image.new("RGBA", face.size, (0, 0, 0, 0))
    for width, colour in reversed(strokes):
        out.alpha_composite(tint(mask(text, name, size, width, aa, gap, align), colour))
    out.alpha_composite(tint(face, fill))
    return out.crop(out.getbbox())


def tint(m, colour):
    if isinstance(colour[0], tuple):
        x0, y0, x1, y1 = m.getbbox()
        a, b = (np.array(c, float) for c in colour)
        t = np.clip((np.arange(m.height) - y0) / max(1, y1 - y0 - 1), 0, 1)[:, None, None]
        layer = Image.fromarray(np.broadcast_to(a + (b - a) * t, (m.height, m.width, 3)).astype("uint8"))
    else:
        layer = Image.new("RGB", m.size, colour)
    layer = layer.convert("RGBA")
    layer.putalpha(m)
    return layer


def fit(text, name, box, fill, strokes=(), size=40, **kw):
    """The largest lettering not above `size` that fits the (w, h) box."""
    while size > 5:
        im = lettering(text, name, size, fill, strokes, **kw)
        if im.width <= box[0] and im.height <= box[1]:
            return im
        size -= 1
    raise ValueError(f"{text!r} does not fit {box}")


@lru_cache(None)
def bdf(name):
    glyphs, code, rows = {}, None, None
    for line in (FONTS / name).read_text("latin-1").splitlines():
        key, _, rest = line.partition(" ")
        if key == "ENCODING":
            code = int(rest)
        elif key == "DWIDTH":
            adv = int(rest.split()[0])
        elif key == "BITMAP":
            rows = []
        elif key == "ENDCHAR":
            glyphs[code], rows = (adv, rows), None
        elif rows is not None:
            rows.append((int(line, 16), len(line) * 4))
    return glyphs


def pixel(text, name, fill, outline=None):
    """RGBA text in a bitmap font, tight horizontally, full cell height; outline = 1 px, eight neighbours."""
    glyphs, lines = bdf(name), text.split("\n")
    adv, rows = glyphs[65]
    im = Image.new("L", (adv * max(map(len, lines)) + 2, len(rows) * len(lines) + 2), 0)
    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            for y, (bits, n) in enumerate(glyphs[ord(ch)][1]):
                for x in range(adv):
                    if bits >> (n - 1 - x) & 1:
                        im.putpixel((1 + c * adv + x, 1 + r * len(rows) + y), 255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    if outline:
        out.alpha_composite(tint(grow(im, 1), outline))
    out.alpha_composite(tint(im, fill))
    x0, _, x1, _ = out.getbbox()
    return out.crop((x0, 0, x1, out.height))


def grow(m, n):
    return Image.fromarray(cv2.dilate(np.asarray(m), np.ones((2 * n + 1, 2 * n + 1), np.uint8)))


# ---- placing and cleaning ----
def put(im, layer, x, y, w=None, h=None, align="c"):
    """Paste at x, y; with w, h: inside that box (align l/c/r, vertically centred)."""
    if w is not None:
        if layer.width > w or layer.height > h:
            raise ValueError(f"lettering {layer.size} over box {(w, h)} at {(x, y)}")
        x += {"l": 0, "c": (w - layer.width) // 2, "r": w - layer.width}[align]
        y += (h - layer.height) // 2
    im.paste(layer, (int(x), int(y)), layer)


def box(im, x, y, w, h, colour):
    im.paste(colour, (x, y, x + w, y + h))


def near(arr, colours, tol):
    d = np.stack([np.abs(arr.astype(int) - c).max(axis=2) for c in np.array(colours)])
    return d.min(axis=0) <= tol


def erase(im, area, pick, spread=1, radius=3):
    """Inpaint the pixels of area (x, y, w, h, or a list of polygon points) that pick(int array) selects, grown by
    `spread`."""
    a = np.asarray(im).copy()
    inside = Image.new("L", im.size, 0)
    if isinstance(area, list):
        ImageDraw.Draw(inside).polygon(area, fill=255)
    else:
        box(inside, *area, 255)
    m = np.where((np.asarray(inside) > 0) & pick(a.astype(int)), 255, 0).astype(np.uint8)
    grown = cv2.dilate(m, np.ones((2 * spread + 1,) * 2, np.uint8)) if spread else m
    im.paste(Image.fromarray(cv2.inpaint(a, grown, radius, cv2.INPAINT_TELEA)))


def lum(a):
    return a @ np.array([0.3, 0.59, 0.11])


def warp(im, layer, quad):
    """Paste a layer with its corners (tl, tr, br, bl) on the quad: signs seen at an angle."""
    big = layer.resize((layer.width * 4, layer.height * 4), Image.LANCZOS)
    src = np.float32([(0, 0), (big.width, 0), big.size, (0, big.height)])
    s = 4  # supersample, then shrink: a direct warp to 10 px letters aliases
    m = cv2.getPerspectiveTransform(src, np.float32(quad) * s)
    rgba = np.asarray(big).astype(np.float32)
    rgba[..., :3] *= rgba[..., 3:] / 255
    out = cv2.warpPerspective(rgba, m, (im.width * s, im.height * s))
    out = cv2.resize(out, im.size, interpolation=cv2.INTER_AREA)
    a = out[..., 3:] / 255
    im.paste(Image.fromarray(np.clip(np.asarray(im) * (1 - a) + out[..., :3], 0, 255).astype("uint8")))


def snap(im, orig):
    """Every pixel to the nearest colour the original picture uses."""
    pal = np.array([c for _, c in orig.getcolors(1 << 20)], int)
    a = np.asarray(im).reshape(-1, 3).astype(int)
    uniq, back = np.unique(a, axis=0, return_inverse=True)
    best = np.array([pal[((pal - u) ** 2).sum(axis=1).argmin()] for u in uniq])
    return Image.fromarray(best[back.reshape(-1)].reshape(im.height, im.width, 3).astype("uint8"))


# ---- chapter cards ----
CARDS = {  # title rects of the Japanese, English, (light, dark) of the original lettering
    1: ([(20, 90, 282, 44)], "Jabberwocky", ((40, 208, 120), (0, 72, 48))),
    2: ([(18, 82, 288, 42), (152, 118, 166, 50)], "The Mad Hacker's\nTea Party", ((40, 200, 216), (0, 64, 72))),
    3: ([(18, 82, 200, 38), (18, 114, 284, 44)], "Venus\nOverdrive", ((64, 120, 232), (8, 16, 88))),
    4: ([(18, 90, 284, 44)], "Cybernarchist", ((48, 200, 40), (0, 72, 8))),
    5: ([(104, 90, 112, 36)], "Zone", ((240, 160, 40), (120, 56, 0))),
    6: ([(104, 88, 116, 38)], "Underclassman", ((216, 48, 96), (96, 0, 40))),
}


@lru_cache(None)
def card_art():
    """The six cards with their Japanese titles removed. The character art is the same in all six and the cloud only
    differs in tint, so a pixel under one title comes from a card whose title lies elsewhere."""
    c = np.stack([np.asarray(Image.open(gfx.ORIG / f"SBTI0{i}.TIM.png").convert("RGB")).astype(float)
                  for i in CARDS])
    hidden = np.zeros(c.shape[:3], bool)
    for k, (rects, _, (light, dark)) in enumerate(CARDS.values()):
        ramp = [np.array(dark) + (np.array(light) - dark) * t for t in np.linspace(-0.3, 1.3, 12)]
        for x, y, w, h in rects:
            part = c[k, y:y + h, x:x + w]
            ink = near(part, ramp, 36) | (part.min(axis=2) > 205)  # false hits cost nothing: other cards fill them
            hidden[k, y:y + h, x:x + w] |= cv2.dilate(ink.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    med = np.median(c, axis=0)
    same = (np.abs(c - med).max(axis=3) <= 24).sum(axis=0) >= 4  # four cards agree: no title there, or none matters
    hidden &= ~(same & (np.abs(c - med).max(axis=3) <= 24))
    out = c.copy()
    ys, xs = np.where(hidden.any(axis=0))
    cloud = ~same & ~hidden.any(axis=0)
    tintmap = {}
    for i in range(6):
        for j in range(6):
            src = np.c_[c[j][cloud], np.ones(cloud.sum())]
            tintmap[i, j] = np.linalg.lstsq(src, c[i][cloud], rcond=None)[0]
    left = np.zeros(hidden.shape, np.uint8)
    for y, x in zip(ys, xs):
        seen = [k for k in range(6) if not hidden[k, y, x]]
        for i in (k for k in range(6) if hidden[k, y, x]):
            vals = c[seen, y, x]
            if len(seen) >= 2 and np.abs(vals - np.median(vals, axis=0)).max() <= 24:
                out[i, y, x] = np.median(vals, axis=0)  # character art
            elif seen:
                out[i, y, x] = np.mean([np.r_[c[j, y, x], 1] @ tintmap[i, j] for j in seen], axis=0)
            else:
                left[i, y, x] = 255
    out = np.clip(out, 0, 255).astype(np.uint8)
    return [Image.fromarray(cv2.inpaint(out[i], left[i], 3, cv2.INPAINT_TELEA)) for i in range(6)]


def card(n):
    _, text, fill = CARDS[n]
    im = card_art()[n - 1].copy()
    layer = fit(text, ROUND, (284, 74), fill, [(2, WHITE), (3, (32, 24, 48))], size=38, gap=2)
    put(im, layer, 18, 82, 284, 78 if "\n" in text else 54)
    return im


# ---- system menu sheet ----
def con0000(im):
    white, blue, back = (248, 248, 248), (72, 72, 192), im.getpixel((255, 255))
    blue = min((c for _, c in im.getcolors()), key=lambda c: sum(abs(a - b) for a, b in zip(c, blue)))

    def label(x, y, w, text, size, h=16):
        """Antialiased (snap() keeps it in the sheet's own blue shades), every label on one baseline."""
        f = next((f for f in (font(SANS, size), font(NARROW, size)) if f.getlength(text) <= w - 2), None)
        if not f:
            raise ValueError(f"{text!r} over {w} px")
        box(im, x, y, w, h, back)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((1, h - 4), text, blue, f, anchor="ls", stroke_width=1, stroke_fill=blue)
        d.text((1, h - 4), text, white, f, anchor="ls")
        part = im.crop((x, y, x + w, y + h))
        part.paste(layer, (0, 0), layer)
        im.paste(snap(part, inks), (x, y))

    # the load menu's palette turns the sheet's other blues magenta: use only the shades of the first title row
    inks = im.crop((0, 0, 256, 15)).copy()

    for x, y, w, text in ((0, 0, 104, "Jabberwocky"), (104, 0, 152, "Venus Overdrive"),
                          (0, 16, 144, "Mad Hacker's Tea Party"), (144, 16, 48, "Extra"), (192, 16, 64, "Fantomas"),
                          (0, 32, 104, "Cybernarchist"), (104, 32, 40, "Zone")):
        label(x, y, w, text, 13, 15)  # row 15 is the selection line
    for x, y, w, text in ((144, 32, 48, "Save"), (192, 32, 64, "Sound"), (0, 48, 48, "Load"), (48, 48, 80, "Config"),
                          (128, 48, 48, "Color"), (176, 48, 80, "Message"), (0, 64, 48, "Voice"),
                          (48, 64, 64, "Stereo"), (112, 64, 64, "Mono"), (0, 80, 48, "Fast"), (64, 80, 48, "Normal"),
                          (128, 80, 48, "Slow"), (96, 160, 80, "New Game"), (16, 192, 112, "Sound Test"),
                          (128, 192, 48, "Alice"), (176, 192, 48, "Rena"), (176, 208, 48, "Juri"),
                          (16, 224, 64, "Leave"), (80, 224, 80, "Continue")):
        label(x, y, w, text, 15)


# ---- windows, alerts, small sheets ----
def a05d2000(im):
    back = im.getpixel((250, 250))
    box(im, 0, 0, 216, 128, back)
    # the window shows two cells side by side as one 272 px row: `cut` px of the upper one, then the lower one
    for y, cut, text in ((0, 200, "Unknown program file detected"), (64, 216, "TYPE: Parasite Bomb")):
        row = Image.new("RGB", (272, 32), back)
        put(row, lettering(text, SERIF, 19, WHITE), 4, 0, 264, 32)
        im.paste(row.crop((0, 0, cut, 32)), (0, y))
        im.paste(row.crop((cut, 0, 272, 32)), (0, y + 32))


def a06a0401(im):
    colours = [c for _, c in im.getcolors()]
    ink = min(colours, key=lambda c: abs(c[0] - 40) + abs(c[1] - 40) + abs(c[2] - 64))

    def text(x, y, w, h, words, align="l"):
        box(im, x, y, w, h, max(im.crop((x, y, x + w, y + h)).getcolors())[1])
        put(im, fit(words, SANS, (w, h), ink, size=12, align="left", gap=2), x, y, w, h, align)

    text(35, 35, 121, 28, "Jacking in this way\nis not recommended.")
    for x, w, words in ((43, 32, "Force"), (95, 53, "Cancel")):
        box(im, x, 69, w, 12, max(im.crop((x, 69, x + w, 81)).getcolors())[1])
        put(im, fit(words, SANS, (w, 12), ink, size=12), x, 69, w, 12)
    text(10, 102, 144, 42, "This data is locked.\nEnter the password.")
    text(5, 216, 118, 28,"Now jacking in to\nCyberland Level 1.")
    text(138, 211, 110, 15, "Jack in?", "c")


def emer00(im):
    colours = [c for _, c in im.getcolors()]
    red = max(colours, key=lambda c: c[0] - c[1] - c[2])
    back = im.getpixel((128, 46))
    a = np.asarray(im).copy()
    for x, y, w, h in ((48, 26, 47, 48), (161, 26, 48, 48), (91, 55, 74, 27)):
        part = a[y:y + h, x:x + w].astype(int)
        # lettering only: reds, whites and greys with their black edge; the green and blue circuit lines stay
        circuit = (part[..., 1] > part[..., 0] + 20) | (part[..., 2] > part[..., 0] + 40)
        part[~circuit] = back
        a[y:y + h, x:x + w] = part
    im.paste(Image.fromarray(a))
    put(im, lettering("WARNING", SANS, 28, red, [(1, BLACK)], aa=False), 50, 42, 157, 24)
    put(im, pixel("ENEMY APPROACHING", "7x13B.bdf", WHITE, BLACK), 60, 64, 137, 15)


def kara_spr(im):
    yellow = im.getpixel((113, 52))
    purple = min((c for _, c in im.getcolors()), key=lambda c: abs(c[0] - 160) + c[1] + abs(c[2] - 248))
    box(im, 112, 78, 77, 15, im.getpixel((2, 100)))
    layer = pixel("ONLINE KARAOKE", "6x13B.bdf", yellow, purple)
    put(im, layer, 189 - layer.width, 78)


def map0000(im):
    # boutique: white script on wood; karaoke: free-standing letters on the roof
    colours = [c for _, c in im.getcolors()]
    erase(im, (90, 5, 48, 23), lambda a: a.min(axis=2) > 120, 1, 2)
    put(im, fit("Boutique", SANS, (47, 16), WHITE, [(1, (56, 16, 0))], size=13), 89, 8, 48, 16)
    magenta = max(colours, key=lambda c: c[0] + c[2] - 3 * c[1])
    back = im.getpixel((255, 255))
    word = pixel("KARAOKE", "6x13B.bdf", (248, 240, 0), (96, 0, 0))
    word = word.crop(word.getbbox())
    a = np.asarray(im).copy()
    a[0:20, 142:200] = back
    part = a[20:27, 142:200].astype(int)  # the roof's back edge stays; yellow, brown and magenta letter parts go
    drop = (part[..., 2] < 60) & (part[..., 0] > 60) | near(part, [magenta], 40)
    part[drop] = back
    a[20:27, 142:200] = part
    im.paste(Image.fromarray(a))
    roof = min(colours, key=lambda c: abs(c[0] - 48) + abs(c[1]) + abs(c[2] - 96))
    ImageDraw.Draw(im).polygon([(150, 21), (192, 21), (190, 27), (172, 32), (152, 27)], fill=roof)
    put(im, word, 171 - word.width // 2, 11)
    a = np.asarray(im).copy()  # the 1 px magenta edge every building has
    part = a[0:34, 142:200]
    empty = (part == back).all(axis=2)
    solid = (~empty & ~near(part, [magenta], 8)).astype(np.uint8)
    part[empty & (cv2.dilate(solid, cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))) > 0)] = magenta
    im.paste(Image.fromarray(a))


def map_sib(im):
    # the gate over the shopping street: white brush letters on a red board
    a = np.asarray(im).copy()
    part = a[222:235, 352:382]
    board = max(im.crop((352, 220, 382, 235)).getcolors())[1]
    part[~near(part, [board], 40)] = board
    im.paste(Image.fromarray(a))
    put(im, fit("CENTER", NARROW, (29, 9), WHITE, size=10), 352, 223, 30, 10)


# ---- janken minigame ----
def doka_names(im):
    back = im.getpixel((150, 5))
    face, red, pink = (248, 208, 0), (248, 0, 0), (248, 120, 120)
    for x, y, w, text in ((200, 0, 56, "Juri"), (184, 24, 56, "Yuko"), (184, 48, 40, "Saki"), (176, 72, 40, "Mai"),
                          (216, 72, 40, "Rena"), (176, 96, 56, "Alice")):
        box(im, x, y, w, 24, back)
        put(im, fit(text, ROUND, (w, 20), face, [(1, red), (2, pink)], size=16, aa=False), x, y, w, 20)  # the plate's middle
    for y, text in ((168, "HOW TO PLAY"), (192, "GAME START")):
        for x0, fill, edge in ((0, (96, 0, 248), (248, 248, 248)), (128, (248, 0, 0), (80, 80, 80))):
            a = np.asarray(im).copy()
            for row in range(y + 4, y + 20):  # stripes: one colour per row between the rivets
                cells = a[row, x0 + 10:x0 + 118]
                vals, n = np.unique(cells, axis=0, return_counts=True)
                a[row, x0 + 10:x0 + 118] = vals[n.argmax()]
            im.paste(Image.fromarray(a))
            put(im, fit(text, COMIC, (104, 17), fill, [(1, edge)], size=20, aa=False), x0 + 10, y + 3, 108, 18)


def doka_calls(im):
    back = im.getpixel((250, 250))
    hot = ((248, 0, 0), [(2, (248, 248, 248))])
    cool = ((0, 248, 248), [(2, (0, 0, 248))])
    big = ((248, 248, 0), [(2, (104, 0, 248))])
    for rect in ((0, 48, 256, 128), (200, 176, 56, 24), (0, 200, 97, 56), (128, 200, 128, 56)):  # digits, heart stay
        box(im, *rect, back)
    for x, y, w, h, text, (fill, strokes) in (
            (0, 48, 168, 24, "Continue?", hot), (168, 48, 64, 24, "Pon!", hot),
            (0, 72, 96, 24, "Let's go!", cool), (96, 80, 120, 24, "No way!", cool),
            (72, 104, 56, 24, "Rena", hot), (0, 104, 72, 24, "Yuko", hot), (128, 104, 48, 24, "Saki", hot),
            (176, 104, 48, 24, "Mai", hot), (0, 128, 72, 24, "Alice", hot), (72, 128, 72, 24, "Juri", hot),
            (144, 128, 96, 24, "Again...", hot), (0, 152, 120, 24, "Janken...", hot), (120, 152, 48, 24, "Pon!", hot),
            (200, 152, 56, 24, "Winner", big), (0, 200, 96, 24, "Draw", big), (128, 200, 40, 24, "Won!", big),
            (168, 200, 72, 24, "Begin!", big), (96, 224, 64, 24, "Round", big)):
        put(im, fit(text, ROUND, (w, h), fill, strokes, size=21, aa=False), x, y, w, h)
    # the two "no. .. battle" cells at y 224 are empty now: gfx/rects.tsv points the first one at "Round"


def doka_logo(im):
    paper = im.getpixel((2, 2))
    a = np.asarray(im).copy()
    a[0:117] = paper
    # the ellipse under the logo: its lower half shows, so mirror it up
    mid = 135
    row = a[141:153].copy()
    a[117:153] = paper
    a[141:153] = row
    for k in range(6, 18):
        a[mid - k] = a[mid + k]
    for k in range(-5, 6):
        a[mid + k] = a[141 + abs(k) % 3]
    im.paste(Image.fromarray(a))
    fire = ((248, 216, 0), (240, 88, 32))
    strokes = [(2, BLACK), (4, WHITE), (6, BLACK)]
    # hard edges: the antialiased logo does not fit its block of dokabaki.tpk
    put(im, fit("SMASH-BASH", COMIC, (300, 78), fire, strokes, size=74, aa=False), 10, 12, 300, 78)
    put(im, fit("JANKEN", COMIC, (230, 66), fire, strokes, size=62, aa=False), 45, 80, 230, 68)


def doka_plaque(im):
    a = np.asarray(im).copy()
    for x0 in (0, 80):
        for top, bottom, left in ((121, 145, 8), (145, 192, 48)):  # vertical stripes: one colour per column
            part = a[top:bottom, x0 + left:x0 + 72]
            for col in range(part.shape[1]):
                p = part[:, col].astype(int)
                yellow = p[(p[:, 0] > 100) & (p[:, 1] * 10 >= p[:, 0] * 9)]
                if len(yellow):
                    vals, n = np.unique(yellow, axis=0, return_counts=True)
                    fill = vals[n.argmax()]
                part[:, col] = fill
    im.paste(Image.fromarray(a))
    for x0, ink in ((0, (248, 0, 0)), (80, (240, 80, 0))):
        edge = [(1, (80, 0, 0))]
        put(im, fit("HOW TO", COMIC, (61, 22), ink, edge, size=24, aa=False), x0 + 9, 122, 62, 23)
        for k, letter in enumerate("PLAY"):
            put(im, fit(letter, SANS, (20, 11), ink, edge, size=14, aa=False), x0 + 49, 145 + 11 * k, 22, 11)


def balloon(im, rect, text, ink, strokes=(), size=22, clear=()):
    """Repaint a flat balloon area (clear: its parts, where the whole rect would cross the edge) and letter it."""
    x, y, w, h = rect
    fill = max(im.crop((x, y, x + w, y + h)).getcolors(1 << 16))[1]
    for part in clear or [rect]:
        box(im, *part, fill)
    put(im, fit(text, COMIC, (w, h), ink, strokes, size=size, aa=False, gap=1), x, y, w, h)


def doka_win(im):
    balloon(im, (10, 18, 105, 44), "PRESS THE D-PAD\nFORWARD!!", BLACK,
            clear=[(10, 18, 105, 22), (50, 40, 66, 22)])
    balloon(im, (24, 131, 92, 26), "IF YOU WIN!", (248, 248, 248))


def doka_lose(im):
    balloon(im, (23, 36, 106, 24), "IF YOU LOSE...", (248, 248, 248))
    balloon(im, (18, 137, 104, 44), "PRESS THE D-PAD\nBACK!!", BLACK,
            clear=[(18, 137, 104, 22), (58, 159, 64, 22)])


def doka_luck(im):
    balloon(im, (11, 26, 188, 34), "GOOD LUCK!!", BLACK, size=34)


def doka_strips(im):
    back = im.getpixel((20, 60))
    black, red = BLACK, (248, 40, 0)
    for x, y, w, h, words in ((72, 0, 26, 152, (("The rules are ", black), ("simple", red))),
                              (128, 0, 24, 72, (("First,", black),)), (104, 48, 24, 115, (("play janken", red),)),
                              (160, 0, 26, 172, (("Press a ", black), ("button", red)))):
        size = 22
        while True:
            f = font(ROUND, size)
            full = "".join(t for t, _ in words)
            if f.getlength(full) <= h - 4 and size <= w - 4:
                break
            size -= 1
        strip = Image.new("RGB", (h, w), back)
        at = (h - f.getlength(full)) / 2
        for t, ink in words:
            m = Image.new("L", strip.size, 0)
            ImageDraw.Draw(m).text((at, w / 2), t, 255, f, anchor="lm")
            strip.paste(ink, (0, 0), m.point(lambda v: 255 if v >= 110 else 0))
            at += f.getlength(t)
        im.paste(strip.rotate(-90, expand=True), (x, y))


# ---- cutscene screens ----
def mail(im):
    box(im, 100, 102, 182, 75, im.getpixel((96, 110)))
    text = lettering("The Keijo kids are having\na party next week. Wanna\ngo check it out?", ROUND, 14, (24, 24, 40),
                     align="left", gap=3)
    put(im, text, 100, 105)
    put(im, lettering("by Juri", ROUND, 15, (24, 24, 40)), 216, 160)


def hologram(im):
    green, void = im.getpixel((300, 6)), im.getpixel((0, 0))
    green = max((c for _, c in im.getcolors()), key=lambda c: c[1])
    hole = np.asarray(im).copy()
    for x, y, w, h in ((342, 17, 73, 42), (373, 48, 86, 40), (326, 75, 74, 18), (375, 90, 100, 20), (326, 111, 71, 22)):
        part = hole[y:y + h, x:x + w]
        part[(part == green).all(axis=2)] = BLACK
    im.paste(Image.fromarray(hole))

    def line(text, x, y, w, h, size):
        layer = fit(text, ROUND, (w, h), BLACK, [(1, green)], size=size, aa=False)
        put(im, layer, x, y, w, h)

    line("Top", 342, 18, 70, 38, 38)
    line("spot! Yay!", 372, 60, 92, 20, 20)
    line("Got a new", 325, 76, 74, 18, 18)
    line("NAVI WATCH?", 374, 91, 100, 19, 18)
    line("Lucky!", 326, 112, 68, 20, 19)
    a = np.asarray(im).copy()  # unmapped tiles hold no pixels
    was = np.asarray(Image.open(gfx.ORIG / "004A0430.MBD.png").convert("RGB"))
    a[(was == void).all(axis=2)] = void
    im.paste(Image.fromarray(a))


MINISTRY = "Ministry of Information Headquarters"


def tero(im):
    a = np.asarray(im).copy()
    low = a[192:]
    low[(low != im.getpixel((0, 0))).any(axis=2)] = BLACK  # unmapped tiles stay as they are
    im.paste(Image.fromarray(a))
    put(im, fit(MINISTRY, NARROW, (190, 15), WHITE, size=16), 64, 192, 192, 16)


# ---- stills ----
def bright(level):
    return lambda a: lum(a) > level


def headline(text, rect):
    """Yellow news caption on the striped studio wall: the wall is vertical panels, so refill it column by column."""
    def run(im):
        x, y, w, h = rect
        a = np.asarray(im).astype(float).copy()
        top, low = a[y + h:y + h + 2, x:x + w].mean(axis=0), a[y + h + 1:y + h + 4, x:x + w].mean(axis=0)
        a[y:y + h, x:x + w] = (top + low) / 2
        im.paste(Image.fromarray(a.astype("uint8")))
        put(im, fit(text, SANS, (w - 4, h), (248, 240, 0), [(1 if h < 15 else 2, BLACK)], size=26), x, y, w, h)
    return run


def news(rects, lines):
    """Title card over a dark picture: inpaint the old lettering, then set the new lines."""
    def run(im):
        for rect in rects:
            erase(im, rect, lambda a: (lum(a) > 105) | (a[..., 0] > a[..., 1] + a[..., 2] + 30) & (a[..., 0] > 90), 4, 4)
        for text, x, y, w, h, colour, size in lines:
            put(im, fit(text, SERIF, (w, h), colour, [(2, BLACK)], size=size, align="left"), x, y, w, h, "l")
    return run


RED = (240, 0, 0)


def ad_139(im):
    a = np.asarray(im).copy()
    bar = a[105:122, 80:304].copy()
    news([(4, 22, 154, 82), (12, 128, 304, 72)], [])(im)
    erase(im, (80, 76, 236, 30), lambda p: (p[..., 0] > p[..., 1] + p[..., 2] + 40) & (p[..., 0] > 110) & (p[..., 1] < 40), 2, 4)
    b = np.asarray(im).copy()
    letter = (bar[..., 0].astype(int) > 100) & (bar[..., 2] < 110)
    cols = [bar[8:16, i][~letter[8:16, i]] for i in range(bar.shape[1])]
    shade = np.array([np.median(c, axis=0) if len(c) else (np.nan,) * 3 for c in cols])
    for i in range(10, 212):  # the bar fades from white to navy: a running median drops the letters' edges
        b[107:121, 80 + i] = np.nanmedian(shade[max(9, i - 12):i + 13], axis=0)
    im.paste(Image.fromarray(b))
    put_tilt = fit("Cybernarchist", SERIF, (150, 30), WHITE, [(2, BLACK)], size=22)
    warp(im, put_tilt, [(6, 62), (146, 20), (153, 44), (13, 86)])
    put(im, fit("Torquemada", SERIF, (212, 44), RED, [(2, BLACK)], size=42), 88, 74, 216, 46)
    put(im, fit("Radical hackers follow him\nlike the founder of a cult!!", SERIF, (300, 62), WHITE, [(2, BLACK)], size=26),
        10, 134, 300, 64)


def sign(steps):
    """steps: ("erase", rect, pick, spread) or ("text", words, font, fill, strokes, quad)"""
    def run(im):
        for step in steps:
            if step[0] == "erase":
                erase(im, *step[1:4], 3)
            else:
                _, words, name, fill, strokes, quad = step
                warp(im, lettering(words, name, 40, fill, strokes), quad)
    return run


def food(quad, rect):
    return [("erase", rect, bright(95), 1), ("text", "FOOD", SANS, (208, 220, 232), (), quad)]


def ad_146(im):
    headline("Digital Art Thefts Continue", (91, 25, 103, 11))(im)
    sign(food([(15, 10), (52, 14), (52, 26), (15, 22)], (12, 6, 44, 22)))(im)


def ana_02(im):
    """The studio on two slanted screens. The left one is a mirror image, headline included; its text runs off the edge."""
    was = np.asarray(im).astype(int)
    r, g, b = was[..., 0], was[..., 1], was[..., 2]
    clear = was.max(-1) == 0  # black is the sprite's transparent colour
    yellow = (abs(r - g) < 50) & (b < g - 25)
    letters = cv2.dilate(yellow.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    band = Image.new("1", im.size)
    for quad in ([(0, 0), (79, 15), (74, 28), (0, 18)], [(6, 114), (119, 87), (119, 107), (12, 125)]):
        ImageDraw.Draw(band).polygon(quad, fill=1)
    a = np.asarray(im).copy()
    a[np.asarray(band) & letters & ~clear & (yellow | (r < b + 15))] = (74, 74, 139)  # the wall; brown hair stays
    im.paste(Image.fromarray(a))
    look = "Digital Art Thefts Continue", SANS, (248, 240, 0), [(3, (32, 32, 82))]
    sign([("text", *look, [(76, 19), (-21, 0), (-23, 12), (73, 29)]),
          ("text", *look, [(12, 115), (111, 94), (113, 106), (15, 125)])])(im)
    a = np.asarray(im).copy()
    a[clear] = 0
    im.paste(Image.fromarray(a))


def ad_39(im):
    cx, cy, r = 139.0, 133.0, 116.0
    yy, xx = np.indices((im.height, im.width))
    band = (np.abs(np.hypot(xx - cx, yy - cy) - r) < 11) & (xx > 80) & (xx < 214)
    erase(im, (76, 0, 142, 48), lambda a: band & (lum(a) < 115) & (a[..., 2] > a[..., 1] + 15), 1, 3)
    # letters along the arch: each one placed and turned on the circle through the panel's middle
    text, f = "Thank you for coming!", font(ROUND, 64)
    total = f.getlength(text) / 4
    s = min(1.0, 126 / total)
    at = -total * s / 2
    for ch in text:
        w = f.getlength(ch) / 4 * s
        if ch != " ":
            ang = (at + w / 2) / r
            glyph = Image.new("RGBA", (int(w * 4 / s) + 8, 88), (0, 0, 0, 0))
            ImageDraw.Draw(glyph).text((4, 4), ch, (72, 24, 88, 255), f)
            hw, hh = glyph.width / 8 * s, 11 * s
            ux, uy = np.array([np.cos(ang), np.sin(ang)]), np.array([-np.sin(ang), np.cos(ang)])
            mid = np.array([cx + r * np.sin(ang), cy - r * np.cos(ang)])
            warp(im, glyph, [mid - ux * hw - uy * hh, mid + ux * hw - uy * hh, mid + ux * hw + uy * hh,
                             mid - ux * hw + uy * hh])
        at += w


# ---- leftovers no code or script names: a sales notice, a trade-show label, an animator's note ----
def sales(im):
    box(im, 0, 0, *im.size, BLACK)
    put(im, fit("ALICE", SANS, (170, 60), WHITE, [(4, (0, 152, 248))], 60), 14, 26, 170, 72)
    put(im, fit("in\nCYBERLAND", SANS, (120, 50), (0, 248, 0), (), 20, align="left"), 190, 40, 120, 56, "l")
    put(im, fit("ON SALE DECEMBER '96", SANS, (290, 30), (248, 40, 0), (), 24), 0, 132, 320, 30)
    put(im, fit("COMING SOON!!", SANS, (290, 40), (248, 248, 0), (), 36), 0, 166, 320, 42)


def title3(im):
    box(im, 0, 0, *im.size, BLACK)
    put(im, pixel("PS EXPO Version", "7x13B.bdf", WHITE), 0, 0, 128, 16)


def a25d0301(im):
    box(im, 20, 40, 54, 16, WHITE)
    put(im, pixel("Top left", "6x13B.bdf", (248, 200, 176)), 20, 40, 54, 16)


# ---- popup windows (SUB_*.SPA) ----
def panel(im, rect, rows, ink=None, size=12):
    """Clear rect (x, y, w, h) with its own background colour and letter `rows` in it, one per equal slice,
    centred. ink: the darkest colour of the rect if not given."""
    x, y, w, h = rect
    colours = im.crop((x, y, x + w, y + h)).getcolors(w * h)
    ink = ink or min((c for _, c in colours if any(c)), key=sum)
    box(im, x, y, w, h, max(colours)[1])
    step = h // len(rows)
    for i, text in enumerate(rows):
        put(im, fit(text, NARROW, (w, step), ink, size=size), x, y + step * i, w, step)


def sub_01(im):
    panel(im, (5, 146, 56, 11), ["Cyberland"])
    ink, white = (24, 24, 40), im.getpixel((250, 160))
    box(im, 163, 158, 89, 30, white)
    box(im, 163, 188, 43, 22, white)
    box(im, 206, 190, 7, 14, white)  # the end of the signature, beside the cat's ear
    put(im, fit("Let's hit the pet\nshop after school!", ROUND, (86, 28), ink, size=13, gap=2), 164, 159, 87, 29)
    put(im, fit("by Juri", ROUND, (40, 16), ink, size=13), 164, 191, 40, 17)


def sub_03(im):
    a = np.asarray(im).astype(int)
    paper = tuple(int(v) for v in np.median(a[60:110, 150:160].reshape(-1, 3), axis=0))
    ink, red = (24, 24, 24), (224, 0, 0)
    box(im, 15, 13, 144, 22, paper)
    put(im, fit("MISSING!", ROUND, (140, 20), (0, 224, 248), [(1, (232, 80, 232))], size=26), 16, 14, 142, 20)
    box(im, 87, 37, 76, 82, paper)
    put(im, fit("SimWorm V3", NARROW, (74, 13), red, size=13), 88, 39, 74, 13)
    body = "His name is\nWocky. He's\na very cute\nworm. Find\nhim and get\na \u00a550,000..."
    put(im, fit(body, NARROW, (74, 64), ink, size=12, gap=1, align="left"), 89, 53, 74, 65, "l")


def sub_05(im):
    panel(im, (163, 44, 90, 11), ["Decompiling"])
    panel(im, (3, 124, 90, 11), ["You've got mail"])
    panel(im, (107, 124, 90, 11), ["Extracting"])
    # the garbled mail: its first line was katakana, so it is garbled again without any
    mail_ink = min((c for _, c in im.crop((3, 184, 108, 244)).getcolors(1 << 12) if any(c)), key=sum)
    panel(im, (3, 182, 106, 62), ["#$%&@[]^~|<>{}*+=", "@(c)\\[[^[#]TM[TM[", "##(c)]\\\\]\\[#]TM\\",
                                  "TM\\TM[#(c)\\\\][\\^", "RQQQRR^R^R^S^S^^^"], mail_ink)
    panel(im, (142, 185, 86, 24), ["VR pet", "tracer data"])


def sub_06(im):
    panel(im, (4, 124, 104, 10), ["Virus Tracer"])
    panel(im, (3, 141, 106, 26), ["The virus has", "already left."], size=13)
    panel(im, (4, 196, 104, 10), ["Virus Tracer"])
    panel(im, (3, 209, 106, 14), ["Scanning..."])


def sub_09(im):
    ink = (24, 24, 24)
    white = im.getpixel((88, 140))
    box(im, 4, 135, 89, 29, white)
    box(im, 4, 164, 62, 22, white)
    box(im, 66, 164, 2, 10, white)  # the end of the last letter, beside the heart
    put(im, fit("Alice", ROUND, (62, 46), ink, size=32), 5, 137, 62, 46)


def sub_12(im):
    ink = min((c for _, c in im.crop((4, 125, 93, 135)).getcolors(1 << 10) if any(c)), key=sum)
    panel(im, (3, 124, 91, 10), ["Top Exam Scores"], ink)
    box(im, 4, 138, 89, 47, max(im.crop((4, 137, 93, 186)).getcolors(1 << 12))[1])
    for i, name in enumerate(("Kumiko Sato", "Alice Minazuki", "Rika Ohashi", "Mutsumi Sasaki")):
        put(im, fit(str(i + 1), NARROW, (8, 11), ink, size=12), 7, 139 + 12 * i, 8, 11)
        put(im, fit(name, NARROW, (75, 11), ink, size=12), 18, 139 + 12 * i, 75, 11, "l")


def sub_13(im):
    a = np.asarray(im).astype(int)
    paper = tuple(int(v) for v in np.median(a[113:181, 89:91].reshape(-1, 3), axis=0))
    ink = (64, 24, 24)
    box(im, 2, 113, 88, 15, paper)
    put(im, fit("Phantom Thief Cat", NARROW, (86, 13), ink, size=13), 3, 113, 86, 14)
    box(im, 90, 113, 19, 68, paper)
    side = fit("STRIKES AGAIN", NARROW, (66, 15), ink, size=14).transpose(Image.ROTATE_270)
    put(im, side, 91, 114, 17, 66)
    panel(im, (4, 196, 104, 11), ["Search Engine"])
    panel(im, (4, 210, 104, 14), ["Searching..."])


def sub_19(im):
    erase(im, (72, 19, 88, 17), lambda p: p.min(axis=2) > 160, 2)  # white name
    # the name is already printed in romaji under it, so the top band takes the ministry, spelled out
    put(im, fit("Ministry of Information", NARROW, (88, 16), WHITE, size=13), 72, 19, 88, 17)
    erase(im, (66, 56, 98, 14), lambda p: lum(p) < 80, 1)  # black post
    put(im, fit("Inspector   Class C", NARROW, (96, 13), (16, 16, 32), size=12), 67, 56, 96, 14)


def sub_20(im):
    ink = min((c for _, c in im.crop((55, 38, 140, 62)).getcolors(1 << 12) if any(c)), key=sum)
    panel(im, (50, 38, 108, 24), ["Not enough memory", "Line disconnected"], ink, size=13)


def sub_21(im):
    a = np.asarray(im).astype(int)
    erase(im, [(98, 56), (122, 42), (132, 56), (108, 72)], lambda p: lum(p) < 200, 1)
    erase(im, (0, 164, 3, 9), lambda p: lum(p) < 225, 0)  # the last stroke, on the slice that holds the corner
    layer = lettering("Class 1-D\nYuka Imai", NARROW, 9, (64, 56, 56), gap=1)
    w, h = layer.size
    t = np.radians(30)
    cx, cy = 107.0, 60.0
    quad = [(cx + x * np.cos(t) + y * np.sin(t), cy - x * np.sin(t) + y * np.cos(t))
            for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    warp(im, layer, quad)


def sub_22(im):
    box(im, 64, 137, 44, 14, BLACK)
    text = fit("Here!", ROUND, (40, 13), WHITE, [(1, (64, 64, 128))], size=14, aa=False)
    put(im, text, 65, 137, 42, 14)


def yuk_05(im):
    erase(im, [(18, 21), (54, 31), (52, 47), (19, 40)], lambda p: lum(p) < 100, 1)
    layer = lettering("Ali-", ROUND, 13, (16, 16, 24))
    warp(im, layer, [(21, 21), (50, 29), (49, 44), (19, 35)])


STILLS = {
    "AD_116A.BS": headline("LEWIS EXHIBITION OPENS", (30, 16, 262, 26)),
    "AD_116B.BS": headline("DIGITAL ART THEFTS CONTINUE", (14, 16, 292, 26)),
    # はきものは きちんと, a notice on the shoe lockers
    "AD_17.BS": sign([("erase", (22, 60, 25, 34), lambda a: lum(a) < 57, 1),
                      ("text", "KEEP\nSHOES\nTIDY", NARROW, (24, 40, 46), (), [(25, 62), (47, 64), (47, 90), (25, 92)])]),
    "AD_118.BS": sign([("erase", (36, 138, 42, 25), bright(60), 1),
                       ("text", "Reception", NARROW, (216, 224, 248), (), [(40, 145), (77, 145), (74, 157), (37, 157)])]),
    "AD_124.BS": sign([("erase", (160, 48, 74, 17), lambda a: lum(a) < 78, 1),
                       ("erase", (188, 63, 32, 14), lambda a: (a[..., 0] > 95) | (lum(a) < 70), 1),
                       ("text", "CYBERLAND", NARROW, (24, 40, 72), (), [(162, 50), (232, 50), (232, 63), (162, 63)]),
                       ("text", "NEWS", SANS, (224, 112, 72), (), [(193, 66), (217, 66), (215, 75), (191, 75)])]),
    "AD_136.BS": news([(8, 22, 304, 182)], [
        ("MIT's educational software", 14, 24, 296, 26, WHITE, 25), ("infected with a", 14, 52, 296, 22, WHITE, 22),
        ("MIND-CONTROL", 14, 76, 296, 30, RED, 34), ("VIRUS!!", 14, 106, 296, 30, RED, 34),
        ("More and more students", 14, 142, 296, 24, WHITE, 23), ("losing their minds!!", 14, 166, 296, 24, WHITE, 23)]),
    "AD_137.BS": news([(6, 28, 312, 164)], [
        ("Swiss bank data", 12, 32, 300, 30, WHITE, 28), ("bank breached!!", 12, 64, 300, 30, WHITE, 28),
        ("Account balances", 12, 112, 300, 30, WHITE, 28), ("altered, funds moved!!", 12, 144, 300, 30, WHITE, 28)]),
    "AD_138.BS": news([(6, 34, 312, 154)], [
        ("British insurers' data", 12, 38, 300, 28, WHITE, 27), ("tampered with!!", 12, 68, 300, 28, WHITE, 27),
        ("POLICYHOLDERS", 12, 104, 300, 36, RED, 32), ("going bankrupt in droves!!", 12, 148, 300, 28, WHITE, 25)]),
    "AD_139.BS": ad_139,
    "AD_145.BS": sign(food([(15, 10), (52, 14), (52, 26), (15, 22)], (12, 6, 44, 22))),
    "AD_146.BS": ad_146,
    "AD_22.BS": sign([("erase", (90, 14, 21, 10), bright(80), 1), ("erase", (246, 47, 30, 12), bright(150), 1),
                      ("text", "FOOD", SANS, (208, 216, 232), (), [(92, 16), (110, 16), (110, 23), (92, 23)]),
                      ("text", "MAXI", SANS, (232, 248, 240), (), [(248, 50), (273, 49), (273, 57), (248, 58)])]),
    "AD_24.BS": sign([("erase", (90, 0, 14, 38), bright(150), 1),
                      ("text", "TA", SANS, (248, 208, 216), (), [(91, 1), (103, 2), (103, 9), (91, 8)]),
                      ("text", "KA", SANS, (248, 208, 216), (), [(91, 14), (103, 14), (103, 21), (91, 21)]),
                      ("text", "N", SANS, (248, 208, 216), (), [(94, 27), (101, 27), (101, 35), (94, 35)])]),
    "AD_37.BS": sign([("erase", (60, 4, 60, 22), lambda a: (a[..., 1] > a[..., 0] + 5) & (a[..., 1] > a[..., 2] + 30), 1),
                      ("erase", (140, 8, 90, 24), lambda a: (a[..., 0] > a[..., 1] + 75), 2),
                      ("text", "Dream", ROUND, (56, 160, 72), (), [(62, 8), (112, 4), (113, 19), (63, 23)]),
                      ("text", "Gondola", ROUND, (216, 40, 48), [(3, (248, 176, 152))], [(142, 10), (226, 10), (226, 32), (142, 32)])]),
    "AD_39.BS": ad_39,
    "AD_93.BS": sign([
        ("erase", [(70, 0), (236, 0), (236, 35), (70, 17)], lambda a: (a[..., 1] > 95) & (a[..., 0] > 150), 1),
        ("text", "TOKYO KARAOKE", ROUND, (240, 152, 48), (), [(74, 4), (230, 19), (230, 34), (74, 23)]),
        ("erase", (264, 18, 56, 18), bright(120), 1),
        ("text", "LIQUOR SHO", NARROW, (208, 232, 216), (), [(266, 20), (322, 28), (322, 38), (266, 31)]),
        ("erase", (200, 97, 18, 20), lambda a: a[..., 0] > a[..., 2] + 45, 1),
        ("text", "KARA\nOKE", NARROW, (200, 120, 56), (), [(201, 99), (215, 100), (215, 113), (201, 112)])]),
    "AD_94.BS": sign([
        ("erase", (0, 34, 60, 30), lambda a: lum(a) < 70, 1),
        ("text", "DINER", SANS, (24, 32, 16), (), [(2, 45), (56, 39), (56, 54), (2, 61)]),
        ("erase", (62, 13, 20, 22), bright(75), 1),
        ("text", "Cut &\nPerm", NARROW, (128, 144, 184), (), [(64, 14), (80, 17), (80, 32), (64, 29)]),
        ("erase", (88, 18, 54, 20), bright(95), 1),
        ("text", "Hair Salon", ROUND, (184, 160, 200), (), [(90, 26), (140, 18), (140, 28), (90, 36)]),
        ("erase", (150, 4, 90, 42), lambda a: (lum(a) > 90) & (a[..., 2] > a[..., 1] + 8), 1),
        ("text", "ASUKA", SANS, (184, 160, 208), (), [(154, 19), (232, 7), (229, 32), (152, 45)])]),
    "AD_97.BS": sign([
        ("erase", (170, 91, 42, 20), bright(95), 1),
        ("text", "SWEETS", NARROW, (208, 192, 200), (), [(173, 97), (210, 92), (210, 103), (173, 108)]),
        ("erase", [(216, 102), (233, 104), (224, 139), (208, 131)], bright(75), 1),
        ("text", "TEA", ROUND, (184, 208, 232), (), [(207, 117), (233, 109), (228, 126), (203, 135)])]),
    # the first letter of an address plate that runs round the pole, over its block number 4-11
    "06B0600.BS": sign([("erase", (215, 1, 28, 38), lambda a: a[..., 2] > a[..., 1] - 45, 2),
                        ("text", "T", SANS, (232, 208, 224), [(3, (104, 64, 88))], [(220, 5), (240, 5), (240, 33), (220, 33)])]),
    "SALES.TIM": sales,
}

INDEXED = {
    "CON0000.TIM": con0000, "A05D2000.TIM": a05d2000, "A06A0401.TIM": a06a0401, "EMER00.TIM": emer00,
    "KARA_SPR.TIM": kara_spr, "MAP0000.TIM": map0000, "MAP_SIB.TIM": map_sib, "dokabaki.tpk#0.2": doka_names, "dokabaki.tpk#0.3": doka_calls,
    "dokabaki.tpk#2.0": doka_logo, "dokabaki.tpk#3.2": doka_plaque, "dokabaki.tpk#3.3": doka_win,
    "dokabaki.tpk#3.4": doka_lose, "dokabaki.tpk#3.5": doka_luck, "dokabaki.tpk#3.6": doka_strips,
    "006D0300.MBD": mail, "004A0430.MBD": hologram, "tero0001.mbd": tero,
    "TITLE3.TIM": title3, "A25D0301.TIM": a25d0301, "ANA_02.SPA#0": ana_02,
    **{f"{f.__name__.upper()}.SPA#0": f for f in (sub_01, sub_03, sub_05, sub_06, sub_09, sub_12, sub_13, sub_19,
                                                  sub_20, sub_21, sub_22, yuk_05)},
}

# movie: (first frame, last frame, caption rect, English, font, size); frames counted from 1 at the disc's own rate
MOVIES = {
    "PROLOGUE.STR": (26, 72, (84, 96, 150, 30), "Tokyo, 21st Century", SERIF, 18),
    "S0A.STR": (6, 45, (98, 188, 122, 24), "System Control Room", SANS, 14),
    "S0P.STR": (16, 999, (62, 186, 190, 26), MINISTRY, NARROW, 15),
}
# frame: how strong the caption is there, measured against its full frames; every other frame is 1
FADES = {
    "PROLOGUE.STR": {26: 0.2, 27: 0.4, 28: 0.6, 29: 0.85, 69: 0.7, 70: 0.5, 71: 0.3, 72: 0.1},
    "S0P.STR": {16: 0.2, 17: 0.6},
}


def caption_ink(p):
    return (p.min(axis=2) > 95) & (p.max(axis=2) - p.min(axis=2) < 75)


def movie_caption(name, frame, number, full):
    """The frame with its Japanese caption replaced. full: a frame with the caption at full strength, which tells where
    the letters of a faded one are."""
    _, _, rect, text, face, size = MOVIES[name]
    x, y, w, h = rect
    fade = FADES.get(name, {}).get(number, 1)
    im = frame.convert("RGB")
    letters = caption_ink(np.asarray(full.convert("RGB")).astype(int))
    erase(im, rect, caption_ink if fade == 1 else lambda p: letters, 4, 3)  # 4: the letters' drop shadow too
    layer = fit(text, face, (min(316, w + 60), h), (232, 232, 232), [(1, (16, 16, 24))], size=size)
    layer.putalpha(layer.getchannel("A").point(lambda v: round(v * fade)))
    put(im, layer, x - 30, y, w + 60, h)
    return im


def draw(name):
    orig = Image.open(gfx.ORIG / gfx.png(name)).convert("RGB")
    if name.startswith("SBTI"):
        return card(int(name[5]))
    im = orig.copy()
    if name in INDEXED:
        INDEXED[name](im)
        return snap(im, orig)
    STILLS[name](im)
    return im


def draw_all(names, save=True):
    """Draw them; save=False only compares with the saved ones, so an old picture can't pass for the current code's."""
    failed = []
    for name in names:
        try:
            im, path = draw(name), EN / gfx.png(name)
            if save:
                im.save(path)
            elif path.exists() and Image.open(path).convert("RGB").tobytes() != im.convert("RGB").tobytes():
                failed.append(f"{name}: saved picture differs from what draw.py draws now")
        except Exception as e:  # one bad picture must not hide the others
            failed.append(f"{name}: {type(e).__name__} {e}")
    return failed


def run(names, save=True):
    cards = [n for n in names if n.startswith("SBTI")]  # one job: they share card_art()
    jobs = [cards] * bool(cards) + [[n] for n in names if n not in cards]
    with ProcessPoolExecutor(4) as pool:
        return [f for fs in pool.map(draw_all, jobs, [save] * len(jobs)) for f in fs]


def redraws():
    return [r["file"] for r in gfx.rows() if r["state"] == "redraw"]


def bounds():
    """gfx/bounds.tsv: {file: [(x, y, w, h)]}, the regions each redraw may change, looked at beside the original."""
    rows = [line.split("\t") for line in (ROOT / "gfx/bounds.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    return {f: [tuple(map(int, b.split(","))) for b in regions.split()] for f, _, regions in rows}


def stray(en, orig, regions):
    """How many pixels differ from the original outside the regions."""
    changed = np.asarray(ImageChops.difference(en, orig)).any(axis=2)
    for x, y, w, h in regions:
        changed[y:y + h, x:x + w] = False
    return int(changed.sum())


def check():
    allowed, names = bounds(), redraws()
    bad = [f"{f}: in gfx/bounds.tsv, not a redraw" for f in sorted(set(allowed) - set(names))] + run(names, save=False)
    for r in gfx.rows():
        if r["state"] == "movie":
            if r["file"] not in MOVIES:
                bad.append(f"{r['file']}: no caption")
        elif r["state"] == "redraw":
            p = EN / gfx.png(r["file"])
            if not p.exists():
                bad.append(f"{r['file']}: not drawn")
                continue
            en, orig = (Image.open(q).convert("RGB") for q in (p, gfx.ORIG / p.name))
            if en.size != orig.size or not ImageChops.difference(en, orig).getbbox():
                bad.append(f"{r['file']}: same picture or another size")
            elif n := stray(en, orig, allowed.get(r["file"], [])):
                bad.append(f"{r['file']}: {n} pixels changed outside gfx/bounds.tsv")
            if r["file"] in INDEXED and {c for _, c in en.getcolors(1 << 20)} - {c for _, c in orig.getcolors(1 << 20)}:
                bad.append(f"{r['file']}: colours outside the original's")
        elif r["state"] != "keep" or r["text"] in ("", "-"):
            bad.append(f"{r['file']}: state {r['state']!r} needs redraw, movie, or keep with a reason")
    print("\n".join(bad + [f"{len(gfx.rows())} pictures, {len(bad)} problems"]))
    return bool(bad)


if __name__ == "__main__":
    EN.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["check"]:
        sys.exit(check())
    names = sys.argv[1:] or redraws()
    failed = run(names)
    print("\n".join(failed + [f"{len(names)} pictures, {len(failed)} failed"]))
    sys.exit(bool(failed))
