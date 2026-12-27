"""ALICE13.FNT: 26 bytes per glyph, 13 rows of u16 LE, bit 15 = left pixel, 13 px wide.

sheets <file.FNT> <outdir>: labelled 8x8 zoomed glyph sheets (label = first glyph number of each row).
"""
import struct
import sys
from pathlib import Path

W = H = 13
SIZE = 26


def rows(font, n):
    return [struct.unpack_from("<H", font, n * SIZE + 2 * y)[0] for y in range(H)]


def sheets(font, outdir, cols=8, per=64, zoom=6):
    from PIL import Image, ImageDraw

    count = len(font) // SIZE
    cell = W * zoom + 18
    for first in range(0, count, per):
        img = Image.new("L", (60 + cols * cell, (per // cols) * cell), 255)
        d = ImageDraw.Draw(img)
        for i in range(min(per, count - first)):
            x, y = 60 + i % cols * cell, i // cols * cell
            if i % cols == 0:
                d.text((8, y + cell // 2), str(first + i), 0, font_size=18)
            d.rectangle([x, y, x + cell - 1, y + cell - 1], outline=180)
            for gy, bits in enumerate(rows(font, first + i)):
                for gx in range(W):
                    if bits & (0x8000 >> gx):
                        px, py = x + 9 + gx * zoom, y + 9 + gy * zoom
                        d.rectangle([px, py, px + zoom - 1, py + zoom - 1], fill=0)
        img.save(Path(outdir) / f"glyph{first:04d}.png")


if __name__ == "__main__":
    Path(sys.argv[3]).mkdir(parents=True, exist_ok=True)
    sheets(Path(sys.argv[2]).read_bytes(), sys.argv[3])
