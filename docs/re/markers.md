# English marker disc

Run `python -X utf8 tools/markers.py check` from the repo root. This builds `build/markers.cue`, exports
`work/qa/markers/text.tsv`, cold boots in PCSX-Redux, checks pixels in the proof shots and runs the skill's
`boxes.py` against [the measured budgets](../boxes.tsv). Use `build` in place of `check` to skip the emulator.
The tour needs Pillow. The shots stay in work/. No changes to the JSON translations are needed.

## What the gate covers

- 2,226 entries and 1,825 inline name fields in 15 groups. Two layout records stay unchanged. Skip `sys.055`
  (marquee padding around a single %s) and `staff.174` (three spaces before a heading control) in translation batches.
- The marker uses the scene pack and key together because keys repeat between packs. The ASCII sample puts the
  short key in the name position. System IDs omit the sys prefix, and the three-cell slot sys.034 says 34M.
  Song tags start with A, R or J. The credits use the three-digit staff index.
- `tests/test_markers.py` decodes the generated streams, checks both halves of paired glyphs and checks the
  four copies of each overlay slot. The emulator samples every **layout**, including both choice paths and all
  three songs. It checks ink positions of the Latin alphabet and bracket strokes in system menus. This does
  not show that every story path visits every key or that every picture has been translated.
- The px rows in boxes.tsv use `Markers.validate` for the actual width and line checks. The original uses different
  strides. Replaying the original SCB advances from x7 with 13 px ink puts all dialogue inside x309 except the extra
  comma following a question mark in PDS115B.01A11040 (origin x307). The original choices fit through x306.
  Discard Japanese line breaks when wrapping the translation.

## Scene layout (verified in ADV and the width tour)

- `tools/lettering.py` supplies the 95 printable ASCII glyphs at codes 0..94. A 2,470-byte ALICE13.FNT replaces
  the 23,478-byte font in every pack. The build rejects a pack larger than its original or an offset >= 0x8000.
  The marker keeps delays at zero. Restore English typing delays and punctuation pauses against the voices in insertion.
- `markers.dialog` starts with a blank step of 9 to inset the first glyph to x16. Body origin is x97, moving right
  for bracketed names over 75 px. The test name [Makoto Kisaragi] uses 108 px. Measure with `markers.pixels`.
  End by x293 exclusive. Three baselines are 18 pixels apart. The SCB high field 19 is masked with 0xF800
  (ADV 0x800992BC), giving 18. Set the last glyph's advance to return to the body origin. At the fourth line
  send commands 1 and 2, then 2 for subsequent rows, repeating the pair every third break as in the source.
  The six-row test ends with rows 4–6 visible. Cap a stream at 256 rendered glyphs including blanks until longer
  pages have been tested. The sole unlabelled entry P2S020A.02A02176 gets one line above the wait arrow.
- **All 42 entries containing [c16] are choices**, including the 18 whose extracted box says dialog. ADV 0x800998F8
  skips the first ten bytes (two dummy glyphs), starts at x17 and ignores per-glyph advances. At 0x80099A68,
  command 16 starts a new row 18 px down. At 0x80099A84, command 32 adds a 5 px gap. Change only the addiu
  immediate at 0x80099F90 from 15 to 7 to fit 39 characters **including** the option number. Preserve the
  number of options and the gap flags. The tour swaps the first prompt's key once to exercise the gap version.
- Review the speaker split of P1S190A.01A19010. Its original brackets contain part of the spoken line before Alice.

## System messages (verified in TITLE)

- System labels use the game's existing 16 px full-width Shift-JIS path at 0x80046358. Preserve ASCII placeholders
  and LF in sys.056–058. The track title scrolls through a 20-byte slice, advanced by two bytes every eight ticks
  (0x80091D78–0x80091DF8). Keep characters two bytes wide. A one-byte character breaks subsequent slices.
  Source slots vary. Budget (slot - 1) // 2 characters until the table is relocated. Plan relocation for short
  track slots to keep full titles. Other overlays contain copies of the same strings.
- sys.060 and sys.061 are save header metadata. TITLE copies exactly 29 or 37 bytes including the terminator
  (0x80094234, 0x80094300, 0x800943D0). The marker caps them at 14 and 16 full-width characters. The normal
  message screen has no title field, so marker.lua previews the two actual strings there. This does not verify
  the BIOS memory card browser. All proof runs use disposable cards.

## Karaoke and staff roll (verified in the marker disc)

- Repack cSTR and cBIT inside the original hFNT extent. Preserve each NUL, layout code and cSTR record count.
  Both loaders put four-byte pointers before the words. KARAOKE allocates 0x1000 bytes at 0x8008C800,
  ENDING allocates 0x1800 at 0x8008C02C. The marker checks both allocations. Repeated pairs share a font cell.
- KARAOKE uses 14 px cells with two 7 px letters. The cue index at 0x8009E0FC (read by the code at 0x8008DFAC) selects pointer (index + 1)
  for nonzero indices. The title and three CRLF-separated credit lines occupy records 0 and 1. They are
  marked and preserved as metadata. Visible lyrics start at .004. The original timings stay attached to the
  same records. A full line of 40 letters spans x20..299. Check highlight timing with final English during QA.
- ENDING measures the widest line in a group (0x8008C21C, 0x8008C8A4), then centres the group.
  A cell is 12 px, FF20 is a 6 px space, FF40 ends a group, FF5B frames a heading and FF5F underlines it.
  Body pitch is 16 px and heading pitch 20 px. The paired font fits 24 letters per row in both side layouts.
  The final group is centred. The tour reaches staff.176 at frame 15700. Continuing this **debug warp** past
  frame 17100 pauses at PC 8002804C on both original and marker discs. Test the natural ending separately.
- Marker pairs repeat often. Real translations may need more pairs than fit in the original extents or texture
  buffers. Plan a single-letter stride patch or a different font packing scheme before shortening any names.
  In particular, split long cast pairs into separate rows if needed and recheck the group height and buffer size.
