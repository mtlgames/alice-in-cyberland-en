"""The inserter's output: scene streams spell the English, and the overlays' rewritten code and pointers work."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import extract  # noqa: E402
import insert  # noqa: E402
import lettering  # noqa: E402
import scb  # noqa: E402

if not (extract.ROOT / "work/disc/tree/ALICE.PAC").exists():
    pytest.skip("needs the unpacked disc (tools/build.py)", allow_module_level=True)

ROWS = {e["id"]: e for e in insert.entries("system.json")}


def test_wrap_leaves_no_word_alone_and_lists_options_on_rows():
    rows = insert.batches.wrap({"speaker": ""}, "Choose one. 1: Open up, please. 2: Open the gate, please.")[0]
    assert rows == ["Choose one.", "1: Open up, please.", "2: Open the gate, please."]
    for path in (extract.SCRIPT / "scene").glob("*.json"):
        for e in insert.entries(f"scene/{path.name}"):
            if "[c16]" not in e["jp"]:
                rows, limit = insert.batches.wrap(e, e["en"])
                assert " ".join(rows).strip() == e["en"].strip() and all(insert.batches.pixels(r) <= limit for r in rows)
                assert len(rows) == 1 or " " in rows[-1], (e["id"], rows)


def test_scene_stream_spells_the_english():
    rows = insert.entries("scene/P1S020A.json")
    for e in rows:
        tokens, _ = scb.decode(insert.scene(e), 0)
        text = "".join(lettering.ASCII[t.code] for t in tokens if not t.cmd and t.code != scb.NONE)
        want = e["en"].replace("[c16]", "").replace("[c32]", "")
        assert text.replace(" ", "").endswith(want.replace(" ", "")), e["id"]


@pytest.mark.parametrize("name", extract.OVERLAYS)
def test_save_titles_are_copied_whole(name):
    from unicorn import UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32, Uc, mips_const as m

    data = insert.patch_overlay(name, extract.archive()[name])
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN)
    mu.mem_map(0, 0x200000)
    mu.mem_write(insert.BASE & 0x1FFFFFFF, data)
    copied = []
    for pos in range(8, len(data), 4):
        w = insert.word(data, pos)
        if w >> 16 != 0x3408 or insert.word(data, pos + 4) != 0x91220000:  # the loop's ori t0 + lbu
            continue
        src, dst = (insert.word(data, pos - 8) >> 21 & 31), (insert.word(data, pos - 4) >> 21 & 31)
        # find the title the site loads into src: the lui/addiu pair just above it
        address = next(a for key in insert.TITLE_SLOTS for a in candidates(name, data, key, pos - 8, src))
        mu.reg_write(m.UC_MIPS_REG_0 + src, address)
        mu.reg_write(m.UC_MIPS_REG_0 + dst, 0x80100000)
        mu.mem_write(0x100000, b"\xff" * 80)
        mu.emu_start(insert.BASE + pos - 8, insert.BASE + pos + 28)
        out = bytes(mu.mem_read(0x100000, 80))
        copied.append(out[:out.index(b"\0")])
    want = [insert.full(ROWS[k]["en"]) for k in ("sys.060", "sys.060", "sys.061")]
    assert sorted(copied) == sorted(want)


def candidates(name, data, key, before, reg):
    """The address in register reg at offset `before`, if it is a lui/addiu pair pointing at this title."""
    text = insert.full(ROWS[key]["en"]) + b"\0"
    at = data.find(text)
    while at >= 0:
        for pos, target in insert.refs(data, insert.BASE + at):
            if target == reg and before - 32 <= pos < before:
                yield insert.BASE + at
        at = data.find(text, at + 1)


def test_title_screen_track_names_are_repointed():
    blob = extract.archive()["TITLE.BIN"]
    data = insert.patch_overlay("TITLE.BIN", blob)
    pointed = {insert.word(data, p) for p in range(0, len(blob), 4)}
    for e in ROWS.values():
        if e["box"] != "bgm" or not e["en"]:
            continue
        at = data.find(insert.full(e["en"]) + b"\0")
        assert at >= 0 and insert.BASE + at in pointed, e["id"]


def test_staff_line_break_adds_a_record():
    blob = extract.archive()["sroll.tpk"]
    old, new = (extract.cstr_chunk(b) for b in (blob, insert.patch_hfont("sroll.tpk", blob)))
    breaks = sum(e["en"].count("[n]") for e in insert.entries("staffroll.json"))
    assert struct.unpack_from("<I", new, 8)[0] == struct.unpack_from("<I", old, 8)[0] + breaks


def test_no_staff_roll_page_is_taller_than_the_screen():
    rows, pages = 0, []
    for e in insert.staff_pages(insert.entries("staffroll.json")):
        rows += e["en"].count("[n]") + e["sep"].count("　")  # one row per name line and per extra blank
        if "[x:40]" in e["sep"] or "[x:5B]" in e["sep"]:
            pages.append(rows)
            rows = 0
    assert max(pages) <= 15, pages  # 240 px, 16 px a row
