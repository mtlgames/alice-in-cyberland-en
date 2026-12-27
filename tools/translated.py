"""Phase 6 done-when in one command: every line (script and movies) has valid English, every chapter's story review covers
the script as it is now and passed, every picture and movie on the disc is surveyed, and every one on gfx/list.tsv is
drawn in English (or kept, with the reason). Exits 1 if any of these fails."""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches  # noqa: E402

STORY = "work/qa/story/"
CHECKS = (
    ["tools/batches.py", "lint"],
    ["tools/skill.py", "qa_gate.py", "check", STORY + "manifest.tsv", STORY + "verdicts", "--polish", "docs/polish.md"],
    ["tools/draw.py", "check"],
    ["tools/survey.py", "check"],
)


def outdated(reviewed, synopsis, manifest):
    """Chapter files the reviewers did not see as the script makes them now, and ones missing from the manifest."""
    with tempfile.TemporaryDirectory() as d:
        code = batches.chapters(synopsis, Path(d))
        now = {p.name: p.read_bytes() for p in Path(d).glob("*.txt")}
    seen = {p.name: p.read_bytes() for p in reviewed.glob("*.txt")}
    listed = {Path(line.split("\t")[1]).name for line in manifest.read_text("utf-8").splitlines()}
    return (["a line is in no chapter"] * code + [f"{n}: changed since its review" for n in sorted(set(now) | set(seen))
                                                 if now.get(n) != seen.get(n)]
            + [f"{n}: not in {manifest.name}" for n in sorted(set(now) - listed)])


def main():
    bad = outdated(ROOT / STORY / "chapters", ROOT / "docs/synopsis.md", ROOT / STORY / "manifest.tsv")
    print("\n".join(bad + [f"story chapters: {len(bad)} outdated"]))
    with ThreadPoolExecutor(len(CHECKS)) as pool:
        runs = list(pool.map(lambda c: subprocess.run([sys.executable, "-X", "utf8", *c], cwd=ROOT, capture_output=True,
                                                      text=True, encoding="utf-8"), CHECKS))
    for c, r in zip(CHECKS, runs):
        print(f"{' '.join(c[:2])}: exit {r.returncode}\n{r.stdout[-3000:]}{r.stderr[-2000:]}")
    return int(bool(bad) or any(r.returncode for r in runs))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
