"""PS1 TIM -> PIL image, and contact sheets of every TIM in ALICE.PAC (into sub-PACs, FA and tpk by magic).

sheets <ALICE.PAC> <outdir>: labelled sheets, identical images once. Uses the first CLUT of each TIM.
"""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pac  # noqa: E402


def rgb(v):
    return ((v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3)


def decode(d, pos=0):
    """PIL image of the TIM at pos, or None if the bytes are not a whole TIM."""
    from PIL import Image

    if d[pos:pos + 4] != b"\x10\0\0\0" or len(d) < pos + 20:
        return None
    flags = struct.unpack_from("<I", d, pos + 4)[0]
    if flags not in (0, 1, 2, 3, 8, 9):
        return None
    mode, p, clut = flags & 7, pos + 8, None
    if flags & 8:
        n, _, _, cw, ch = struct.unpack_from("<IHHHH", d, p)
        if n != 12 + cw * ch * 2 or cw not in (16, 256) and cw % 16 or p + n > len(d):
            return None
        clut = [rgb(x) for x in struct.unpack_from(f"<{cw}H", d, p + 12)]
        p += n
    if p + 12 > len(d):
        return None
    n, _, _, ww, h = struct.unpack_from("<IHHHH", d, p)
    if not ww or not h or ww > 1024 or h > 512 or n != 12 + ww * h * 2 or p + n > len(d):
        return None
    data = d[p + 12:p + n]
    w = ww * {0: 4, 1: 2, 2: 1}.get(mode, 1) if mode != 3 else ww * 2 // 3
    im = Image.new("RGB", (w, h))
    if mode == 0:
        clut = clut or [(i * 17,) * 3 for i in range(16)]
        px = [clut[v] for b in data for v in (b & 15, b >> 4)]
    elif mode == 1:
        clut = (clut or [(i,) * 3 for i in range(256)]) + [(255, 0, 255)] * 256
        px = [clut[b] for b in data]
    elif mode == 2:
        px = [rgb(x) for x in struct.unpack(f"<{ww * h}H", data)]
    else:
        px = [tuple(data[y * ww * 2 + x * 3:y * ww * 2 + x * 3 + 3]) for y in range(h) for x in range(w)]
    im.putdata(px)
    return im


def leaves(d, prefix=""):
    for _, name, off, size in pac.entries(d):
        if not name:
            continue
        sub = d[off:off + size]
        if name.upper().endswith(".PAC"):
            yield from leaves(sub, prefix + name + "/")
        else:
            yield prefix + name, sub


def every_tim(data):
    """(label, image) for each TIM found by magic in any file; identical ones once."""
    seen = set()
    for name, blob in leaves(data):
        pos = blob.find(b"\x10\0\0\0")
        while pos >= 0:
            if pos % 4 == 0:
                im = decode(blob, pos)
                if im:
                    h = hashlib.sha1(im.tobytes()).digest()
                    if h not in seen:
                        seen.add(h)
                        yield f"{name}@{pos:x}" if pos else name, im
            pos = blob.find(b"\x10\0\0\0", pos + 4)


def sheet(items, outdir, prefix, cell=(320, 256), cols=4, rows=4):
    from PIL import Image, ImageDraw

    Path(outdir).mkdir(parents=True, exist_ok=True)
    n = cols * rows
    for s in range(0, len(items), n):
        out = Image.new("RGB", (cols * cell[0], rows * (cell[1] + 14)), (40, 0, 60))
        d = ImageDraw.Draw(out)
        for i, (label, im) in enumerate(items[s:s + n]):
            x, y = i % cols * cell[0], i // cols * (cell[1] + 14)
            im = im.copy()
            im.thumbnail(cell)
            out.paste(im, (x, y + 14))
            d.text((x + 2, y), f"{s + i} {label}", (255, 255, 0))
        out.save(Path(outdir) / f"{prefix}{s // n:02d}.png")


if __name__ == "__main__":
    items = list(every_tim(Path(sys.argv[2]).read_bytes()))
    big = [x for x in items if x[1].width >= 128]
    small = [x for x in items if x[1].width < 128]
    sheet(big, sys.argv[3], "big")
    sheet(small, sys.argv[3], "small", (128, 128), 8, 8)
    print(len(items), len(big), len(small))
