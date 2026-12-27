"""check.py: the one-command check (the pre-commit hook runs it). Tests, then the text lint once tools/batches.py exists."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
steps = [[sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests"]]
if (ROOT / "tools/batches.py").exists():
    steps.append([sys.executable, "-X", "utf8", "tools/batches.py", "check"])
for cmd in steps:
    code = subprocess.run(cmd, cwd=ROOT).returncode
    if code:
        sys.exit(code)
