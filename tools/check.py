"""check.py: the one-command check (the pre-commit hook runs it). Every test and the text lint, side by side."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
steps = [[*PY, "-m", "pytest", "-q", str(p)] for p in sorted((ROOT / "tests").glob("test_*.py"))]
steps.append([*PY, "tools/batches.py", "lint"])
# collecting unpacks the disc and draws missing pictures (tests/conftest.py): once, before two runs would both do it
first = subprocess.run([*PY, "-m", "pytest", "-q", "--collect-only", "tests"], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
if first.returncode:
    sys.exit(first.stdout + first.stderr)
runs = [subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for cmd in steps]
failed = False
for run in runs:
    out = run.communicate()[0]
    sys.stdout.buffer.write(out + b"\n")
    failed |= run.returncode != 0
sys.exit(failed)
