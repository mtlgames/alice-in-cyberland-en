"""Cold boot the marker disc and compare the glyph masks to the emulated screen."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

from PIL import Image

import lettering

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/qa/markers"
JOBS = [
    ("smoke", "", 2400, ()),
    ("P1S020A", "P1S020A", 2480, ("--mash", "120", "--mash-key", "circle",
                                 "--shots", "1320,1440,1560,1680,2400")),
    ("P1S200A", "P1S200A", 1650, ()),
    ("P2S020A", "P2S020A", 1850, ("--script", "tools/debug/viewer.lua", "--var", "START=18")),
    ("choice32", "P1S020A", 2460, ("--mash", "120", "--mash-key", "circle",
                                   "--script", "tools/debug/marker.lua", "--var", "CHOICE_KEY=0x01A02295")),
    ("load", "load", 1900, ()),
    ("titles", "load", 2240, ("--script", "tools/debug/marker.lua", "--var", "PREVIEW_SAVE=true",
                              "--shots", "1840,2040")),
    ("sound", "sound", 2400, ("--shots", "2200")),
    ("karaoke", "karaoke", 3120, ("--mash", "90", "--mash-key", "circle", "--shots", "2700")),
    ("rena", "karaoke", 4000, ("--route-str", "1300 -;6 down;60 -;6 circle", "--shots", "2800")),
    ("juri", "karaoke", 4000, ("--route-str", "1300 -;6 down;60 -;6 down;60 -;6 circle", "--shots", "2800")),
    ("ending", "ending", 15800, ("--shots", "4000,10750,15700")),
]


def boot(job, cue="build/markers.cue", out=OUT):
    folder, scene, frames, args = job
    dest = out / folder
    options = ["--debugger", "--script", "tools/debug/warp.lua", "--var", f"SCENE='{scene}'"] if scene else []
    subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "emu.py", cue,
                    "--out", str(dest), "--frames", str(frames), "--smoke", *options, *args], cwd=ROOT, check=True)


def shot(file):
    with Image.open(OUT / (file+".png")) as image:
        return image.convert("RGB")


def ink(file, s, x, y, step=0, gap=0, paired=False):
    """Compare every lit pixel, including the last printable column. y = top of the 9 px caps."""
    frame = shot(file)
    for i, c in enumerate(s):
        for row, bits in enumerate(lettering.letter(c, 11, not paired)):
            for col in range(5):
                if bits & (0x8000 >> col):
                    rgb = frame.getpixel((x+col, y+row))
                    if rgb not in ((255, 255, 255), (255, 123, 255)):
                        raise ValueError(f"{file}: missing {c!r} ink at {x+col},{y+row}: {rgb}")
        x += step or lettering.advance(c)
        if i == 0:
            x += gap


def menu(file, x, y):
    # Both brackets of the full-width BIOS [nn] tag. Their strokes are at +2 and +44.
    frame = shot(file)
    if not all(frame.getpixel((x+i, y)) == (255, 255, 255) for i in (2, 3, 4, 5, 41, 42, 43, 44)):
        raise ValueError(f"{file}: no BIOS marker at {x},{y}")


def verify(rows):
    def lines(key):
        return rows[key][2].split("\n")

    for frame, key in ((1320, "10"), (1440, "20"), (1560, "30"), (1680, "40")):
        file = f"P1S020A/f{frame:06}"
        for i, line in enumerate(lines("P1S020A.01A020"+key)[-3:]):
            ink(file, line, 97, 160+18*i)
    ink("P1S200A/final", rows["P1S200A.01A20010#name"][2], 16, 160)
    ink("P1S200A/final", lines("P1S200A.01A20010")[0], 130, 160)
    ink("P2S020A/final", lines("P2S020A.02A02176")[0], 16, 160)
    for file, key, gap in (("P1S020A/f002400", "P1S020A.01A02095", 0),
                           ("choice32/final", "P1S020A.01A02295", 5)):
        for i, line in enumerate(lines(key)):
            ink(file, line, 17, 161+18*i, 7, gap)
    for file in ("load/final", "titles/f001840", "titles/f002040"):
        menu(file, 40, 104)
    for y in (64, 96, 112, 144):
        menu("sound/f002200", 48, y)
    menu("sound/f002200", 144, 64)
    for file, key in (("karaoke/f002700", "alice.004"), ("rena/f002800", "rena.007"), ("juri/f002800", "juri.005")):
        ink(file, lines("kara."+key)[0], 20, 201, 7, paired=True)
    for file, key, x, y in (("f004000", "012", 160, 80), ("f010750", "092", 16, 50), ("f015700", "176", 79, 124)):
        ink("ending/"+file, lines("staff."+key)[0], x, y, 6, paired=True)
    print("Marker tour: ink checks passed")


def tour(rows):
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(boot, JOBS))
    verify(rows)


if __name__ == "__main__":  # the same routes on the English disc, for looking at: work/qa/en/
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(lambda job: boot(job, "build/alice_en.cue", ROOT / "work/qa/en"), JOBS))
