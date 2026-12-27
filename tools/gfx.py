"""Pictures with Japanese lettering (docs/re/graphics.md): originals out of ALICE.PAC as full-size PNGs.

export   work/gfx/orig/<name>.png for every picture the redraw list (gfx/list.tsv) names
"""
import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fa2  # noqa: E402
import mbd  # noqa: E402
import pac  # noqa: E402
import spa  # noqa: E402
import tim # noqa: E402
import tpk  # noqa: E402

str_ = __import__("str")  # tools/str.py, the MDEC helper
ORIG, LIST = ROOT / "work/gfx/orig", ROOT / "gfx/list.tsv"


def rows():
    with LIST.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def originals(names):
    """{name: RGB image}. Names: FILE.TIM[@hex offset], FILE.BS, FILE.MBD, FILE.tpk#block, FILE.SPA#page."""
    leaves = {n.split("/")[-1]: b for n, b in tim.leaves((ROOT / "work/disc/tree/ALICE.PAC").read_bytes())}
    out, stills = {}, []
    for name in names:
        if name.endswith(".BS"):
            stills.append(name)
        elif ".tpk#" in name:
            file, block = name.split("#")
            found = {str(i): c for i, _, c in tpk.blocks(leaves[file])}[block]
            out[name] = tpk.image(tpk.Decoder(leaves["GG.EXE"], leaves["ENDING.BIN"]), found, name)
        elif ".SPA#" in name:
            file, page = name.split("#")
            out[name] = spa.decode(leaves[file], int(page))
        elif name.upper().endswith(".MBD"):
            continue
        else:
            file, _, at = name.partition("@")
            out[name] = tim.decode(leaves[file], int(at or "0", 16))
    want = {n for n in names if n.upper().endswith(".MBD")}
    for file, blob in leaves.items() if want else ():
        if file.endswith(".FA2"):
            o = fa2.decompress(blob)
            for _, member, off, size in pac.entries(o):
                if member in want:
                    want.discard(member)
                    out[member] = mbd.screens(o[off:off + size])[0]
    if stills:
        from PIL import Image

        tmp = ORIG / "_tmp.raw"
        tmp.write_bytes(str_.wrap_bs([leaves[n] for n in stills]))
        subprocess.run(["ffmpeg", "-v", "fatal", "-y", "-i", str(tmp), "-an", "-fps_mode", "passthrough",
                        str(ORIG / "_%03d.png")], check=True)
        tmp.unlink()
        for i, n in enumerate(stills, 1):
            frame = ORIG / f"_{i:03d}.png"
            with Image.open(frame) as im:
                out[n] = im.convert("RGB")
            frame.unlink()
    missing = set(names) - {n for n, im in out.items() if im}
    if missing:
        raise SystemExit(f"not found: {sorted(missing)}")
    return out


def png(name):
    return name.replace("#", "_") + ".png"


if __name__ == "__main__":
    if sys.argv[1:] != ["export"]:
        sys.exit(__doc__)
    ORIG.mkdir(parents=True, exist_ok=True)
    for name, im in originals(sorted({r["file"] for r in rows() if r["state"] != "movie"})).items():
        im.save(ORIG / png(name))
        print(name, im.size)
