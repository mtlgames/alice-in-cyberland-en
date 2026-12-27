# Archive and scene text

These are the original format notes. See [the marker build](markers.md) for the tested English font, the separate
choice reader, click-through and scrolling behaviour, overlay formats and size limits.

## ALICE.PAC - verified (all 1,601 files unpack; offsets chain)
Directory of 20-byte records `{char name[12], u32 offset, u32 size}`, ended by an empty record; the first offset is the
directory size. Scene packs (`P*.PAC`, `PC*.PAC`, `PD*.PAC`), `MENU.PAC` and `KARAPRI.PAC` use the same format.
`tools/pac.py list|unpack`. The disc also holds `SLPS_006.36` (small loader), STR movies and two XA voice files.

## Programs
- `GG.EXE`: PS-X EXE at 0x80028000 (resident). `BATTLE.EXE`: PS-X EXE at 0x80118000.
- Overlays (`ADV`, `MAP`, `EVENT`, `EYE`, `TITLE`, `DOKA`, `KARAOKE`, `KARAPRI`, `ENDING`, `MOVIE`, `SUBT`, `CSEL` `.BIN`): load
  base 0x80089E60. **Verified** for ADV (jal targets line up with function prologues); **guess** for the others (DOKA's string
  references point to the same base, the rest not checked).

## Scene pack: ALICE13.FNT, WAIT.TIM, <id>.GG, <id>.SCB, <id>.DAT (131 packs)
- `.GG`: event bytecode, not decoded yet. Holds the text keys (e.g. 0x01A02010) and probably the choices' branches.
- `.DAT`: Shift-JIS source text the game parses for sprites (`SPA FILES`, `GROUP`, `END OF VIEW` keywords are in ADV.BIN). Each
  line `1A02010,0,{...},...// ありす:おっはよ～！` ends with the writers' copy of the line. Good for speaker and context;
  it can differ from the script (e.g. 探/捜), so the `.SCB` is the truth. About half the records have such a line.
- `.SCB`: the text the game draws. `tools/scb.py`; **verified**: 1,868 strings in 131 files roundtrip, no gaps
  (`tests/test_scb.py`). Header `u16 0, u16 count`, then `{u32 key, u32 offset, char id[8]}`. The game reads the offset as
  **signed 16-bit** (ADV 0x80098B58): keep every offset under 0x8000 or patch that load.

### Text stream (ADV.BIN 0x80098A24-0x800998D0) - verified by disassembly and by 596 lines matching their `.DAT` copy
u16 little-endian. Bit 15 set: command = low 12 bits. Else glyph = low 12 bits (0xFFF = draw nothing), then in this order:
| Flag | Extra bytes | Meaning |
|---|---|---|
| 0x1000 | u16 | advance used from now on: x = signed low 10 bits, y = signed high 6 bits |
| 0x2000 | u8 | delay (types the text in time with the voice) |
| 0x4000 | u8 | colour |

Commands (jump table 0x8008B930): 0 end; 1 scroll the box up by 0x12 px; 2 clear; 3 step back one glyph; 4 falls in the
0x80098C7C dispatch, not read yet. In the data the low 12 bits seen are 0, 1, 2, 16 and 32 (0x10 and 0x20 are above the
table, so they look like no-ops there: **guess**, probably read by the event code, e.g. choice markers).

The advance is per glyph and set by the script. Proportional dialogue works with only narrow glyphs and advance words
(verified by the phase 5 tour). Choices use a different reader that ignores advance words.

### Font ALICE13.FNT - verified
903 glyphs x 26 bytes (13 rows of u16 little-endian, bit 15 = left pixel, 13 px wide), identical in all 131 packs. Every glyph is
used and codes follow first use in the script, not JIS. Glyph 0 = `　`, 1 = `【`, 2 = `】`; lines start `【speaker】　`.
Codes have 12 bits, so there is room for English glyphs up to 0xFFE; the pack's load buffer size is not known yet.
Drawn glyphs are cached in VRAM as 16x14 cells, 256 per box (ADV 0x800993A8).
All 903 glyphs are named in `tbl/font.txt` (8 per line, glyph 0 first): **verified** against the 593 lines that match
their `.DAT` copy in length (only writer spelling differences remain) and each other glyph read in context.
`tools/dump.py` decodes all 1,868 strings to `work/script_jp.tsv`.

## Free space
- Scene text: English needs about 100 glyphs, so each pack's `ALICE13.FNT` shrinks by ~20 KB; ALICE.PAC offsets are u32.
  Marker packs stay under the originals' size (original maximum 50,164 bytes, largest original `.SCB` 6,771).
  Keep `.SCB` offsets under 0x8000.
- Overlays and EXE strings: fixed slots; measure per string when they are extracted (phase 4).

## Text outside the scene packs - verified (`tools/extract.py`, `tests/test_extract.py`)
- Shift-JIS: 62 strings, the same list in `MAP`, `ADV`, `EYE`, `TITLE` `.BIN`, all below offset 0x1500, NUL-padded fixed
  slots: 18 memory-card messages, 37 sound-test track names (pointer pairs `{file, name}` from TITLE 0x404), 5 sound-test
  screen strings, 2 save-file titles. How they are drawn is not read yet (**guess**: BIOS kanji font). No other
  Shift-JIS kana in any `.BIN`/EXE, none in `.GG` or outside the `//` comments of `.DAT`.
- Karaoke lyrics (`alice/rena/juri.tpk`) and staff roll (`sroll.tpk`): the `hFNT` block is `cSTR` + `cBIT`.
  `cSTR` = tag, u32 size, u32 count, then u16 values: v draws font cell v-1, 0 = blank, 0xFF20 = space, 0xFF0D 0xFF0A =
  new line, 0xFF40/5B/5F = staff-roll layout (meaning not read). `cBIT` = tag, u32 size, u32 cells, u16 16, u16 13
  (11 for the staff roll), 4 bytes, then from +0x14 one u16 row (bit 15 = left) per glyph row. Cells named in
  `tbl/{alice,rena,juri,sroll}.txt` (10 per line). Line timing is probably in `KARAOKE.BIN` or the data around it
  (**guess**, not read).
- `MOJI00.TIM` (battle kanji): BATTLE.EXE's 32x32 kanji draw routine (0x80121880) and its ASCII string routines
  (0x801213xx) have no callers, so the kanji are likely never shown (**guess**; confirm on battle shots in phase 8).
- Everything else found is drawn art: `docs/re/graphics.md`.
