"""The disc check itself: writes stay in their ranges, card messages point at English, and damage is reported."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import draw  # noqa: E402
import extract  # noqa: E402
import insert  # noqa: E402
import inserted  # noqa: E402
import pac  # noqa: E402
import pictures  # noqa: E402

if not (extract.ROOT / "work/disc/tree/ALICE.PAC").exists():
    pytest.skip("needs the unpacked disc (tools/build.py)", allow_module_level=True)

# pointer slots of the 19 memory-card messages, 8 apart, the last one "Formatting..."
CARD_SLOTS = {"TITLE.BIN": 0x6C, "ADV.BIN": 0x04, "EYE.BIN": 0x1C, "MAP.BIN": 0xB0}


@pytest.fixture(scope="module")
def files():
    return extract.archive()


@pytest.fixture(scope="module")
def built(files):
    return {name: insert.patch(name, files[name]) for name in inserted.BINARIES}


def test_code_writes_stay_in_their_ranges(files, built):
    for name, data in built.items():
        assert inserted.code_problems(name, files[name], data) == [], name


def test_an_extra_byte_is_reported(files, built):
    data = bytearray(built["KARAOKE.BIN"])
    data[0x1000] ^= 1
    assert inserted.code_problems("KARAOKE.BIN", files["KARAOKE.BIN"], bytes(data))


@pytest.mark.parametrize("name", extract.OVERLAYS)
def test_card_message_pointers_reach_the_english(files, built, name):
    rows = {e["at"][name]: e for e in insert.entries("system.json")}
    seen = []
    for slot in range(CARD_SLOTS[name], CARD_SLOTS[name] + 19 * 8, 8):
        at = struct.unpack_from("<I", files[name], slot)[0] - extract.BASE
        assert built[name][slot:slot + 4] == files[name][slot:slot + 4]
        text = built[name][at:built[name].index(b"\0", at)]
        assert rows[at]["box"] == "card" and text.decode("cp932").strip("\u3000") == insert.full(rows[at]["en"]).decode("cp932")
        assert abs(len(text) - len(rows[at]["en"]) - 16) <= 1, f"{rows[at]['id']} is not centred in 16 cells"
        seen.append(rows[at]["id"])
    assert seen[-1] == "sys.062" and len(set(seen)) == 19


def test_nothing_branches_into_a_rewritten_copy(files):
    for name in extract.OVERLAYS:
        log = []
        insert.patch(name, files[name], log)
        spans = [(pos, pos + len(new)) for pos, _, new, by in log if by == "title copy loop"]
        assert len(spans) == 3
        data = files[name]
        for pos in range(0, len(data) - 3, 4):
            w = struct.unpack_from("<I", data, pos)[0]
            op = w >> 26
            if op in (2, 3):  # j, jal
                target = 0x80000000 + (w & 0x3FFFFFF) * 4 - extract.BASE
            elif op in (1, 4, 5, 6, 7):  # branches
                target = pos + 4 + 4 * struct.unpack("<h", struct.pack("<H", w & 0xFFFF))[0]
            else:
                continue
            for lo, hi in spans:
                assert not (lo < target < hi and not lo <= pos < hi), (name, hex(pos), hex(target))


def rebuilt(files):
    """A small archive with a scene pack and a compressed picture container, original and patched."""
    archive = pac.files((extract.ROOT / "work/disc/tree/ALICE.PAC").read_bytes())
    fa2s = [n for n, b in archive if n.upper().endswith(".FA2") and pictures.patch(n, b) != b]
    keep = {"P1S020A.PAC", fa2s[0], *inserted.BINARIES}
    old = pac.pack([(n, b) for n, b in archive if n in keep])
    new = pac.pack([(n, insert.patch(n, b)) for n, b in pac.files(old)])
    return old, new, fa2s[0]


def test_archive_damage_is_reported(files, monkeypatch):
    old, new, fa2_name = rebuilt(files)
    # only the redraws this small archive holds
    mine = {m.lower() for m, _ in pac.files(pictures.fa2.decompress(files[fa2_name]))}
    mine |= {n.lower() for n, _ in pac.files(old)}
    redraws = [n for n in draw.redraws() if n.lower() in mine]
    monkeypatch.setattr(draw, "redraws", lambda: redraws)
    assert inserted.archive_problems(old, new, new) == []
    original = dict(pac.files(old))
    for name, blob in (("P1S020A.PAC", original["P1S020A.PAC"]), (fa2_name, bytes(len(dict(pac.files(new))[fa2_name])))):
        broken = pac.pack([(n, blob if n == name else b) for n, b in pac.files(new)])
        assert inserted.archive_problems(old, broken, new), name


def test_sprite_pages_are_compared_one_by_one():
    import spa

    name, blob = next((n, b) for n, b in pictures.disc_files().items() if n.endswith(".SPA") and len(spa.pages(b)) > 1)
    broken = bytearray(blob)
    broken[spa.pages(blob)[1][1]] ^= 1
    a, b = (inserted.parts(pac.pack([(name, x)])) for x in (blob, bytes(broken)))
    assert [k for k in a if a[k] != b[k]] == [f"{name}#1"]


def test_an_unsubtitled_movie_with_one_byte_changed_is_reported():
    source = (extract.ROOT / "work/disc/tree/S6A.STR").read_bytes()
    data = bytearray(source)
    frames = pictures.frames_of(source)
    data[frames[0][0] * 2336 + 40] ^= 1
    problems = inserted.movie_problems("S6A.STR", source, bytes(data), pictures.movie_cues()["S6A.STR"])
    assert any("has no subtitle" in p for p in problems)


def test_movie_cache_notices_fonts_and_damage(tmp_path, monkeypatch):
    src, out = tmp_path / "a.str", tmp_path / "b.str"
    src.write_bytes(b"source")
    fonts = tmp_path / "fonts"
    fonts.mkdir()
    (fonts / "a.ttf").write_bytes(b"one")
    monkeypatch.setattr(draw, "FONTS", fonts)
    key = pictures.movie_key(src, [])
    out.write_bytes(b"movie")
    out.with_suffix(".key").write_text(pictures.stamp(out, key))
    assert pictures.fresh(out, key)
    out.write_bytes(b"movle")
    assert not pictures.fresh(out, key)
    (fonts / "a.ttf").write_bytes(b"two")
    assert pictures.movie_key(src, []) != key
