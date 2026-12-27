"""pac.py: ALICE.PAC archive. Directory of 20-byte records (name[12], u32 offset, u32 size), an empty record, then
the files, each padded with zeros to 4 bytes. pack(unpacked) gives the original bytes back.

    python -X utf8 tools/pac.py list   ALICE.PAC
    python -X utf8 tools/pac.py unpack ALICE.PAC OUTDIR
"""
import struct
import sys
from pathlib import Path

REC = struct.Struct("<12sII")


def entries(data):
    """[(index, name, offset, size)]; the first file's offset marks the end of the directory."""
    end = REC.unpack_from(data, 0)[1]
    out = []
    for i, pos in enumerate(range(0, end - REC.size + 1, REC.size)):
        name, off, size = REC.unpack_from(data, pos)
        out.append((i, name.split(b"\0")[0].decode("ascii", "replace"), off, size))
    return out


def files(data):
    """[(name, bytes)] in directory order, without the closing empty record."""
    return [(name, data[off:off + size]) for _, name, off, size in entries(data) if name]


def pad(blob):
    return blob + bytes(-len(blob) % 4)


def pack(items):
    """[(name, bytes)] -> archive."""
    offset = (len(items) + 1) * REC.size
    directory, body = [], []
    for name, blob in items:
        directory.append(REC.pack(name.encode("ascii"), offset, len(blob)))
        body.append(pad(blob))
        offset += len(body[-1])
    return b"".join(directory + [bytes(REC.size)] + body)


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("list", "unpack"):
        sys.exit(__doc__)
    data = Path(sys.argv[2]).read_bytes()
    for i, name, off, size in entries(data):
        if sys.argv[1] == "list":
            print(f"{i}\t{name}\t{off:#x}\t{size:#x}")
        else:
            out = Path(sys.argv[3])
            out.mkdir(parents=True, exist_ok=True)
            (out / f"{i:04d}_{name}").write_bytes(data[off:off + size])


if __name__ == "__main__":
    main()
