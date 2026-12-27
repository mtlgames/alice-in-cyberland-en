# Engine: overlays, story script, scene loading

All **verified** by `tools/debug/warp.lua` / `viewer.lua` booting them (see `tools/debug/scenes.tsv`), unless marked.

## Overlays (GG.EXE)
- Loader `0x8002AD24(a0 = overlay number)`; current number at `0x8002645C`. Name/entry table from `0x800495E4`, 8 bytes per
  number: 2 ADV, 3 MOVIE, 4 EVENT, 5 EYE, 6 TITLE, 7 ENDING, 8 MAP, 9 KARAPRI, 10 KARAOKE, 11 DOKA, 12 CSEL, 13 SUBT.

## Story script
- `SF_01A.GG` is the whole story flow. Interpreter `0x80029680`: `op = *p; p = table[op](p + 1)`, table `0x800494CC`,
  dispatch `jalr` at `0x80029748`. Scene packs' own `.GG` use the same interpreter (**guess**).
- Overlay ops (args are u16 unless noted): 2 ADV (hi, lo of the scene key), 3 movie (path string), 4 event (n),
  5 eye-catch (TIM name), 6 title (1), 7 ending, 8 map (0, n), 9 karaoke, 0xB DOKA, 0xC battle/CSEL (6 values),
  0xD subtitle card (TIM name).

## Scene key
- Stored as a u32 at `0x80026468` (pointer to it at `0x80028030`). ADV builds `P%cS%4s` from `"%6X" % key` at
  `0x8009F7F0` (chapter char at `0x8009F7F1`, 4-char id after it), e.g. `0x11020A` -> `P1S020A`.
- The top digit is 1 or 2 per scene (taken from SF_01A.GG). With 0 the scene loads with broken graphics. What it selects
  is not known (**guess**: window/portrait layout).
- 8 packs have no call in SF_01A.GG or any `.GG`: P1S190A P1S410A P5S140A P5S151A P5S152A P6S1000 P6S110A P6S190A. The
  warp uses top digit 1 for them.

## ADV text lookup
- `0x80098A24(a0 = text key)`: searches the loaded `.SCB` (pointer at `0x800CCDA0`: u16 0, u16 count, 16-byte records),
  keeps the last key at `0x8009F268`. The string viewer swaps `a0` there.
