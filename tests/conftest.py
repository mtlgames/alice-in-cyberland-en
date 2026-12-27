"""Unpack the disc before collection: the test modules decide their skips when they are imported."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build  # noqa: E402
import check_rom  # noqa: E402

if (build.ROOT / build.ROM).exists():
    check_rom.check()
    build.unpack()
