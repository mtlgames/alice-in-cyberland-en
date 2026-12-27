"""Images in .tpk archives (hTIX/hFNT blocks, cCLT + cBIT chunks), decoded by running the game's own decoder.

The cBIT data is Huffman-packed; instead of a port, unicorn runs ENDING.BIN 0x80090048 (open) and 0x80090098
(two rows) with GG.EXE loaded for its library calls.

sheets <ALICE.PAC> <outdir>: contact sheets of every tpk image.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tim  # noqa: E402

OVL, STRUCT, CHUNK, BUF0, BUF1, STACK, STOP = (
    0x80089E60, 0x80140000, 0x80150000, 0x80180000, 0x80190000, 0x801F0000, 0x801FF000)


class Decoder:
    def __init__(self, exe, overlay):
        from unicorn import UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32, Uc

        self.exe, self.overlay = exe, overlay
        self.mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN)
        self.mu.mem_map(0, 0x200000)  # kseg0 0x80000000 translates to physical 0

    def write(self, addr, data):
        self.mu.mem_write(addr & 0x1FFFFFFF, data)

    def read(self, addr, n):
        return self.mu.mem_read(addr & 0x1FFFFFFF, n)

    def call(self, addr, a0, a1=0):
        from unicorn import mips_const as m

        for reg, v in ((m.UC_MIPS_REG_A0, a0), (m.UC_MIPS_REG_A1, a1), (m.UC_MIPS_REG_SP, STACK),
                       (m.UC_MIPS_REG_RA, STOP)):
            self.mu.reg_write(reg, v)
        self.mu.emu_start(addr, STOP, count=50_000_000)
        assert self.mu.reg_read(m.UC_MIPS_REG_PC) == STOP, "decoder did not return"

    def rows(self, chunk):
        """(row bytes, height, pixel bytes) of one cBIT chunk, tag and size included."""
        h, rowbytes = struct.unpack_from("<HI", chunk, 0x16)
        text = struct.unpack_from("<I", self.exe, 0x18)[0]
        self.write(text, self.exe[0x800:])
        self.write(OVL, self.overlay)
        self.write(CHUNK, chunk)
        head = bytearray(chunk[8:0x28]) + bytes(32)
        struct.pack_into("<II", head, 0x24, CHUNK + 0x20, BUF0)
        self.write(STRUCT, bytes(head))
        self.call(0x80090048, STRUCT)
        out = bytearray()
        for i in range(h // 2):
            buf = BUF1 if i & 1 else BUF0
            self.call(0x80090098, buf, BUF0 if i & 1 else BUF1)
            out += self.read(buf, rowbytes * 2)
        return rowbytes, h, bytes(out)


def blocks(b):
    """[(index, tag, {chunk tag: chunk bytes})] of a tpk; entries that are not hTIX/hFNT are skipped."""
    count = struct.unpack_from("<I", b)[0]
    for i, off in enumerate(struct.unpack_from(f"<{count}I", b, 4)):
        tag = b[off:off + 4]
        if tag not in (b"hTIX", b"hFNT"):
            # the karaoke archives nest a second offset table
            n = struct.unpack_from("<I", b, off)[0]
            if 0 < n < 256 and struct.unpack_from("<I", b, off + 4)[0] == 4 + 4 * n:
                yield from ((f"{i}.{j}", t, c) for j, t, c in blocks(b[off:]))
            continue
        end, q, found = off + struct.unpack_from("<I", b, off + 4)[0], off + 8, {}
        while q + 8 <= end:
            size = struct.unpack_from("<I", b, q + 4)[0]
            if size < 8:
                break
            found[b[q:q + 4]] = b[q:q + size]
            q += size
        yield i, tag, found


def palette(clut):
    """BGR555 words of a cCLT chunk (16-byte header), or [] without one."""
    return struct.unpack_from(f"<{(len(clut) - 16) // 2}H", clut, 16) if clut else []


def bank_map(name, shape):
    """(h, w) array: which 16-colour row of the CLUT each pixel of a 4 bpp sheet is drawn with."""
    import numpy as np

    out = np.zeros(shape, int)
    top, bank = BANKS.get(name, (0, 0))
    out[top:] = bank
    return out


# the label records in DOKA.BIN (0xB274, 0xB444) draw the lower part of these sheets with palette 6
BANKS = {"dokabaki.tpk#0.2": (120, 6), "dokabaki.tpk#0.3": (48, 6)}


def image(dec, found, name=None):
    from PIL import Image

    bit = found[b"cBIT"]
    depth = struct.unpack_from("<I", bit, 0xC)[0]
    rowbytes, h, data = dec.rows(bit)
    clut = found.get(b"cCLT")
    if depth == 15:
        w, px = rowbytes // 2, [tim.rgb(x) for x in struct.unpack(f"<{len(data) // 2}H", data)]
    else:
        n = 1 << (4 if depth == 4 else 8)
        colours = [tim.rgb(x) for x in palette(clut)]
        colours = (colours or [(i * 255 // (n - 1),) * 3 for i in range(n)]) + [(255, 0, 255)] * 256
        if depth == 4:
            w = rowbytes * 2
            values = [v for x in data for v in (x & 15, x >> 4)]
            banks = bank_map(name, (len(values) // w, w)).ravel().tolist()
            px = [colours[16 * b + v] for b, v in zip(banks, values)]
        else:
            w, px = rowbytes, [colours[x] for x in data]
    im = Image.new("RGB", (w, len(px) // w))
    im.putdata(px)
    return im


def every_image(pacdata):
    leaves = dict(tim.leaves(pacdata))
    dec = Decoder(leaves["GG.EXE"], leaves["ENDING.BIN"])
    for name, blob in leaves.items():
        if name.lower().endswith(".tpk"):
            for i, _, found in blocks(blob):
                # shortcut: 15 bpp pictures (ending.tpk#0, sroll.tpk) decode to black here; see them in-game
                if b"cBIT" in found and found[b"cBIT"][0xC] != 15:
                    yield f"{name}#{i}", found, dec


if __name__ == "__main__":
    items = []
    for label, found, dec in every_image(Path(sys.argv[2]).read_bytes()):
        try:
            items.append((label, image(dec, found)))
        except Exception as e:
            print(label, "failed:", e)
    tim.sheet(items, sys.argv[3], "tpk", (320, 256), 4, 4)
    print(len(items))
