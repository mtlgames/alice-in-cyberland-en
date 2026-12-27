"""scb.py: scene script text (.SCB inside the P*/PC*/PD* sub-PACs). Format notes: docs/re/text.md.

Header: u16 0, u16 count, then count records {u32 key, u32 text offset, char id[8]}.
Text: a u16 stream. Bit 15 set = command (low 12 bits). Otherwise low 12 bits = glyph (0xFFF = none), and
bit 12 adds an advance word (x: signed 10 bits, y: signed 6 bits), bit 13 a delay byte, bit 14 a colour byte.
"""
import struct
from typing import NamedTuple

REC = struct.Struct("<II8s")
NONE = 0xFFF
END = 0


class Tok(NamedTuple):
    cmd: bool
    code: int             # command number or glyph
    adv: int | None = None
    delay: int | None = None
    color: int | None = None


def records(scb):
    """[(key, offset, id bytes)]"""
    count = struct.unpack_from("<H", scb, 2)[0]
    return [REC.unpack_from(scb, 4 + i * REC.size) for i in range(count)]


def decode(scb, pos):
    """Tokens from pos through the END command, and the offset after it."""
    out = []
    while True:
        w = struct.unpack_from("<H", scb, pos)[0]
        pos += 2
        if w & 0x8000:
            out.append(Tok(True, w & 0x7FFF))
            if w & 0xFFF == END:
                return out, pos
            continue
        adv = delay = color = None
        if w & 0x1000:
            adv = struct.unpack_from("<H", scb, pos)[0]
            pos += 2
        if w & 0x2000:
            delay = scb[pos]
            pos += 1
        if w & 0x4000:
            color = scb[pos]
            pos += 1
        out.append(Tok(False, w & 0xFFF, adv, delay, color))


def encode(tokens):
    out = bytearray()
    for t in tokens:
        if t.cmd:
            out += struct.pack("<H", 0x8000 | t.code)
            continue
        flags = (0x1000 if t.adv is not None else 0) | (0x2000 if t.delay is not None else 0)
        flags |= 0x4000 if t.color is not None else 0
        out += struct.pack("<H", t.code | flags)
        if t.adv is not None:
            out += struct.pack("<H", t.adv)
        if t.delay is not None:
            out.append(t.delay)
        if t.color is not None:
            out.append(t.color)
    return bytes(out)
