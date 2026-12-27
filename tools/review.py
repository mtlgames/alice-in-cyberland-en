"""Independent reviews by codex (docs/decisions.md D7), four at a time. The prompt holds every input: the reviewer runs nothing.

    python -X utf8 tools/review.py batch work/review/b001.txt ...    -> work/review/b001.report.md
    python -X utf8 tools/review.py story work/qa/story/chapters/x.txt ... -> work/qa/story/reports/x.md
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF = {"batch": "docs/reviewer-brief.md", "story": "docs/story-reviewer-brief.md"}


def run(kind, path):
    out = path.with_suffix(".report.md") if kind == "batch" else ROOT / "work/qa/story/reports" / f"{path.stem}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    files = [BRIEF[kind], "glossary.md", "docs/style-reference.md", "docs/synopsis.md"]
    parts = ["Everything you need is below. Do not open files, run commands or edit anything. Return only the report."]
    parts += [f"===== {f} =====\n{(ROOT / f).read_text(encoding='utf-8')}" for f in files]
    parts.append(f"===== TEXT TO REVIEW: {path.name} =====\n{path.read_text(encoding='utf-8')}")
    code = subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "review_agent.py", "codex", "--out", str(out)],
                          input="\n\n".join(parts).encode("utf-8"), cwd=ROOT, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode
    print(f"{path.name}: {'ok' if code == 0 else f'FAILED {code}'} -> {out.relative_to(ROOT)}", flush=True)
    return code


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in BRIEF:
        sys.exit(__doc__)
    with ThreadPoolExecutor(4) as pool:
        sys.exit(max(pool.map(lambda p: run(sys.argv[1], Path(p).resolve()), sys.argv[2:])))
