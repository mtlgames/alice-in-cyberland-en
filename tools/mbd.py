"""MBD image (inside a decompressed FA2): "hMBD", u32 size, chunks {tag, u32 size, ...}.

cBIT: u32 flags, u16 x, y, w (in 16-bit units), h, then 8bpp pixels. cCLT: ends with 256 BGR555 colours.
cMAP (screen tile map) is not decoded: page() shows the raw VRAM pages side by side.

sheets <ALICE.PAC> <outdir>: contact sheets of every MBD's pages.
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


if __name__ == "__main__":
    items = []
    for name, blob in tim.leaves(Path(sys.argv[2]).read_bytes()):
        if not name.endswith(".FA2"):
            continue
        o = fa2.decompress(blob)
        for _, member, off, size in pac.entries(o):
            im = member and page(o[off:off + size])
            if im:
                items.append((member, im))
    tim.sheet(items, sys.argv[3], "mbd", (384, 256), 4, 6)
    print(len(items))
