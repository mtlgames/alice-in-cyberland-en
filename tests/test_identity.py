"""Identity build: unpack and repack with no edits gives the original disc back, byte for byte."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import pac  # noqa: E402

ROM = ROOT / build.ROM


def test_pack_pads_to_four_bytes():
    items = [("A.BIN", b"12345"), ("B.BIN", b"6789")]
    data = pac.pack(items)
    assert pac.files(data) == items
    assert len(data) == 3 * pac.REC.size + 8 + 4


@pytest.mark.skipif(not ROM.exists(), reason="no dump in rom/")
def test_patched_archive_reaches_the_image(monkeypatch):
    """Without this, a build that silently packed the pristine tree would still pass the identity test."""
    marker = b"BUILD-MARKER-7f3a"
    monkeypatch.setattr(build, "patch", lambda items, identity: [("MARK.BIN", marker)] + items[1:])
    out = build.build(ROOT / "work/identity/marker.bin", identity=True)
    with open(out, "rb") as f:
        found = marker in f.read(8 << 20)  # ALICE.PAC starts in the first few hundred sectors
    out.unlink()
    out.with_suffix(".cue").unlink()
    assert found


@pytest.mark.skipif(not ROM.exists(), reason="no dump in rom/")
def test_identity_disc():
    out = build.build(ROOT / "work/identity/identity.bin", identity=True)
    assert build.sha1(out) == build.sha1(ROM)
    out.unlink()
    out.with_suffix(".cue").unlink()
