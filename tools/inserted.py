"""Phase 7 done-when in one command: tests and lint, the phase 6 checks (with docs/polish.md ticked), a fresh build, and
the built disc compared with the original: nothing changed outside the files and bytes meant to change, and every
redrawn picture and subtitled movie is on it.

    python -X utf8 tools/inserted.py [--disc-only]    (--disc-only: compare the disc already in build/)
"""
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import draw  # noqa: E402
import extract  # noqa: E402
import insert  # noqa: E402
import pac  # noqa: E402
import pictures  # noqa: E402
import tim  # noqa: E402

VERIFY = ROOT / "work/verify"
CODE = (*extract.OVERLAYS, "KARAOKE.BIN", "DOKA.BIN", "sroll.tpk", *insert.SONGS)  # text overlays and fonts
SCRIPTS = (".SCB", "ALICE13.FNT")  # in every scene pack


def movie_problems(name, old, new):
    """Only the video payload, its length word and the EDC/ECC of video sectors may differ."""
    if len(old) != len(new):
        return [f"{name}: size changed"]
    for i in range(0, len(old), 2336):
        a, b = old[i:i + 2336], new[i:i + 2336]
        if a != b and (a[8:10] != b"\x60\x01" or a[:20] != b[:20] or a[24:40] != b[24:40]):
            return [f"{name}: sector {i // 2336} changed outside its picture data"]
    return []


def archive_problems(old, new):
    a, b = list(tim.leaves(old)), list(tim.leaves(new))
    if [n for n, _ in a] != [n for n, _ in b]:
        return ["ALICE.PAC: another file list"]
    wanted, bad, seen = pictures.names(), [], set()
    for (path, x), (_, y) in zip(a, b):
        if x == y:
            continue
        name = path.split("/")[-1]
        drawn = [name.lower()] if name.lower() in wanted else []
        if name.upper().endswith(".FA2"):
            members = pictures.fa2.decompress(x)
            drawn = [m.lower() for m, _ in pac.files(members) if m.lower() in wanted]
        seen.update(drawn)
        if not (drawn or name in CODE or name.upper().endswith(SCRIPTS)):
            bad.append(f"ALICE.PAC: {path} changed")
    return bad + [f"{n}: the picture is not on the disc" for n in sorted(set(wanted) - seen)]


def disc_problems(disc):
    VERIFY.mkdir(parents=True, exist_ok=True)
    subprocess.run([build.exe("dumpsxiso"), "-x", "work/verify/tree", "-s", "work/verify/layout.xml",
                    str(disc.with_suffix(".cue"))], cwd=ROOT, check=True, capture_output=True)
    movies = {f"{p.stem}.STR" for p in (ROOT / "script/movie").glob("*.json")} | set(draw.MOVIES)
    old = {p.name: p for p in build.TREE.iterdir()}
    new = {p.name: p for p in (VERIFY / "tree").iterdir()}
    bad = [f"{n}: only on one disc" for n in sorted(set(old) ^ set(new))]
    for name in sorted(set(old) & set(new)):
        x, y = old[name].read_bytes(), new[name].read_bytes()
        if x == y:
            if name in movies or name == "ALICE.PAC":
                bad.append(f"{name}: unchanged")
        elif name in movies:
            bad += movie_problems(name, x, y)
        elif name == "ALICE.PAC":
            bad += archive_problems(x, y)
        else:
            bad.append(f"{name}: changed")
    return bad


def main():
    if "--disc-only" not in sys.argv:
        for script in ("check.py", "translated.py", "build.py"):
            code = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / script)], cwd=ROOT).returncode
            if code:
                return code
    bad = disc_problems(ROOT / "build/alice_en.bin")
    print("\n".join(bad + [f"disc compare: {len(bad)} problems"]))
    return bool(bad)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
