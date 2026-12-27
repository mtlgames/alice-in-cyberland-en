"""Decode every .SCB string with tbl/font.txt -> work/script_jp.tsv (scene, key, id, text); report crib mismatches.

Commands show as <n>; end (0) is dropped.
"""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pac  # noqa: E402
import scb  # noqa: E402

TABLE = "".join((ROOT / "tbl/font.txt").read_text("utf-8").split("\n"))


def strings():
    for p in sorted((ROOT / "work/pac").glob("*.PAC")):
        d = p.read_bytes()
        m = {n.rsplit(".")[-1]: d[o:o + s] for _, n, o, s in pac.entries(d) if n}
        if "SCB" not in m:
            continue
        crib = {}
        for line in m["DAT"].decode("cp932", "replace").splitlines():
            if "//" in line and "," in line:
                head, _, tail = line.partition("//")
                crib.setdefault(head.split(",")[0].strip(), tail.strip())
        for key, off, ident in scb.records(m["SCB"]):
            toks, _ = scb.decode(m["SCB"], off)
            text = "".join(
                (f"<{t.code}>" if t.code else "") if t.cmd else ("" if t.code == scb.NONE else TABLE[t.code])
                for t in toks
            )
            name = ident.split(b"\0")[0].decode("ascii", "replace").strip()
            yield p.stem, key, name, text, crib.get(name) or crib.get(f"{key:X}")


if __name__ == "__main__":
    assert len(TABLE) == 903, len(TABLE)
    out, diff, n = [], Counter(), 0
    for scene, key, name, text, c in strings():
        out.append(f"{scene}\t{key:08X}\t{name}\t{text}")
        if c:
            c = c.replace(" ", "").replace("\t", "").replace("〜", "～")
            who, colon, said = c.partition(":")
            want = f"【{who}】　{said}" if colon else c
            if len(want) == len(text):
                diff.update((a, b) for a, b in zip(text, want) if a != b)
                n += 1
    (ROOT / "work/script_jp.tsv").write_text("\n".join(out) + "\n", "utf-8")
    print(len(out), "strings,", n, "compared; mismatches (table, crib):", diff.most_common(60))
