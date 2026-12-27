"""MBD image (inside a decompressed FA2): "hMBD", u32 size, chunks {tag, u32 size, ...}.

cBIT: u32 flags, u16 x, y, w (in 16-bit units), h, then 8bpp pixels. cCLT: ends with 256 BGR555 colours.
cMAP: screen tile map over those pages (screens()).

sheets <ALICE.PAC> <outdir>: contact sheets of every MBD screen.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fa2  # noqa: E402
import pac  # noqa: E402
import tim  # noqa: E402


def chunks(m):
    q = 8
    while q + 8 <= len(m):
        size = struct.unpack_from("<I", m, q + 4)[0]
        if size < 8 or q + size > len(m):
            return
        yield m[q:q + 4], m[q + 8:q + size]
        q += size


def page(m):
    from PIL import Image

    pages, clut = [], [(i, i, i) for i in range(256)]
    for tag, body in chunks(m):
        if tag == b"cBIT":
            w, h = struct.unpack_from("<HH", body, 8)
            pages.append((w * 2, h, body[12:12 + w * h * 2]))
        elif tag == b"cCLT" and len(body) >= 512:  # 16-colour ones keep the grey ramp
            clut = [tim.rgb(x) for x in struct.unpack("<256H", body[-512:])]
    if not pages:
        return None
    out = Image.new("RGB", (sum(p[0] for p in pages), max(p[1] for p in pages)))
    x = 0
    for w, h, data in pages:
        im = Image.new("RGB", (w, h))
        im.putdata([clut[b] for b in data])
        out.paste(im, (x, 0))
        x += w
    return out


def screens(m):
    """Each cMAP laid out as the game shows it; the raw pages if there is none.

    cMAP: u32, u16 tile w, h, columns, rows, then tile numbers (0xFFFF = empty), 128 per 128 px page, 8 per row.
    """
    from PIL import Image

    pg = page(m)
    if not pg:
        return []
    out = []
    for body in (b for t, b in chunks(m) if t == b"cMAP"):
        tw, th, cols, rows = struct.unpack_from("<4H", body, 4)
        im = Image.new("RGB", (cols * tw, rows * th), (40, 0, 60))
        for c, t in enumerate(struct.unpack_from(f"<{cols * rows}H", body, 12)):
            if t != 0xFFFF:
                p, r = divmod(t, 128)
                x, y = p * 128 + r % 8 * tw, r // 8 * th
                im.paste(pg.crop((x, y, x + tw, y + th)), (c % cols * tw, c // cols * th))
        out.append(im)
    return out or [pg]


if __name__ == "__main__":
    items = []
    for name, blob in tim.leaves(Path(sys.argv[2]).read_bytes()):
        if not name.endswith(".FA2"):
            continue
        o = fa2.decompress(blob)
        for _, member, off, size in pac.entries(o):
            if member:
                items += [(f"{member} {i}", im) for i, im in enumerate(screens(o[off:off + size]))]
    tim.sheet(items, sys.argv[3], "mbd", (384, 256), 4, 6)
    print(len(items))
