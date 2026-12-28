"""insert.py: script/*.json English -> the game's files. build.py runs patch() on every ALICE.PAC file.

Layouts and budgets: docs/re/markers.md (the encoders are the marker disc's, proven on a cold boot).
"""
import json
import struct

import batches
import extract
import lettering
import markers
import pac
import pictures
import scb
import tpk
import voicesubs

BASE = 0x80089E60
SONGS = ("alice.tpk", "rena.tpk", "juri.tpk")
SONG_CELLS = 16 * (256 // 13)  # KARAOKE's staging buffer, doubled by patch_karaoke()
# other overlays have no sound test; their save titles move into these unused track-name slots
TITLE_SLOTS = {"sys.060": "sys.039", "sys.061": "sys.041"}
SUFFIX = {"sys.056": b"\n\n", "sys.057": b"\n", "sys.058": b"\n\n"}  # line breaks the card routine expects


def entries(file):
    return json.loads((extract.SCRIPT / file).read_text("utf-8"))["entries"]


def full(s):
    """Full-width Shift-JIS, the only width the system routines take."""
    quotes = {"'": "\u2019", '"': "\u201d", " ": "\u3000"}
    return "".join(quotes.get(c) or chr(ord(c) + 0xFEE0) for c in s).encode("cp932")


def system_text(e):
    """The bytes a system string's English takes, without the NUL. The Japanese centres card messages with spaces."""
    pad = (batches.CELLS["card"] - len(e["en"])) // 2 if e["box"] == "card" else 0
    return full(" " * pad + e["en"]) + SUFFIX.get(e["id"], b"")


# ---- scene scripts ----
def scene(e):
    if "[c16]" in e["jp"]:
        return markers.choice(e, [o.replace("[c32]", "") for o in e["en"].split("[c16]")])
    name = batches.label(e)
    return markers.dialog(name, batches.wrap(e, e["en"])[0], typed=True)


def patch_pack(name, blob):
    items = dict(pac.files(blob))
    if "ALICE13.FNT" not in items:  # a menu or karaoke pack: only its pictures change
        new = {member: pictures.patch(member, data) for member, data in items.items()}
        return blob if new == items else pac.pack(new.items())
    pack = name[:-4]
    records = [(key, ident) for key, _, ident in scb.records(items[pack + ".SCB"])]
    rows = entries(f"scene/{pack}.json")
    assert [e["id"] for e in rows] == [f"{pack}.{key:08X}" for key, _ in records]
    items["ALICE13.FNT"] = lettering.font()
    items[pack + ".SCB"] = extract.build_scb(records, [scene(e) for e in rows])
    data = pac.pack(items.items())
    if len(data) > len(blob):
        raise ValueError(f"{name}: {len(data)} bytes, original {len(blob)}")
    return data


# ---- overlays ----
def word(data, pos):
    return struct.unpack_from("<I", data, pos)[0]


def refs(data, address):
    """Offsets of the addiu that ends each lui/addiu pair building `address`, with its target register."""
    hi, low = (address + 0x8000) >> 16, address & 0xFFFF
    for pos in range(0, len(data) - 3, 4):
        w = word(data, pos)
        if w >> 26 != 9 or w & 0xFFFF != low:  # addiu
            continue
        base = w >> 21 & 31
        for back in range(pos - 4, max(pos - 64, -4), -4):
            v = word(data, back)
            if v >> 26 == 15 and v >> 16 & 31 == base:  # lui
                if v & 0xFFFF == hi:
                    yield pos, w >> 16 & 31
                break


def copy_loop(src, dst, count):
    """MIPS: copy count bytes from register src to register dst (t0-t2 are scratch)."""
    return [
        src << 21 | 9 << 11 | 0x21,          # move  t1, src
        dst << 21 | 10 << 11 | 0x21,         # move  t2, dst
        0x34080000 | count,                  # ori   t0, zero, count
        0x91220000,                          # lbu   v0, 0(t1)
        0x25290001,                          # addiu t1, t1, 1
        0x2508FFFF,                          # addiu t0, t0, -1
        0xA1420000,                          # sb    v0, 0(t2)
        0x1500FFFB,                          # bnez  t0, lbu
        0x254A0001,                          # addiu t2, t2, 1
    ]


def write(data, pos, new, by, log):
    """The one way code bytes change; log gets (offset, old, new, writer) for romdiff (tools/inserted.py)."""
    old = bytes(data[pos:pos + len(new)])
    if old == new:
        return
    # past the end of the original counts as 0xFF, as romdiff does
    if log is not None:
        log.append((pos, old.ljust(len(new), b"\xff"), bytes(new), by))
    data[pos:pos + len(new)] = new


def patch_title_copy(data, old, new, length, log=None):
    """The save code copies a fixed 29 or 37 bytes with inline word moves: point it at the new title and
    replace the moves with a byte loop of the new length."""
    sites = 0
    for pos, src in list(refs(data, old)):
        start = next((p for p in range(pos + 4, pos + 24, 4)
                      if word(data, p) >> 26 == 0x22 or word(data, p) & 0xFC0007FF == 0x25), None)  # lwl / or
        if start is None:
            continue  # the address is used, not copied
        end = next(p for p in range(start, start + 0x100, 4)  # sb v1, 0x1c or 4 (dst): the last byte moved
                   if word(data, p) >> 26 == 0x28 and word(data, p) >> 16 & 31 == 3 and word(data, p) & 0xFFFF in (4, 0x1C))
        dst = word(data, end) >> 21 & 31
        code = copy_loop(src, dst, length)
        code += [0] * ((end + 4 - start) // 4 - len(code))
        write(data, start, struct.pack(f"<{len(code)}I", *code), "title copy loop", log)
        sites += 1
    return sites


def repoint(data, old, new, log=None):
    """Every pointer word and lui/addiu pair that builds `old` now builds `new`."""
    hits = 0
    for pos in range(0, len(data) - 3, 4):
        if word(data, pos) == old:
            write(data, pos, struct.pack("<I", new), "pointer", log)
            hits += 1
    for pos, _ in list(refs(data, old)):
        base = word(data, pos) >> 21 & 31
        lui = next(p for p in range(pos - 4, -4, -4) if word(data, p) >> 26 == 15 and word(data, p) >> 16 & 31 == base)
        write(data, lui, struct.pack("<H", (new + 0x8000) >> 16), "pointer lui", log)
        write(data, pos, struct.pack("<H", new & 0xFFFF), "pointer addiu", log)
        hits += 1
    if not hits:
        raise ValueError(f"nothing points at {old:08X}")


def patch_overlay(name, blob, log=None):
    data = bytearray(blob)
    system = entries("system.json")
    slots = {e["id"]: e for e in system}
    moved = bytearray()
    title_screen = name == "TITLE.BIN"  # the only one with the sound test, and nothing lives past its end

    def put(e, raw):
        write(data, e["at"][name], raw.ljust(e["slot"], b"\0"), e["id"], log)

    for e in system:
        # outside TITLE, the spare track-name slots hold the save titles
        if not e["en"] or not title_screen and e["id"] in TITLE_SLOTS.values():
            continue
        at, raw = e["at"][name], system_text(e)
        if e["box"] == "savetitle":
            if len(raw) >= 64:
                raise ValueError(f"{e['id']}: save title over the 64-byte header field")
            old = BASE + at
            if title_screen:
                new = BASE + len(blob) + len(moved)
                moved += raw + b"\0" * (4 - len(raw) % 4)
            else:
                spare = slots[TITLE_SLOTS[e["id"]]]
                if len(raw) >= spare["slot"]:
                    raise ValueError(f"{e['id']}: no room")
                new = BASE + spare["at"][name]
                put(spare, raw)
            sites = patch_title_copy(data, old, new, len(raw) + 1, log)
            if sites != (2 if e["id"] == "sys.060" else 1):
                raise ValueError(f"{name}: {sites} copies of {e['id']} found")
            if list(refs(data, old)):  # the copy sites and the other uses of the title
                repoint(data, old, new, log)
        elif len(raw) < e["slot"]:
            put(e, raw)
        elif e["box"] in ("bgm", "soundtest"):
            if title_screen:  # elsewhere the track names are never drawn and stay Japanese
                repoint(data, BASE + at, BASE + len(blob) + len(moved), log)
                moved += raw + b"\0" * (4 - len(raw) % 4)
        else:
            raise ValueError(f"{e['id']}: {len(raw)} bytes, slot {e['slot']}")
    if name == "ADV.BIN":  # choice rows: 39 characters instead of 33 (docs/re/markers.md)
        pos = 0x80099F90 - BASE
        assert data[pos:pos + 4] == bytes.fromhex("0f004224")
        write(data, pos, b"\x07", "choice row width", log)
    write(data, len(blob), bytes(moved), "moved strings", log)
    return bytes(data)


def patch_karaoke(blob, log=None):
    """Twice the font staging buffer: paired English letters need up to 224 cells, the original holds 144."""
    data = bytearray(blob)
    pos = 0x8008AD74 - BASE
    assert data[pos:pos + 4] == bytes.fromhex("00400434")  # ori a0, zero, 0x4000
    write(data, pos, struct.pack("<H", 0x8000), "font staging buffer", log)
    return bytes(data)


def staff_pages(rows):
    """The 2D Graphics page has two names per Japanese row, so one per row in English runs off the screen: end a page
    after staff.056 instead of running on to staff.059."""
    sep = {"staff.056": "　[x:40]　", "staff.059": "　"}
    return [dict(e, sep=sep.get(e["id"], e["sep"])) for e in rows]


def patch_hfont(name, blob):
    staff = name == "sroll.tpk"
    source = entries("staffroll.json" if staff else "karaoke.json")
    rows = [(e, None if e["id"] in markers.EXCLUDE else e["en"])
            for e in (staff_pages(source) if staff else source)
            if staff or e["id"].split(".")[1] == name[:-4]]
    chunks = next(c for _, tag, c in tpk.blocks(blob) if tag == b"hFNT")
    return markers.hfont(blob, chunks, rows, None if staff else SONG_CELLS)


def patch(name, blob, log=None):
    if name in extract.OVERLAYS:
        return pictures.rects(name, patch_overlay(name, blob, log), log)
    if name == "KARAOKE.BIN":
        return patch_karaoke(blob, log)
    if name in SONGS or name == "sroll.tpk":
        return patch_hfont(name, blob)
    if name.endswith(".PAC"):
        return patch_pack(name, blob)
    if name == "EVENT.BIN" or name.startswith("I_CMD"):
        return voicesubs.patch(name, blob, write, log)
    return pictures.patch(name, blob, log)
