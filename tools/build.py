"""build.py: rom/ dump -> unpack -> patch -> repack -> build/alice_en.bin + .cue.

    python -X utf8 tools/build.py [--identity] [--out FILE.bin]

--identity applies no patches: the output must equal the original disc byte for byte (tests/test_identity.py).
The unpacked disc in work/disc/tree is never written; changed files go to work/build/.
"""
import argparse
import hashlib
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_rom  # noqa: E402
import pac  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CUE = "rom/Alice in Cyberland (Japan).cue"
ROM = "rom/Alice in Cyberland (Japan).bin"
MKPSXISO = ROOT / "tools/mkpsxiso/mkpsxiso-2.30-win64"
TREE = ROOT / "work/disc/tree"
LAYOUT = ROOT / "work/disc/layout.xml"


def exe(name):
    found = MKPSXISO / (name + (".exe" if sys.platform == "win32" else ""))
    if not found.exists():
        sys.exit(f"missing {found}: python tools/skill.py fetch_emu.py mkpsxiso")
    return str(found)


def sha1(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


def unpack():
    """Dump the disc once. Relative paths: dumpsxiso writes -x verbatim into layout.xml."""
    if LAYOUT.exists() and (TREE / "ALICE.PAC").exists():
        return
    subprocess.run([exe("dumpsxiso"), "-x", "work/disc/tree", "-s", "work/disc/layout.xml", CUE], cwd=ROOT, check=True)


def patch(items, identity):
    """ALICE.PAC files -> patched files. Nested packs are unpacked and repacked either way."""
    out = []
    for name, blob in items:
        if name.endswith(".PAC"):
            blob = pac.pack(patch(pac.files(blob), identity))
        out.append((name, blob))
    return out


def layout(work, replaced):
    """layout.xml in `work` that takes files from the pristine tree, except those in `replaced`."""
    xml = ET.parse(LAYOUT)
    root = xml.getroot()
    tree = TREE.resolve().as_posix()
    root.find(".//license").set("file", f"{tree}/license_data.dat")
    root.find(".//directory_tree").set("source", tree)
    found = set()
    for node in root.iter("file"):
        if node.get("name") in replaced:
            node.set("source", replaced[node.get("name")].resolve().as_posix())
            found.add(node.get("name"))
    if found != set(replaced):
        sys.exit(f"not in layout.xml: {sorted(set(replaced) - found)}")
    path = work / "layout.xml"
    xml.write(path, encoding="utf-8")
    return path


def build(out, identity=False, patch_file=None, work="build", extra=None):
    """extra: {disc file name: replacement file} beside ALICE.PAC."""
    check_rom.check()
    unpack()
    work = ROOT / "work" / ("identity" if identity else work)
    work.mkdir(parents=True, exist_ok=True)
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    archive = work / "ALICE.PAC"
    items = pac.files((TREE / "ALICE.PAC").read_bytes())
    if patch_file is not None and not identity:
        items = [(name, patch_file(name, blob)) for name, blob in items]
    else:
        items = patch(items, identity)
    archive.write_bytes(pac.pack(items))
    xml = layout(work, {"ALICE.PAC": archive, **(extra or {})})
    subprocess.run([exe("mkpsxiso"), "-y", "-q", "-o", str(out), "-c", str(out.with_suffix(".cue")), str(xml)],
                   cwd=ROOT, check=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--identity", action="store_true", help="no patches: must reproduce the original disc")
    ap.add_argument("--out", help="default build/alice_en.bin (work/identity/identity.bin with --identity)")
    args = ap.parse_args()
    out = args.out or ("work/identity/identity.bin" if args.identity else "build/alice_en.bin")
    import insert  # here: insert -> markers imports this module
    movies = None
    if not args.identity:
        import pictures
        check_rom.check()
        unpack()
        pictures.prepare()
        movies = pictures.movies(ROOT / "work/build/str")
    built = build(ROOT / out, args.identity, None if args.identity else insert.patch, extra=movies)
    print(built)
    if args.identity:
        if sha1(built) != sha1(ROOT / ROM):
            sys.exit("identity build differs from the original disc")
        print("identity ok")


if __name__ == "__main__":
    main()
