"""Every picture on the disc against gfx/survey.tsv, so a picture with Japanese that gfx/list.tsv forgot fails.

export   work/gfx/all/NNNN.png + names.tsv for every distinct picture (loose, inside .FA/.BIN, FA2 members, .BS, tpk, .SPA)
ocr      reads them with rapidocr and writes work/gfx/all/ocr.tsv: a hint for the eye, not a verdict
check    the pictures and movies on the disc are exactly the rows of gfx/survey.tsv, and each `japanese` row is in
         gfx/list.tsv. survey.tsv: file, japanese | none, note
"""
import csv
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fa2  # noqa: E402
import gfx  # noqa: E402
import mbd  # noqa: E402
import pac  # noqa: E402
import spa  # noqa: E402
import tim # noqa: E402
import tpk  # noqa: E402

TREE, ALL, SURVEY = ROOT / "work/disc/tree", ROOT / "work/gfx/all", ROOT / "gfx/survey.tsv"


def members(leaves):
    """{name: MBD bytes}: the first copy of each picture inside the FA2 archives; another picture under a used name
    is listed as ARCHIVE/name."""
    out = {}
    for file, blob in leaves:
        if file.upper().endswith(".FA2"):
            o = fa2.decompress(blob)
            for _, name, off, size in pac.entries(o):
                m = o[off:off + size]
                if name.upper().endswith(".MBD") and m not in (out.get(name), out.get(f"{file}/{name}")):
                    out[name if name not in out else f"{file}/{name}"] = m
    return out


def names():
    """Name of every picture and movie, as gfx/list.tsv spells them."""
    data = (TREE / "ALICE.PAC").read_bytes()
    leaves = list(tim.leaves(data))
    out = [n for n, _ in tim.every_tim(data)] + list(members(leaves))
    out += [n for n, _ in leaves if n.upper().endswith(".BS")]
    out += [f"{n}#{i}" for n, b in leaves if n.lower().endswith(".tpk") for i, _, c in tpk.blocks(b) if b"cBIT" in c]
    out += [f"{n}#{i}" for n, b in leaves if n.upper().endswith(".SPA") for i in range(len(spa.pages(b)))]
    return [n.split("/")[-1] if not n.upper().endswith(".MBD") else n for n in out] + sorted(
        p.name for p in TREE.glob("*.STR"))


def export():
    ALL.mkdir(parents=True, exist_ok=True)
    data = (TREE / "ALICE.PAC").read_bytes()
    leaves = list(tim.leaves(data))
    pics = [(n.split("/")[-1], im) for n, im in tim.every_tim(data)]
    for n, m in members(leaves).items():
        pics += [(n, im) for im in mbd.screens(m)]
    for n, found, dec in tpk.every_image(data):
        try:
            pics.append((n, tpk.image(dec, found)))
        except Exception as e:  # hFNT blocks: raw font rows, not a picture (docs/re/graphics.md)
            print(n, "not exported:", type(e).__name__)
    pics += [(f"{n.split('/')[-1]}#{i}", spa.decode(b, i)) for n, b in leaves if n.upper().endswith(".SPA")
             for i in range(len(spa.pages(b)))]
    stills = sorted({n.split("/")[-1] for n, _ in leaves if n.upper().endswith(".BS")})
    pics += [(n, im) for i in range(0, len(stills), 100) for n, im in gfx.originals(stills[i:i + 100]).items()]
    rows, seen = [], set()
    for name, im in pics:
        h = hashlib.sha1(im.tobytes()).digest()
        if h not in seen:
            seen.add(h)
            im.convert("RGB").save(ALL / f"{len(rows):04d}.png")
            rows.append(f"{len(rows):04d}\t{name}\n")
    (ALL / "names.tsv").write_text("".join(rows), encoding="utf-8", newline="\n")
    print(len(rows), "pictures")


def read(rows):
    import numpy as np
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    engine, out = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1), []
    for number, name in rows:
        im = Image.open(ALL / f"{number}.png").convert("RGB")
        found, _ = engine(np.array(im.resize((im.width * 2, im.height * 2), Image.NEAREST)))
        if found:
            out.append(f"{number}\t{name}\t{' '.join(t for _, t, _ in found)}\n")
    return out


def ocr():
    rows = [r.split("\t") for r in (ALL / "names.tsv").read_text("utf-8").splitlines()]
    with ProcessPoolExecutor(5) as pool:
        lines = sorted(x for part in pool.map(read, [rows[i::5] for i in range(5)]) for x in part)
    (ALL / "ocr.tsv").write_text("".join(lines), encoding="utf-8", newline="\n")
    print(len(lines), "pictures with something read, of", len(rows))


def problems(disc, survey, listed):
    """disc: names; survey: [(name, state)]; listed: names in gfx/list.tsv."""
    known = dict(survey)
    return ([f"{n}: on the disc, not in gfx/survey.tsv" for n in sorted(set(disc) - set(known))]
            + [f"{n}: in gfx/survey.tsv, not on the disc" for n in sorted(set(known) - set(disc))]
            + [f"{n}: state {s!r}" for n, s in survey if s not in ("japanese", "none")]
            + [f"{n}: Japanese, not in gfx/list.tsv" for n, s in survey if s == "japanese" and n not in listed]
            + [f"{n}: in gfx/list.tsv, not on the disc" for n in sorted(set(listed) - set(disc))])


def check():
    with SURVEY.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    bad = problems(names(), [(r["file"], r["state"]) for r in rows], [r["file"] for r in gfx.rows()])
    print("\n".join(bad + [f"{len(rows)} surveyed pictures and movies, {len(bad)} problems"]))
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1:] not in (["export"], ["ocr"], ["check"]):
        sys.exit(__doc__)
    sys.exit(globals()[sys.argv[1]]())
