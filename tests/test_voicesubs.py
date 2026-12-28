"""script/voice covers the cutscenes that speak without text, and its blocks fit behind their scripts."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import extract  # noqa: E402
import insert  # noqa: E402
import voice  # noqa: E402
import voicesubs  # noqa: E402

if not (extract.ROOT / "work/disc/tree/ALICE.PAC").exists():
    pytest.skip("needs the unpacked disc (tools/build.py)", allow_module_level=True)


@pytest.mark.parametrize("event", voice.events())
def test_block_spells_the_cues_of_the_cutscene(event):
    rows, clips = voicesubs.entries(event), voice.events()[event]
    ids = [e["id"].split(".")[1] for e in rows]
    assert ids and set(ids) <= set(clips)
    assert sorted(ids, key=clips.index) == ids  # a clip's cues stand together: the routine stops at the next clip
    name = f"I_CMD{event:02}.BIN"
    blob = extract.archive()[name]
    out = voicesubs.patch(name, blob, insert.write)
    block = out[voicesubs.BLOCK - voicesubs.SCRIPT:]
    assert out[:len(blob)] == blob
    for i, e in enumerate(rows):
        clip, start, end, text, _ = struct.unpack_from("<8sHHHH", block, 0x20 + 16 * i)
        shown = []
        while block[text + 1]:
            row = block[text + 2:block.index(0, text + 2)]
            shown.append(row.decode())
            text += len(row) + 3
        assert (clip.rstrip(b"\0").decode(), " ".join(shown)) == (ids[i], e["en"]) and start < end
    assert not any(block[0x20 + 16 * len(rows):][:16])
