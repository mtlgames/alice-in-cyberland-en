"""QA tour of the English disc and, for comparison, the original: every scene pack, screen and movie from a cold boot.

    python -X utf8 tools/tour.py run [--jp] [NAME..]     boot what changed since its last run -> work/qa/runs/{en,jp}/JOB/
    python -X utf8 tools/tour.py view [--jp]             scene lines no route reached, through the game's own box
    python -X utf8 tools/tour.py sheets [scenes|NAME..]  contact sheets -> work/qa/tour/ and, same names, work/qa/tour_jp/

Order: run, view, run --jp, view --jp, sheets. NAME: a scene pack, a warp name (tools/debug/warp.lua), or a job.
A job is skipped while the disc files it read, its scripts and its settings are the ones of its last good run.
Text coverage of the runs: textcover.py work/qa/runs/en build/strings.tsv --waive docs/text_unshown.tsv
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import skill  # noqa: E402

SKILL = Path(skill.SKILL)
sys.path.append(str(SKILL / "scripts"))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import build  # noqa: E402
import draw  # noqa: E402
import extract  # noqa: E402
import insert  # noqa: E402
import pac  # noqa: E402
import pool  # noqa: E402

RUNS = ROOT / "work/qa/runs"
SHEETS = {"en": ROOT / "work/qa/tour", "jp": ROOT / "work/qa/tour_jp"}
CUES = {"en": "build/alice_en.cue", "jp": build.CUE}
WARP_LUA, TOUR_LUA, SYSTEM_LUA = (f"tools/debug/{n}.lua" for n in ("warp", "tour", "system"))
BOX = (0, 150, 320, 224)  # the dialogue window
WARP = 800  # the frame every warp starts at
TITLE, KARAOKE, ENDING = 6, 10, 7  # overlay numbers (docs/re/engine.md)
SONGS = {"karaoke": "alice", "rena": "rena", "juri": "juri"}  # job: song


def presses(*steps):
    """("up", 40) = press up 6 frames, then wait 40; (None, 40) = just wait."""
    return ";".join((f"6 {key};" if key else "") + f"{wait} -" for key, wait in steps)


SAVE = presses((None, 400), ("up", 40), ("up", 40), ("up", 40), ("circle", 1000), ("circle", 400), ("up", 40), ("circle", 1700),
               ("circle", 300))
CONFIG = presses((None, 100), ("circle", 60), ("down", 40), ("circle", 60), ("down", 40), ("circle", 60), ("right", 40),
                 ("circle", 60), ("down", 40), ("circle", 60), ("down", 40), ("circle", 60), ("down", 40), ("circle", 60),
                 ("down", 40), ("circle", 60))
CARD = presses((None, 700), ("start", 60), ("up", 40), ("up", 40), ("circle", 900))  # SYSTEM menu > Load, empty card
JANKEN = presses((None, 600), ("start", 200), *[("circle", 90)] * 90)
RULES = presses((None, 600), ("start", 200), ("down", 60), *[("circle", 240)] * 14)

# screens: job -> (warp name, last frame, frames between shots, emu.py arguments, route after the warp)
SCREENS = {
    "title_menu": ("title_menu", 1800, 60, (), ""),
    "config": ("config", 3000, 20, (), CONFIG),
    "gameover": ("gameover", 1400, 60, (), ""),
    "save": ("eye0001", 5300, 40, (), SAVE),
    "card_scene": ("P1S020A", 3000, 40, (), CARD),
    "card_map": ("map0", 3000, 40, (), CARD),
    "karaoke": ("karaoke", 17000, 60, ("--mash", "90", "--mash-key", "circle"), ""),
    "rena": ("karaoke", 19000, 60, ("--route-str", "1300 -;6 down;60 -;6 circle"), ""),
    "juri": ("karaoke", 19000, 60, ("--route-str", "1300 -;6 down;60 -;6 down;60 -;6 circle"), ""),
    "ending": ("ending", 19000, 100, (), ""),
    "janken": ("doka", 10500, 30, (), JANKEN),
    "janken_rules": ("doka", 5400, 30, (), RULES),
    **{f"battle{n}": (f"battle{n}", 4000, 60, ("--mash", "60", "--mash-key", "circle"), "") for n in range(1, 6)},
    **{f"map{n}": (f"map{n}", 2400, 60, (), "") for n in (0, 2, 5, 9, 11, 17, 18, 19, 23)},
    **{f"event{n}": (f"event{n}", 20000, 120, (), "")
       for n in (0, 5, 10, 13, 14, 16, 18, 20, 21, 22, 23, 24, 26, 29, 33, 34, 35)},
    **{f"eye{n:04}": (f"eye{n:04}", 1800, 60, (), "") for n in (1, 5, 6, 7, 8, 9, 10)},
    **{f"sbti{n:02}": (f"sbti{n:02}", 1400, 40, (), "") for n in range(1, 7)},
}


@lru_cache
def script(pack):
    return json.loads((ROOT / f"script/scene/{pack}.json").read_text("utf-8"))["entries"]


PACKS = sorted(p.stem for p in (ROOT / "script/scene").glob("*.json"))


def key_of(entry):
    return entry["id"].split(".")[1].upper()


@lru_cache
def answers():
    """{pack: {key the scene asks a choice with: number of answers}}"""
    out = {}
    with open(ROOT / "tbl/branches.tsv", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            pack, shown = row["choice"].split(".")
            key = (row["key"] or shown).upper()
            out.setdefault(pack, {})[key] = max(int(row["option"]), out.get(pack, {}).get(key, 0))
    return out


@lru_cache
def pictures_shown():
    """Files of ALICE.PAC whose loading is worth a shot: the redrawn pictures and the containers they sit in."""
    names = {n.split("#")[0].lower() for n in draw.redraws()}
    import fa2
    out = set()
    for name, blob in extract.archive().items():
        inside = []
        if name.upper().endswith(".FA2"):
            inside = [m.lower() for m, _ in pac.files(fa2.decompress(blob))]
        if name.lower() in names or names & set(inside):
            out.add(name.upper())
    return sorted(out)


def lua_keys(keys):
    return "{" + ",".join(f"0x{k}" for k in keys) + "}"


# ---- system strings ----
@lru_cache
def archive(disc):
    data = (ROOT / ("work/build/ALICE.PAC" if disc == "en" else "work/disc/tree/ALICE.PAC")).read_bytes()
    return dict(pac.files(data))


@lru_cache
def title_strings(disc):
    """{sys id: its address in TITLE.BIN on that disc}; the English build moves some (tools/insert.py)."""
    data, out = archive(disc)["TITLE.BIN"], {}
    for e in insert.entries("system.json"):
        at = e["at"]["TITLE.BIN"]
        if disc == "en" and e["en"]:
            raw = insert.system_text(e) + b"\0"
            if not data.startswith(raw, at):
                at = data.rindex(raw)
        out[e["id"]] = insert.BASE + at
    return out


@lru_cache
def tracks():
    """Names of the sound test's tracks in the order it steps through them: {file, name} pointers at TITLE.BIN+0x404."""
    data = archive("jp")["TITLE.BIN"]
    ids = {a: i for i, a in title_strings("jp").items()}
    out = []
    for pos in range(0x408, len(data), 8):
        address = struct.unpack_from("<I", data, pos)[0]
        if address not in ids:
            return out
        out.append(ids[address])


def sound_job():
    """Step through every track and shoot each name as it scrolls through its 10-cell window (a cell per 16 frames)."""
    names = {e["id"]: max(len(e["en"]), len(e["jp"])) for e in insert.entries("system.json")}
    route, shots, at = [(None, 100), ("up", 40), ("up", 40), ("up", 40)], [], 2370
    for i, track in enumerate(tracks()):
        wait = 16 * (names[track] + 4)
        shots += [at + t for t in range(150, wait, 160)] + [at + wait - 10]
        route.append(("right" if i else None, wait))
        at += wait + (6 if i else 0)
    return ("sound", at + 60, ["THEN='" + presses(*route) + "'", *strings_vars()], ("--shots", ",".join(map(str, shots))))


def strings_vars():
    return ["STRS={" + ",".join(f"[0x{a:X}]=true" for a in sorted(set(title_strings(DISC).values()))) + "}", f"STRS_IN={TITLE}"]


# ---- jobs: name -> (warp, last frame, Lua variables, emu.py arguments) ----
DISC = "en"


def scene_jobs():
    out = {}
    for pack in PACKS:
        options = answers().get(pack, {})
        table = "{" + ",".join(f"[0x{k}]={n}" for k, n in sorted(options.items())) + "}"
        for n in range(1, max(options.values(), default=1) + 1):
            out[f"{pack}.{n}"] = (pack, 40000, [f"OPTION={n}", f"OPTIONS={table}"], ())
    return out


def stress_card(first):
    """A card whose five slots name five chapters from `first` on: the game's only list that a player fills.
    Its base is a real save, made with tools/debug/play.lua (work/saves/{en,jp}.mcd)."""
    card = bytearray((ROOT / f"work/saves/{DISC}.mcd").read_bytes())
    struct.pack_into("<5I", card, 0x2200, *range(first, first + 5))
    path = ROOT / f"work/saves/stress{first}_{DISC}.mcd"
    path.write_bytes(card)
    return "--sav", str(path.relative_to(ROOT))


def screen_jobs():
    out = {name: (warp, frames, [f"THEN='{then}'"], ("--shot-every", str(every), *extra))
           for name, (warp, frames, every, extra, then) in SCREENS.items()}
    for first in (1, 2):  # chapters 1 to 5, then 2 to 6
        out[f"stress{first}"] = ("load", 2400, [], ("--shot-every", "100", *stress_card(first)))
    for name, index in (("karaoke", 0x8009E0FC), ("rena", 0x800A3250), ("juri", 0x800A31DC)):  # each song's cue index
        out[name][2].append(f"WATCH={{0x{index:X},{KARAOKE}}}")
    out["ending"][2].append(f"WATCH_A0={{0x8008C21C,{ENDING}}}")  # measures a line of the roll
    out["sound"] = sound_job()
    messages = [title_strings(DISC)[e["id"]] for e in insert.entries("system.json") if e["box"] in ("card", "savetitle")]
    out["cards"] = ("load", 2000 + 120 * len(messages) + 100, ["CYCLE_AT=2000", f"CYCLE={lua_keys(f'{a:X}' for a in messages)}",
                                                             *strings_vars()], ())
    for path in sorted((ROOT / "script/movie").glob("*.json")):
        cues = json.loads(path.read_text("utf-8"))["entries"]
        # one shot in the middle of each subtitle; the picture starts at frame 862 (measured on BANKB)
        shots = [862 + round(60 * (c["start"] + c["end"]) / 2) for c in cues]
        out[f"movie{path.stem}"] = (f"movie{path.stem}", max(shots) + 60, [], ("--shots", ",".join(map(str, shots))))
    out["movieS0P"] = ("movieS0P", 1500, [], ("--shot-every", "60"))
    return out


def view_jobs():
    """The English runs decide what is left, so both discs show the same lines in the same jobs."""
    plan = RUNS / "view.json"
    wanted = json.loads(plan.read_text("utf-8")) if plan.exists() else {}
    out = {}
    for pack, parts in wanted.items():
        for n, (lines, choices) in enumerate(parts, 1):
            out[f"{pack}.v{n}"] = (pack, 40000, [f"WANT_DIALOG={lua_keys(lines)}", f"WANT_CHOICE={lua_keys(choices)}"], ())
    return out


def logged(log, word):
    return set(re.findall(rf"^{word} (\S+)", log.read_text("utf-8", "replace"), re.M)) if log.exists() else set()


def plan_views():
    """Split each pack's unseen lines over runs of as many as its longest route shows."""
    out = {}
    for pack in PACKS:
        rows = script(pack)
        choice = {key_of(e) for e in rows if "[c16]" in e["jp"]}
        logs = [logged(log, "TEXT") for log in (RUNS / "en").glob(f"{pack}.[0-9]*/log.txt")]
        seen = set().union(*logs)
        lines = [key_of(e) for e in rows if key_of(e) not in seen | choice]
        choices = [key_of(e) for e in rows if key_of(e) not in seen and key_of(e) in choice]
        if not lines and not choices:
            continue
        room = max((len(s - choice) for s in logs), default=0) or 1
        asks = max((len(s & choice) for s in logs), default=0) or 1
        count = max(-(-len(lines) // room), -(-len(choices) // asks))
        out[pack] = [(lines[i * room:(i + 1) * room], choices[i * asks:(i + 1) * asks]) for i in range(count)]
    (RUNS / "view.json").write_text(json.dumps(out), encoding="utf-8")


def is_scene(name):
    return "." in name


def scripts(name):
    return [WARP_LUA, TOUR_LUA] if is_scene(name) else [WARP_LUA, TOUR_LUA, SYSTEM_LUA] if name not in (
        "card_scene",) else [WARP_LUA, SYSTEM_LUA]


@lru_cache
def digests(disc):
    return {name: hashlib.sha1(blob).hexdigest() for name, blob in archive(disc).items()}


def job_key(disc, name, job):
    """What a run depends on: the archive files its last run read, the resident program, the movie and the scripts."""
    read = logged(RUNS / disc / name / "log.txt", "LOAD")
    files = {n: h for n, h in digests(disc).items() if n in read or n.endswith((".EXE", ".GG"))}
    if is_scene(name):
        files.pop("MENU.PAC", None)  # the SYSTEM menu's labels: loaded with every scene, never opened in one
    movie = ROOT / "work" / ("build/str" if disc == "en" else "disc/tree") / f"{job[0][5:]}.STR"
    lua = [hashlib.sha1((ROOT / p).read_bytes()).hexdigest() for p in scripts(name)]
    size = hashlib.sha1(movie.read_bytes()).hexdigest() if job[0].startswith("movie") and movie.exists() else ""
    return hashlib.sha1(json.dumps([sorted(files.items()), lua, size, job]).encode()).hexdigest()


def write_strings(folder, name, disc):
    """The run's own table for textcover.py: scene keys repeat between packs, addresses move between builds."""
    rows = []
    if is_scene(name):
        rows = [(e["id"], key_of(e)) for e in script(name.split(".")[0])]
    elif name in ("sound", "cards"):
        rows = [(i, f"{a:08X}") for i, a in title_strings(disc).items()]
    elif name in SONGS:  # cue n > 0 draws record n + 1, and the first two records hold ids 000 to 003
        ids = [e["id"] for e in insert.entries("karaoke.json") if e["id"].split(".")[1] == SONGS[name]]
        rows = [(i, f"{n - 3:08X}") for n, i in enumerate(ids) if n > 3]
    elif name == "ending":
        rows = staff_rows(folder, disc)
    (folder / "strings.tsv").write_text("".join(f"{i}\t{a}\n" for i, a in rows), encoding="utf-8", newline="\n")


def write_all_strings():
    """build/strings.tsv: every string textcover.py has to find. Each run's own table has the real addresses."""
    rows = [e["id"] for pack in PACKS for e in script(pack)]
    rows += [e["id"] for f in ("system.json", "karaoke.json", "staffroll.json") for e in insert.entries(f) if e["en"]]
    (ROOT / "build/strings.tsv").write_text("".join(f"{i}\tFFFFFFFF\n" for i in rows), encoding="utf-8", newline="\n")


def staff_rows(folder, disc):
    """Staff roll ids -> the address of their first record: strings lie in RAM as in the file, the lowest one first."""
    import tpk
    found = next(c for _, tag, c in tpk.blocks(archive(disc)["sroll.tpk"]) if tag == b"hFNT")
    data = found[b"cSTR"]
    words = struct.unpack(f"<{(len(data) - 12) // 2}H", data[12:12 + (len(data) - 12) // 2 * 2])
    starts = [0] + [i + 1 for i, w in enumerate(words) if w == 0]
    # an entry is a record with letters; between them lie records of layout codes only
    starts = [a for a, b in zip(starts, [*starts[1:], len(words) + 1]) if any(0 < w < 0xFF00 for w in words[a:b - 1])]
    seen = sorted(int(a, 16) for a in logged(folder / "log.txt", "TEXT"))
    if not seen:
        return []
    out, record = [], 0
    for e in insert.entries("staffroll.json"):
        if not e[disc]:
            continue  # staff.174 only spaces out the last card
        out.append((e["id"], f"{seen[0] + 2 * starts[record]:08X}"))
        record += 1 + (e["en"].count("[n]") if disc == "en" else 0)
    return out


def run(disc, jobs):
    pics = "PICS={" + ",".join(f"['{n}']=true" for n in pictures_shown()) + "}"

    def boot(name):
        warp, frames, variables, extra = jobs[name]
        dest = RUNS / disc / name
        shutil.rmtree(dest, ignore_errors=True)
        dest.mkdir(parents=True)
        cmd = [sys.executable, "-X", "utf8", str(SKILL / "scripts/emu.py"), CUES[disc], "--out", str(dest), "--debugger",
               "--frames", str(frames), "--timeout", "400", *extra]
        for value in [f"SCENE='{warp}'", pics, *variables]:
            cmd += ["--var", value]
        for path in scripts(name):
            cmd += ["--script", path]
        code = pool.run_cmd(cmd, dest / "emu.log", 420)
        if code == 0 and is_scene(name) and " no text " in (dest / "log.txt").read_text("utf-8", "replace"):
            code = 1
        write_strings(dest, name, disc)
        return code

    write_all_strings()
    results = pool.run_pool(list(jobs), boot, key=lambda n: job_key(disc, n, jobs[n]),
                            marker=lambda n: RUNS / disc / n / "done", cost=lambda n: jobs[n][1])
    bad = {n: r for n, r in results.items() if r.startswith("FAIL")}
    print(f"{disc}: {len(jobs)} jobs, {sum(r == 'ok' for r in results.values())} run, {len(bad)} failed", *bad.items(), sep="\n  ")
    return not bad


# ---- contact sheets ----
def tile(path, crop, zoom, label, size):
    im = Image.new("RGB", (size[0] * zoom, size[1] * zoom + 12), (40, 40, 40))
    if path:
        with Image.open(path) as shot:
            shot = shot.convert("RGB")
            if crop:
                shot = shot.crop(crop)
            shot = shot.crop((0, 0, *size)).resize((size[0] * zoom, size[1] * zoom), Image.NEAREST)
        im.paste(shot, (0, 12))
    ImageDraw.Draw(im).text((2, 0), label, fill=(255, 255, 0))
    return im


def sheet(name, tiles, crop=None, zoom=2, cols=2):
    """tiles: [(label, {disc: path or None})] -> name.png, name_2.png.. in both sheet folders, tile for tile."""
    size = (crop[2] - crop[0], crop[3] - crop[1]) if crop else (320, 240)
    count = cols * (10 if crop else 4)
    for page in range(0, len(tiles), count):
        part = tiles[page:page + count]
        stem = name + (f"_{page // count + 1}" if len(tiles) > count else "")
        for disc, folder in SHEETS.items():
            cell = (size[0] * zoom + 4, size[1] * zoom + 16)
            im = Image.new("RGB", (cell[0] * min(cols, len(part)), cell[1] * -(-len(part) // cols)))
            for i, (label, paths) in enumerate(part):
                im.paste(tile(paths.get(disc), crop, zoom, label, size), (i % cols * cell[0], i // cols * cell[1]))
            im.save(folder / f"{stem}.png")


def pixels(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("L"), dtype=int)


def changed(paths, least=0.01):
    """Shots that differ from the last one kept in more than `least` of their pixels."""
    last, out = None, []
    for path in paths:
        now = pixels(path)
        if now.max() - now.min() < 8:
            continue  # a blank screen between two others
        if last is None or last.shape != now.shape or (abs(now - last) > 24).mean() > least:
            out.append(path)
            last = now
    return out


def twins(path):
    """The same shot of the same job on both discs. The message shots are named by address, which moves."""
    name = path.name
    if name.startswith("m_"):
        ids = {a: i for i, a in title_strings("en").items()}
        name = f"m_{title_strings('jp')[ids[int(path.stem[2:], 16)]]:08X}.png"
    other = RUNS / "jp" / path.parent.name / name
    return {"en": path, "jp": other if other.exists() else None}


def scene_sheet(pack):
    folders, tiles, missing = sorted((RUNS / "en").glob(f"{pack}.*")), [], []
    for e in script(pack):
        key = key_of(e)
        found = next((f for f in folders if any((f / f"{k}_{key}.png").exists() for k in "tc")), None)
        if not found:
            missing.append(e["id"])
            continue
        shots = sorted(found.glob(f"t_{key}_*.png"), key=lambda p: int(p.stem.split("_")[2]))
        shots += [p for p in (found / f"t_{key}.png", found / f"c_{key}.png") if p.exists()]
        tiles += [(f"{e['id']} {p.stem[0]}{p.stem[10:]}", twins(p)) for p in shots]
    sheet(pack, tiles, BOX)
    return missing


def screen_sheet(name):
    folder, missing = RUNS / "en" / name, []
    shots = [p for p in sorted(folder.glob("[fm][0_]*.png")) if p.stem[0] == "m" or int(p.stem[1:]) >= WARP + 10]
    # no two of these shots are alike by design; a still screen elsewhere is kept once
    least = (0.004 if name in ("config", "save", "card_scene", "card_map")
             else 0.06 if name.startswith(("event", "battle", "map")) else 0.01)  # these move all the time
    kept = shots if name.startswith("movie") or name in ("sound", "cards") else changed(shots, least)
    if name.startswith("movie"):
        cues = ROOT / f"script/movie/{name[5:]}.json"
        ids = [c["id"] for c in json.loads(cues.read_text("utf-8"))["entries"]] if cues.exists() else []
        for cue, path in zip(ids, shots):  # the subtitle is what differs from the original's frame
            jp = twins(path)["jp"]
            if jp and (abs(pixels(path) - pixels(jp))[150:] > 60).sum() < 60:
                missing.append(cue)
    if not shots:
        missing.append(name)
    sheet(name, [(f"{name} {p.stem}", twins(p)) for p in kept])
    return missing


def picture_sheet(picture):
    """The first run that loaded it."""
    paths = sorted((RUNS / "en").glob(f"*/p_{picture.replace('.', '-')}_*.png"))
    if not paths:
        return [picture]
    shots = sorted((p for p in paths if p.parent == paths[0].parent), key=lambda p: int(p.stem.rsplit("_", 1)[1]))
    sheet(f"pic_{picture}", [(f"{picture} in {p.parent.name} +{p.stem.rsplit('_', 1)[1]}", twins(p)) for p in changed(shots)])
    return []


def sheets(names):
    for folder in SHEETS.values():
        if not names:
            shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, exist_ok=True)

    def asked(every):
        return [n for n in every if not names or n in names or n.startswith("P") and "scenes" in names]

    with ProcessPoolExecutor(6) as workers:
        parts = [workers.map(scene_sheet, asked(PACKS)), workers.map(screen_sheet, asked(screen_jobs())),
                 workers.map(picture_sheet, asked(pictures_shown()))]
        missing = [m for part in parts for found in part for m in found]
    print(f"{len(list(SHEETS['en'].glob('*.png')))} sheets; not shown: {len(missing)}", *missing, sep="\n  ")
    return not missing


def main():
    global DISC
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("run", "view", "sheets"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jp", action="store_true", help="boot the original disc")
    args = ap.parse_args()
    if args.step == "sheets":
        sys.exit(not sheets(args.names))
    DISC = "jp" if args.jp else "en"
    if args.step == "view":
        if DISC == "en":
            plan_views()
        jobs = view_jobs()
    else:
        jobs = {**screen_jobs(), **scene_jobs()}
    if args.names:
        jobs = {n: j for n, j in jobs.items() if n in args.names or j[0] in args.names}
    sys.exit(not run(DISC, jobs))


if __name__ == "__main__":
    main()
