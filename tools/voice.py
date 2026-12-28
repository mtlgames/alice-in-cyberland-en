"""Voice clips of XA.XA and the cutscene scripts (I_CMDnn.BIN) that play them without any text (docs/re/voices.md).

    python -X utf8 tools/voice.py list            event, clip, seconds, line of every voiced cutscene
    python -X utf8 tools/voice.py wav OUTDIR      one WAV per cutscene clip
"""
import re
import struct
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract  # noqa: E402

TREE = Path(__file__).resolve().parents[1] / "work/disc/tree"
TABLE = 0xB878           # in SLPS_006.36: {char id[8], s16 blocks, u8 channel, u8 0, u32 first block}, sorted by id
SECTOR, CHANNELS = 2336, 32
RATE = 18900
BLOCK = 4032 / RATE      # seconds: a block is one sector of each of the 32 channels
CALL = re.compile(rb"[\x50\x51]([0-9A-Z]{7,8})\0")  # 0x51 also makes the script wait for the end of the clip


@lru_cache
def table():
    """{clip: (blocks, channel, first block)}"""
    data = (TREE / "SLPS_006.36").read_bytes()
    out, pos = {}, TABLE
    while re.fullmatch(rb"[0-9A-Z]+\0*", data[pos:pos + 8]):
        blocks, channel, _, first = struct.unpack_from("<hBBI", data, pos + 8)
        out[data[pos:pos + 8].rstrip(b"\0").decode()] = blocks, channel, first
        pos += 16
    return out


@lru_cache
def events():
    """{event number: [clip, ...] in the order the script plays them}. A clip missing from the table (6A03090) is silent."""
    out = {}
    for name, blob in extract.archive().items():
        m = re.fullmatch(r"I_CMD(\d+)\.BIN", name)
        clips = [c.decode() for c in CALL.findall(blob) if c.decode() in table()] if m else []
        if clips:
            out[int(m[1])] = clips
    return out


def adpcm(sector, old, older):
    """One mono 4-bit XA sector -> (4032 samples, the last two)."""
    out = []
    for g in range(18):
        group = sector[8 + 128 * g:8 + 128 * (g + 1)]
        for unit in range(8):
            head = group[4 + unit]
            shift, (a, b) = 12 - min(head & 15, 12), ((0, 0), (60, 0), (115, -52), (98, -55))[head >> 4 & 3]
            for i in range(28):
                n = group[16 + 4 * i + unit // 2] >> 4 * (unit & 1) & 15
                s = ((n - 16 if n > 7 else n) << shift) + (old * a + older * b + 32 >> 6)
                old, older = max(-32768, min(32767, s)), old
                out.append(old)
    return out, old, older


def pcm(clip):
    blocks, channel, first = table()[clip]
    out, old, older = [], 0, 0
    with open(TREE / "XA.XA", "rb") as f:
        for block in range(first, first + blocks):
            f.seek((block * CHANNELS + channel) * SECTOR)
            sector = f.read(SECTOR)
            if sector[1] != channel or sector[3] != 4:
                raise ValueError(f"{clip}: block {block} is not mono 18.9 kHz on channel {channel}: {sector[:4].hex()}")
            samples, old, older = adpcm(sector, old, older)
            out += samples
    return np.array(out, np.int16)


def main():
    if sys.argv[1:] == ["list"]:
        for n, clips in events().items():
            for c in clips:
                print(f"{n}\t{c}\t{table()[c][0] * BLOCK:.1f}")
    elif len(sys.argv) == 3 and sys.argv[1] == "wav":
        out = Path(sys.argv[2])
        out.mkdir(parents=True, exist_ok=True)
        clips = sorted({c for clips in events().values() for c in clips})
        with ProcessPoolExecutor(4) as pool:
            for clip, sound in zip(clips, pool.map(pcm, clips, chunksize=8)):
                with wave.open(str(out / f"{clip}.wav"), "wb") as w:
                    w.setparams((1, 2, RATE, 0, "NONE", ""))
                    w.writeframes(sound.tobytes())
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
