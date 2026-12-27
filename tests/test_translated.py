"""Phase 6's gate must fail on missing English, on chapters edited after their review, and on forgotten pictures."""
import csv
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches
import branches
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


def test_list_names_exist():
    assert {r["file"] for r in gfx.rows()} >= {"SALES.TIM", "TITLE3.TIM", "MOJI00.TIM"}
