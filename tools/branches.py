"""Which lines follow which answer, read from the scene packs' .GG scripts -> tbl/branches.tsv, for batches.py chapters.

    python -X utf8 tools/branches.py     choice id, option number, its line ids, id where the options meet again

.GG (docs/re/engine.md): 0x41 u32 key = show a line; 0x42 u16 n, u32 key, n u16 file offsets = choice; 0x32 u16 = jump.
An option runs from its offset to the next option's; the last one to where the first option's closing jump lands.
"""
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tim  # noqa: E402

OUT = ROOT / "tbl/branches.tsv"


def key(raw):
    return "%04X%04X" % struct.unpack("<HH", raw)


def shown(gg, start, end, ids):
    return [k for m in re.finditer(rb"(?=\x41(.{4}))", gg[start:end], re.S) if (k := key(m[1])) in ids]


def branches(gg, ids):
    """[(choice, [ids per option], id where they meet or "")]"""
    out = []
    for m in re.finditer(rb"(?=\x42([\2-\4])\0(.{4}))", gg, re.S):
        n, choice = m[1][0], key(m[2])
        if choice not in ids:
            continue
        at = struct.unpack_from(f"<{n}H", gg, m.start() + 7)
        jumps = [struct.unpack_from("<H", gg, a - 2)[0] for a in at[1:] if gg[a - 3] == 0x32]
        # an option may loop back to the question: the options meet at the furthest jump past the last one
        meet = max((j for j in jumps if j >= at[-1]), default=None)
        ends = [*at[1:], meet or at[-1]]
        after = shown(gg, meet, len(gg), ids) if meet else []
        out.append((choice, [shown(gg, a, b, ids) for a, b in zip(at, ends)], after[0] if after else ""))
    return out


if __name__ == "__main__":
    rows = ["choice\toption\tlines\tmeet\n"]
    for name, gg in tim.leaves((ROOT / "work/disc/tree/ALICE.PAC").read_bytes()):
        path = ROOT / f"script/scene/{name.split('.')[0]}.json"
        if name.endswith(".GG") and path.exists():
            ids = [e["id"].split(".")[1] for e in json.loads(path.read_text("utf-8"))["entries"]]
            for choice, options, meet in branches(gg, ids):
                rows += [f"{path.stem}.{choice}\t{i}\t{' '.join(o)}\t{meet}\n" for i, o in enumerate(options, 1)]
    OUT.write_text("".join(rows), encoding="utf-8", newline="\n")
    print(len({r.split("\t")[0] for r in rows[1:]}), "choices")
