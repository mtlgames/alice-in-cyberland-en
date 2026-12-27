"""The read-back check catches what an inserter bug would leave: a missed reference, a dropped line."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import extract  # noqa: E402
import insert  # noqa: E402
import pac  # noqa: E402
import textcheck  # noqa: E402

if not (extract.ROOT / "work/disc/tree/ALICE.PAC").exists():
    pytest.skip("needs the unpacked disc (tools/build.py)", allow_module_level=True)


@pytest.fixture(scope="module")
def files():
    return extract.archive()


@pytest.mark.parametrize("name", extract.OVERLAYS)
def test_system_strings_read_back(files, name):
    built = insert.patch(name, files[name])
    assert textcheck.system_problems(name, files[name], built) == []


def test_one_skipped_duplicate_reference_is_reported(files, tmp_path):
    """TITLE.BIN +0x4B8 and +0x4C0 point at one track name; only the first keeps its Japanese."""
    old = files["TITLE.BIN"]
    data = bytearray(insert.patch("TITLE.BIN", old))
    data[0x4B8:0x4BC] = old[0x4B8:0x4BC]
    assert any("0x4b8" in p for p in textcheck.system_problems("TITLE.BIN", old, bytes(data)))
    assert textcheck.slot_scan("TITLE.BIN", old, bytes(data), tmp_path)


def test_a_dropped_line_is_reported(files, monkeypatch):
    name = "P1S190A.PAC"
    scene = insert.scene
    assert textcheck.scene_problems(name, files[name], insert.patch(name, files[name])) == []
    monkeypatch.setattr(insert, "scene", lambda e: scene({**e, "en": ""} if e["id"] == "P1S190A.01A19010" else e))
    problems = textcheck.scene_problems(name, files[name], insert.patch(name, files[name]))
    assert len(problems) == 1 and problems[0].startswith("P1S190A.01A19010: reads ''"), problems


@pytest.mark.parametrize("name", ["alice.tpk", "sroll.tpk"])
def test_a_dropped_lyric_or_credit_is_reported(files, monkeypatch, name):
    assert textcheck.hfont_problems(name, files[name], insert.patch(name, files[name])) == []
    entries = insert.entries

    def dropped(file):
        rows = entries(file)
        if file in ("karaoke.json", "staffroll.json"):
            row = next(e for e in rows if e["en"] and (file == "staffroll.json" or ".alice." in e["id"]))
            row["en"] = " " * len(row["en"])
        return rows

    with monkeypatch.context() as m:
        m.setattr(insert, "entries", dropped)
        built = insert.patch(name, files[name])
    assert textcheck.hfont_problems(name, files[name], built)
