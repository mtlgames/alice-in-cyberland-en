"""Contact sheets of the MDEC pictures, decoded by ffmpeg's psxstr demuxer (it wants raw 2352-byte sectors).

movies <outdir> <file.STR>...  : one frame every 2 s of each movie (dumpsxiso writes them 2336 bytes/sector).
stills <ALICE.PAC> <outdir>    : every .BS still, wrapped as a one-frame-per-still movie.
"""
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tim  # noqa: E402

SYNC = b"\0" + b"\xff" * 10 + b"\0"


def raw(sector2336, n):
    return SYNC + bytes((0, 2, n % 75, 2)) + sector2336


def sized(sector, width=320, height=224):
    """This game's movie sectors leave width and height 0: fill them in for the demuxer."""
    if sector[2] & 0x0E and sector[8:10] == b"\x60\x01":
        return sector[:24] + struct.pack("<HH", width, height) + sector[28:]
    return sector


def wrap_bs(frames, width=320, height=224):
    out, n = bytearray(), 0
    for number, bs in enumerate(frames, 1):
        count = -(-len(bs) // 2016)
        for i in range(count):
            head = struct.pack("<HHHHIIHH", 0x160, 0x8001, i, count, number, len(bs), width, height)
            body = head + bs[:8] + bytes(4) + bs[i * 2016:(i + 1) * 2016].ljust(2016, b"\0")
            out += raw((bytes((1, 1, 0x48, 0)) * 2 + body).ljust(2336, b"\0"), n)
            n += 1
    return bytes(out)


def ffmpeg(src, pattern, vf):
    # not check=True: a damaged last frame makes ffmpeg exit non-zero after writing every sheet
    r = subprocess.run(["ffmpeg", "-v", "fatal", "-y", "-i", str(src), "-an", "-vf", vf, "-fps_mode",
                        "passthrough", str(pattern)])
    if r.returncode:
        print("ffmpeg exit", r.returncode, "for", pattern)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "movies":
        outdir = Path(sys.argv[2])
        outdir.mkdir(parents=True, exist_ok=True)
        tmp = outdir / "_tmp.raw"
        for movie in map(Path, sys.argv[3:]):
            d = movie.read_bytes()
            tmp.write_bytes(b"".join(raw(sized(d[i:i + 2336]), i // 2336) for i in range(0, len(d), 2336)))
            ffmpeg(tmp, outdir / f"{movie.stem}_%02d.png", "fps=1/2,scale=256:-1,tile=4x8")
        tmp.unlink()
    elif mode == "stills":
        outdir = Path(sys.argv[3])
        outdir.mkdir(parents=True, exist_ok=True)
        stills = [(n, b) for n, b in tim.leaves(Path(sys.argv[2]).read_bytes()) if n.endswith(".BS")]
        tmp = outdir / "_tmp.raw"
        tmp.write_bytes(wrap_bs([b for _, b in stills]))
        ffmpeg(tmp, outdir / "bs_%02d.png", "scale=256:-1,tile=4x6")
        tmp.unlink()
        (outdir / "names.txt").write_text("\n".join(f"{i} {n}" for i, (n, _) in enumerate(stills)), "utf-8")
        print(len(stills))
