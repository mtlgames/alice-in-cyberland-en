"""Subtitles for the voiced EVENT cutscenes (docs/re/voices.md): script/voice/eventNN.json -> EVENT.BIN and I_CMDnn.BIN.

EVENT.BIN gets the routine in tools/asm/event_subs.asm. Each I_CMDnn.BIN gets, at +0x1000, the letters, the cues and their text.
The look is the movies' (pictures.subtitle): white bold letters with a dark outline.
"""
import json
import re
import struct
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import draw  # noqa: E402

ASM = ROOT / "tools/asm/event_subs.asm"
BASE, TAIL = 0x80089E60, 0x8009A24C      # EVENT.BIN in memory: start, end of the original
SCRIPT, BLOCK = 0x801EE000, 0x801EF000   # where the game loads I_CMDnn.BIN; where event_subs.asm looks for our part
LIMIT = 0x801F6000                       # the game's stack comes down to about 0x801F7000 (docs/re/voices.md)
VOICE, DRAW, STOP = TAIL, TAIL + 8, TAIL + 16
CALLS = {0x80090FBC: (0x8002BEF0, VOICE), 0x80091060: (0x8002BEF0, VOICE), 0x8008C848: (0x8002BEF0, STOP),
         0x8008C530: (0x8004153C, DRAW), 0x8008D430: (0x8004153C, DRAW), 0x8008DCFC: (0x8004153C, DRAW)}
X, Y, ROWS = 256, 480, 31                # free corner of VRAM: 31 rows of letters, then a row with the two palettes
SIZE, STROKE, PITCH, BOTTOM, WIDE = 15, 2, 17, 217, 312  # BOTTOM: baseline of the last row
FPS = 59.94


def jal(address):
    return struct.pack("<I", 0x0C000000 | address >> 2 & 0x3FFFFFF)


@lru_cache
def routine():
    exe = ROOT / "tools/armips/armips.exe"
    if not exe.exists():
        exe = exe.with_suffix("")
    out = ROOT / "work/build/asm"
    out.mkdir(parents=True, exist_ok=True)
    done = subprocess.run([str(exe), str(ASM), "-root", str(out)], capture_output=True, text=True)
    if done.returncode or done.stdout.strip():
        raise SystemExit(f"{ASM.name}: {done.stdout}{done.stderr}")
    return (out / "event_subs.bin").read_bytes()


def entries(event):
    path = ROOT / f"script/voice/event{event:02}.json"
    return json.loads(path.read_text("utf-8"))["entries"] if path.exists() else []


# ---- letters ----
@lru_cache
def glyph(c):
    """(palette indices, x, y, advance) of one letter; x and y from the pen on the baseline."""
    f = draw.font(draw.SANS, SIZE)
    layers = []
    for stroke in (STROKE, 0):
        im = Image.new("L", (40, 40))
        ImageDraw.Draw(im).text((10, 25), c, 255, font=f, anchor="ls", stroke_width=stroke)
        layers.append(np.asarray(im).astype(int))
    edge, ink = layers
    level = np.rint(ink * 14 / 255).astype(int)
    px = np.where(level > 0, level + 1, edge > 127)
    ys, xs = np.nonzero(px)
    step = round(f.getlength(c))
    if not len(xs):
        return np.zeros((0, 0), int), 0, 0, step
    x, y = xs.min(), ys.min()
    return px[y:ys.max() + 1, x:xs.max() + 1], x - 10, y - 25, step


def width(text):
    return sum(glyph(c)[3] for c in text)


def wrap(text):
    """One row, or the two most even ones."""
    if width(text) <= WIDE:
        return [text]
    words = text.split()
    rows = min(([" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))), key=lambda r: max(map(width, r)))
    if max(map(width, rows)) > WIDE:
        raise ValueError(f"over two rows of {WIDE} px: {text}")
    return rows


def atlas(chars):
    """(pixels, {character: (u, v, page)}): shelves in texture pages of 256 x 31, tallest letters first."""
    pages, where = [], {}
    for c in sorted(chars, key=lambda c: (-glyph(c)[0].shape[0], c)):
        h, w = glyph(c)[0].shape
        if not h:
            continue
        for p, shelves in enumerate(pages + [[]]):
            shelf = next((s for s in shelves if s[1] >= h and s[2] + w <= 256), None)
            top = sum(s[1] for s in shelves)
            if shelf is None and top + h <= ROWS:
                shelf = [top, h, 0]
                shelves.append(shelf)
            if shelf is not None:
                if p == len(pages):
                    pages.append(shelves)
                where[c] = shelf[2], shelf[0], p
                shelf[2] += w
                break
        else:
            raise ValueError("letters do not fit")
    if len(pages) > 4:
        raise ValueError(f"{len(pages)} texture pages, 4 are free")
    px = np.zeros((ROWS, 256 * len(pages)), int)
    for c, (u, v, p) in where.items():
        g = glyph(c)[0]
        px[v:v + g.shape[0], 256 * p + u:256 * p + u + g.shape[1]] = g
    return px, where


def colour(r, g, b):
    return r >> 3 | g >> 3 << 5 | b >> 3 << 10


def palettes():
    dark, light = np.array((8, 8, 16)), np.array((248, 248, 248))
    ramp = [colour(*(int(v) for v in np.rint(dark + (light - dark) * i / 14))) for i in range(1, 15)]
    return [0] + [colour(*map(int, dark))] * 15 + [0, 0] + ramp


# ---- the block behind the cutscene script ----
def block(rows):
    """rows: script/voice entries, id "EVENTnn.CLIP" or "EVENTnn.CLIP.2" for a clip's next line."""
    lines = [wrap(e["en"]) for e in rows]
    chars = sorted({c for text in lines for row in text for c in row})
    px, where = atlas(chars)
    halfwords = px.shape[1] // 4
    image = np.zeros((ROWS + 1, halfwords), "<u2")
    for i in range(4):
        image[:ROWS] |= (px[:, i::4] << 4 * i).astype("<u2")
    image[ROWS, :32] = palettes()

    table = bytearray(8 * 96)
    for c in chars:
        g, x, y, step = glyph(c)
        u, v, p = where.get(c, (0, 0, 0))
        # x and y are kept from going negative: the text's own position allows for it
        struct.pack_into("<8B", table, 8 * (ord(c) - 32), u, 224 + v, g.shape[1], g.shape[0], y + 20, step, 0x14 + p,
                         x + STROKE + 1)

    texts, cues = bytearray(), bytearray()
    text_at = 0x20 + 16 * (len(rows) + 1)
    for e, text in zip(rows, lines):
        clip = e["id"].split(".")[1].encode()
        start, end = (round(e[k] * FPS) for k in ("start", "end"))
        cues += struct.pack("<8sHHHH", clip, start, end, text_at + len(texts), 0)
        for i, row in enumerate(text):
            x = (320 - width(row)) // 2 - STROKE - 1
            y = BOTTOM - PITCH * (len(text) - 1 - i) - 20
            texts += bytes((x, y)) + row.encode("ascii") + b"\0"
        texts += b"\0\0"
    head = text_at + len(texts)
    glyphs = head + -head % 4
    pixels = glyphs + len(table)
    packets = pixels + image.nbytes
    out = struct.pack("<4H3I12x", X, Y, halfwords, ROWS + 1, BLOCK + pixels, BLOCK + glyphs - 8 * 32, BLOCK + packets)
    out += cues + bytes(16) + texts + bytes(-head % 4) + table + image.tobytes()
    assert len(out) == packets
    longest = max(sum(len(r.replace(" ", "")) for r in text) for text in lines)
    if BLOCK + packets + 48 * longest > LIMIT:
        raise ValueError(f"block ends at {BLOCK + packets + 48 * longest:08X}, over {LIMIT:08X}")
    return out


def patch(name, blob, write, log=None):
    """EVENT.BIN or an I_CMDnn.BIN with subtitles; write: insert.write."""
    data = bytearray(blob)
    if name == "EVENT.BIN":
        assert BASE + len(blob) == TAIL
        for at, (old, new) in CALLS.items():
            assert data[at - BASE:at - BASE + 4] == jal(old), hex(at)
            write(data, at - BASE, jal(new), "event subtitles", log)
        write(data, len(blob), routine(), "event subtitles", log)
        return bytes(data)
    rows = entries(int(re.fullmatch(r"I_CMD(\d+)\.BIN", name)[1]))
    if not rows:
        return blob
    assert len(blob) <= BLOCK - SCRIPT
    write(data, len(blob), bytes(BLOCK - SCRIPT - len(blob)) + block(rows), "event subtitles", log)
    return bytes(data)
