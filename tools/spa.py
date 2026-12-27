"""Character sprites (.SPA, docs/re/graphics.md): a header of animation tables, then pages of palette + texture.

A page: u16 256, u16 1, 256 BGR555 colours; u16 width in 16-bit words, u16 height, 8-bit pixels. Five files (window frames,
flashes) have u16 16, u16 16: sixteen 16-colour palettes and 4-bit pixels. Pages follow each other to the end of the file.
"""
import struct

import numpy as np
from PIL import Image

DEPTH = {b"\x00\x01\x01\x00": 8, b"\x10\x00\x10\x00": 4}


def pages(blob):
    """[(offset of the palette, offset of the pixels, width, height, bits)] in pixels, one per page."""
    for start in range(0, len(blob) - 520, 4):
        out, at = [], start
        while bits := DEPTH.get(blob[at:at + 4]):
            words, height = struct.unpack_from("<2H", blob, at + 516)
            out.append((at + 4, at + 520, words * 16 // bits, height, bits))
            at += 520 + 2 * words * height
            if at == len(blob):
                return out
            if at > len(blob) - 520:
                break
    raise ValueError("no pages up to the end of the file")


def palette(blob, at):
    c = np.frombuffer(blob, "<u2", 256, at).astype(int)
    return np.stack([(c >> s & 31) * 255 // 31 for s in (0, 5, 10)], 1)


def decode(blob, page):
    """RGB image; a 4-bit page in shades of its colour numbers, since its parts use different palettes."""
    colours, at, w, h, bits = pages(blob)[page]
    if bits == 4:
        packed = np.frombuffer(blob, np.uint8, w * h // 2, at)
        return Image.fromarray((np.stack([packed & 15, packed >> 4], 1) * 17).reshape(h, w).astype(np.uint8)).convert("RGB")
    return Image.fromarray(palette(blob, colours)[np.frombuffer(blob, np.uint8, w * h, at).reshape(h, w)].astype(np.uint8))
