"""Align SCB glyph streams with the .DAT comments; vote a glyph -> character table. Also: coverage and commands."""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pac  # noqa: E402
import scb  # noqa: E402

votes = defaultdict(Counter)
cmds, gaps, nrec, nomatch, lens, roundtrip = Counter(), Counter(), 0, 0, Counter(), 0
strings = []
used = Counter()
for p in sorted((ROOT / "work/pac").glob("*.PAC")):
    d = p.read_bytes()
    m = {n.rsplit(".")[-1]: d[o:o + s] for _, n, o, s in pac.entries(d) if n}
    if "SCB" not in m:
        continue
    text = m["DAT"].decode("cp932", "replace")
    crib = {}
    for line in text.splitlines():
        if "//" in line and "," in line:
            head, _, tail = line.partition("//")
            crib.setdefault(head.split(",")[0].strip(), tail.strip())
    s = m["SCB"]
    ends = []
    for key, off, ident in scb.records(s):
        nrec += 1
        toks, end = scb.decode(s, off)
        ends.append((off, end))
        roundtrip += scb.encode(toks) == s[off:end]
        name = ident.split(b"\0")[0].decode("ascii", "replace").strip()
        cmds.update(t.code for t in toks if t.cmd)
        g = [t.code for t in toks if not t.cmd and t.code != scb.NONE]
        used.update(g)
        strings.append((p.name, hex(key), name, g))
        c = crib.get(name) or crib.get(f"{key:X}")
        if not c:
            nomatch += 1
            continue
        c = c.replace(" ", "").replace("\t", "").replace("〜", "～")
        who, colon, said = c.partition(":")
        want = [f"【{who}】　{said}" if colon else c]
        if len(want[0]) != len(g) and abs(len(want[0]) - len(g)) < 3 and len(sys.argv) > 1:
            print(name, len(g), len(want[0]), want[0])
        lens[len(want[0]) - len(g)] += 1
        for w in want[:1]:
            if len(w) == len(g):
                for a, b in zip(g, w):
                    votes[a][b] += 1
    ends.sort()
    first = 4 + 16 * len(ends)
    last = first
    for a, b in ends:
        if a != last:
            gaps[a - last] += 1
        last = max(last, b)
    gaps["tail", len(s) - last] += 1
print("records", nrec, "roundtrip ok", roundtrip, "no crib", nomatch)
print("cmds", cmds)
print("gaps", gaps.most_common(8))
print("len diff", lens.most_common(12))
print("glyphs used", len(used), "max", max(used), "voted", len(votes))
table = {g: c.most_common(1)[0][0] for g, c in votes.items()}
weak = {g: c.most_common(3) for g, c in votes.items() if c.most_common(1)[0][1] / sum(c.values()) < 0.8}
print("weak", len(weak), list(weak.items())[:10])
print("".join(table.get(i, "□") for i in range(0, 200)))
(ROOT / "work/crib.json").write_text(json.dumps({"table": table, "strings": strings}, ensure_ascii=False), "utf-8")
