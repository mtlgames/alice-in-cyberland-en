"""The built text read back the way the game reads it and compared with the reviewed English, without running the
inserter: every original reference to a system string, every scene record, every lyrics and staff-roll line.
tools/inserted.py runs it on the built disc.
"""
import struct
import subprocess
import sys

import batches
import extract
import insert
import lettering
import markers
import pac
import scb
import tpk

ROOT = extract.ROOT
SAVE_TITLES = {spare: title for title, spare in insert.TITLE_SLOTS.items()}
LINE = 19  # dialogue row pitch


# ---- overlay strings ----
def wanted(name, e, rows):
    """(bytes a reference to e must reach in overlay `name`, whether it may stay unscanned Japanese)."""
    if name != "TITLE.BIN":
        if e["id"] in SAVE_TITLES:  # the spare track-name slot holds a save title; the name is never drawn here
            return wanted(name, rows[SAVE_TITLES[e["id"]]], rows)
        if e["box"] in ("bgm", "soundtest") and len(insert.full(e["en"])) >= e["slot"]:
            return e["jp"].encode("cp932"), True  # no room, and only TITLE draws track names
    if not e["en"]:
        return e["jp"].encode("cp932"), True
    return insert.system_text(e), False


def references(data, address):
    """Offsets of every pointer word and lui/addiu pair (its addiu) that builds `address`."""
    words = [("word", p) for p in range(0, len(data) - 3, 4) if insert.word(data, p) == address]
    return words + [("code", p) for p, _ in insert.refs(data, address)]


def pointed(data, kind, pos):
    """The address the built reference at pos gives."""
    w = insert.word(data, pos)
    if kind == "word":
        return w
    base = w >> 21 & 31
    lui = next(v for p in range(pos - 4, -4, -4)
               if (v := insert.word(data, p)) >> 26 == 15 and v >> 16 & 31 == base)
    return ((lui & 0xFFFF) << 16) + (w & 0xFFFF) - (0x10000 if w & 0x8000 else 0) & 0xFFFFFFFF


def string(data, offset):
    if not 0 <= offset < len(data):
        return None
    return data[offset:data.find(b"\0", offset)]


def system_problems(name, old, new):
    rows = {e["id"]: e for e in insert.entries("system.json")}
    bad = []
    for e in rows.values():
        at = e["at"][name]
        want, _ = wanted(name, e, rows)
        if len(want) < e["slot"] and string(new, at) != want:
            bad.append(f"{name}: {e['id']} at {at:#x} does not read its text")
        for kind, pos in references(old, extract.BASE + at):
            if string(new, pointed(new, kind, pos) - extract.BASE) != want:
                bad.append(f"{name}: the {kind} reference at {pos:#x} to {e['id']} does not reach its text")
    return bad


def slot_scan(name, old, new, work):
    """jp_left.py over what every original reference into the string area points at in the built overlay.
    Confirmed false positives: tools/jp_known_<name>.txt, one built-file offset and reason per line."""
    rows = {e["id"]: e for e in insert.entries("system.json")}
    skip = {(kind, pos) for e in rows.values() if wanted(name, e, rows)[1]
            for kind, pos in references(old, extract.BASE + e["at"][name])}
    starts = {("word", p): insert.word(old, p) - extract.BASE for p in range(0, len(old) - 3, 4)}
    starts.update({r: e["at"][name] for e in rows.values() for r in references(old, extract.BASE + e["at"][name])})
    slots = [f"{pos:X} {pointed(new, kind, pos) - extract.BASE:X}" for (kind, pos), at in sorted(starts.items())
             if 0 <= at < extract.SYSTEM_END and (kind, pos) not in skip
             and 0 <= pointed(new, kind, pos) - extract.BASE < len(new)]
    work.mkdir(parents=True, exist_ok=True)
    (work / name).write_bytes(new)
    (work / f"{name}.slots").write_text("\n".join(slots) + "\n", "utf-8")
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "tools/skill.py"), "jp_left.py", str(work / name), "--sjis",
           "--dbcs", "--kanji-runs", "--min", "2", "--slots", str(work / f"{name}.slots")]
    known = ROOT / f"tools/jp_known_{name}.txt"
    if known.exists():
        cmd += ["--known", str(known)]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding="utf-8")
    return [f"{name}: Japanese still referenced:\n{run.stdout}{run.stderr}"] if run.returncode else []


# ---- scene scripts ----
def signed(value, bits):
    return value - (1 << bits) if value >> (bits - 1) else value


def dialog_problems(e, tokens):
    """Glyphs, speaker, spacing and line breaks of one dialogue record."""
    label = batches.label(e)
    origin = markers.body_start(label)
    right = markers.BODY + 90 if label else origin + batches.UNNAMED
    x = y = adv = 0
    drawn, bad = [], []
    for t in tokens:
        if t.cmd or t.code == scb.NONE:
            continue
        adv = adv if t.adv is None else t.adv
        drawn.append((lettering.ASCII[t.code], x, y))
        x, y = x + signed(adv & 0x3FF, 10), y + signed(adv >> 10, 6)
    if not drawn or drawn[0] != (" ", 0, 0):
        return ["no leading blank cell"]
    name, body = drawn[1:1 + len(label)], drawn[1 + len(label):]
    if "".join(c for c, _, _ in name) != label:
        return [f"speaker is not {label!r}"]
    rows = []
    for i, (c, cx, cy) in enumerate(name + body):
        if not i:
            want = [(9, 0)]
        else:
            pc, px, py = (name + body)[i - 1]
            if i == len(label):
                want = [(origin, 0)]
            else:
                want = [(px + lettering.advance(pc), py)]
                if i > len(label):
                    want.append((origin, py + LINE))
        if (cx, cy) not in want:
            bad.append(f"glyph {i} {c!r} at {(cx, cy)}, expected {want}")
        if i >= len(label):
            if not rows or cy != rows[-1][0]:
                rows.append([cy, ""])
            rows[-1][1] += c
            if cx + lettering.advance(c) > right:
                bad.append(f"glyph {i} {c!r} past the box")
    text = " ".join(r for _, r in rows)
    if text != e["en"].lstrip(" "):  # batches.wrap drops a leading space (the Japanese full-width indent)
        bad.append(f"reads {text!r}, not {e['en']!r}")
    cmds = [t.code for t in tokens if t.cmd]
    if cmds[-1:] != [scb.END] or set(cmds[:-1]) - {1, 2} or cmds.count(2) != max(0, len(rows) - 3):
        bad.append(f"commands {cmds}")
    return bad[:3]


def choice_problems(e, tokens):
    if [(t.cmd, t.code) for t in tokens[:2]] != [(False, 0)] * 2 or tokens[-1:] != [scb.Tok(True, scb.END)]:
        return ["bad choice header or end"]
    options = [["", []]]
    for t in tokens[2:-1]:
        if t.cmd and t.code == 16:
            options.append(["", []])
        elif t.cmd:
            options[-1][1].append((t.code, len(options[-1][0])))
        else:
            options[-1][0] += lettering.ASCII[t.code]
    want = [[o.replace("[c32]", ""), [(32, 1)] if "[c32]" in e["jp"] else []] for o in e["en"].split("[c16]")]
    return [] if options == want else [f"options read {options}, not {want}"]


def scene_problems(name, old, new):
    """name: a pack of ALICE.PAC with a .SCB; old/new: its bytes before and after insertion."""
    pack = name[:-4]
    items = dict(pac.files(new))
    data = items[pack + ".SCB"]
    bad = [] if items.get("ALICE13.FNT") == lettering.font() else [f"{name}: ALICE13.FNT is not the English font"]
    records = scb.records(data)
    if [(k, i) for k, _, i in records] != [(k, i) for k, _, i in scb.records(dict(pac.files(old))[pack + ".SCB"])]:
        return bad + [f"{name}: other records than the original"]
    rows = {e["id"]: e for e in insert.entries(f"scene/{pack}.json")}
    for key, off, _ in records:
        e = rows.pop(f"{pack}.{key:08X}", None)
        if e is None:
            bad.append(f"{name}: record {key:08X} has no script entry")
            continue
        try:
            tokens = scb.decode(data, off)[0]
            found = (choice_problems if "[c16]" in e["jp"] else dialog_problems)(e, tokens)
        except Exception as error:  # damaged bytes are a finding, not a crash
            found = [f"does not decode: {error!r}"]
        bad += [f"{e['id']}: {f}" for f in found]
    return bad + [f"{i}: not on the disc" for i in rows]


# ---- lyrics and staff roll ----
def hfont_problems(name, old, new):
    """name: a song .tpk or sroll.tpk. Each cSTR value draws the letter pair of the English at that place."""
    staff = name == "sroll.tpk"
    entries = [e for e in insert.entries("staffroll.json" if staff else "karaoke.json")
               if staff or e["id"].split(".")[1] == name[:-4]]
    entries = insert.staff_pages(entries) if staff else entries
    chunks = next(c for _, tag, c in tpk.blocks(new) if tag == b"hFNT")
    words, bit = extract.cstr_words(chunks[b"cSTR"]), chunks[b"cBIT"]
    height = struct.unpack_from("<H", bit, 14)[0]
    count = struct.unpack_from("<I", extract.cstr_chunk(old), 8)[0]
    pos, bad = 0, []
    for e in entries:
        want = []
        if e["id"] in markers.EXCLUDE:
            want = extract.cstr_encode(e["src"], "")
        else:
            for n, part in enumerate(e["en"].split("[n]")):
                if n:
                    want.append(0)
                    count += 1
                want += [part[i:i + 2].ljust(2) for i in range(0, len(part), 2)]
        want += extract.cstr_encode(e["sep"], "")
        for w in want:
            got = words[pos] if pos < len(words) else None
            if isinstance(w, int):
                same = got == w
            else:
                same = (got is not None and 0 < got < 0xFF00
                        and bit[20 + (got - 1) * height * 2:20 + got * height * 2] == lettering.pair(w, height))
            if not same:
                bad.append(f"{name}: {e['id']} does not draw {e['en']!r} (word {pos})")
                return bad  # everything after is out of step
            pos += 1
    if any(words[pos:]):
        bad.append(f"{name}: extra words after the last line")
    if struct.unpack_from("<I", chunks[b"cSTR"], 8)[0] != count:
        bad.append(f"{name}: record count is not {count}")
    return bad


def archive_problems(old, new):
    """old, new: {name: bytes} of ALICE.PAC before and after."""
    bad = []
    for name, blob in new.items():
        try:
            if name in extract.OVERLAYS:
                bad += system_problems(name, old[name], blob)
            elif name in (*insert.SONGS, "sroll.tpk"):
                bad += hfont_problems(name, old[name], blob)
            elif name.endswith(".PAC") and "ALICE13.FNT" in dict(pac.files(old[name])):
                bad += scene_problems(name, old[name], blob)
        except Exception as error:
            bad.append(f"{name}: text does not read back: {error!r}")
    return bad
