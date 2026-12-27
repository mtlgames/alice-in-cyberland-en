"""extract.py: all game text -> script/*.json, and the codec back to bytes (tests/test_extract.py proves the roundtrip).

    python -X utf8 tools/extract.py     writes script/; keeps the "en" already there

Entries: {id, speaker, box, jp, en, src}. src is lossless (encode() gives the original bytes back), jp is what the
translator sees. Formats: docs/re/text.md.

Scene src: glyph chars plus, before a glyph, [a:x,y] advance, [d:n] delay, [c:n] colour; [cmd:n] command, [nil] the
blank 0xFFF glyph, [g:n] glyph n when an earlier glyph draws the same character.
Karaoke / staff-roll src: glyph chars, "　" blank (value 0), " " (0xFF20), [x:nn] control 0xFFnn, [g:n].
"""
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pac  # noqa: E402
import scb  # noqa: E402
import tpk  # noqa: E402

SCRIPT = ROOT / "script"
SINGERS = ("alice", "rena", "juri")
OVERLAYS = ("MAP.BIN", "ADV.BIN", "EYE.BIN", "TITLE.BIN")
# the Shift-JIS strings all sit below this overlay offset; code follows
SYSTEM_END = 0x1500
BASE = 0x80089E60  # every overlay loads here
COMMANDS = {1: "[scroll]", 2: "[clear]", 3: "[back]", 16: "[c16]", 32: "[c32]"}
SRC = re.compile(r"\[(a|d|c|cmd|g|x):([^\]]*)\]|\[nil\]|(.)", re.S)


def table(name):
    return "".join((ROOT / f"tbl/{name}.txt").read_text("utf-8").split("\n"))


def archive():
    return dict(pac.files((ROOT / "work/disc/tree/ALICE.PAC").read_bytes()))


def glyph(chars, code):
    return chars[code] if chars.index(chars[code]) == code else f"[g:{code}]"


# ---- scene scripts (.SCB) ----
def signed(value, bits):
    return value - (1 << bits) if value >> (bits - 1) else value


def scene_src(tokens, chars):
    out = []
    for t in tokens:
        if t.cmd:
            out.append(f"[cmd:{t.code}]")
            continue
        if t.adv is not None:
            out.append(f"[a:{signed(t.adv & 0x3FF, 10)},{signed(t.adv >> 10, 6)}]")
        if t.delay is not None:
            out.append(f"[d:{t.delay}]")
        if t.color is not None:
            out.append(f"[c:{t.color}]")
        out.append("[nil]" if t.code == scb.NONE else glyph(chars, t.code))
    return "".join(out)


def scene_tokens(src, chars):
    out, extra = [], {}
    for m in SRC.finditer(src):
        kind, arg, char = m.groups()
        if kind == "a":
            x, y = map(int, arg.split(","))
            extra["adv"] = (x & 0x3FF) | (y & 0x3F) << 10
        elif kind == "d":
            extra["delay"] = int(arg)
        elif kind == "c":
            extra["color"] = int(arg)
        elif kind == "cmd":
            out.append(scb.Tok(True, int(arg)))
        else:
            code = int(arg) if kind == "g" else scb.NONE if char is None else chars.index(char)
            out.append(scb.Tok(False, code, **extra))
            extra = {}
    return out


def scene_jp(tokens, chars):
    """(speaker, text): the text without timing; a glyph whose advance goes down a row ends a line ([n])."""
    out = []
    for t in tokens:
        if t.cmd:
            out.append(COMMANDS.get(t.code, "" if t.code == scb.END else f"[c{t.code}]"))
        elif t.code != scb.NONE:
            out.append(chars[t.code])
            if t.adv is not None and signed(t.adv >> 10, 6) > 0:
                out.append("[n]")
    text = "".join(out)
    name = re.match(r"【(.*?)】　?", text)
    if not name:
        return "", text
    return name.group(1).replace("　", ""), text[name.end():]


def build_scb(records, streams):
    """records [(key, id bytes)] and their encoded strings, in file order -> .SCB bytes."""
    pos = 4 + scb.REC.size * len(records)
    head = [struct.pack("<HH", 0, len(records))]
    for (key, ident), stream in zip(records, streams, strict=True):
        # the game reads the offset as signed 16-bit
        if pos >= 0x8000:
            raise ValueError("scene script over 0x8000 bytes: offsets no longer fit")
        head.append(scb.REC.pack(key, pos, ident))
        pos += len(stream)
    return b"".join(head + streams)


def scenes(files):
    """(pack name, .SCB bytes) of every scene pack, in name order."""
    for name, blob in sorted(files.items()):
        if name.endswith(".PAC"):
            for member, data in pac.files(blob):
                if member.endswith(".SCB"):
                    yield name[:-4], data


def scene_entries(pack, data, chars):
    for key, off, _ in scb.records(data):
        tokens, _ = scb.decode(data, off)
        speaker, jp = scene_jp(tokens, chars)
        yield {"id": f"{pack}.{key:08X}", "speaker": speaker, "box": "choice" if "[c32]" in jp else "dialog",
               "jp": jp, "en": "", "src": scene_src(tokens, chars)}


# ---- overlay Shift-JIS (memory card, sound test, save titles) ----
def sjis_strings(data):
    """[(offset, text, slot)] of the Shift-JIS strings in an overlay; slot = bytes up to the next non-zero byte."""
    found = system_runs(data[:SYSTEM_END], data)
    # A string right after a pointer word merges with the pointer's non-zero bytes into one undecodable run. Those
    # are appended after the others, so earlier ids keep their number.
    masked = bytearray(data[:SYSTEM_END])
    for pos in range(0, SYSTEM_END, 4):
        if BASE <= struct.unpack_from("<I", data, pos)[0] < BASE + SYSTEM_END:
            masked[pos:pos + 4] = bytes(4)
    seen = {s[0] for s in found}
    return found + [s for s in system_runs(masked, data) if s[0] not in seen]


def system_runs(text_area, data):
    out = []
    for m in re.finditer(rb"[^\0]+", text_area):
        try:
            text = m.group().decode("cp932")
        except UnicodeDecodeError:
            continue
        # full-width text only: code bytes also decode, to half-width kana and private-use characters
        japanese = any("　" <= c <= "ヿ" or "一" <= c <= "鿿" or "！" <= c <= "～" for c in text)
        clean = all((c >= " " or c == "\n") and not ("\ue000" <= c <= "\uf8ff" or "｡" <= c <= "ﾟ") for c in text)
        if japanese and clean:
            end = m.end()
            while data[end] == 0:
                end += 1
            out.append((m.start(), text, end - m.start()))
    return out


def system_box(text):
    if text.startswith("ありす　イン"):
        return "savetitle"
    if "%" in text or text == "もどる　":
        return "soundtest"
    return "card" if text.startswith("　") or text.endswith("　") else "bgm"


def system_entries(files):
    found = {name: sjis_strings(files[name]) for name in OVERLAYS}
    first = found[OVERLAYS[0]]
    for name, strings in found.items():
        if [s[1] for s in strings] != [s[1] for s in first]:
            raise ValueError(f"{name}: its strings differ from {OVERLAYS[0]}'s")
    for i, (_, text, _) in enumerate(first):
        yield {"id": f"sys.{i:03d}", "speaker": "", "box": system_box(text), "jp": text, "en": "",
               "at": {name: found[name][i][0] for name in OVERLAYS},
               "slot": min(found[name][i][2] for name in OVERLAYS)}


# ---- karaoke lyrics and staff roll (tpk hFNT blocks: cSTR glyph values + own font) ----
def cstr_chunk(blob):
    for _, tag, found in tpk.blocks(blob):
        if tag == b"hFNT":
            return found[b"cSTR"]
    raise ValueError("no hFNT block")


def cstr_words(chunk):
    return list(struct.unpack_from(f"<{(len(chunk) - 12) // 2}H", chunk, 12))


def word_src(word, chars):
    """Value v draws font cell v-1; 0 is blank."""
    if word >= 0xFF00:
        return " " if word == 0xFF20 else f"[x:{word & 0xFF:02X}]"
    return "　" if word == 0 else glyph(chars, word - 1)


def cstr_encode(src, chars):
    out = []
    for m in SRC.finditer(src):
        kind, arg, char = m.groups()
        if kind == "x":
            out.append(0xFF00 | int(arg, 16))
        elif kind == "g":
            out.append(int(arg) + 1)
        else:
            out.append(0xFF20 if char == " " else 0 if char == "　" else chars.index(char) + 1)
    return out


def cstr_entries(prefix, chunk, chars, box):
    """One entry per line: a run of glyphs and spaces; blanks and controls after it go to "sep"."""
    lines = [["", ""]]  # src, sep; the first pair's empty src holds any leading separators
    for word in cstr_words(chunk):
        piece = word_src(word, chars)
        if word == 0 or word >= 0xFF00 and word != 0xFF20:
            lines[-1][1] += piece
        elif lines[-1][1]:
            lines.append([piece, ""])
        else:
            lines[-1][0] += piece
    for i, (src, sep) in enumerate(lines):
        jp = re.sub(r"\[g:(\d+)\]", lambda m: chars[int(m.group(1))], src)
        yield {"id": f"{prefix}.{i:03d}", "speaker": "", "box": box, "jp": jp, "en": "", "src": src, "sep": sep}


def extract():
    """{path under script/: entries}"""
    files = archive()
    font = table("font")
    out = {f"scene/{pack}.json": list(scene_entries(pack, data, font)) for pack, data in scenes(files)}
    out["system.json"] = list(system_entries(files))
    out["karaoke.json"] = [e for name in SINGERS
                           for e in cstr_entries(f"kara.{name}", cstr_chunk(files[f"{name}.tpk"]), table(name), "lyrics")]
    out["staffroll.json"] = list(cstr_entries("staff", cstr_chunk(files["sroll.tpk"]), table("sroll"), "staffroll"))
    return out


def main():
    total = 0
    for rel, entries in extract().items():
        path = SCRIPT / rel
        if path.exists():
            old = {e["id"]: e["en"] for e in json.loads(path.read_text("utf-8"))["entries"]}
            for e in entries:
                e["en"] = old.pop(e["id"], "")
            if any(old.values()):
                sys.exit(f"{path}: English for ids that are gone: {[k for k, v in old.items() if v][:5]}")
        path.parent.mkdir(parents=True, exist_ok=True)
        body = ",\n".join(json.dumps(e, ensure_ascii=False) for e in entries)
        path.write_text('{"entries": [\n' + body + "\n]}\n", "utf-8", newline="\n")
        total += len(entries)
    print(total, "entries")


if __name__ == "__main__":
    main()
