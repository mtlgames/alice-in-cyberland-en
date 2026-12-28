"""The English pictures and movies of phase 6 (work/gfx/en, script/movie) back into the disc's formats.

pictures.patch(name, blob) rewrites one ALICE.PAC file; pictures.movies(outdir) writes the subtitled .STR files.
Unchanged pixels keep their original bytes in every indexed and 16 bpp format.
"""
import csv
import hashlib
import json
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import draw  # noqa: E402
import fa2  # noqa: E402
import gfx  # noqa: E402
import mbd  # noqa: E402
import mdec  # noqa: E402
import pac  # noqa: E402
import tim  # noqa: E402
import spa  # noqa: E402
import tpk  # noqa: E402


def names():
    """{file name: [redraw names]}; a redraw name is FILE, FILE#block (tpk) or an .MBD member."""
    out = {}
    for name in draw.redraws():
        out.setdefault(name.split("#")[0].lower(), []).append(name)
    return out


def prepare():
    """Export and draw what a fresh clone does not have yet."""
    missing = [n for n in draw.redraws() if not (draw.EN / gfx.png(n)).exists()]
    if missing:
        for script in (["gfx.py", "export"], ["draw.py", *missing]):
            subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / script[0]), *script[1:]], check=True)


def english(name):
    with Image.open(draw.EN / gfx.png(name)) as im:
        return np.asarray(im.convert("RGB"))


def to_indices(old, was, now, palette, used=None):
    """Palette indices of the new picture. old/was: the original indices and RGB, now: the new RGB (all (h, w[, 3])).
    New pixels take only indices the original picture used (`used`, default: those in `old`)."""
    out = old.copy()
    changed = (was != now).any(-1)
    used = np.unique(old) if used is None else used
    colours = np.asarray(palette, int)[used]
    new, inverse = np.unique(now[changed], axis=0, return_inverse=True)
    if len(new):
        near = used[((new[:, None].astype(int) - colours[None]) ** 2).sum(-1).argmin(1)]
        out[changed] = near[inverse.reshape(-1)]
    return out


def import_tim(blob, rgb, solid=False):
    """The TIM with the pixels of `rgb`; 4, 8 and 16 bpp, first CLUT.
    solid: black lettering on an opaque ground, so no new pixel may take a CLUT entry that is 0x0000 (transparent)."""
    flags = struct.unpack_from("<I", blob, 4)[0]
    mode, p, clut = flags & 7, 8, None
    if flags & 8:
        n, _, _, cw, _ = struct.unpack_from("<IHHHH", blob, p)
        words = struct.unpack_from(f"<{cw}H", blob, p + 12)
        clut, clear = [tim.rgb(x) for x in words], [i for i, x in enumerate(words) if solid and not x]
        p += n
    n, _, _, words, h = struct.unpack_from("<IHHHH", blob, p)
    start, end = p + 12, p + n
    data = np.frombuffer(blob[start:end], np.uint8)
    was = np.asarray(tim.decode(blob))
    if rgb.shape != was.shape:
        raise ValueError(f"size {rgb.shape} != {was.shape}")
    if mode == 2:
        old = np.frombuffer(blob[start:end], "<u2").reshape(h, words).copy()
        new = (rgb[..., 0] >> 3 | (rgb[..., 1] >> 3).astype("<u2") << 5 | (rgb[..., 2] >> 3).astype("<u2") << 10)
        new = new | (old & 0x8000)
        new[(new == 0) & (old != 0)] = 0x8000  # 0x0000 is transparent
        changed = (rgb >> 3 != was >> 3).any(-1)
        old[changed] = new[changed]
        out = old.astype("<u2").tobytes()
    elif mode == 1:
        old = data.reshape(h, words * 2)
        out = to_indices(old, was, rgb, clut, np.setdiff1d(old, clear)).astype(np.uint8).tobytes()
    elif mode == 0:
        old = np.stack([data & 15, data >> 4], -1).reshape(h, words * 4)
        new = to_indices(old, was, rgb, clut)
        out = (new[:, 0::2] | new[:, 1::2] << 4).astype(np.uint8).tobytes()
    else:
        raise ValueError(f"TIM mode {mode}")
    return blob[:start] + out + blob[end:]


def import_spa(blob, wanted, reshaped=False):
    """The sprite file with pages {number: RGB} redrawn; 8-bit pages only."""
    for page, rgb in wanted.items():
        colours, at, w, h, bits = spa.pages(blob)[page]
        assert bits == 8 and rgb.shape == (h, w, 3)
        old = np.frombuffer(blob, np.uint8, w * h, at).reshape(h, w)
        new = to_indices(old, np.asarray(spa.decode(blob, page)), rgb, spa.palette(blob, colours)).astype(np.uint8)
        if not reshaped and ((new == 0) != (old == 0)).any():
            raise ValueError(f"page {page}: a pixel turned transparent or opaque")
        blob = blob[:at] + new.tobytes() + blob[at + w * h:]
    return blob


# ---- tpk ----
def pack_rows(pixels, unit):
    """cBIT bit stream: pixels is (h, w) indices; a unit is `unit` pixels (4 bpp: 2 per byte) x 2 rows.

    00 = same as the unit on the left, 01 = same as the two rows above, 10 = built round one repeated value,
    11 = literal (docs/re/graphics.md).
    """
    bits = []
    bpp = 4 if unit[1] == 4 else 8
    put = lambda values: "".join(format(v, f"0{bpp}b") for v in values)  # noqa: E731

    def pair(a, b, s):
        """(mode, extra bits) of one row's two pixels, given the shared value s."""
        if a == s:
            return (3, "") if b == s else (2, put([b]))
        return (1, put([a])) if b == s else (0, put([a, b]))
    step = unit[0]
    h, w = pixels.shape
    for y in range(0, h, 2):
        for x in range(0, w, step):
            cur = pixels[y:y + 2, x:x + step]
            if x and np.array_equal(cur, pixels[y:y + 2, x - step:x]):
                bits.append("00")
            elif y and np.array_equal(cur, pixels[y - 2:y, x:x + step]):
                bits.append("01")
            else:
                values = cur.reshape(-1).tolist()
                codes = ["11" + put(values)]
                if step == 2:
                    for s in set(values):
                        (top, x1), (low, x2) = pair(*values[:2], s), pair(*values[2:], s)
                        codes.append("10" + format(top << 2 | low, "04b") + put([s]) + x1 + x2)
                bits.append(min(codes, key=len))
    s = "".join(bits)
    s += "0" * (-len(s) % 32)
    return b"".join(struct.pack("<I", int(s[i:i + 32], 2)) for i in range(0, len(s), 32))


def cbit_indices(decoder, found):
    """(h, w) palette indices of an indexed cBIT chunk, and its depth."""
    chunk = found[b"cBIT"]
    rowbytes, h, data = decoder.rows(chunk)
    a = np.frombuffer(data, np.uint8)
    if chunk[0xC] == 4:
        return np.stack([a & 15, a >> 4], -1).reshape(h, rowbytes * 2), 4
    return a.reshape(h, rowbytes), 8


def import_tpk(blob, wanted, exe, overlay):
    """The tpk with the named blocks ({"0.2": rgb}) redrawn. Each new cBIT must fit in the old one's bytes."""
    decoder = tpk.Decoder(exe, overlay)
    out, left = bytearray(blob), dict(wanted)
    for index, _, found in tpk.blocks(blob):
        rgb = left.pop(str(index), None)
        if rgb is None:
            continue
        old, depth = cbit_indices(decoder, found)
        sheet = f"dokabaki.tpk#{index}"
        was = np.asarray(tpk.image(decoder, found, sheet))
        if rgb.shape != was.shape:
            raise ValueError(f"block {index}: size {rgb.shape} != {was.shape}")
        palette = [tim.rgb(x) for x in tpk.palette(found[b"cCLT"])] + [(255, 0, 255)] * 256
        if depth == 4:
            banks = tpk.bank_map(sheet, old.shape)
            new = old.copy()
            for bank in np.unique(banks):
                here = banks == bank
                new[here] = to_indices(old[here], was[here], rgb[here], palette[16 * bank:16 * bank + 16])
        else:
            # CLUT 0x0000 decodes to black but is transparent in game; these sheets are only lettered on opaque paper
            clear = [i for i, word in enumerate(tpk.palette(found[b"cCLT"])) if not word]
            new = to_indices(old, was, rgb, palette, np.setdiff1d(old, clear))
        chunk = found[b"cBIT"]
        stream = pack_rows(new, (2, 4) if depth == 4 else (2, 8))
        if 0x20 + len(stream) > len(chunk):
            raise ValueError(f"block {index}: {0x20 + len(stream)} bytes, {len(chunk)} free")
        body = (chunk[:0x20] + stream).ljust(len(chunk), b"\0")
        at = blob.find(chunk)
        out[at:at + len(chunk)] = body
        check = cbit_indices(decoder, {b"cBIT": body})[0]
        if not np.array_equal(check, new):
            raise ValueError(f"block {index}: the game's decoder gives other pixels")
    if left:
        raise ValueError(f"blocks not found: {sorted(left)}")
    return bytes(out)


# ---- FA2 / MBD ----
def compress(data):
    """Greedy LZSS for fa2.decompress (and the game's EVENT.BIN 0x80093AF0)."""
    heads, items, i = {}, [], 0
    while i < len(data):
        best, at = 0, 0
        for j in reversed(heads.get(data[i:i + 2], ())):
            if i - j > 256:
                break
            n = 2
            while n < 17 and i + n < len(data) and data[j + n] == data[i + n]:
                n += 1
            if n > best:
                best, at = n, j
                if n == 17:
                    break
        step = best if best >= 2 else 1
        items.append((best, (0xEF + at) & 0xFF) if best >= 2 else (0, data[i]))
        for k in range(i, i + step):
            heads.setdefault(data[k:k + 2], []).append(k)
        i += step
    out, shared, flags_at = bytearray(), None, 0
    for k, (n, value) in enumerate(items):
        if k % 8 == 0:
            flags_at = len(out)
            out.append(0)
        if not n:
            out[flags_at] |= 1 << (7 - k % 8)
            out.append(value)
            continue
        out.append(value)
        if shared is None:
            shared = len(out)
            out.append((n - 2) << 4)
        else:
            out[shared] |= n - 2
            shared = None
    return bytes(out)


def import_mbd(blob, rgb):
    """The MBD whose first screen shows `rgb`. A tile used twice with different new pixels gets a free tile."""
    was = np.asarray(mbd.screens(blob)[0])
    if rgb.shape != was.shape:
        raise ValueError(f"size {rgb.shape} != {was.shape}")
    pages, clut, cmap, q = [], None, None, 8
    for tag, body in mbd.chunks(blob):
        if tag == b"cBIT":
            w, h = struct.unpack_from("<HH", body, 8)
            pages.append((q + 8 + 12, w * 2, h))
        elif tag == b"cCLT" and len(body) >= 512:
            clut = [tim.rgb(x) for x in struct.unpack("<256H", body[-512:])]
        elif tag == b"cMAP" and cmap is None:
            cmap = (q + 8, *struct.unpack_from("<4H", body, 4))
        q += 8 + len(body)
    if clut is None or cmap is None:
        raise ValueError("MBD without cCLT or cMAP")
    start, tw, th, cols, rows = cmap
    tiles = list(struct.unpack_from(f"<{cols * rows}H", blob, start + 12))
    out = bytearray(blob)
    indices = [np.frombuffer(blob, np.uint8, w * h, at).reshape(h, w).copy() for at, w, h in pages]

    def slot(t):
        p, r = divmod(t, 128)
        x, y = r % 8 * tw, r // 8 * th
        return indices[p][y:y + th, x:x + tw] if p < len(indices) and y + th <= indices[p].shape[0] else None

    used = np.unique(np.concatenate([slot(t).ravel() for t in set(tiles) if t != 0xFFFF]))
    wanted = {}  # cell -> new indices
    for c, t in enumerate(tiles):
        x, y = c % cols * tw, c // cols * th
        old_rgb, new_rgb = was[y:y + th, x:x + tw], rgb[y:y + th, x:x + tw]
        if np.array_equal(old_rgb, new_rgb):
            continue
        if t == 0xFFFF:
            raise ValueError(f"cell {c} is empty and was drawn on")
        wanted[c] = to_indices(slot(t), old_rgb, new_rgb, clut, used)
    keep = {t for c, t in enumerate(tiles) if c not in wanted}
    free = [t for t in range(128 * len(indices)) if t not in set(tiles) and slot(t) is not None]
    placed = {}  # pixel bytes -> tile
    for c, new in wanted.items():
        key, t = new.tobytes(), tiles[c]
        if key not in placed:
            if t in keep or t in placed.values():
                if not free:
                    raise ValueError("no free tile left")
                t = free.pop(0)
            slot(t)[:] = new
            placed[key] = t
        tiles[c] = placed[key]
    for (at, w, h), page in zip(pages, indices):
        out[at:at + w * h] = page.tobytes()
    struct.pack_into(f"<{cols * rows}H", out, start + 12, *tiles)
    off = np.abs(np.asarray(mbd.screens(bytes(out))[0]).astype(int) - rgb).max()
    if off > 16:  # drawn in the original's colours, so only rounding may differ
        raise ValueError(f"the rebuilt screen differs from the drawn one by {off}")
    return bytes(out)


# ---- ALICE.PAC ----
def rects(name, blob, log=None):
    """gfx/rects.tsv: fixed uv edits in overlays."""
    with (ROOT / "gfx/rects.tsv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if r["file"] == name]
    out = bytearray(blob)
    for r in rows:
        at = int(r["offset"], 16)
        was, now = ([int(v) for v in r[k].split(",")] for k in ("was", "now"))
        fmt = f"<{len(was)}{'h' if min(was + now) < 0 or len(was) == 2 else 'H'}"
        if list(struct.unpack_from(fmt, out, at)) != was:
            raise ValueError(f"{name} {r['offset']}: not {r['was']}")
        old, new = bytes(out[at:at + 2 * len(now)]), struct.pack(fmt, *now)
        if log is not None and old != new:
            log.append((at, old, new, f"rects.tsv {r['offset']}"))
        struct.pack_into(fmt, out, at, *now)
    return bytes(out)


@lru_cache(None)
def disc_files():
    return dict((n.split("/")[-1], b) for n, b in tim.leaves((ROOT / "work/disc/tree/ALICE.PAC").read_bytes()))


def patch(name, blob, log=None):
    """One ALICE.PAC file (packs are walked by insert.patch_pack) with its pictures redrawn."""
    wanted = names()
    if name.upper().endswith(".FA2"):
        data = fa2.decompress(blob)
        items = pac.files(data)
        if not any(m.lower() in wanted for m, _ in items):
            return blob
        items = [(m, import_mbd(b, english(wanted[m.lower()][0])) if m.lower() in wanted else b) for m, b in items]
        packed = compress(pac.pack(items))
        assert fa2.decompress(packed) == pac.pack(items)
        return packed
    mine = wanted.get(name.lower())
    if mine and name.lower().endswith(".tpk"):
        leaves = disc_files()
        return import_tpk(blob, {n.split("#")[1]: english(n) for n in mine}, leaves["GG.EXE"], leaves["ENDING.BIN"])
    if mine and name.upper().endswith(".SPA"):
        # SUB_22's page is a free-standing label on the transparent colour, so its English letters change the shape
        return import_spa(blob, {int(n.split("#")[1]): english(n) for n in mine}, "sub_22.spa#0" in
                          {n.lower() for n in mine})
    if mine and name.upper().endswith(".BS"):
        planes = mdec.decode([blob])[0]
        rgb = english(mine[0])
        with Image.open(gfx.ORIG / gfx.png(mine[0])) as im:
            changed = (np.asarray(im.convert("RGB")) != rgb).any(-1)
        return mdec.encode(mdec.paste(planes, rgb, changed), len(blob))
    if mine:
        return import_tim(blob, english(mine[0]), solid=mine[0] == "EMER00.TIM")
    return rects(name, blob, log)


# ---- movies ----
def wrap(text):
    """One line up to 40 characters, else the two most even ones."""
    words = text.split()
    if len(text) <= 40:
        return text
    return min(("\n".join((" ".join(words[:i]), " ".join(words[i:]))) for i in range(1, len(words))),
               key=lambda s: max(map(len, s.split("\n"))))


def subtitle(text, bottom):
    """(rgba array, x, y) of one subtitle with its last pixel row at `bottom`."""
    im = draw.fit(wrap(text), draw.SANS, (312, 46), (248, 248, 248), [(2, (8, 8, 16))], size=15, gap=5)
    return np.asarray(im.convert("RGBA")), (320 - im.width) // 2, bottom - im.height


def frames_of(data):
    """[[sector index, ...]] of the movie's frames in order; the end sentinels after the last one are left out."""
    out, expect = [], 1
    for i in range(len(data) // 2336):
        sector = data[i * 2336:(i + 1) * 2336]
        if sector[8:10] != b"\x60\x01":
            continue
        chunk, _, number = struct.unpack_from("<HHI", sector, 12)
        if number != expect - (chunk > 0):
            break
        if chunk == 0:
            out.append([i])
            expect += 1
        else:
            out[-1].append(i)
    return out


def burn(planes, number, seconds, movie, cues, full=None):
    """The frame's planes with its caption replaced and subtitle drawn, or None if it needs neither.
    full: a frame (planes) that shows the caption at full strength."""
    was = mdec.to_rgb(*planes)
    rgb, bottom = was, 220
    caption = draw.MOVIES.get(movie)
    if caption and caption[0] <= number <= caption[1]:
        rgb = np.asarray(draw.movie_caption(movie, Image.fromarray(was), number, Image.fromarray(mdec.to_rgb(*full))))
        _, y, _, h = caption[2]
        if y + h > 176 and not np.array_equal(rgb, was):
            bottom = y - 4
    text = next((e["en"] for e in cues if e["start"] <= seconds < e["end"]), None)
    if text:
        over, x, y = subtitle(text, bottom)
        rgb = rgb.copy()
        under = rgb[y:y + over.shape[0], x:x + over.shape[1]]
        alpha = over[..., 3:] / 255
        under[:] = np.rint(under * (1 - alpha) + over[..., :3] * alpha)
    changed = (rgb != was).any(-1)
    return mdec.paste(planes, rgb, changed) if changed.any() else None


def movie(src, out, cues):
    data = bytearray(src.read_bytes())
    frames = frames_of(data)
    payload = []
    for sectors in frames:
        size = struct.unpack_from("<I", data, sectors[0] * 2336 + 20)[0]
        payload.append(bytes(b"".join(data[s * 2336 + 40:s * 2336 + 2056] for s in sectors)[:size]))
    ceiling = max(struct.unpack_from("<H", p)[0] for p in payload)  # the game's VLC buffer holds at least this
    full = None
    if src.name in draw.MOVIES:
        full = mdec.decode([payload[draw.MOVIES[src.name][0] + 8]])[0]  # past the fade-in (draw.FADES)
    for start in range(0, len(frames), 150):
        for k, planes in enumerate(mdec.decode(payload[start:start + 150]), start):
            sectors = frames[k]
            new = burn(planes, k + 1, sectors[0] / 150, src.name, cues, full)
            if new is None:
                continue
            room = len(sectors) * 2016
            body = mdec.encode(new, room, ceiling)
            for n, s in enumerate(sectors):
                struct.pack_into("<I", data, s * 2336 + 20, len(body))
                data[s * 2336 + 40:s * 2336 + 2056] = body[n * 2016:(n + 1) * 2016].ljust(2016, b"\0")
    out.write_bytes(data)


def movie_cues():
    """{disc file name: subtitle cues} of every movie to remake."""
    jobs = {f"{p.stem}.STR": json.loads(p.read_text("utf-8"))["entries"]
            for p in sorted((ROOT / "script/movie").glob("*.json"))}
    for name in draw.MOVIES:
        jobs.setdefault(name, [])
    return jobs


def movie_key(src, cues):
    """Everything a rendered movie depends on: the source, the cues, the drawing code and the font files."""
    code = [ROOT / "tools" / f"{n}.py" for n in ("pictures", "draw", "mdec", "gfx")]
    key = hashlib.sha1(json.dumps(cues, sort_keys=True).encode())
    for p in (src, *code, *sorted(p for p in draw.FONTS.rglob("*") if p.is_file())):
        key.update(hashlib.sha1(p.read_bytes()).digest())
    return key.hexdigest()


def stamp(out, key):
    return f"{key} {hashlib.sha1(out.read_bytes()).hexdigest()}"


def fresh(out, key):
    """out is what was rendered for key, and nothing has touched it since."""
    mark = out.with_suffix(".key")
    return out.exists() and mark.exists() and mark.read_text() == stamp(out, key)


def movies(outdir):
    """{disc file name: subtitled copy}; a copy is remade when anything in movie_key changes, or the copy does."""
    outdir.mkdir(parents=True, exist_ok=True)
    todo, out = [], {}
    for name, cues in movie_cues().items():
        src, path = ROOT / "work/disc/tree" / name, outdir / name
        out[name] = path
        key = movie_key(src, cues)
        if not fresh(path, key):
            todo.append((src, path, cues, key))
    if todo:
        with ProcessPoolExecutor(6) as pool:
            runs = [pool.submit(movie, src, path, cues) for src, path, cues, _ in todo]
            for run, (_, path, _, key) in zip(runs, todo):
                run.result()
                path.with_suffix(".key").write_text(stamp(path, key))
    return out
