"""Phase 4: script/ holds all the text, and every entry's src goes back to the original bytes."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract  # noqa: E402
import pac  # noqa: E402
import scb  # noqa: E402

pytestmark = pytest.mark.skipif(not (ROOT / "work/disc/tree/ALICE.PAC").exists(),
                                reason="disc not unpacked (dumpsxiso, see AGENTS.md)")


def script(rel):
    return json.loads((extract.SCRIPT / rel).read_text("utf-8"))["entries"]


@pytest.fixture(scope="module")
def files():
    return extract.archive()


def test_scene_scripts_rebuild(files):
    font = extract.table("font")
    packs = strings = 0
    for pack, data in extract.scenes(files):
        entries = script(f"scene/{pack}.json")
        records = [(key, ident) for key, _, ident in scb.records(data)]
        assert [e["id"] for e in entries] == [f"{pack}.{key:08X}" for key, _ in records]
        streams = [scb.encode(extract.scene_tokens(e["src"], font)) for e in entries]
        assert extract.build_scb(records, streams) == data, pack
        packs += 1
        strings += len(entries)
    assert (packs, strings) == (131, 1868)
    assert len(list((extract.SCRIPT / "scene").glob("*.json"))) == packs


def test_system_strings(files):
    entries = script("system.json")
    assert len(entries) == 63
    # every pointer into the string area reaches an extracted string, or ASCII
    at = {name: {e["at"][name] for e in entries} for name in extract.OVERLAYS}
    for name in extract.OVERLAYS:
        for pos in range(0, extract.SYSTEM_END, 4):
            target = int.from_bytes(files[name][pos:pos + 4], "little") - extract.BASE
            if 0 <= target < extract.SYSTEM_END and target not in at[name]:
                assert files[name][target:files[name].index(b"\0", target)].isascii(), (name, hex(pos))
    # and no run of kanji is left outside them (kana are checked below)
    kanji = re.compile(rb"(?:[\x89-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|\x88[\x9f-\xfc]){2,}")
    for name in extract.OVERLAYS:
        for m in kanji.finditer(files[name][:extract.SYSTEM_END]):
            assert any(m.group() in e["jp"].encode("cp932") for e in entries), (name, hex(m.start()), m.group())
    for name in extract.OVERLAYS:
        for e in entries:
            raw = e["jp"].encode("cp932") + b"\0"
            assert files[name][e["at"][name]:][:len(raw)] == raw, (name, e["id"])
            assert len(raw) <= e["slot"]
    # no kana left in an overlay or EXE outside the extracted strings
    kana = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x96]){2,}")
    known = {e["jp"].encode("cp932") for e in entries}
    for name, blob in files.items():
        if name.endswith((".BIN", ".EXE")):
            for m in kana.finditer(blob):
                assert any(m.group() in s for s in known), (name, hex(m.start()))


@pytest.mark.parametrize("name", [*extract.SINGERS, "sroll"])
def test_cstr_roundtrip(files, name):
    singer = name != "sroll"
    entries = script("karaoke.json" if singer else "staffroll.json")
    prefix = f"kara.{name}." if singer else "staff."
    src = "".join(e["src"] + e["sep"] for e in entries if e["id"].startswith(prefix))
    assert extract.cstr_encode(src, extract.table(name)) == extract.cstr_words(extract.cstr_chunk(files[f"{name}.tpk"]))


def test_script_is_current():
    for rel, entries in extract.extract().items():
        assert [{**e, "en": ""} for e in script(rel)] == entries, f"{rel}: run tools/extract.py"


def test_markup_escapes():
    chars = "あいあ"
    src = "[a:-195,19][d:3][c:7]あ[g:2][nil][cmd:0]"
    tokens = extract.scene_tokens(src, chars)
    assert [t.code for t in tokens] == [0, 2, scb.NONE, 0]
    assert extract.scene_src(tokens, chars) == src
    assert extract.cstr_encode("あ　 [x:40][g:2]", chars) == [1, 0, 0xFF20, 0xFF40, 3]
    assert pac.pack([]) == bytes(20)
