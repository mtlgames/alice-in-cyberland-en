"""Phase 6 done-when in one command: every line translated and valid, every chapter's story review current and passed,
every picture on gfx/list.tsv drawn in English (or kept, with the reason). Exits 1 if any of the three fails."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORY = "work/qa/story/"
CHECKS = (
    ["tools/batches.py", "check"],
    ["tools/skill.py", "qa_gate.py", "check", STORY + "manifest.tsv", STORY + "verdicts", "--polish", "docs/polish.md"],
    ["tools/draw.py", "check"],
)

if __name__ == "__main__":
    sys.exit(max(subprocess.run([sys.executable, "-X", "utf8", *c], cwd=ROOT).returncode != 0 for c in CHECKS))
