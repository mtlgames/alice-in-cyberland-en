"""Scene script codec: every string of the original disc survives decode -> encode, with no unread bytes between."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pac  # noqa: E402
import scb  # noqa: E402

PAC = ROOT / "work/disc/tree/ALICE.PAC"


def test_codec_flags():
    raw = bytes.fromhex("01700f000007" "3300" "452003" "ff2f03" "0080")
    toks, end = scb.decode(raw, 0)
    assert end == len(raw)
    assert toks[0] == scb.Tok(False, 1, adv=15, delay=0, color=7)
    assert [t.code for t in toks] == [1, 0x33, 0x45, scb.NONE, scb.END]
    assert scb.encode(toks) == raw


@pytest.mark.skipif(not PAC.exists(), reason="disc not unpacked (dumpsxiso, see AGENTS.md)")
def test_original_scripts_roundtrip():
    data = PAC.read_bytes()
    scenes = strings = 0
    for _, name, off, size in pac.entries(data):
        if not name.endswith(".PAC"):
            continue
        sub = data[off:off + size]
        for _, member, o, s in pac.entries(sub):
            if not member.endswith(".SCB"):
                continue
            script = sub[o:o + s]
            recs = scb.records(script)
            pos = 4 + scb.REC.size * len(recs)
            for _, start, _ in sorted(recs, key=lambda r: r[1]):
                assert start == pos, f"{name}: gap before {start:#x}"
                toks, pos = scb.decode(script, start)
                assert scb.encode(toks) == script[start:pos]
                strings += 1
            assert pos == len(script), name
            scenes += 1
    assert (scenes, strings) == (131, 1868)
