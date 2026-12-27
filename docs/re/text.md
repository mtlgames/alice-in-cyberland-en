# Archive and scene text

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

The advance is per glyph and set by the script: proportional English needs only narrow glyphs and advance words, no
renderer patch (**guess** until the phase-5 spike shows it).

### Font ALICE13.FNT - verified
903 glyphs x 26 bytes (13 rows of u16 little-endian, bit 15 = left pixel, 13 px wide), identical in all 131 packs. Every glyph is
used and codes follow first use in the script, not JIS. Glyph 0 = `　`, 1 = `【`, 2 = `】`; lines start `【speaker】　`.
Codes have 12 bits, so there is room for English glyphs up to 0xFFE; the pack's load buffer size is not known yet.
Drawn glyphs are cached in VRAM as 16x14 cells, 256 per box (ADV 0x800993A8).
472 of 903 glyphs are named by aligning with the `.DAT` copies (`tools/crib.py` -> `work/crib.json`); the other 431
must be read from a labelled glyph sheet with script context.

## Other text found by a Shift-JIS scan (not mapped yet)
- Memory-card messages: 28 strings each in `ADV`, `MAP`, `EYE`, `TITLE` `.BIN` (same text, four copies).
- Not yet looked at: `BATTLE.EXE`, `MOJI00.TIM`, `STATUS.FA`, `MENU.PAC` (8 TIMs), `KARAOKE.BIN` lyrics, `SUBT.BIN`, `ENDING.BIN`,
  `DOKA.BIN`, `EYE*.TIM`, `TITLE*.TIM`, FA2 backgrounds (LZSS-like compression, starts with an MBD name; decoder not written).
- `BS` files are MDEC stills; `SPA` sprites; `HBS`/`VAB` sound.
