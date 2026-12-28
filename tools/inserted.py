"""Phase 7 done-when in one command: tests and lint, the phase 6 checks (with docs/polish.md ticked), a fresh build, and
the built disc compared with the original:
  - every file, scene script, font, picture member and tpk block meant to change did, to what its inputs make;
  - nothing else changed, and code bytes changed only inside tools/ranges.tsv, each with a logged write;
  - the text read back off the disc is the reviewed English (tools/textcheck.py);
  - every movie changed in exactly the frames with a subtitle or caption, to the rendered frames, audio untouched.

    python -X utf8 tools/inserted.py [--disc-only]    (--disc-only: compare the disc already in build/)
"""
import csv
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
import romdiff  # noqa: E402
import spa  # noqa: E402
import textcheck  # noqa: E402
import tim  # noqa: E402
import tpk  # noqa: E402
import voice  # noqa: E402

VERIFY = ROOT / "work/verify"
FONTS = (*insert.SONGS, "sroll.tpk")  # hFNT: lyrics and staff roll
BINARIES = (*extract.OVERLAYS, "KARAOKE.BIN", "DOKA.BIN", "EVENT.BIN")  # code: every byte accounted for


def allowed(name):
    with (ROOT / "tools/ranges.tsv").open(encoding="utf-8", newline="") as f:
        return [range(int(r["lo"], 16), int(r["hi"], 16) + 1)
                for r in csv.DictReader(f, delimiter="\t") if r["file"] == name]


def code_problems(name, old, new):
    """new against the original: every changed byte has a logged write and lies in an allowed range."""
    log = []
    insert.patch(name, old, log)
    errors = romdiff.check(old, new, [], log)[0] + romdiff.check(old, new, allowed(name), [])[0]
    return [f"{name}: {e}" for e in errors]


def parts(archive):
    """{path: bytes} of every leaf of ALICE.PAC; .FA2 by member (decompressed), .tpk by block and .SPA by page."""
    out = {}
    for path, blob in tim.leaves(archive):
        if path.upper().endswith(".FA2"):
            try:
                members = pac.files(pictures.fa2.decompress(blob))
            except Exception as e:  # a corrupt container must be reported, not crash the check
                out[path] = f"does not decompress: {e!r}".encode()
                continue
            out.update((f"{path}/{m}", data) for m, data in members)
        elif path.lower().endswith(".tpk"):
            out.update((f"{path}#{index}", repr((tag, found)).encode()) for index, tag, found in tpk.blocks(blob))
        elif path.upper().endswith(".SPA"):
            rest = bytearray(blob)
            for k, (_, at, w, h, bits) in enumerate(spa.pages(blob)):
                size = w * h * bits // 8
                out[f"{path}#{k}"] = blob[at:at + size]
                rest[at:at + size] = bytes(size)
            out[path] = bytes(rest)
        else:
            out[path] = blob
    return out


def archive_problems(old, new, expected=None):
    """expected: the archive the current inputs make (computed here when not given)."""
    if expected is None:
        expected = pac.pack([(n, insert.patch(n, b)) for n, b in pac.files(old)])
    a, b, c = parts(old), parts(new), parts(expected)
    if set(a) != set(b):
        return [f"ALICE.PAC: another file list: {sorted(set(a) ^ set(b))[:5]}"]
    redraws = {n.lower() for n in draw.redraws()}
    with (ROOT / "gfx/rects.tsv").open(encoding="utf-8", newline="") as f:
        rects = {r["file"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
    voiced = {f"I_CMD{event:02}.BIN" for event in voice.events()}  # their subtitles sit behind the script
    bad, seen = [], set()
    for key in a:
        path, _, block = key.partition("#")
        name = path.split("/")[-1]
        want = (f"{name}#{block}" if block else name).lower()
        hfnt = name in FONTS and block and a[key].startswith(b"(b'hFNT'")
        must = (want in redraws or hfnt or name.upper().endswith((".SCB", "ALICE13.FNT"))
                or name in (*extract.OVERLAYS, "KARAOKE.BIN", "EVENT.BIN") or name in rects or name in voiced)
        seen.add(want)
        if must and b[key] == a[key]:
            bad.append(f"ALICE.PAC: {key} is not translated on the disc")
        elif not must and b[key] != a[key]:
            bad.append(f"ALICE.PAC: {key} changed")
        elif b[key] != c.get(key):
            bad.append(f"ALICE.PAC: {key} is not what its inputs make")
    bad += [f"{n}: no such picture on the disc" for n in sorted(redraws - seen)]
    if not bad and new != expected:  # container bytes outside every part
        bad.append("ALICE.PAC: not what its inputs make")
    old_files, new_files = dict(pac.files(old)), dict(pac.files(new))
    bad += textcheck.archive_problems(old_files, new_files)
    for name in BINARIES:
        bad += code_problems(name, old_files[name], new_files[name])
    return bad


def movie_problems(name, old, new, cues, rendered=None):
    """Only the picture data of the frames with a cue or caption may differ, and all of those must."""
    if len(old) != len(new):
        return [f"{name}: size changed"]
    for i in range(0, len(old), 2336):
        a, b = old[i:i + 2336], new[i:i + 2336]
        if a != b and (a[8:10] != b"\x60\x01" or a[:20] != b[:20] or a[24:40] != b[24:40]):
            return [f"{name}: sector {i // 2336} changed outside its picture data"]
    bad, video, captioned = [], set(), []
    caption = draw.MOVIES.get(name)
    for number, sectors in enumerate(pictures.frames_of(old), 1):
        video.update(sectors)
        spoken = any(e["start"] <= sectors[0] / 150 < e["end"] for e in cues)
        in_caption = bool(caption and caption[0] <= number <= caption[1])
        spans = [(s * 2336, s * 2336 + 2056) for s in sectors]
        changed = any(old[lo:hi] != new[lo:hi] for lo, hi in spans)
        if in_caption:
            captioned.append(changed)
        if spoken and not changed:
            bad.append(f"{name}: frame {number} has no subtitle")
        elif changed and not (spoken or in_caption):
            bad.append(f"{name}: frame {number} changed without a cue")
        elif rendered is not None and any(new[lo:hi] != rendered[lo:hi] for lo, hi in spans):
            bad.append(f"{name}: frame {number} is not the rendered one")
    if not all(captioned):
        bad.append(f"{name}: caption replaced in {sum(captioned)} of {len(captioned)} frames")
    bad += [f"{name}: sector {i} changed after the last frame" for i in range(len(old) // 2336)
            if i not in video and old[i * 2336:(i + 1) * 2336] != new[i * 2336:(i + 1) * 2336]]
    return bad[:10]


def disc_problems(disc):
    VERIFY.mkdir(parents=True, exist_ok=True)
    subprocess.run([build.exe("dumpsxiso"), "-x", "work/verify/tree", "-s", "work/verify/layout.xml",
                    str(disc.with_suffix(".cue"))], cwd=ROOT, check=True, capture_output=True)
    movies, cues = pictures.movies(ROOT / "work/build/str"), pictures.movie_cues()
    old = {p.name: p for p in build.TREE.iterdir()}
    new = {p.name: p for p in (VERIFY / "tree").iterdir()}
    bad = [f"{n}: only on one disc" for n in sorted(set(old) ^ set(new))]
    bad += [f"{n}: not on the disc" for n in sorted({*movies, "ALICE.PAC"} - set(new))]
    for name in sorted(set(old) & set(new)):
        x, y = old[name].read_bytes(), new[name].read_bytes()
        if name in movies:
            bad += movie_problems(name, x, y, cues[name], movies[name].read_bytes())
        elif name == "ALICE.PAC":
            bad += archive_problems(x, y)
            before, after = dict(pac.files(x)), dict(pac.files(y))
            for overlay in extract.OVERLAYS:
                bad += textcheck.slot_scan(overlay, before[overlay], after[overlay], VERIFY / "slots")
        elif x != y:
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
