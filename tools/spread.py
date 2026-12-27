"""Turn "id|English" review fixes into a batches.py fix file, repeating each on its twins: entries with the same speaker,
Japanese and current English (the script repeats scenes as A/B variants).

    python -X utf8 tools/spread.py work/tl/r1.txt   -> work/tl/r1.tsv, then: batches.py fix work/tl/r1.tsv --since none
"""
import re
import sys
from pathlib import Path

import batches


def main(path):
    entries = batches.index()
    fixes = dict(line.split("|", 1) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    if unknown := set(fixes) - set(entries):
        sys.exit(f"unknown ids: {sorted(unknown)}")

    def key(e):
        return e.get("speaker"), re.sub(r"\[(n|scroll|clear)\]", "", e["jp"]), e["en"]

    by_key = {key(entries[i]): en for i, en in fixes.items()}
    out = {i: by_key[key(e)] for i, e in entries.items() if key(e) in by_key} | fixes
    path.with_suffix(".tsv").write_text("".join(f"{i}\t{en}\n" for i, en in out.items()), encoding="utf-8", newline="\n")
    print(f"{len(fixes)} fixes, {len(out)} entries")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
