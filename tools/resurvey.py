"""Second reading of every exported picture (tools/survey.py export) at full size, by the review agent, for Japanese
the thumbnail survey missed. Sheets and answers go to work/resurvey/; an answered sheet is not asked again.

    python -X utf8 tools/resurvey.py [PART]  then prints every picture with Japanese that gfx/list.tsv doesn't name;
                                             PART keeps only names containing it (.SPA#)
"""
import csv
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PART = sys.argv[1] if len(sys.argv) > 1 else ""
ALL, OUT = ROOT / "work/gfx/all", ROOT / f"work/resurvey{PART.strip('.#')}"
CELL, COLS, ROWS = (340, 280), 3, 3
PROMPT = """The image is a sheet of pictures from a PlayStation game, each with a 4-digit number above it in yellow.
Find every picture that shows any Japanese writing: kana or kanji, at any size, including tiny, faint, decorative,
handwritten or partly cut off text, signs, window titles and buttons. English-only text does not count.
Answer with one line per such picture, `NUMBER: the Japanese as far as you can read it`, and nothing else.
If no picture has Japanese, answer exactly `none`.
"""


def sheets():
    names = [l.split("\t") for l in (ALL / "names.tsv").read_text(encoding="utf-8").splitlines()]
    names = [n for n in names if PART in n[1]]
    for i in range(0, len(names), COLS * ROWS):
        path = OUT / f"s{i // (COLS * ROWS):03d}.png"
        if not path.exists():
            sheet = Image.new("RGB", (CELL[0] * COLS, CELL[1] * ROWS), (90, 0, 90))
            draw = ImageDraw.Draw(sheet)
            for k, (number, _) in enumerate(names[i : i + COLS * ROWS]):
                x, y = k % COLS * CELL[0], k // COLS * CELL[1]
                picture = Image.open(ALL / f"{number}.png")
                # bigger pages keep their pixels readable: shrink only what overflows the cell
                picture.thumbnail((CELL[0], CELL[1] - 16))
                sheet.paste(picture, (x, y + 16))
                draw.text((x + 2, y + 2), number, (255, 255, 0))
            sheet.save(path)
        yield path


def ask(sheet):
    answer = sheet.with_suffix(".txt")
    if not answer.exists():
        subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "review_agent.py", "codex", "--out", str(answer),
                        "--image", str(sheet)], cwd=ROOT, input=PROMPT, encoding="utf-8", capture_output=True)
    return answer.read_text(encoding="utf-8") if answer.exists() else None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    todo = list(sheets())
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(ask, todo))
    names = dict(l.split("\t") for l in (ALL / "names.tsv").read_text(encoding="utf-8").splitlines())
    with open(ROOT / "gfx/list.tsv", encoding="utf-8", newline="") as f:
        listed = {r["file"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
    unanswered = 0
    for sheet, text in zip(todo, answers):
        if text is None:
            unanswered += 1
            continue
        for line in text.splitlines():
            number, _, japanese = line.partition(":")
            name = names.get(number.strip(" `-*"))
            if name and name not in listed:
                print(f"{number.strip()}\t{name}\t{japanese.strip()}")
    print(len(todo), "sheets,", unanswered, "unanswered")
    return int(bool(unanswered))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
