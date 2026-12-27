"""PS1 MDEC encoder, version 2 bitstream (.BS stills and .STR frames), and the matching ffmpeg decoder.

Planes are full-range (yuvj420p): y (h, w), cb and cr (h/2, w/2), h and w multiples of 16.
"""
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np

str_ = __import__("str")  # tools/str.py: wraps frames into sectors ffmpeg can demux

QUANT = np.array([
    2, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38,
    22, 22, 26, 27, 29, 34, 37, 40, 22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58,
    26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38, 46, 56, 69, 83], float)
ZIGZAG = np.array(sorted(range(64), key=lambda i: (i // 8 + i % 8, i % 8 if (i // 8 + i % 8) % 2 == 0 else i // 8)))
DCT = np.array([[np.sqrt((1 if u == 0 else 2) / 8) * np.cos((2 * x + 1) * u * np.pi / 16) for x in range(8)]
                for u in range(8)])
# MPEG-1 AC codes (run, level) without the sign bit; anything else is escaped, which is always legal.
_CODES = """0 1 11|1 1 011|0 2 0100|2 1 0101|0 3 00101|3 1 00111|4 1 00110|1 2 000110|5 1 000111|6 1 000101|7 1 000100
0 4 0000110|2 2 0000100|8 1 0000111|9 1 0000101|0 5 00100110|0 6 00100001|1 3 00100101|3 2 00100100|10 1 00100111
11 1 00100011|12 1 00100010|13 1 00100000|0 7 0000001010|1 4 0000001100|2 3 0000001011|4 2 0000001111|5 2 0000001001
14 1 0000001110|15 1 0000001101|16 1 0000001000|0 8 000000011101|0 9 000000011000|0 10 000000010011
0 11 000000010000|1 5 000000011011|2 4 000000010100|3 3 000000011100|4 3 000000010010|6 2 000000011110
7 2 000000010101|8 2 000000010001|17 1 000000011111|18 1 000000011010|19 1 000000011001|20 1 000000010111
21 1 000000010110"""
VLC = {(int(r), int(lv)): (int(c, 2), len(c))
       for r, lv, c in (x.split() for x in _CODES.replace("\n", "|").split("|"))}


def _blocks(plane, size):
    """(rows, cols, 8, 8) blocks of a plane cut into size x size macroblock parts."""
    h, w = plane.shape
    return plane.reshape(h // size, size, w // size, size).swapaxes(1, 2)


def coefficients(y, cb, cr):
    """(N, 64) DCT coefficients in zigzag order; macroblocks column by column, each Cr Cb Y0 Y1 Y2 Y3."""
    ym = _blocks(y, 16).reshape(y.shape[0] // 16, y.shape[1] // 16, 2, 8, 2, 8).swapaxes(3, 4)
    ym = ym.reshape(*ym.shape[:2], 4, 8, 8)
    mb = np.concatenate([_blocks(cr, 8)[:, :, None], _blocks(cb, 8)[:, :, None], ym], axis=2)
    mb = mb.swapaxes(0, 1).reshape(-1, 8, 8).astype(float) - 128
    return (DCT @ mb @ DCT.T).reshape(-1, 64)[:, ZIGZAG]


def _pack(coeffs, qscale):
    """(bytes, number of MDEC words) of the frame at this quantiser scale."""
    q = QUANT[ZIGZAG] * qscale / 8
    q[0] = 2
    levels = coeffs / q
    levels = (np.sign(levels) * np.floor(np.abs(levels) + 0.45)).astype(int)
    levels[:, 0] = np.rint(coeffs[:, 0] / 2)
    levels = np.clip(levels, -512, 511)
    out, acc, bits, words = bytearray(), 0, 0, 0

    def put(value, n):
        nonlocal acc, bits
        acc, bits = acc << n | value, bits + n
        while bits >= 16:
            bits -= 16
            out.extend((acc >> bits & 0xFFFF).to_bytes(2, "little"))
            acc &= (1 << bits) - 1

    rows, cols = np.nonzero(levels[:, 1:])
    starts = np.searchsorted(rows, np.arange(len(levels) + 1))
    values, dc, cols = levels[rows, cols + 1].tolist(), levels[:, 0].tolist(), (cols + 1).tolist()
    for b in range(len(levels)):
        put(dc[b] & 1023, 10)
        last = 0
        for i in range(starts[b], starts[b + 1]):
            run, level = cols[i] - last - 1, values[i]
            last = cols[i]
            code = VLC.get((run, abs(level)))
            if code:
                put(code[0] << 1 | (level < 0), code[1] + 1)
            else:
                put(1 << 16 | run << 10 | level & 1023, 22)
        put(2, 2)  # end of block
        words += 2 + starts[b + 1] - starts[b]
    put(0x1FF, 10)  # end of frame
    put(0, 15)
    return bytes(out), int(words)


def encode(planes, limit, max_words=1 << 20):
    """A .BS frame of at most `limit` bytes (padded to 4), at the finest quantiser that fits."""
    coeffs = coefficients(*planes)
    lo, hi, best = 1, 63, None
    while lo <= hi:
        mid = (lo + hi) // 2
        body, words = _pack(coeffs, mid)
        length = -(-words // 64) * 32  # 32-bit words, a multiple of 32
        size = (8 + len(body) + 3) & ~3
        if size <= limit and length <= max_words:
            best, hi = (struct.pack("<4H", length, 0x3800, mid, 2) + body).ljust(size, b"\0"), mid - 1
        else:
            lo = mid + 1
    if best is None:
        raise ValueError(f"frame does not fit in {limit} bytes")
    return best


def decode(frames, width=320, height=224):
    """[(y, cb, cr)] of the frames, decoded by ffmpeg."""
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "frames.raw"
        src.write_bytes(str_.wrap_bs(frames, width, height))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-an", "-fps_mode", "passthrough",
                              "-f", "rawvideo", "-pix_fmt", "yuvj420p", "-"], capture_output=True, check=True).stdout
    size = width * height * 3 // 2
    if len(raw) != size * len(frames):
        raise ValueError(f"ffmpeg decoded {len(raw) / size} of {len(frames)} frames")
    out = []
    for i in range(len(frames)):
        a = np.frombuffer(raw, np.uint8, size, i * size)
        y, c = a[:width * height], a[width * height:].reshape(2, height // 2, width // 2)
        out.append((y.reshape(height, width), c[0], c[1]))
    return out


def to_rgb(y, cb, cr):
    """(h, w, 3) uint8, JFIF full range."""
    y = y.astype(float)
    cb, cr = (np.repeat(np.repeat(c.astype(float) - 128, 2, 0), 2, 1) for c in (cb, cr))
    rgb = np.stack([y + 1.402 * cr, y - 0.344136 * cb - 0.714136 * cr, y + 1.772 * cb], -1)
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8)


def paste(planes, rgb, changed):
    """The planes with the `changed` (h, w) pixels taken from `rgb`; the rest keeps its exact decoded values."""
    y, cb, cr = (p.copy() for p in planes)
    r, g, b = (rgb[..., i].astype(float) for i in range(3))
    ny = 0.299 * r + 0.587 * g + 0.114 * b
    y[changed] = np.clip(np.rint(ny), 0, 255)[changed]
    quad = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))  # noqa: E731
    share = quad(changed.astype(float))
    for plane, new in ((cb, (b - ny) / 1.772 + 128), (cr, (r - ny) / 1.402 + 128)):
        old = np.repeat(np.repeat(plane.astype(float), 2, 0), 2, 1)
        mixed = quad(np.where(changed, new, old))
        plane[share > 0] = np.clip(np.rint(mixed), 0, 255)[share > 0]
    return y, cb, cr
