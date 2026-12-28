"""Build and exercise a separate marker disc. English JSON is never overwritten."""
import argparse
import json
import re
import struct
import subprocess
import sys

import build
import extract
import lettering
import pac
import scb
import tpk

ROOT = build.ROOT
WORK = ROOT / "work/qa/markers"
DISC = ROOT / "build/markers.bin"
EXCLUDE = {"sys.055", "staff.174"}  # marquee padding format and blank before final heading
BODY = 196
NAME = 108
CHOICE = 39
STAFF = 24
SONG = 40


def entries(file):
    return json.loads((extract.SCRIPT / file).read_text("utf-8"))["entries"]


def pixels(s):
    return sum(map(lettering.advance, s))


def fill(s, limit):
    tail = " The quick brown fox jumps over the lazy dog."
    while tail and pixels(s + tail[0]) <= limit - 12:
        s += tail[0]
        tail = tail[1:]
    left = limit - pixels(s)
    for n in range(7):
        if left >= 3*n and (left - 3*n) % 7 == 0:
            return s + "!"*n + "W"*((left-3*n)//7)
    raise ValueError((limit, s, left))


def dialog(name, lines, typed=False):
    """First-line label and body use independent origins. Advances apply AFTER drawing.
    typed: the original's typing delays (3 to start, 1 a glyph, 6 on the stop that ends a sentence)."""
    origin = body_start(name)
    out, prev = [scb.Tok(False, 0, 9, 0, 7)], 9
    delay, body = 0, 0
    for i, line in enumerate(lines):
        label = name if not i else ""
        x = 9 if label else origin
        for j, c in enumerate(label + line):
            step = lettering.advance(c)
            if j == len(label)-1:
                step = origin - x
            end = j == len(label + line)-1
            adv = ((19 << 10) | ((origin - x) & 1023)) if end and i+1 < len(lines) else step
            wait = delay
            if typed and j >= len(label):
                stop = c in ".!?" and line[j-len(label)+1:j-len(label)+2] in ("", " ", '"')
                wait = 6 if stop else 3 if not body else 1
                body += 1
            out.append(scb.Tok(False, ord(c)-32, adv if adv != prev else None, wait if wait != delay else None))
            delay = wait
            x += step
            prev = adv
        if i >= 2 and i+1 < len(lines):
            if i % 3 == 2:
                out.append(scb.Tok(True, 1))
            out.append(scb.Tok(True, 2))
    if typed:
        out.append(scb.Tok(False, scb.NONE, delay=3))
    return scb.encode(out + [scb.Tok(True, 0)])


def body_start(name):
    return max(90, pixels(name)+15) if name else 9


def choice(e, lines):
    # The second SCB reader skips a fixed ten-byte header even on a two-option prompt.
    out = [scb.Tok(False, 0, 15, 0, 7), scb.Tok(False, 0, 60)]
    for i, line in enumerate(lines):
        if i:
            out.append(scb.Tok(True, 16))
        for j, c in enumerate(line):
            out.append(scb.Tok(False, ord(c)-32))
            if not j and "[c32]" in e["jp"]:
                out.append(scb.Tok(True, 32))
    return scb.encode(out + [scb.Tok(True, 0)])


def full(s):
    return "".join("　" if c == " " else chr(ord(c)+0xfee0) for c in s).encode("cp932")


def system(e):
    n = int(e["id"][-3:])
    tag = f"[{n:02}]"
    if n == 55:
        return None
    if 56 <= n <= 59:
        tail = {56: b"%s\n\n", 57: b"%2d\n", 58: b"%2d\n\n", 59: b""}[n]
        label = tag if n in (56, 59) else tag+"TEST"
        return label, full(label)+tail
    limit = 16 if n < 18 or n == 62 else {60:14, 61:16}.get(n, (e["slot"]-1)//2)
    s = (tag+"MARKER"*6)[:limit]
    if limit < 4:
        s = f"{n:02}M"
    return s, full(s)


def hfont(blob, chunks, rows, cells=None):
    """Rebuild a self-contained hFNT. Preserve the original chunk boundaries outside it.
    "[n]" in a row starts another cSTR record; cells: font cells the (patched) staging buffer holds."""
    old = chunks[b"cSTR"]
    bit = chunks[b"cBIT"]
    height = struct.unpack_from("<H", bit, 14)[0]
    pairs, words = {}, []
    count = struct.unpack_from("<I", old, 8)[0]
    for e, s in rows:
        if s is None:
            words.extend(extract.cstr_encode(e["src"], ""))
        else:
            for n, part in enumerate(s.split("[n]")):
                if n:
                    words.append(0)
                    count += 1
                for i in range(0, len(part), 2):
                    pair = part[i:i+2].ljust(2)
                    words.append(pairs.setdefault(pair, len(pairs)+1))
        words.extend(extract.cstr_encode(e["sep"], ""))
    data = pac.pad(struct.pack(f"<{len(words)}H", *words))
    if count*4 + len(data) > (0x1800 if height == 11 else 0x1000):
        raise ValueError("cSTR pointer table + strings exceed the overlay allocation")
    if len(pairs) > (cells or (16*(512//11) if height == 11 else 16*(128//13))):
        raise ValueError(f"cBIT: {len(pairs)} cells exceed the font staging buffer")
    strings = b"cSTR"+struct.pack("<II", len(data)+12, count)+data
    font = pac.pad(b"".join(lettering.pair(p, height) for p in pairs))
    bitmap = b"cBIT"+struct.pack("<II", len(font)+20, len(pairs))+bit[12:20]+font
    start = blob.index(old)-8
    size = struct.unpack_from("<I", blob, start+4)[0]
    new = b"hFNT"+struct.pack("<I", 8+len(strings)+len(bitmap))+strings+bitmap
    if len(new) <= size:
        return blob[:start]+new.ljust(size, b"\0")+blob[start+size:]
    if cells is None:
        raise ValueError(f"hFNT {len(new)} > {size}")
    # karaoke: hFNT ends the first archive and the sound bank follows, so move the later top-level offsets
    new = pac.pad(new)
    head = list(struct.unpack_from("<I", blob)) + list(struct.unpack_from(f"<{struct.unpack_from('<I', blob)[0]}I", blob, 4))
    head[1:] = [o + len(new) - size if o > start else o for o in head[1:]]
    return struct.pack(f"<{len(head)}I", *head) + blob[4*len(head):start] + new + blob[start+size:]


class Markers:
    def __init__(self):
        self.rows = {}
        self.system = entries("system.json")

    def record(self, e, group, text, suffix=""):
        key = e["id"] + suffix
        jp = re.sub(r"\[(?:n|scroll|clear|c16|c32)\]", "\n", e["jp"])
        row = (group, e["speaker"] if suffix else jp, text)
        if self.rows.setdefault(key, row) != row:
            raise ValueError(key)

    def scene(self, e):
        key = e["id"]
        tag = "["+key+"]"
        if "[c16]" in e["jp"]:
            group = "choice32" if "[c32]" in e["jp"] else "choice"
            lines = [(str(i+1)+tag+" The quick brown fox jumps over!")[:CHOICE]
                     for i in range(e["jp"].count("[c16]")+1)]
            self.record(e, group, "\n".join(lines))
            return choice(e, lines)
        name = "[Alice]" if e["speaker"] else ""
        lines = [fill(tag, BODY+90-body_start(name))]
        if key == "P1S020A.01A02010":
            lines += [fill("Second row", BODY), fill("Third row", BODY)]
        if key == "P1S020A.01A02020":
            name = "[01A02020]"
            lines = [lettering.ASCII[:32], lettering.ASCII[32:60], lettering.ASCII[60:87]]
        if key == "P1S020A.01A02030":
            lines = [tag + " " + lettering.ASCII[87:] + "  A"]
        if key == "P1S020A.01A02040":
            lines += [fill(f"Row {n}", BODY) for n in range(2, 7)]
        if key == "P1S200A.01A20010":
            name = "[Makoto Kisaragi]"
            lines = [fill(tag, BODY+90-body_start(name))]
        if name:
            self.record(e, "speaker", name, "#name")
        self.record(e, "dialog" if name else "unnamed", "\n".join(lines))
        return dialog(name, lines)

    def patch(self, name, blob):
        if name in extract.OVERLAYS:
            data = bytearray(blob)
            for e in self.system:
                mark = system(e)
                if not mark:
                    continue
                text, encoded = mark
                at = e["at"][name]
                if len(encoded) >= e["slot"]:
                    raise ValueError(e["id"])
                data[at:at+len(encoded)+1] = encoded + b"\0"
                group = e["box"] if e["box"] != "soundtest" else e["id"]
                if group == "card":
                    text = encoded.decode("cp932")
                elif group == "sys.056":
                    text += "M"*10
                elif group in ("sys.057", "sys.058"):
                    text += "99"
                self.record(e, group, text)
            if name == "ADV.BIN":
                pos = 0x80099F90 - tpk.OVL
                assert data[pos:pos+4] == bytes.fromhex("0f004224")
                data[pos] = 7
            return bytes(data)
        if name in ("sroll.tpk", "alice.tpk", "rena.tpk", "juri.tpk"):
            staff = name == "sroll.tpk"
            rows = []
            for e in entries("staffroll.json" if staff else "karaoke.json"):
                if not staff and e["id"].split(".")[1] != name[:-4]:
                    continue
                s = None
                if e["id"] not in EXCLUDE:
                    n = int(e["id"][-3:])
                    tag = f"[{n:03}] " if staff else f"[{name[0].upper()}{n:02}] "
                    s = (tag+"The quick brown fox jumps over the lazy dog")[:STAFF if staff else SONG]
                    group = "song"
                    if staff:
                        sep = rows[-1][0]["sep"] if rows else ""
                        group = "staff_heading" if sep.endswith(("[x:5F]", "[x:5B]")) else "staff"
                    self.record(e, group, s)
                rows.append((e, s))
            chunks = next(c for _, tag, c in tpk.blocks(blob) if tag == b"hFNT")
            return hfont(blob, chunks, rows)
        if name.endswith(".PAC"):
            items = dict(pac.files(blob))
            if "ALICE13.FNT" in items:
                pack = name[:-4]
                scbname = pack+".SCB"
                records = [(key, ident) for key, _, ident in scb.records(items[scbname])]
                rows = entries(f"scene/{pack}.json")
                assert [e["id"] for e in rows] == [f"{pack}.{key:08X}" for key, _ in records]
                items["ALICE13.FNT"] = lettering.font()
                items[scbname] = extract.build_scb(records, [self.scene(e) for e in rows])
                data = pac.pack(items.items())
                if len(data) > len(blob):
                    raise ValueError(name)
                return data
        return blob

    def export(self):
        WORK.mkdir(parents=True, exist_ok=True)
        with (WORK / "text.tsv").open("w", encoding="utf8", newline="\n") as out:
            for key, row in sorted(self.rows.items()):
                print(key, *(x.replace("\n", r"\n") for x in row), sep="\t", file=out)

    def validate(self):
        """Every extracted id has exactly one destination, plus any inline speaker."""
        paths = [p for p in extract.SCRIPT.rglob("*.json") if p.parent.name not in ("movie", "voice")]  # spoken, no text on the disc
        rows = [e for p in paths for e in entries(p.relative_to(extract.SCRIPT))]
        expected = {e["id"] for e in rows} - EXCLUDE
        expected.update(e["id"]+"#name" for e in rows if e["speaker"])
        if len(rows) != 2228 or expected != self.rows.keys():
            raise ValueError(f"marker coverage: {len(rows)} rows, diff {expected ^ self.rows.keys()}")
        for key, (group, _, text) in self.rows.items():
            if group in ("dialog", "unnamed", "speaker"):
                name = self.rows.get(key+"#name", ("", "", ""))[2]
                limit = NAME if group == "speaker" else BODY+90-body_start(name)
                lines = text.splitlines()
                if max(map(pixels, lines)) > limit or len(name)+sum(map(len, lines))+1 > 256:
                    raise ValueError(f"{key}: width or VRAM glyph budget")
                if group != "dialog" and len(lines) != 1:
                    raise ValueError(key)
            elif group in ("choice", "choice32"):
                lines = text.splitlines()
                if len(lines) not in (2, 3) or max(map(len, lines)) > CHOICE:
                    raise ValueError(key)
            else:
                limit = {"card": 16, "bgm": 35, "sys.056": 14, "sys.057": 10, "sys.058": 10,
                         "sys.059": 4, "savetitle": 14 if key == "sys.060" else 16,
                         "song": SONG, "staff": STAFF, "staff_heading": STAFF}[group]
                if len(text) > limit or "\n" in text:
                    raise ValueError(f"{key}: over {limit} cells")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("build", "check"))
    args = ap.parse_args()
    m = Markers()
    build.build(DISC, patch_file=m.patch, work="markers")
    m.validate()
    m.export()
    print(len(m.rows), "marker fields")
    if args.action == "check":
        import marker_tour
        marker_tour.tour(m.rows)
        subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "boxes.py", str(WORK/"text.tsv"),
                        "docs/boxes.tsv"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
