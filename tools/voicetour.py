"""Every voiced EVENT cutscene from a cold boot, one shot in the middle of each subtitle (docs/re/voices.md).

    python -X utf8 tools/voicetour.py run [--jp] [EVENT ...]     work/qa/voice/{en,jp}/eventNN/: v_<clip>_<frame>.png, log.txt
    python -X utf8 tools/voicetour.py sheets [--jp] [EVENT ...]  contact sheets beside them
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import skill  # noqa: E402
SKILL = Path(skill.SKILL)
sys.path.append(str(SKILL / "scripts"))
import pool  # noqa: E402
import voice  # noqa: E402
import voicesubs  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

RUNS = ROOT / "work/qa/voice"
CUES = {"en": "build/alice_en.cue", "jp": "rom/Alice in Cyberland (Japan).cue"}


def shots(event):
    """{clip: [frames after its first sound]}; the middle of each subtitle, or of a clip that has none yet."""
    out = {c: [] for c in voice.events()[event]}
    for e in voicesubs.entries(event):
        out[e["id"].split(".")[1]].append(round((e["start"] + e["end"]) / 2 * voicesubs.FPS))
    return {c: f or [round(voice.table()[c][0] * voice.BLOCK * voicesubs.FPS / 2)] for c, f in out.items()}


def boot(disc, event):
    dest = RUNS / disc / f"event{event:02}"
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    grown = len(voicesubs.routine()) if disc == "en" else 0
    lua = ",".join(f"['{c}']={{{','.join(map(str, f))}}}" for c, f in shots(event).items())
    cmd = [sys.executable, "-X", "utf8", str(SKILL / "scripts/emu.py"), CUES[disc], "--out", str(dest), "--debugger",
           "--frames", "30000", "--timeout", "1200", "--script", "tools/debug/warp.lua", "--script", "tools/debug/eventprobe.lua"]
    for value in (f"SCENE='event{event}'", f"CLIPSHOTS={{{lua}}}", f"LAST='{voice.events()[event][-1]}'", "POISON=1", f"GROWN={grown}"):
        cmd += ["--var", value]
    if disc == "en":
        cmd += ["--var", f"BLOCKEND={voicesubs.BLOCK + len(voicesubs.block(voicesubs.entries(event)))}"]
    code = pool.run_cmd(cmd, dest / "emu.log", 1300)
    log = (dest / "log.txt").read_text("utf-8", "replace") if (dest / "log.txt").exists() else ""
    missed = [f"{c}_{f}" for c, fs in shots(event).items() for f in fs if not (dest / f"v_{c}_{f}.png").exists()]
    changed = re.findall(r"^CHANGED .*", log, re.M)
    if code or "END frame" not in log or missed or changed:
        print(f"{disc} event{event}: exit {code}, missed {missed} {changed}", flush=True)
        return code or 1
    return 0


def sheet(disc, event, columns=4):
    folder = RUNS / disc / f"event{event:02}"
    paths = [folder / f"v_{c}_{f}.png" for c, fs in shots(event).items() for f in fs]
    paths = [p for p in paths if p.exists()]
    tiles = [Image.new("RGB", (324 * columns, 242 * -(-len(paths[i:i + 16]) // columns))) for i in range(0, len(paths), 16)]
    for i, p in enumerate(paths):
        at = i % 16 % columns * 324, i % 16 // columns * 242
        with Image.open(p) as im:
            tiles[i // 16].paste(im.convert("RGB"), (at[0], at[1] + 12))
        ImageDraw.Draw(tiles[i // 16]).text((at[0] + 2, at[1]), p.stem[2:], (255, 255, 0))
    for i, im in enumerate(tiles, 1):
        im.save(folder / f"sheet{i}.png")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["run", "sheets"])
    ap.add_argument("events", nargs="*", type=int)
    ap.add_argument("--jp", action="store_true")
    args = ap.parse_intermixed_args()  # event numbers after --jp too
    disc, events = "jp" if args.jp else "en", args.events or sorted(voice.events())
    if args.mode == "run":
        length = {e: sum(voice.table()[c][0] for c in voice.events()[e]) for e in events}
        results = pool.run_pool(events, lambda e: boot(disc, e), cost=length.get)
        if failed := {e: r for e, r in results.items() if r != "ok"}:
            sys.exit(f"failed: {failed}")
        logs = "".join((RUNS / disc / f"event{e:02}/log.txt").read_text("utf-8", "replace") for e in events)
        print(f"{len(events)} cutscenes, {len(re.findall('^SOUND', logs, re.M))} clips heard")
    for e in events:
        sheet(disc, e)


if __name__ == "__main__":
    main()
