import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fa2  # noqa: E402
import pictures  # noqa: E402


def test_fa2_compress_roundtrip():
    rng = np.random.default_rng(0)
    for data in (b"", b"a", bytes(5000), b"abcabcabc" * 100, rng.integers(0, 4, 3000, np.uint8).tobytes(),
                 rng.integers(0, 256, 700, np.uint8).tobytes()):
        assert fa2.decompress(pictures.compress(data)) == data


def test_subtitle_wrap():
    assert pictures.wrap("Damage?") == "Damage?"
    two = pictures.wrap("Torpedoes won't work on something that big.").split("\n")
    assert len(two) == 2 and min(map(len, two)) > 15


def test_tpk_rows_decode_with_the_games_decoder():
    import tpk

    leaves = pictures.disc_files()
    decoder = tpk.Decoder(leaves["GG.EXE"], leaves["ENDING.BIN"])
    for index, _, found in tpk.blocks(leaves["dokabaki.tpk"]):
        if str(index) in ("0.3", "3.3"):  # 4 and 8 bpp
            pixels, depth = pictures.cbit_indices(decoder, found)
            stream = pictures.pack_rows(pixels, (2, depth))
            body = (found[b"cBIT"][:0x20] + stream).ljust(len(found[b"cBIT"]), b"\0")
            assert np.array_equal(pictures.cbit_indices(decoder, {b"cBIT": body})[0], pixels)


def test_sprite_pages_and_the_redrawn_one():
    import spa

    leaves = pictures.disc_files()
    for name, blob in leaves.items():
        if name.endswith(".SPA"):
            spa.pages(blob)  # raises unless its pages end where the file does
    old = leaves["ANA_02.SPA"]
    assert pictures.import_spa(old, {0: np.asarray(spa.decode(old, 0))}) == old
    new = pictures.patch("ANA_02.SPA", old)
    assert len(new) == len(old) and np.array_equal(np.asarray(spa.decode(new, 0)), pictures.english("ANA_02.SPA#0"))


def test_black_lettering_on_opaque_paper_stays_opaque():
    import tpk

    leaves = pictures.disc_files()
    decoder = tpk.Decoder(leaves["GG.EXE"], leaves["ENDING.BIN"])
    sheets = {str(i): f for i, _, f in tpk.blocks(pictures.patch("dokabaki.tpk", leaves["dokabaki.tpk"]))}
    for index, _, found in tpk.blocks(leaves["dokabaki.tpk"]):
        if str(index) in ("3.2", "3.3", "3.4", "3.5", "3.6"):
            clear = [i for i, word in enumerate(tpk.palette(found[b"cCLT"])) if not word]
            old, new = (np.isin(pictures.cbit_indices(decoder, f)[0], clear) for f in (found, sheets[str(index)]))
            assert np.array_equal(old, new), index


def test_strokes_stay_on_every_line():
    import draw

    face, stroke = (np.flatnonzero(np.asarray(draw.mask("II\nII", draw.SANS, 15, s)).max(1) > 128) for s in (0, 2))
    assert (stroke[0], stroke[-1]) == (face[0] - 2, face[-1] + 2)


def test_every_movie_cue_fits():
    import json

    for p in (pictures.ROOT / "script/movie").glob("*.json"):
        for e in json.loads(p.read_text("utf-8"))["entries"]:
            lines = pictures.wrap(e["en"]).split("\n")
            assert len(lines) <= 2 and max(map(len, lines)) <= 40, e["id"]
