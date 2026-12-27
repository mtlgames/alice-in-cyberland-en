"""FA2 decompressor (EVENT.BIN 0x80093AF0): LZSS, 256-byte ring starting at 0xEF, flags MSB first, 1 = literal.

A match is a ring position byte and a 4-bit length (+2); two matches share one length byte (high nibble first).
"""


def decompress(data):
    ring, pos, out, i = bytearray(256), 0xEF, bytearray(), 0
    spare = None

    def put(b):
        nonlocal pos
        ring[pos] = b
        pos = (pos + 1) & 0xFF
        out.append(b)

    while i < len(data):
        flags = data[i]
        i += 1
        for bit in range(7, -1, -1):
            if i >= len(data):
                break
            b = data[i]
            i += 1
            if flags >> bit & 1:
                put(b)
                continue
            if spare is None:
                if i >= len(data):
                    break
                n, spare = data[i] >> 4, data[i] & 15
                i += 1
            else:
                n, spare = spare, None
            for k in range(n + 2):
                put(ring[(b + k) & 0xFF])
    return bytes(out)
