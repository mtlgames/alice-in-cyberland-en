"""Marker coverage, including scenes not visited by the width tour."""
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract
import lettering
import markers
import pac
import scb
import tpk


def test_letters():
    assert len(lettering.font()) == 95*26
    assert len(set(lettering.MASKS.values())) == 95
    for c in lettering.ASCII:
        rows = lettering.letter(c)
        assert len(rows) == 13
        assert max(rows).bit_length() <= 16
        assert all(not r & ((1 << (18-lettering.advance(c)))-1) for r in rows)
        for height, half in ((11, 6), (13, 7)):
            pair = struct.unpack(f"<{height}H", lettering.pair(c+c, height))
            left = lettering.letter(c, height, False)
            assert all(x & ((1 << (17-half))-1) == 0 for x in left)
            assert list(pair) == [x+(x >> half) for x in left]


@pytest.fixture(scope="module")
def marked():
    if not (ROOT / "work/disc/tree/ALICE.PAC").exists():
        pytest.skip("unpack disc first")
    m = markers.Markers()
    files = extract.archive()
    changed = {key: m.patch(key, blob) for key, blob in files.items()}
    m.validate()
    return m, files, changed


def test_scenes(marked):
    m, files, changed = marked
    seen = set()
    for pack, data in extract.scenes(changed):
        name = pack+".PAC"
        assert len(changed[name]) <= len(files[name])
        orig = dict(pac.files(files[name]))
        new = dict(pac.files(changed[name]))
        assert new["ALICE13.FNT"] == lettering.font()
        assert all(new[k] == v for k, v in orig.items() if not k.endswith((".FNT", ".SCB")))
        for key, pos, _ in scb.records(data):
            ident = f"{pack}.{key:08X}"
            seen.add(ident)
            tokens, _ = scb.decode(data, pos)
            group, _, message = m.rows[ident]
            if group.startswith("choice"):
                assert len(scb.encode(tokens[:2])) == 10
                tokens = tokens[2:]
                text = message
                assert sum(t.cmd and t.code == 32 for t in tokens) == (
                    len(message.splitlines()) if group == "choice32" else 0)
                assert sum(t.cmd and t.code == 16 for t in tokens) == message.count("\n")
            else:
                text = " "+m.rows.get(ident+"#name", ("", "", ""))[2]+message
            assert "".join(lettering.ASCII[t.code] for t in tokens if not t.cmd) == "".join(text.split("\n"))
    assert len(seen) == 1868


def test_overlay_slots(marked):
    m, files, changed = marked
    for key in extract.OVERLAYS:
        assert len(files[key]) == len(changed[key])
        for e in m.system:
            at = e["at"][key]
            msg = changed[key][at:at+e["slot"]].split(b"\0")[0].decode("cp932")
            if e["id"] == "sys.055":
                assert msg == e["jp"]
            else:
                assert msg != e["jp"]
                assert re.findall(r"%2?d|%s|\n", msg) == re.findall(r"%2?d|%s|\n", e["jp"])


@pytest.mark.parametrize("name", ["sroll", *extract.SINGERS])
def test_tpk(marked, name):
    m, files, changed = marked
    before, after = files[name+".tpk"], changed[name+".tpk"]
    start = before.index(b"hFNT")
    end = start+struct.unpack_from("<I", before, start+4)[0]
    assert before[:start] == after[:start] and before[end:] == after[end:]
    chunks = next(c for _, tag, c in tpk.blocks(after) if tag == b"hFNT")
    font = chunks[b"cBIT"]
    height = struct.unpack_from("<H", font, 14)[0]
    stream = iter(extract.cstr_words(chunks[b"cSTR"]))
    for e in markers.entries("staffroll.json" if name == "sroll" else "karaoke.json"):
        if name != "sroll" and e["id"].split(".")[1] != name:
            continue
        if e["id"] == "staff.174":
            assert [next(stream) for _ in e["src"]] == [0xff20]*3
        else:
            text = m.rows[e["id"]][2]
            for i in range(0, len(text), 2):
                offset = 20+(next(stream)-1)*height*2
                assert font[offset:offset+2*height] == lettering.pair(text[i:i+2], height)
        for control in extract.cstr_encode(e["sep"], ""):
            assert next(stream) == control
    assert list(stream) in ([], [0])
