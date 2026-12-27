"""Phase 6's gate must fail on missing English, on chapters edited after their review, and on forgotten pictures."""
import csv
import json
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches
import branches
import draw
import gfx
import survey
import translated


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A copy of the script with its chapters reviewed as they are."""
    shutil.copytree(ROOT / "script", tmp_path / "script")
    monkeypatch.setattr(batches, "SCRIPT", tmp_path / "script")
    chapters, manifest = tmp_path / "chapters", tmp_path / "manifest.tsv"
    batches.chapters(ROOT / "docs/synopsis.md", chapters)
    manifest.write_text("".join(f"{p.stem}\t{p}\n" for p in chapters.glob("*.txt")), "utf-8")
    return tmp_path, lambda: translated.outdated(chapters, ROOT / "docs/synopsis.md", manifest)


def edit(root, en):
    path = root / "script/scene/P1S020A.json"
    doc = json.loads(path.read_text("utf-8"))
    entry = next(e for e in doc["entries"] if e["id"] == "P1S020A.01A02010")
    entry["en"] = en
    batches.write_doc(path, doc)


def test_missing_english_fails(repo):
    root, outdated = repo
    assert ["tools/batches.py", "lint"] in translated.CHECKS and not outdated()
    edit(root, "")
    assert batches.main(["lint"]) == 1
    assert outdated() == ["01_part_1_jabberwocky.txt: changed since its review"]


def test_edit_after_review_fails(repo):
    root, outdated = repo
    edit(root, "Good morning, everybody!")
    assert outdated() == ["01_part_1_jabberwocky.txt: changed since its review"]


def test_missing_or_unlisted_chapter_fails(repo):
    root, outdated = repo
    next((root / "chapters").glob("03*")).unlink()
    (root / "manifest.tsv").write_text("", "utf-8")
    assert len(outdated()) == 8


def test_forgotten_picture_fails():
    good = [("A.TIM", "japanese"), ("B.TIM", "none")]
    assert not survey.problems(["A.TIM", "B.TIM"], good, ["A.TIM"])
    assert survey.problems(["A.TIM", "B.TIM"], good, [])
    assert survey.problems(["A.TIM", "B.TIM", "C.TIM"], good, ["A.TIM"])


def test_every_spoken_movie_has_timed_lines():
    """gfx/survey.tsv says which movies hold speech; each needs its lines, in order, inside the movie."""
    with survey.SURVEY.open(encoding="utf-8", newline="") as f:
        movies = {r["file"][:-4]: r["note"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                  if r["file"].endswith(".STR")}
    spoken = {m for m, note in movies.items() if note.startswith("speech")}
    assert len(movies) == 22 and all(n.startswith(("speech", "no speech")) for n in movies.values())
    assert spoken == {p.stem for p in (ROOT / "script/movie").glob("*.json")}
    for name in spoken:
        lines = json.loads((ROOT / f"script/movie/{name}.json").read_text("utf-8"))["entries"]
        times = [t for e in lines for t in (e["start"], e["end"])]
        assert times == sorted(times) and times[0] >= 0, name
        assert times[-1] <= float(movies[name].split()[1]), name
        assert all(e["id"].startswith(name + ".") and e["speaker"] in batches.SPEAKERS for e in lines)


def test_branches():
    """choice at 0 with two answers: the first shows line 2 and jumps to line 4, the second shows line 3 and falls into it"""
    def show(n):
        return b"\x41" + bytes((0xA0, 1, n, 0))
    gg = b"\x42\x02\x00" + bytes((0xA0, 1, 1, 0)) + b"\x0b\x00\x13\x00" + show(2) + b"\x32\x18\x00" + show(3) + show(4)
    ids = [f"01A0000{n}" for n in range(1, 5)]
    assert branches.branches(gg, ids) == [(ids[0], [[ids[1]], [ids[2]]], ids[3])]
    swapped = gg[:7] + b"\x13\x00\x0b\x00" + gg[11:]  # P3S070A: answer 1's lines stored after answer 2's
    assert branches.branches(swapped, ids) == [(ids[0], [[ids[2]], [ids[1]]], ids[3])]


def test_displayed_choice():
    """P5S151A.GG asks with the key of the line spoken just before the options"""
    lines = {"1": "a", "2": "What's that?", "3": "1x[c16]2y", "4": "1z[c16]2w"}
    assert branches.displayed("2", lines) == branches.displayed("3", lines) == "3"


def test_subtitle_timing():
    def bad(seconds, en):
        return batches.subtitle_problems({"start": 1.0, "end": 1.0 + seconds}, en)
    assert not bad(1.0, "Juri!") and not bad(2.0, "x" * 30)
    assert bad(0.9, "Juri!") and bad(2.0, "x" * 31) and bad(9.0, "x " * 50)


def test_retime(repo):
    root, _ = repo
    path, times = root / "script/movie/BANKB.json", root / "times.tsv"
    before = path.read_bytes()
    for wrong in ("BANKB.01\t5.0\t9.0\n", "BANKB.01\t3.0\t2.0\n", "NOPE.01\t1.0\t2.0\n"):
        times.write_text(wrong, "utf-8")
        assert batches.retime(times) == 1 and path.read_bytes() == before
    times.write_text("BANKB.01\t1.5\t3.0\n", "utf-8")
    assert batches.retime(times) == 0
    first = json.loads(path.read_text("utf-8"))["entries"][0]
    assert (first["start"], first["end"], first["en"]) == (1.5, 3.0, "Gauge check!")


def test_reviewers_see_what_is_uncertain():
    assert batches.heard({"speaker": "ありす"}) == ("ありす", "")
    assert batches.heard({"speaker": "ありす", "doubt": "speaker: a shout"}) == ("ありす?", "   [not certain: speaker: a shout]\n")
    assert batches.heard({"speaker": "ありす", "doubt": "word: x"})[0] == "ありす"


def test_stray_pixels_are_counted():
    old, new = Image.new("RGB", (8, 8)), Image.new("RGB", (8, 8))
    for x in (1, 2, 6):
        new.putpixel((x, 3), (255, 0, 0))
    assert draw.stray(new, old, [(1, 3, 2, 1)]) == 1 and draw.stray(new, old, [(1, 3, 6, 1)]) == 0


def test_list_names_exist():
    assert {r["file"] for r in gfx.rows()} >= {"SALES.TIM", "TITLE3.TIM", "MOJI00.TIM"}
