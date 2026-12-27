"""Phase 8 done-when in one command, on the last tour (tools/tour.py): the build boots, every contact sheet has a passing
visual-QA verdict, the game read every string (or docs/text_unshown.tsv says why not), and the centred boxes are centred.
Exits 1 if any of these fails."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARDS = sorted((ROOT / "work/qa/runs/en/cards").glob("m_*.png"))
CHECKS = [
    ["emu.py", "build/alice_en.cue", "--out", "work/qa/smoke", "--frames", "2400", "--smoke"],
    ["qa_gate.py", "check", "work/qa/manifest.tsv", "work/qa/verdicts"],
    ["textcover.py", "work/qa/runs/en", "build/strings.tsv", "--waive", "docs/text_unshown.tsv"],
    # card messages are padded in 16 px cells, so one that is a cell off to a side differs by 32
    *[["inkbox.py", str(p), "26,100,268,24", "--ink", "248,248,248", "--tol", "31"] for p in CARDS],
]


def main():
    with ThreadPoolExecutor(6) as pool:
        runs = list(pool.map(lambda c: subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", *c], cwd=ROOT,
                                                      capture_output=True, text=True, encoding="utf-8"), CHECKS))
    for c, r in zip(CHECKS, runs):
        if r.returncode or c[0] != "inkbox.py":
            print(f"{c[0]}: exit {r.returncode}\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    print(f"{len(CARDS)} card messages measured")
    return int(not CARDS or any(r.returncode for r in runs))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
